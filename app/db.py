"""SQLite storage: schema, connection helper and first-start seed data."""

import json
import logging
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from . import config

# India has no daylight saving, so a fixed offset is exact.
IST = timezone(timedelta(hours=5, minutes=30))


def now_ist() -> datetime:
    return datetime.now(IST)


def today_str() -> str:
    return now_ist().date().isoformat()


SCHEMA = """
CREATE TABLE IF NOT EXISTS workers (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL,
    trade   TEXT,
    aliases TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS vendors (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL,
    aliases TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS entries (
    id          INTEGER PRIMARY KEY,
    site        TEXT NOT NULL,
    date        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    type        TEXT NOT NULL CHECK (type IN ('advance', 'wage', 'material', 'expense',
                                              'shop_payment', 'cash_in')),
    amount      INTEGER NOT NULL,
    person_id   INTEGER REFERENCES workers(id),
    vendor_id   INTEGER REFERENCES vendors(id),
    item        TEXT,
    quantity    REAL,
    unit        TEXT,
    category    TEXT,
    payment     TEXT NOT NULL DEFAULT 'cash' CHECK (payment IN ('cash', 'upi', 'credit')),
    note        TEXT,
    spoken_text TEXT NOT NULL DEFAULT '',
    language    TEXT
);

CREATE INDEX IF NOT EXISTS idx_entries_date ON entries(date);

CREATE TABLE IF NOT EXISTS attendance (
    id          INTEGER PRIMARY KEY,
    site        TEXT NOT NULL,
    date        TEXT NOT NULL,
    trade       TEXT NOT NULL,
    count       INTEGER NOT NULL,
    spoken_text TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(date);

-- One row per worker per day: present is 1 (full day) or 0.5 (half day). Absent = no row.
CREATE TABLE IF NOT EXISTS worker_attendance (
    id          INTEGER PRIMARY KEY,
    worker_id   INTEGER NOT NULL REFERENCES workers(id),
    date        TEXT NOT NULL,
    present     REAL NOT NULL CHECK (present IN (0.5, 1)),
    spoken_text TEXT NOT NULL DEFAULT '',
    UNIQUE (worker_id, date)
);

CREATE INDEX IF NOT EXISTS idx_worker_attendance_date ON worker_attendance(date);

-- What an entry looked like before every edit or delete, so nothing said is ever lost.
CREATE TABLE IF NOT EXISTS entry_history (
    id         INTEGER PRIMARY KEY,
    entry_id   INTEGER NOT NULL,
    source     TEXT NOT NULL DEFAULT 'entry' CHECK (source IN ('entry', 'attendance')),
    kind       TEXT NOT NULL CHECK (kind IN ('edit', 'delete')),
    changed_at TEXT NOT NULL,
    old_row    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_entry_history_entry ON entry_history(source, entry_id);

-- Spellings the munshi corrected on the confirm card ("cemnt" -> cement), used the next time.
CREATE TABLE IF NOT EXISTS item_aliases (
    alias TEXT PRIMARY KEY,
    item  TEXT NOT NULL
);

-- One row per Save tap: the phone's own id for it. If the phone sends the same save again
-- (the reply was lost on a bad connection), it gets the first answer back, not a second entry.
CREATE TABLE IF NOT EXISTS saves (
    save_id  TEXT PRIMARY KEY,
    saved_at TEXT NOT NULL,
    result   TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Munshi logins made by the owner. The owner signs in with APP_PIN, which is not stored here.
-- pin_hash is a salted scrypt hash: the PIN itself is never kept.
-- session_ver goes up when a munshi is removed, which signs out their phones.
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    role        TEXT NOT NULL DEFAULT 'munshi' CHECK (role IN ('munshi')),
    pin_hash    TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    last_login  TEXT,
    active      INTEGER NOT NULL DEFAULT 1,
    session_ver INTEGER NOT NULL DEFAULT 1
);

-- Who did what and when: sign-ins (and wrong PINs), saves, edits, deletes, setting changes.
-- Rows are only ever added. The owner reads it in the app.
CREATE TABLE IF NOT EXISTS activity (
    id        INTEGER PRIMARY KEY,
    at        TEXT NOT NULL,
    user_name TEXT,
    role      TEXT,
    action    TEXT NOT NULL,
    detail    TEXT,
    ip        TEXT
);

CREATE INDEX IF NOT EXISTS idx_activity_at ON activity(at);
"""


