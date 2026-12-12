"""SQLite storage: schema, connection helper and first-start seed data."""

import json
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

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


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


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate_entry_types(conn)
        if _is_empty(conn):
            _seed(conn)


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
LEDGER_TABLES = ("entry_history", "worker_attendance", "entries", "attendance", "workers", "vendors")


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

    def add_worker(name, trade):
        return conn.execute(
            "INSERT INTO workers (name, trade, aliases) VALUES (?, ?, ?)",
            (name, trade, json.dumps([])),
        ).lastrowid

    def add_vendor(name, aliases):
        return conn.execute(
            "INSERT INTO vendors (name, aliases) VALUES (?, ?)",
            (name, json.dumps(aliases)),
        ).lastrowid

    ramesh = add_worker("Ramesh", "mason")
    suresh = add_worker("Suresh", "helper")
    lakshmi = add_worker("Lakshmi", "helper")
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

    spoken = "aaj 2 mason aur 4 helper aaye"
    for trade, count in (("mason", 2), ("helper", 4)):
        conn.execute(
            "INSERT INTO attendance (site, date, trade, count, spoken_text) VALUES (?, ?, ?, ?, ?)",
            (site, today, trade, count, spoken),
        )
