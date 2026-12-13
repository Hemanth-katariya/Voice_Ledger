"""Totals used by the home tiles, spoken answers and (later) the People screen.

Kept in one place so the tiles and the answers can never disagree.
"""

import sqlite3

# Money that is new spending. A shop payment is not: it pays off material
# already counted when it was bought on udhaar. It still lowers cash in hand.
SPENDING_TYPES = ("advance", "wage", "material", "expense")


def spend_by_type(conn: sqlite3.Connection, day: str, end: str | None = None) -> dict:
    """Spending per type for one day, or for the days from `day` to `end`."""
    totals = {t: 0 for t in SPENDING_TYPES}
    marks = ", ".join("?" for _ in SPENDING_TYPES)
    for r in conn.execute(
        f"SELECT type, SUM(amount) AS total FROM entries "
        f"WHERE date >= ? AND date <= ? AND type IN ({marks}) GROUP BY type",
        (day, end or day, *SPENDING_TYPES),
    ):
        totals[r["type"]] = r["total"]
    return totals


def spend_on(conn: sqlite3.Connection, start: str | None, end: str | None, *, item: str | None = None,
             kind: str | None = None, category: str | None = None) -> dict:
    """Total spent (and how many entries) on one item, kind of entry or category."""
    where = [f"type IN ({', '.join('?' for _ in SPENDING_TYPES)})"]
    args: list = list(SPENDING_TYPES)
    if start:
        where.append("date >= ?")
        args.append(start)
    if end:
        where.append("date <= ?")
        args.append(end)
    if item:
        where.append("LOWER(COALESCE(item, '')) LIKE ?")
        args.append(f"%{item.lower()}%")
    if kind:
        where.append("type = ?")
        args.append(kind)
    if category:
        where.append("category = ?")
        args.append(category)
    row = conn.execute(f"SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS times "
                       f"FROM entries WHERE {' AND '.join(where)}", args).fetchone()
    return {"total": row["total"], "times": row["times"]}


def spend_ranking(conn: sqlite3.Connection, start: str, end: str) -> list[dict]:
    """What the money went on, biggest first: each item (cement, chai), or advances / wages."""
    marks = ", ".join("?" for _ in SPENDING_TYPES)
    totals: dict[str, int] = {}
    for r in conn.execute(
        f"SELECT type, item, category, SUM(amount) AS total FROM entries "
        f"WHERE date >= ? AND date <= ? AND type IN ({marks}) GROUP BY type, item, category",
        (start, end, *SPENDING_TYPES),
    ):
        if r["type"] in ("advance", "wage"):
            label = r["type"]
        else:
            label = (r["item"] or r["category"] or "other").lower()
        totals[label] = totals.get(label, 0) + r["total"]
    return [{"what": k, "total": v} for k, v in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))]


def cash_in_hand(conn: sqlite3.Connection, day: str) -> int:
    """All cash received up to and including the day, minus everything paid in cash. Money that
    came by UPI or bank transfer is recorded, but it is not in the cash box."""
    return conn.execute(
        """
        SELECT COALESCE(SUM(CASE
                   WHEN type = 'cash_in' AND payment = 'cash' THEN amount
                   WHEN type != 'cash_in' AND payment = 'cash' THEN -amount
                   ELSE 0 END), 0)
        FROM entries WHERE date <= ?
        """,
        (day,),
    ).fetchone()[0]


def named_present(conn: sqlite3.Connection, day: str) -> int:
    """Workers marked by name ("Ramesh aaj aaya"), half days included."""
    return conn.execute("SELECT COUNT(*) FROM worker_attendance WHERE date = ?", (day,)).fetchone()[0]


def attendance_by_trade(conn: sqlite3.Connection, day: str, end: str | None = None) -> list[dict]:
    """Head counts per trade for one day, or summed over day..end (worker-days)."""
    return [
        {"trade": r["trade"], "count": r["count"]}
        for r in conn.execute(
            "SELECT trade, SUM(count) AS count FROM attendance "
            "WHERE date BETWEEN ? AND ? GROUP BY trade ORDER BY count DESC, trade",
            (day, end or day),
        )
    ]


