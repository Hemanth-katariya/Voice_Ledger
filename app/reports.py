"""Totals used by the home tiles, spoken answers and (later) the People screen.

Kept in one place so the tiles and the answers can never disagree.
"""

import sqlite3

SPENDING_TYPES = ("advance", "material", "expense")


def spend_by_type(conn: sqlite3.Connection, day: str) -> dict:
    totals = {t: 0 for t in SPENDING_TYPES}
    for r in conn.execute(
        "SELECT type, SUM(amount) AS total FROM entries "
        "WHERE date = ? AND type != 'cash_in' GROUP BY type",
        (day,),
    ):
        totals[r["type"]] = r["total"]
    return totals


def cash_in_hand(conn: sqlite3.Connection, day: str) -> int:
    """All cash received up to and including the day, minus everything paid in cash."""
    return conn.execute(
        """
        SELECT COALESCE(SUM(CASE
                   WHEN type = 'cash_in' THEN amount
                   WHEN payment = 'cash' THEN -amount
                   ELSE 0 END), 0)
        FROM entries WHERE date <= ?
        """,
        (day,),
    ).fetchone()[0]


def attendance_by_trade(conn: sqlite3.Connection, day: str) -> list[dict]:
    return [
        {"trade": r["trade"], "count": r["count"]}
        for r in conn.execute(
            "SELECT trade, SUM(count) AS count FROM attendance "
            "WHERE date = ? GROUP BY trade ORDER BY count DESC, trade",
            (day,),
        )
    ]


def worker_advances(conn: sqlite3.Connection, day: str) -> list[dict]:
    """Every worker with total advance so far, how many times, today's advance and days present."""
    return [
        dict(r) for r in conn.execute(
            """
            SELECT w.id, w.name, w.trade,
                   COALESCE(SUM(e.amount), 0) AS total,
                   COUNT(e.id) AS times,
                   COALESCE(SUM(CASE WHEN e.date = ? THEN e.amount END), 0) AS today,
                   MAX(e.date) AS last_date,
                   -- Attendance is counted per trade, so this is the days the
                   -- worker's trade was on site (it cannot see one person).
                   (SELECT COUNT(DISTINCT a.date) FROM attendance a
                     WHERE w.trade IS NOT NULL AND LOWER(a.trade) = LOWER(w.trade)
                       AND a.count > 0) AS days_present
            FROM workers w
            LEFT JOIN entries e ON e.person_id = w.id AND e.type = 'advance'
            GROUP BY w.id ORDER BY total DESC, w.name
            """,
            (day,),
        )
    ]


def vendor_dues(conn: sqlite3.Connection) -> list[dict]:
    """Every vendor with total bought and amount owed (material bought on credit)."""
    return [
        dict(r) for r in conn.execute(
            """
            SELECT v.id, v.name,
                   COALESCE(SUM(e.amount), 0) AS bought,
                   COALESCE(SUM(CASE WHEN e.payment = 'credit' THEN e.amount END), 0) AS owed,
                   COUNT(e.id) AS purchases,
                   MAX(e.date) AS last_date
            FROM vendors v
            LEFT JOIN entries e ON e.vendor_id = v.id AND e.type = 'material'
            GROUP BY v.id ORDER BY owed DESC, bought DESC, v.name
            """
        )
    ]
