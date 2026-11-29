"""Checking and saving confirmed entries.

clean_entry() is the single place that decides whether an entry is valid.
It is used for saves now, and for AI parser output later.
"""

import json
import sqlite3

from . import config, db
from .names import clean_name, match_name

TYPES = ("advance", "material", "expense", "cash_in", "attendance")
CATEGORIES = ("transport", "tools", "food", "other")
PAYMENTS = ("cash", "upi", "credit")
MAX_AMOUNT = 10_000_000  # 1 crore: anything above is surely a mishearing
MAX_TEXT = 200

ENTRY_SELECT = """
    SELECT e.id, e.site, e.date, e.created_at, e.type, e.amount,
           e.person_id, w.name AS person, e.vendor_id, v.name AS vendor,
           e.item, e.quantity, e.unit, e.category, e.payment, e.note,
           e.spoken_text, e.language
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
    return n if n == n else None  # drop NaN


def clean_entry(data: dict) -> dict:
    """Return a cleaned copy of an entry, or raise EntryError with a plain reason."""
    entry_type = _text(data.get("type"))
    if entry_type not in TYPES:
        raise EntryError("Choose a type: advance, material, expense, cash in or attendance.")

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
    out["payment"] = payment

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
    if entry_type != "advance":
        out["person"] = None
    if entry_type != "material":
        out["vendor"] = None
    return out


def missing_fields(entry: dict) -> list[str]:
    """Fields the app should ask about. Same rules as the rule parser."""
    if entry.get("type") == "attendance":
        return [] if entry.get("attendance") else ["attendance"]
    missing = []
    if not entry.get("amount"):
        missing.append("amount")
    if entry.get("type") == "advance" and not entry.get("person"):
        missing.append("person")
    if entry.get("type") == "material" and not entry.get("vendor"):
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


# ---------------------------------------------------------------- saving

def fetch_entry(conn: sqlite3.Connection, entry_id: int) -> dict | None:
    row = conn.execute(ENTRY_SELECT + " WHERE e.id = ?", (entry_id,)).fetchone()
    return dict(row) if row else None


def save_entry(conn: sqlite3.Connection, entry: dict, date: str | None = None) -> dict:
    """Insert a cleaned entry. Returns the saved row (or attendance rows)."""
    now = db.now_ist()
    day = date or now.date().isoformat()
    site = config.SITE_NAME

    if entry["type"] == "attendance":
        saved = []
        for row in entry["attendance"]:
            row_id = conn.execute(
                "INSERT INTO attendance (site, date, trade, count, spoken_text) VALUES (?, ?, ?, ?, ?)",
                (site, day, row["trade"], row["count"], entry["spoken_text"]),
            ).lastrowid
            saved.append({"id": row_id, "date": day, "trade": row["trade"], "count": row["count"]})
        return {"type": "attendance", "date": day, "attendance": saved}

    person_id = _find_or_create(conn, "workers", entry["person"]) if entry["person"] else None
    vendor_id = _find_or_create(conn, "vendors", entry["vendor"]) if entry["vendor"] else None
    entry_id = conn.execute(
        """
        INSERT INTO entries (site, date, created_at, type, amount, person_id, vendor_id,
                             item, quantity, unit, category, payment, note, spoken_text, language)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (site, day, now.isoformat(timespec="seconds"), entry["type"], entry["amount"],
         person_id, vendor_id, entry["item"], entry["quantity"], entry["unit"],
         entry["category"], entry["payment"], entry["note"], entry["spoken_text"],
         entry["language"]),
    ).lastrowid
    return fetch_entry(conn, entry_id)