def attendance_by_day(conn: sqlite3.Connection, start: str, end: str) -> list[dict]:
    """Head count on each day that has attendance, oldest first."""
    return [
        {"date": r["date"], "count": r["count"]}
        for r in conn.execute(
            "SELECT date, SUM(count) AS count FROM attendance "
            "WHERE date BETWEEN ? AND ? GROUP BY date ORDER BY date",
            (start, end),
        )
    ]


def settle(row: dict) -> dict:
    """Add what the worker has earned and what is still to pay: days worked x daily rate,
    minus advances, minus wages already paid. Needs a daily rate; otherwise both are None.
    A negative amount due means the worker has been paid more than earned so far."""
    rate = row.get("daily_rate")
    if rate:
        earned = int(round(row["days_worked"] * rate))
        row["earned"], row["due"] = earned, earned - row["total"] - row["wages"]
    else:
        row["earned"] = row["due"] = None
    return row


def worker_advances(conn: sqlite3.Connection, day: str) -> list[dict]:
    """Every worker with total advance so far, how many times, today's advance,
    wages paid, days present, days worked, daily rate and the amount due.
    total is what is still out with the worker: advances minus what he gave back
    ("Ramesh ne 500 wapas kiye" is cash in linked to Ramesh)."""
    return [
        settle(dict(r)) for r in conn.execute(
            """
            SELECT w.id, w.name, w.trade,
                   COALESCE(SUM(e.amount), 0)
                     - (SELECT COALESCE(SUM(r.amount), 0) FROM entries r
                         WHERE r.person_id = w.id AND r.type = 'cash_in') AS total,
                   (SELECT COALESCE(SUM(r.amount), 0) FROM entries r
                     WHERE r.person_id = w.id AND r.type = 'cash_in') AS returned,
                   COUNT(e.id) AS times,
                   COALESCE(SUM(CASE WHEN e.date = ? THEN e.amount END), 0) AS today,
                   MAX(e.date) AS last_date,
                   (SELECT COALESCE(SUM(p.amount), 0) FROM entries p
                     WHERE p.person_id = w.id AND p.type = 'wage') AS wages,
                   -- Attendance is counted per trade, so this is the days the
                   -- worker's trade was on site (it cannot see one person).
                   (SELECT COUNT(DISTINCT a.date) FROM attendance a
                     WHERE w.trade IS NOT NULL AND LOWER(a.trade) = LOWER(w.trade)
                       AND a.count > 0) AS days_present,
                   -- Marked person by person ("Ramesh aaya"): full days count 1, half days 0.5.
                   (SELECT COALESCE(SUM(wa.present), 0) FROM worker_attendance wa
                     WHERE wa.worker_id = w.id) AS days_worked,
                   (SELECT COUNT(*) FROM worker_attendance wa WHERE wa.worker_id = w.id) AS days_marked,
                   w.daily_rate AS daily_rate
            FROM workers w
            LEFT JOIN entries e ON e.person_id = w.id AND e.type = 'advance'
            GROUP BY w.id ORDER BY total DESC, w.name
            """,
            (day,),
        )
    ]


def vendor_dues(conn: sqlite3.Connection) -> list[dict]:
    """Every vendor with total bought, total paid back, and amount owed:
    material bought on udhaar minus shop payments. Owed below 0 means paid in advance."""
    return [
        dict(r) for r in conn.execute(
            """
            SELECT id, name, bought, credit, paid, credit - paid AS owed, purchases, last_date
            FROM (
                SELECT v.id, v.name,
                       COALESCE(SUM(CASE WHEN e.type = 'material' THEN e.amount END), 0) AS bought,
                       COALESCE(SUM(CASE WHEN e.type = 'material' AND e.payment = 'credit'
                                         THEN e.amount END), 0) AS credit,
                       COALESCE(SUM(CASE WHEN e.type = 'shop_payment' THEN e.amount END), 0) AS paid,
                       COUNT(CASE WHEN e.type = 'material' THEN 1 END) AS purchases,
                       MAX(e.date) AS last_date
                FROM vendors v
                LEFT JOIN entries e ON e.vendor_id = v.id
                GROUP BY v.id
            )
            ORDER BY owed DESC, bought DESC, name
            """
        )
    ]
