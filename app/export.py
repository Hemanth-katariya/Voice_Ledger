"""CSV export of the ledger for the owner or accountant. Opens cleanly in Excel."""

import csv
import io

TYPE_NAMES = {
    "advance": "Advance", "wage": "Wages", "material": "Material", "expense": "Expense",
    "shop_payment": "Paid to shop", "cash_in": "Cash received", "attendance": "Attendance",
}
COLUMNS = ["Date", "Time", "Type", "Person or shop", "Item", "Quantity", "Unit", "Category",
           "Payment", "Amount (Rs)", "Note", "What was said", "Edited"]


def indian_date(iso: str) -> str:
    """2026-12-13 -> 13/12/2026"""
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def _safe(value) -> str:
    """Text a spreadsheet must show as text: "=1+1" typed by someone is not a formula."""
    text = "" if value is None else str(value)
    return "\'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def to_csv(rows: list[dict]) -> bytes:
    """Rows from list_entries(), oldest first, as UTF-8 with a BOM (Excel then reads Hindi and Telugu)."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    ordered = sorted(rows, key=lambda r: (r["date"], r.get("created_at") or "", r["id"]))
    for r in ordered:
        time = (r.get("created_at") or "")[11:16]
        if r["type"] == "attendance":
            writer.writerow([indian_date(r["date"]), time, TYPE_NAMES["attendance"], "", _safe(r.get("trade")),
                             r.get("count"), "", "", "", "", "", _safe(r.get("spoken_text")),
                             "yes" if r.get("edits") else ""])
            continue
        writer.writerow([
            indian_date(r["date"]), time, TYPE_NAMES.get(r["type"], r["type"]),
            _safe(r.get("person") or r.get("vendor")), _safe(r.get("item")),
            "" if r.get("quantity") is None else r["quantity"], _safe(r.get("unit")), _safe(r.get("category")),
            r.get("payment") or "", r["amount"], _safe(r.get("note")), _safe(r.get("spoken_text")),
            "yes" if r.get("edits") else "",
        ])
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")
