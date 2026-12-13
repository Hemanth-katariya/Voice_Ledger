"""Checking and saving confirmed entries.

clean_entry() is the single place that decides whether an entry is valid.
It is used for saves now, and for AI parser output later.
"""

import json
import math
import re
import sqlite3
from difflib import SequenceMatcher
from datetime import datetime, timedelta

from . import db, reports
from .names import clean_name, exact_match, match_name, name_key

TYPES = ("advance", "wage", "material", "expense", "shop_payment", "cash_in", "attendance")
PERSON_TYPES = ("advance", "wage")            # money to a worker
VENDOR_TYPES = ("material", "shop_payment")   # bought from, or paid to, a shop
CATEGORIES = ("transport", "tools", "food", "other")
PAYMENTS = ("cash", "upi", "credit")
MAX_AMOUNT = 10_000_000  # 1 crore: anything above is surely a mishearing
MAX_TEXT = 200

ENTRY_SELECT = """
    SELECT e.id, e.site, e.date, e.created_at, e.type, e.amount,
           e.person_id, w.name AS person, e.vendor_id, v.name AS vendor,
           e.item, e.quantity, e.unit, e.category, e.payment, e.note,
           e.spoken_text, e.language, e.created_by
    FROM entries e
    LEFT JOIN workers w ON w.id = e.person_id
    LEFT JOIN vendors v ON v.id = e.vendor_id
"""


class EntryError(ValueError):
    """A user-facing reason the entry cannot be saved."""


def _text(value, limit: int = MAX_TEXT) -> str | None:
    if value is None:
        return None
    s = " ".join(str(value).split())
    return s[:limit] or None