def log_activity(conn: sqlite3.Connection, user: dict | None, action: str, detail: str = "",
                 ip: str | None = None) -> None:
    """Add one line to the activity log. Never changes or removes earlier lines."""
    conn.execute(
        "INSERT INTO activity (at, user_name, role, action, detail, ip) VALUES (?, ?, ?, ?, ?, ?)",
        (now_ist().isoformat(timespec="seconds"), (user or {}).get("name"), (user or {}).get("role"),
         action, (detail or "")[:300], ip),
    )


def get_setting(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def site_name(conn: sqlite3.Connection) -> str:
    """Name set in the app's Settings screen, else SITE_NAME from the environment."""
    return get_setting(conn, "site_name") or config.SITE_NAME


def _connect() -> sqlite3.Connection:
    folder = os.path.dirname(config.DB_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_conn():
    """Open a connection, commit on success, roll back on error, always close."""
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


BACKUPS_KEPT = 14
_backed_up: dict[str, str] = {}      # database path -> day of its last backup


def daily_backup() -> str | None:
    """Copy the ledger to backups/ledger-YYYY-MM-DD.db next to it, once a day, before the first
    change of that day. The last 14 are kept. Returns the new file, or None if there is nothing to do.
    Same disk: this saves the ledger from a bad change, not from losing the server."""
    today = today_str()
    if _backed_up.get(config.DB_PATH) == today or not os.path.exists(config.DB_PATH):
        return None
    folder = os.path.join(os.path.dirname(config.DB_PATH), "backups")
    target = os.path.join(folder, f"ledger-{today}.db")
    try:
        if not os.path.exists(target):
            os.makedirs(folder, mode=0o700, exist_ok=True)
            partial = target + ".part"
            source, copy = sqlite3.connect(config.DB_PATH), sqlite3.connect(partial)
            try:
                source.backup(copy)
            finally:
                copy.close()
                source.close()
            os.chmod(partial, 0o600)
            os.replace(partial, target)
        else:
            target = None
        _backed_up[config.DB_PATH] = today
        old = sorted(f for f in os.listdir(folder) if f.startswith("ledger-") and f.endswith(".db"))
        for name in old[:-BACKUPS_KEPT]:
            os.remove(os.path.join(folder, name))
        return target
    except (OSError, sqlite3.Error):
        logging.getLogger("voice-ledger").exception("daily backup failed")
        return None                  # never stop the munshi from saving


def init_db() -> None:
    daily_backup()                   # before any change an update makes to the tables
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate_entry_types(conn)
        _add_column(conn, "workers", "daily_rate", "INTEGER")
        _add_column(conn, "entries", "created_by", "TEXT")      # who said it: owner or a munshi
        _add_column(conn, "attendance", "created_by", "TEXT")
        if _is_empty(conn):
            _seed(conn)


def _add_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    """Add a column to an existing table if it is not there yet (safe to run on every start)."""
    if column not in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _migrate_entry_types(conn: sqlite3.Connection) -> None:
    """Databases made before wages and shop payments existed only allow four types.
    SQLite cannot change a CHECK, so copy the rows into a table with the new one."""
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'entries'").fetchone()
    if not sql or "'wage'" in sql[0]:
        return
    start = SCHEMA.index("CREATE TABLE IF NOT EXISTS entries")
    create = SCHEMA[start:SCHEMA.index(");", start) + 2]
    conn.execute("ALTER TABLE entries RENAME TO entries_old")
    conn.execute(create)
    columns = ", ".join(r[1] for r in conn.execute("PRAGMA table_info(entries_old)"))
    conn.execute(f"INSERT INTO entries ({columns}) SELECT {columns} FROM entries_old")
    conn.execute("DROP TABLE entries_old")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_date ON entries(date)")
    conn.commit()


def _is_empty(conn: sqlite3.Connection) -> bool:
    for table in ("entries", "workers", "vendors", "attendance"):
        if conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
            return False
    return True


# Everything the ledger stores about the site. Settings (site name) are kept.
LEDGER_TABLES = ("entry_history", "worker_attendance", "entries", "attendance", "workers", "vendors",
                 "item_aliases", "saves")


def reset_demo(conn: sqlite3.Connection) -> None:
    """Erase entries, attendance, workers and vendors, then re-create the demo data."""
    existing = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    for table in LEDGER_TABLES:        # children first: entries point at workers and vendors
        if table in existing:
            conn.execute(f"DELETE FROM {table}")
    _seed(conn, site_name(conn))


def _seed(conn: sqlite3.Connection, site: str | None = None) -> None:
    """Demo data for today and yesterday so the home screen never opens empty."""
    site = site or config.SITE_NAME
    now = now_ist()
    today = now.date().isoformat()
    yesterday = (now.date() - timedelta(days=1)).isoformat()

    def add_worker(name, trade, rate):
        return conn.execute(
            "INSERT INTO workers (name, trade, aliases, daily_rate) VALUES (?, ?, ?, ?)",
            (name, trade, json.dumps([]), rate),
        ).lastrowid

    def add_vendor(name, aliases):
        return conn.execute(
            "INSERT INTO vendors (name, aliases) VALUES (?, ?)",
            (name, json.dumps(aliases)),
        ).lastrowid

    ramesh = add_worker("Ramesh", "mason", 800)
    suresh = add_worker("Suresh", "helper", 800)
    lakshmi = add_worker("Lakshmi", "helper", 500)
    balaji = add_vendor("Balaji Traders", ["Balaji"])
    sri_sai = add_vendor("Sri Sai Sand Supply", ["Sri Sai", "Sai Sand"])

    yday_morning = (now - timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)

    # (date, created_at, fields)
    rows = [
        # Yesterday
        (yesterday, yday_morning, dict(
            type="cash_in", amount=20000, note="From owner",
            spoken_text="sir se 20000 cash mila", language="hi")),
        (yesterday, yday_morning + timedelta(hours=1, minutes=15), dict(
            type="material", amount=4000, vendor_id=balaji, item="cement",
            quantity=10, unit="bag", payment="credit",
            spoken_text="10 bag cement Balaji Traders se 4000 mein udhaar", language="hi")),
        (yesterday, yday_morning + timedelta(hours=4), dict(
            type="advance", amount=300, person_id=lakshmi,
            spoken_text="Lakshmi ko 300 advance diya", language="hi")),
        (yesterday, yday_morning + timedelta(hours=7, minutes=30), dict(
            type="expense", amount=800, item="tractor hire", category="transport",
            spoken_text="tractor ka bhada 800", language="hi")),
        # Today: spaced out before "now" so nothing is in the future.
        (today, now - timedelta(minutes=95), dict(
            type="advance", amount=500, person_id=ramesh,
            spoken_text="Ramesh ko 500 advance diya", language="hi")),
        (today, now - timedelta(minutes=70), dict(
            type="material", amount=2500, vendor_id=sri_sai, item="sand",
            quantity=1, unit="trolley",
            spoken_text="Sri Sai Sand Supply se ek trolley ret 2500", language="hi")),
        (today, now - timedelta(minutes=40), dict(
            type="expense", amount=120, item="chai", category="food",
            spoken_text="chai 120", language="hi")),
        (today, now - timedelta(minutes=15), dict(
            type="advance", amount=1500, person_id=suresh, payment="upi",
            spoken_text="Suresh ko pandrah sau advance UPI se", language="hi")),
    ]

    for date, created, fields in rows:
        record = {
            "site": site, "date": date, "created_at": created.isoformat(timespec="seconds"),
            "person_id": None, "vendor_id": None, "item": None, "quantity": None,
            "unit": None, "category": None, "payment": "cash", "note": None,
        }
        record.update(fields)
        cols = ", ".join(record)
        marks = ", ".join("?" for _ in record)
        conn.execute(f"INSERT INTO entries ({cols}) VALUES ({marks})", tuple(record.values()))

    # Who came, person by person: Lakshmi worked a full day yesterday and a half day today.
    for worker_id, day, present in ((ramesh, yesterday, 1), (suresh, yesterday, 1), (lakshmi, yesterday, 1),
                                    (ramesh, today, 1), (suresh, today, 1), (lakshmi, today, 0.5)):
        conn.execute("INSERT INTO worker_attendance (worker_id, date, present, spoken_text) VALUES (?, ?, ?, ?)",
                     (worker_id, day, present, ""))

    spoken = "aaj 2 mason aur 4 helper aaye"
    for trade, count in (("mason", 2), ("helper", 4)):
        conn.execute(
            "INSERT INTO attendance (site, date, trade, count, spoken_text) VALUES (?, ?, ?, ?, ?)",
            (site, today, trade, count, spoken),
        )
