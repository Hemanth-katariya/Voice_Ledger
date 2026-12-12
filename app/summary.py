"""Plain-text daily summary for sharing on WhatsApp (English, Hindi in Roman script, Telugu)."""

import datetime
import sqlite3

from . import db, reports
from .answers import inr
from .entries import ENTRY_SELECT

MAX_LINES = 30

L = {
    "en": {
        "spent": "Spent", "material": "Material", "advance": "Advance", "expense": "Other",
        "wage": "Wages", "shop_payment": "Paid to shop",
        "received": "Cash received", "in_hand": "Cash in hand", "workers": "Workers present",
        "owed": "Udhaar owed to shops", "entries": "Entries", "none": "No entries.",
        "more": "…and {n} more", "upi": "UPI", "credit": "udhaar", "cash_in": "Cash received",
        "footer": "Sent from Voice Ledger", "came": "Came", "to_pay": "Still to pay workers",
    },
    "hi": {
        "spent": "Kharcha", "material": "Material", "advance": "Advance", "expense": "Baaki kharcha",
        "wage": "Mazdoori", "shop_payment": "Udhaar chukaya",
        "received": "Cash mila", "in_hand": "Haath mein cash", "workers": "Mazdoor aaye",
        "owed": "Dukaanon ka udhaar", "entries": "Entries", "none": "Koi entry nahi.",
        "more": "…aur {n} entries", "upi": "UPI", "credit": "udhaar", "cash_in": "Cash mila",
        "footer": "Voice Ledger se bheja", "came": "Aaye", "to_pay": "Mazdooron ko dena baaki",
    },
    "te": {
        "spent": "ఖర్చు", "material": "మెటీరియల్", "advance": "అడ్వాన్స్", "expense": "ఇతర ఖర్చులు",
        "wage": "కూలి", "shop_payment": "షాపుకు చెల్లింపు",
        "received": "వచ్చిన క్యాష్", "in_hand": "చేతిలో క్యాష్", "workers": "వచ్చిన కార్మికులు",
        "owed": "షాపులకు బాకీ", "entries": "ఎంట్రీలు", "none": "ఎంట్రీలు లేవు.",
        "more": "…ఇంకా {n}", "upi": "UPI", "credit": "బాకీ", "cash_in": "వచ్చిన క్యాష్",
        "footer": "Voice Ledger నుండి", "came": "వచ్చినవారు", "to_pay": "కార్మికులకు ఇంకా ఇవ్వాల్సింది",
    },
}


def rs(n) -> str:
    return ("-₹" if n < 0 else "₹") + inr(abs(n))


def _num(q) -> str:
    return str(int(q)) if q == int(q) else str(q)


def entry_line(e: dict, lang: str) -> str:
    t = L[lang]
    if e["type"] in ("advance", "wage"):
        what = f"{t[e['type']]} – {e['person'] or '?'}"
    elif e["type"] == "shop_payment":
        what = f"{t['shop_payment']} – {e['vendor'] or '?'}"
    elif e["type"] == "material":
        qty = f" {_num(e['quantity'])} {e['unit'] or ''}".rstrip() if e["quantity"] else ""
        what = f"{(e['item'] or 'material').capitalize()}{qty}"
        if e["vendor"]:
            what += f" – {e['vendor']}"
    elif e["type"] == "cash_in":
        what = t["cash_in"] + (f" ({e['note']})" if e["note"] else "")
    else:
        what = (e["item"] or e["category"] or "expense").capitalize()
    pay = {"upi": f" ({t['upi']})", "credit": f" ({t['credit']})"}.get(e["payment"], "")
    sign = "+" if e["type"] == "cash_in" else ""
    return f"• {what} {sign}{rs(e['amount'])}{pay}"


def daily_summary(conn: sqlite3.Connection, day: str, lang: str) -> str:
    lang = lang if lang in L else "en"
    t = L[lang]
    name = db.site_name(conn)
    when = datetime.date.fromisoformat(day).strftime("%a, %d %b %Y")
    parts = reports.spend_by_type(conn, day)
    spent = sum(parts.values())
    received = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM entries WHERE date = ? AND type = 'cash_in'", (day,)
    ).fetchone()[0]
    trades = reports.attendance_by_trade(conn, day)
    owing = [v for v in reports.vendor_dues(conn) if v["owed"] > 0]
    entries = [dict(r) for r in conn.execute(
        ENTRY_SELECT + " WHERE e.date = ? ORDER BY e.created_at, e.id", (day,))]

    lines = [f"*{name}* – {when}", ""]
    lines.append(f"*{t['spent']}: {rs(spent)}*")
    split = [f"{t[k]} {rs(parts[k])}" for k in ("material", "wage", "advance", "expense") if parts[k]]
    if split:
        lines.append("   " + " · ".join(split))
    if received:
        lines.append(f"{t['received']}: {rs(received)}")
    lines.append(f"{t['in_hand']}: {rs(reports.cash_in_hand(conn, day))}")
    if trades:
        total = sum(x["count"] for x in trades)
        detail = ", ".join(f"{x['count']} {x['trade']}" for x in trades)
        lines.append(f"{t['workers']}: {total} ({detail})")
    names = [r["name"] for r in conn.execute(
        "SELECT w.name FROM worker_attendance a JOIN workers w ON w.id = a.worker_id "
        "WHERE a.date = ? ORDER BY w.name", (day,))]
    if names:
        lines.append(f"{t['came']}: {', '.join(names)}")
    if day == db.today_str():                     # what is still to pay is as of now, so only for today
        due = sorted((w for w in reports.worker_advances(conn, day) if (w["due"] or 0) > 0),
                     key=lambda w: -w["due"])
        if due:
            detail = ", ".join(f"{w['name']} {rs(w['due'])}" for w in due[:5])
            lines.append(f"{t['to_pay']}: {rs(sum(w['due'] for w in due))} ({detail})")
    if owing:
        detail = ", ".join(f"{v['name']} {rs(v['owed'])}" for v in owing[:5])
        lines.append(f"{t['owed']}: {rs(sum(v['owed'] for v in owing))} ({detail})")

    lines += ["", f"*{t['entries']} ({len(entries)})*"]
    if not entries:
        lines.append(t["none"])
    lines += [entry_line(e, lang) for e in entries[:MAX_LINES]]
    if len(entries) > MAX_LINES:
        lines.append(t["more"].format(n=len(entries) - MAX_LINES))
    lines += ["", f"_{t['footer']}_"]
    return "\n".join(lines)