def _number(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        n = float(str(value).replace(",", "").replace("₹", "").strip())
    except ValueError:
        return None
    return n if math.isfinite(n) else None  # drop NaN and infinity


def clean_entry(data: dict) -> dict:
    """Return a cleaned copy of an entry, or raise EntryError with a plain reason."""
    entry_type = _text(data.get("type"))
    if entry_type not in TYPES:
        raise EntryError("Choose a type: advance, wages, material, expense, paid to shop, "
                         "cash in or attendance.")

    out = {
        "type": entry_type,
        "spoken_text": _text(data.get("spoken_text"), 500) or "",
        "language": _text(data.get("language"), 10),
        "note": _text(data.get("note")),
    }

    if entry_type == "attendance":
        rows = []
        for row in data.get("attendance") or []:
            if not isinstance(row, dict):
                continue
            trade = _text(row.get("trade"), 40)
            count = _number(row.get("count"))
            if trade and count is not None and count > 0:
                rows.append({"trade": trade.lower(), "count": int(round(count))})
        if not rows:
            raise EntryError("Add at least one trade with how many people came.")
        out["attendance"] = rows
        out["reduce"] = bool(data.get("reduce"))   # "2 mason kam karo": take these off the day
        return out

    amount = _number(data.get("amount"))
    if amount is None or amount <= 0:
        raise EntryError("Amount is missing.")
    amount = int(round(amount))
    if amount > MAX_AMOUNT:
        raise EntryError("That amount looks too big. Please check it.")
    out["amount"] = amount

    payment = _text(data.get("payment")) or "cash"
    if payment not in PAYMENTS:
        raise EntryError("Payment must be cash, UPI or udhaar.")
    if payment == "credit" and entry_type in ("wage", "shop_payment"):
        raise EntryError("Wages and shop payments are paid by cash or UPI, not udhaar.")
    out["payment"] = payment

    for field in ("person", "vendor"):
        if len(" ".join(str(data.get(field) or "").split())) > 80:
            raise EntryError("That name is too long. Please check it.")
    out["person"] = clean_name(_text(data.get("person"), 80)) or None
    out["vendor"] = clean_name(_text(data.get("vendor"), 80)) or None
    out["item"] = _text(data.get("item"), 80)
    out["unit"] = _text(data.get("unit"), 20)
    quantity = _number(data.get("quantity"))
    out["quantity"] = quantity if quantity is not None and quantity > 0 else None

    category = _text(data.get("category"))
    out["category"] = (category if category in CATEGORIES else "other") if entry_type == "expense" else None

    if entry_type == "advance" and not out["person"]:
        raise EntryError("Who got the advance? Add the person's name.")
    if entry_type == "wage" and not out["person"]:
        raise EntryError("Who got the wages? Add the person's name.")
    if entry_type == "shop_payment" and not out["vendor"]:
        raise EntryError("Which shop was paid? Add the shop's name.")
    # Cash in may name a worker: advance he gave back ("Ramesh ne 500 wapas kiye").
    if entry_type not in PERSON_TYPES + ("cash_in",):
        out["person"] = None
    if entry_type not in VENDOR_TYPES:
        out["vendor"] = None
    if entry_type == "shop_payment":
        out["item"] = out["unit"] = out["quantity"] = None
    return out


def missing_fields(entry: dict) -> list[str]:
    """Fields the app should ask about. Same rules as the rule parser."""
    if entry.get("type") == "attendance":
        return [] if entry.get("attendance") else ["attendance"]
    missing = []
    if not entry.get("amount"):
        missing.append("amount")
    if entry.get("type") in PERSON_TYPES and not entry.get("person"):
        missing.append("person")
    if entry.get("type") in VENDOR_TYPES and not entry.get("vendor"):
        missing.append("vendor")
    return missing


# ---------------------------------------------------------------- people lookups

def load_people(conn: sqlite3.Connection, table: str) -> list[dict]:
    assert table in ("workers", "vendors")
    return [dict(r) for r in conn.execute(f"SELECT id, name, aliases FROM {table} ORDER BY id")]


def _find_or_create(conn: sqlite3.Connection, table: str, name: str) -> int:
    match = match_name(name, load_people(conn, table))
    if match:
        return match["id"]
    return conn.execute(
        f"INSERT INTO {table} (name, aliases) VALUES (?, ?)", (name, json.dumps([]))
    ).lastrowid


# ---------------------------------------------------------------- learning from corrections

def load_item_aliases(conn: sqlite3.Connection) -> dict[str, str]:
    return {r["alias"]: r["item"] for r in conn.execute("SELECT alias, item FROM item_aliases")}


def _similar(a: str, b: str) -> bool:
    """Is `a` a misspelling of `b` (Rames / Ramesh), rather than a different name?"""
    ka, kb = name_key(a), name_key(b)
    if not ka or not kb or ka[0] != kb[0]:
        return False                  # Mahesh is not a spelling of Ramesh
    raw = SequenceMatcher(None, a.casefold(), b.casefold()).ratio()
    return (SequenceMatcher(None, ka, kb).ratio() >= 0.7 or raw >= 0.6
            or ka.startswith(kb) or kb.startswith(ka))


def _learn_name(conn: sqlite3.Connection, table: str, heard: str | None, saved_name: str | None) -> None:
    """The app heard `heard`, the munshi saved `saved_name`: remember the heard spelling as an alias."""
    heard = clean_name(heard)
    if not heard or not saved_name or heard.casefold() == saved_name.casefold():
        return
    records = load_people(conn, table)
    target = exact_match(saved_name, records)
    if not target or exact_match(heard, records) or not _similar(heard, saved_name):
        return                       # a different person or shop, or not a spelling slip: do not guess
    current = match_name(heard, records)
    if current and current["id"] == target["id"]:
        return                       # already understood
    aliases = json.loads(target["aliases"]) if isinstance(target["aliases"], str) else list(target["aliases"] or [])
    if heard not in aliases:
        aliases.append(heard)
        conn.execute(f"UPDATE {table} SET aliases = ? WHERE id = ?", (json.dumps(aliases, ensure_ascii=False), target["id"]))


def _learn_item(conn: sqlite3.Connection, heard_item: str | None, saved_item: str | None, spoken: str | None) -> None:
    """The sentence had a word the app did not know ("cemnt"), and the munshi typed "cement":
    remember that word as meaning cement."""
    from . import lexicon as L
    saved = (saved_item or "").strip().lower()
    if not saved or saved == (heard_item or "").lower() or not spoken:
        return
    best, best_score = None, 0.0
    for word in re.findall(r"[^\W\d_]+", spoken.lower()):
        if len(word) < 3 or norm_word(word) in L.ALL_KEYWORDS or word == saved:
            continue
        score = SequenceMatcher(None, word, saved).ratio()
        if score > best_score:
            best, best_score = word, score
    if best and best_score >= 0.6:
        conn.execute("INSERT INTO item_aliases (alias, item) VALUES (?, ?) "
                     "ON CONFLICT(alias) DO UPDATE SET item = excluded.item", (best, saved))


def norm_word(word: str) -> str:
    from . import lexicon as L
    return L.norm(word)


def learn_from_correction(conn: sqlite3.Connection, saved: dict, heard_as: dict | None) -> None:
    """After a save: if the munshi changed a name or an item on the card, remember what the app
    heard as another spelling of it. heard_as = what the parser filled in before any change."""
    if not heard_as or saved.get("type") == "attendance":
        return
    _learn_name(conn, "workers", heard_as.get("person"), saved.get("person"))
    _learn_name(conn, "vendors", heard_as.get("vendor"), saved.get("vendor"))
    if saved.get("type") in ("material", "expense"):
        _learn_item(conn, heard_as.get("item"), saved.get("item"), saved.get("spoken_text"))


# ---------------------------------------------------------------- saving

def fetch_entry(conn: sqlite3.Connection, entry_id: int) -> dict | None:
    row = conn.execute(ENTRY_SELECT + " WHERE e.id = ?", (entry_id,)).fetchone()
    return dict(row) if row else None


def _person_id(conn: sqlite3.Connection, entry: dict) -> int | None:
    """The worker an entry is about. Advances and wages add a new worker if the name is new.
    Cash in only links a worker already saved: "sir se 20000 mila" must not create a worker "Sir"."""
    if not entry["person"]:
        return None
    if entry["type"] == "cash_in":
        match = match_name(entry["person"], load_people(conn, "workers"))
        return match["id"] if match else None
    return _find_or_create(conn, "workers", entry["person"])


def reduce_attendance(conn: sqlite3.Connection, entry: dict, day: str) -> dict:
    """"2 mason kam karo": take the counts off that day's rows for each trade, newest row first.
    A row that reaches 0 is deleted. Each change is kept in the history, like an edit by hand.
    Raises EntryError, changing nothing, if fewer were marked than asked to take off."""
    for row in entry["attendance"]:
        have = conn.execute("SELECT COALESCE(SUM(count), 0) FROM attendance WHERE date = ? AND trade = ?",
                            (day, row["trade"])).fetchone()[0]
        if have < row["count"]:
            marked = f"only {have} {row['trade']}" if have else f"no {row['trade']}"
            raise EntryError(f"There is {marked} marked for this day, so {row['count']} cannot be taken off.")
    after = []
    for row in entry["attendance"]:
        left = row["count"]
        for old in conn.execute("SELECT * FROM attendance WHERE date = ? AND trade = ? ORDER BY id DESC",
                                (day, row["trade"])).fetchall():
            if not left:
                break
            old = dict(old)
            take = min(left, old["count"])
            left -= take
            if take == old["count"]:
                record_history(conn, old["id"], "delete", old, source="attendance")
                conn.execute("DELETE FROM attendance WHERE id = ?", (old["id"],))
            else:
                record_history(conn, old["id"], "edit", old, source="attendance")
                conn.execute("UPDATE attendance SET count = ? WHERE id = ?", (old["count"] - take, old["id"]))
        total = conn.execute("SELECT COALESCE(SUM(count), 0) FROM attendance WHERE date = ? AND trade = ?",
                             (day, row["trade"])).fetchone()[0]
        after.append({"trade": row["trade"], "count": total, "removed": row["count"]})
    return {"type": "attendance", "date": day, "reduced": True, "attendance": after}


def save_entry(conn: sqlite3.Connection, entry: dict, date: str | None = None, by: str | None = None) -> dict:
    """Insert a cleaned entry. Returns the saved row (or attendance rows). by = who said it."""
    now = db.now_ist()
    day = date or now.date().isoformat()
    site = db.site_name(conn)

    if entry["type"] == "attendance" and entry.get("reduce"):
        return reduce_attendance(conn, entry, day)
    if entry["type"] == "attendance":
        saved = []
        for row in entry["attendance"]:
            row_id = conn.execute(
                "INSERT INTO attendance (site, date, trade, count, spoken_text, created_by) VALUES (?, ?, ?, ?, ?, ?)",
                (site, day, row["trade"], row["count"], entry["spoken_text"], by),
            ).lastrowid
            saved.append({"id": row_id, "date": day, "trade": row["trade"], "count": row["count"]})
        return {"type": "attendance", "date": day, "attendance": saved}

    person_id = _person_id(conn, entry)
    vendor_id = _find_or_create(conn, "vendors", entry["vendor"]) if entry["vendor"] else None
    entry_id = conn.execute(
        """
        INSERT INTO entries (site, date, created_at, type, amount, person_id, vendor_id,
                             item, quantity, unit, category, payment, note, spoken_text, language, created_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (site, day, now.isoformat(timespec="seconds"), entry["type"], entry["amount"],
         person_id, vendor_id, entry["item"], entry["quantity"], entry["unit"],
         entry["category"], entry["payment"], entry["note"], entry["spoken_text"],
         entry["language"], by),
    ).lastrowid
    return fetch_entry(conn, entry_id)


def update_entry(conn: sqlite3.Connection, entry_id: int, entry: dict, date: str) -> dict | None:
    """Overwrite an existing money entry with a cleaned entry. Keeps spoken_text and created_at."""
    if entry["type"] == "attendance":
        raise EntryError("A money entry cannot be turned into attendance. Delete it and add attendance instead.")
    if not conn.execute("SELECT 1 FROM entries WHERE id = ?", (entry_id,)).fetchone():
        return None
    person_id = _person_id(conn, entry)
    vendor_id = _find_or_create(conn, "vendors", entry["vendor"]) if entry["vendor"] else None
    conn.execute(
        """
        UPDATE entries SET date = ?, type = ?, amount = ?, person_id = ?, vendor_id = ?,
               item = ?, quantity = ?, unit = ?, category = ?, payment = ?, note = ?
        WHERE id = ?
        """,
        (date, entry["type"], entry["amount"], person_id, vendor_id, entry["item"],
         entry["quantity"], entry["unit"], entry["category"], entry["payment"], entry["note"],
         entry_id),
    )
    return fetch_entry(conn, entry_id)


# ---------------------------------------------------------------- audit trail

TRACKED_FIELDS = ("date", "type", "amount", "person", "vendor", "item", "quantity", "unit",
                  "category", "payment", "note")
ATTENDANCE_FIELDS = ("date", "trade", "count")


def changed(old: dict, new: dict, fields=TRACKED_FIELDS) -> bool:
    return any(old.get(f) != new.get(f) for f in fields)


def record_history(conn: sqlite3.Connection, entry_id: int, kind: str, old: dict,
                   source: str = "entry") -> None:
    """Keep the old row as it was, with the time and the kind of change ('edit' or 'delete')."""
    conn.execute(
        "INSERT INTO entry_history (entry_id, source, kind, changed_at, old_row) VALUES (?, ?, ?, ?, ?)",
        (entry_id, source, kind, db.now_ist().isoformat(timespec="seconds"),
         json.dumps(old, ensure_ascii=False)),
    )


def history_for(conn: sqlite3.Connection, entry_id: int, source: str = "entry") -> list[dict]:
    """Every earlier version of one entry, newest change first."""
    return [
        {"id": r["id"], "kind": r["kind"], "changed_at": r["changed_at"], "old": json.loads(r["old_row"])}
        for r in conn.execute(
            "SELECT id, kind, changed_at, old_row FROM entry_history WHERE source = ? AND entry_id = ? "
            "ORDER BY id DESC", (source, entry_id))
    ]


def edit_counts(conn: sqlite3.Connection, source: str) -> dict[int, int]:
    return {r["entry_id"]: r["n"] for r in conn.execute(
        "SELECT entry_id, COUNT(*) AS n FROM entry_history WHERE source = ? AND kind = 'edit' "
        "GROUP BY entry_id", (source,))}


# ---------------------------------------------------------------- listing

LIST_LIMIT = 500


def _like(q: str) -> str:
    escaped = q.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def _matching_ids(conn: sqlite3.Connection, table: str, q: str) -> list[int]:
    """People whose name or alias sounds like the search, e.g. 'रमेश' finds Ramesh."""
    match = match_name(q, load_people(conn, table))
    return [match["id"]] if match else []


def _date_filter(column: str, date: str | None, date_from: str | None, date_to: str | None):
    where, args = [], []
    if date:
        where.append(f"{column} = ?")
        args.append(date)
    if date_from:
        where.append(f"{column} >= ?")
        args.append(date_from)
    if date_to:
        where.append(f"{column} <= ?")
        args.append(date_to)
    return where, args


def list_entries(conn: sqlite3.Connection, *, date=None, date_from=None, date_to=None,
                 entry_type=None, q=None, limit: int = LIST_LIMIT) -> list[dict]:
    """Money entries and attendance rows, newest first. Each row has kind 'entry' or 'attendance'."""
    q = (q or "").strip()
    rows: list[dict] = []

    if entry_type != "attendance":
        where, args = _date_filter("e.date", date, date_from, date_to)
        if entry_type:
            where.append("e.type = ?")
            args.append(entry_type)
        if q:
            like = _like(q)
            parts = [f"LOWER(COALESCE({c}, '')) LIKE ? ESCAPE '!'"
                     for c in ("w.name", "v.name", "e.item", "e.category", "e.note", "e.spoken_text")]
            args.extend([like] * len(parts))
            for column, table in (("e.person_id", "workers"), ("e.vendor_id", "vendors")):
                ids = _matching_ids(conn, table, q)
                if ids:
                    parts.append(f"{column} IN ({','.join('?' * len(ids))})")
                    args.extend(ids)
            where.append("(" + " OR ".join(parts) + ")")
        sql = ENTRY_SELECT + (" WHERE " + " AND ".join(where) if where else "")
        sql += " ORDER BY e.date DESC, e.created_at DESC, e.id DESC LIMIT ?"
        rows += [{"kind": "entry", **dict(r)} for r in conn.execute(sql, (*args, limit))]

    if entry_type in (None, "attendance"):
        where, args = _date_filter("date", date, date_from, date_to)
        if q:
            like = _like(q)
            where.append("(LOWER(trade) LIKE ? ESCAPE '!' OR LOWER(spoken_text) LIKE ? ESCAPE '!')")
            args.extend([like, like])
        sql = "SELECT id, site, date, trade, count, spoken_text, created_by FROM attendance"
        sql += (" WHERE " + " AND ".join(where) if where else "")
        sql += " ORDER BY date DESC, id DESC LIMIT ?"
        rows += [
            {"kind": "attendance", "type": "attendance", "created_at": None, **dict(r)}
            for r in conn.execute(sql, (*args, limit))
        ]

    # Newest day first; within a day, timed entries newest first, attendance after them.
    rows.sort(key=lambda r: (r["date"], r["created_at"] or "", r["id"]), reverse=True)
    rows = rows[:limit]
    counts = {"entry": edit_counts(conn, "entry"), "attendance": edit_counts(conn, "attendance")}
    for r in rows:
        r["edits"] = counts[r["kind"]].get(r["id"], 0)     # how many times it was changed
    return rows


# ---------------------------------------------------------------- attendance rows

def clean_attendance_row(data: dict) -> dict:
    trade = _text(data.get("trade"), 40)
    count = _number(data.get("count"))
    if not trade:
        raise EntryError("Which trade? For example mason or helper.")
    if count is None or count <= 0:
        raise EntryError("How many people came? Enter a number above 0.")
    if count > 10_000:
        raise EntryError("That count looks too big. Please check it.")
    return {"trade": trade.lower(), "count": int(round(count))}


def fetch_attendance(conn: sqlite3.Connection, row_id: int) -> dict | None:
    row = conn.execute(
        "SELECT id, site, date, trade, count, spoken_text, created_by FROM attendance WHERE id = ?", (row_id,)
    ).fetchone()
    return {"kind": "attendance", "type": "attendance", "created_at": None, **dict(row)} if row else None


# ---------------------------------------------------------------- warnings before saving

LARGE_AMOUNT = 50_000
DUPLICATE_SECONDS = 60
TYPE_WORDS = {"advance": "advance", "wage": "wage payment", "material": "material purchase",
              "expense": "expense", "shop_payment": "shop payment", "cash_in": "cash received"}


def _rupees(n: int) -> str:
    from .answers import inr
    return "₹" + inr(n)


# Rough price per unit when the site has not bought the item enough times to know its usual rate.
DEFAULT_RATES = {
    ("cement", "bag"): 400, ("brick", "piece"): 8, ("steel rod", "kg"): 70,
    ("sand", "trolley"): 3000, ("stone chips", "trolley"): 3500,
}
RATE_FAR = 3          # more than 3 times, or less than a third of the usual rate, looks wrong
MIN_PAST_BUYS = 2     # past purchases needed before the site's own history is trusted


def usual_rate(conn: sqlite3.Connection, item: str, unit: str) -> float | None:
    """What this item usually costs per unit: the middle of the site's past purchases if there
    are enough of them, else a rough built-in price."""
    rows = conn.execute(
        "SELECT amount * 1.0 / quantity AS per FROM entries WHERE type = 'material' AND LOWER(item) = ? "
        "AND LOWER(COALESCE(unit, '')) = ? AND quantity > 0 ORDER BY per", (item.lower(), unit.lower())
    ).fetchall()
    if len(rows) >= MIN_PAST_BUYS:
        return rows[len(rows) // 2]["per"]
    return DEFAULT_RATES.get((item.lower(), unit.lower()))


def rate_warning(conn: sqlite3.Connection, entry: dict) -> dict | None:
    """"10 bag cement 40000" is 4,000 a bag when cement usually costs about 400."""
    item, unit, qty = entry.get("item"), entry.get("unit"), entry.get("quantity")
    if entry["type"] != "material" or not (item and unit and qty and qty > 0):
        return None
    usual = usual_rate(conn, item, unit)
    if not usual:
        return None
    per = entry["amount"] / qty
    if per > usual * RATE_FAR:
        code, word = "rate_high", "high"
    elif per < usual / RATE_FAR:
        code, word = "rate_low", "low"
    else:
        return None
    data = {"item": item, "unit": unit, "per": int(round(per)), "usual": int(round(usual))}
    return {"code": code, "data": data,
            "message": f"{item.capitalize()} at {_rupees(data['per'])} a {unit} looks {word}. "
                       f"It usually costs about {_rupees(data['usual'])}. Please check the amount."}


def cash_warning(conn: sqlite3.Connection, entry: dict) -> dict | None:
    """Paying more cash than there is in hand: probably cash received was not recorded."""
    if entry["type"] == "cash_in" or entry["payment"] != "cash":
        return None
    in_hand = reports.cash_in_hand(conn, db.today_str())
    if in_hand - entry["amount"] >= 0:
        return None
    left = max(in_hand, 0)
    return {"code": "cash_low", "data": {"left": left},
            "message": f"Only {_rupees(left)} cash in hand for this {_rupees(entry['amount'])} payment. "
                       "Record the cash received first, or save anyway."}


def large_amount_warning(amount: int) -> dict:
    return {"code": "large_amount", "message": f"{_rupees(amount)} is a large amount. Please check it is right."}


def attendance_warning(conn: sqlite3.Connection, entry: dict, day: str) -> dict | None:
    """"2 labour aaye" said again on the same day: more people, or the same ones twice?"""
    again = []
    for row in entry["attendance"]:
        have = conn.execute("SELECT COALESCE(SUM(count), 0) FROM attendance WHERE date = ? AND trade = ?",
                            (day, row["trade"])).fetchone()[0]
        if have:
            again.append((have, row["trade"], have + row["count"]))
    if not again:
        return None
    marked = ", ".join(f"{have} {trade}" for have, trade, _ in again)
    total = ", ".join(f"{total} {trade}" for _, trade, total in again)
    return {"code": "attendance_again", "data": {"marked": marked, "total": total},
            "message": f"Already marked for this day: {marked}. Saving this makes it {total}."}


def claim_save(conn: sqlite3.Connection, save_id: str) -> dict | None:
    """First time this save is seen: None, go ahead. Sent again: what the first one saved.
    The INSERT takes the write lock, so two copies arriving together cannot both go ahead."""
    new = conn.execute("INSERT OR IGNORE INTO saves (save_id, saved_at) VALUES (?, ?)",
                       (save_id, db.now_ist().isoformat(timespec="seconds"))).rowcount
    if new:
        return None
    row = conn.execute("SELECT result FROM saves WHERE save_id = ?", (save_id,)).fetchone()
    return json.loads(row["result"])


def finish_save(conn: sqlite3.Connection, save_id: str, saved: dict) -> None:
    conn.execute("UPDATE saves SET result = ? WHERE save_id = ?",
                 (json.dumps(saved, ensure_ascii=False), save_id))


def save_warnings(conn: sqlite3.Connection, entry: dict, smart: bool = False, day: str | None = None) -> list[dict]:
    """Things to double-check before saving a new entry. Empty list = fine to save.
    smart=True also runs the price and cash checks; the app asks for them (checks: true),
    so other clients of POST /api/entries keep the behaviour they had."""
    if entry["type"] == "attendance":
        if entry.get("reduce"):
            return []                           # reduce_attendance checks there are enough to take off
        found = attendance_warning(conn, entry, day or db.today_str()) if smart else None
        return [found] if found else []
    warnings = []
    amount = entry["amount"]
    if amount > LARGE_AMOUNT:
        warnings.append(large_amount_warning(amount))
    for check in (rate_warning, cash_warning) if smart else ():
        found = check(conn, entry)
        if found:
            warnings.append(found)

    # Same type, person (or shop) and amount saved in the last minute: probably said twice.
    person = match_name(entry["person"], load_people(conn, "workers")) if entry["person"] else None
    vendor = match_name(entry["vendor"], load_people(conn, "vendors")) if entry["vendor"] else None
    if (entry["person"] and not person) or (entry["vendor"] and not vendor):
        return warnings                       # a brand-new name cannot be a repeat
    since = (db.now_ist() - timedelta(seconds=DUPLICATE_SECONDS)).isoformat(timespec="seconds")
    row = conn.execute(
        """
        SELECT created_at FROM entries
        WHERE type = ? AND amount = ? AND person_id IS ? AND vendor_id IS ? AND created_at >= ?
        ORDER BY created_at DESC LIMIT 1
        """,
        (entry["type"], amount, person["id"] if person else None, vendor["id"] if vendor else None, since),
    ).fetchone()
    if row:
        ago = max(1, int((db.now_ist() - datetime.fromisoformat(row["created_at"])).total_seconds()))
        to_shop = " to " if entry["type"] == "shop_payment" else " from "
        who = f" for {person['name']}" if person else f"{to_shop}{vendor['name']}" if vendor else ""
        warnings.append({
            "code": "duplicate",
            "message": f"The same {TYPE_WORDS[entry['type']]} of {_rupees(amount)}{who} "
                       f"was saved {ago} seconds ago. Is this a new one?",
        })
    return warnings
