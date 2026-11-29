"""Voice Ledger: FastAPI app serving the API and the static front end."""

import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, db

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SPENDING_TYPES = ("advance", "material", "expense")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Voice Ledger", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
def status():
    sarvam = bool(config.SARVAM_API_KEY)
    gemini = bool(config.GEMINI_API_KEY)
    if sarvam and gemini:
        understanding = "sarvam+gemini"
    elif sarvam:
        understanding = "sarvam"
    elif gemini:
        understanding = "gemini"
    else:
        understanding = "rules"
    return {
        "site_name": config.SITE_NAME,
        "today": db.today_str(),
        "keys": {"sarvam": sarvam, "gemini": gemini},  # true/false only, never the key
        "modes": {
            "speech": "sarvam" if sarvam else "browser",
            "understanding": understanding,
        },
    }


ENTRY_SELECT = """
    SELECT e.id, e.site, e.date, e.created_at, e.type, e.amount,
           e.person_id, w.name AS person, e.vendor_id, v.name AS vendor,
           e.item, e.quantity, e.unit, e.category, e.payment, e.note,
           e.spoken_text, e.language
    FROM entries e
    LEFT JOIN workers w ON w.id = e.person_id
    LEFT JOIN vendors v ON v.id = e.vendor_id
"""


def _check_date(date: str | None) -> str:
    if not date:
        return db.today_str()
    if not DATE_RE.match(date):
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
    return date


@app.get("/api/today")
def today(date: str | None = Query(default=None)):
    day = _check_date(date)
    with db.get_conn() as conn:
        entries = [
            dict(r) for r in conn.execute(
                ENTRY_SELECT + " WHERE e.date = ? ORDER BY e.created_at DESC, e.id DESC",
                (day,),
            )
        ]

        by_category = {t: 0 for t in SPENDING_TYPES}
        for r in conn.execute(
            "SELECT type, SUM(amount) AS total FROM entries "
            "WHERE date = ? AND type != 'cash_in' GROUP BY type",
            (day,),
        ):
            by_category[r["type"]] = r["total"]

        # Cash in hand up to and including this day:
        # all cash received minus everything else that was paid in cash.
        cash_in_hand = conn.execute(
            """
            SELECT COALESCE(SUM(CASE
                       WHEN type = 'cash_in' THEN amount
                       WHEN payment = 'cash' THEN -amount
                       ELSE 0 END), 0)
            FROM entries WHERE date <= ?
            """,
            (day,),
        ).fetchone()[0]

        trades = [
            {"trade": r["trade"], "count": r["count"]}
            for r in conn.execute(
                "SELECT trade, SUM(count) AS count FROM attendance "
                "WHERE date = ? GROUP BY trade ORDER BY count DESC",
                (day,),
            )
        ]

    return {
        "date": day,
        "site_name": config.SITE_NAME,
        "spent_today": sum(by_category.values()),
        "by_category": by_category,
        "cash_in_hand": cash_in_hand,
        "attendance": {"total": sum(t["count"] for t in trades), "by_trade": trades},
        "entries": entries,
    }
