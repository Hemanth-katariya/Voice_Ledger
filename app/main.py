"""Voice Ledger: FastAPI app serving the API and the static front end."""

import datetime
import hashlib
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, answers, config, db, reports, summary
from .entries import (
    ENTRY_SELECT, TYPES, EntryError, clean_attendance_row, clean_entry, fetch_attendance,
    list_entries, load_people, save_entry, save_warnings, update_entry,
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Voice Ledger", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def no_stale_pages(request, call_next):
    """Make browsers check for a newer page and script on every load, so an update
    is never hidden behind an old cached app.js. Unchanged files still come back as
    a quick 304, so this costs almost nothing."""
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _versioned(name: str) -> str:
    """'/static/app.js?v=<content hash>': a new URL whenever the file changes, so no
    browser can keep running an old copy after an update."""
    digest = hashlib.sha1((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def home():
    page = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    for name in ("app.js", "style.css"):
        page = page.replace(f'"/static/{name}"', f'"{_versioned(name)}"')
    return HTMLResponse(page)


@app.get("/api/status")
def status():
    with db.get_conn() as conn:
        site = db.site_name(conn)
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
        "site_name": site,
        "today": db.today_str(),
        "keys": {"sarvam": sarvam, "gemini": gemini},  # true/false only, never the key
        "demo_reset": config.DEMO_RESET,
        "modes": {
            "speech": "sarvam" if sarvam else "browser",
            "understanding": understanding,
        },
    }


def _check_date(date: str | None) -> str:
    if not date:
        return db.today_str()
    try:
        if not DATE_RE.match(date):
            raise ValueError
        datetime.date.fromisoformat(date)
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")
    return date


def _optional_date(date: str | None) -> str | None:
    return _check_date(date) if date else None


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

        by_category = reports.spend_by_type(conn, day)
        cash_in_hand = reports.cash_in_hand(conn, day)
        trades = reports.attendance_by_trade(conn, day)
        site = db.site_name(conn)

    return {
        "date": day,
        "site_name": site,
        "spent_today": sum(by_category.values()),
        "by_category": by_category,
        "cash_in_hand": cash_in_hand,
        "attendance": {"total": sum(t["count"] for t in trades), "by_trade": trades},
        "entries": entries,
    }


# ---------------------------------------------------------------- parse and save

class ParseIn(BaseModel):
    text: str = ""
    language: str | None = None


@app.post("/api/parse")
def parse_sentence(body: ParseIn):
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Nothing was heard. Please speak or type again.")
    if len(text) > 500:
        raise HTTPException(status_code=400, detail="That is too long. Say one entry at a time.")
    with db.get_conn() as conn:
        workers = load_people(conn, "workers")
        vendors = load_people(conn, "vendors")
    # Sarvam -> Gemini -> rules; with no keys this is the rule parser straight away.
    return ai.smart_parse(text, body.language, workers, vendors)


class QuestionIn(BaseModel):
    topic: str | None = None
    name: str | None = None
    day: str | None = None
    date_day: int | None = None
    item: str | None = None
    type: str | None = None
    category: str | None = None


class AskIn(BaseModel):
    text: str = ""
    language: str | None = None
    question: QuestionIn | None = None


@app.post("/api/ask")
def ask(body: AskIn):
    """Answer a question. Send the parsed question from /api/parse, or just the text."""
    text = body.text.strip()
    with db.get_conn() as conn:
        if body.question and body.question.topic:
            question = body.question.model_dump()
            lang = (body.language or "hi").split("-")[0].lower()
        else:
            if not text:
                raise HTTPException(status_code=400, detail="Ask a question, for example: aaj kitna kharcha hua?")
            parsed = ai.smart_parse(text[:500], body.language, load_people(conn, "workers"),
                                    load_people(conn, "vendors"))
            if parsed["kind"] != "question":
                raise HTTPException(status_code=400,
                                    detail="That sounds like an entry, not a question. Tap the mic to add it.")
            question, lang = parsed["question"], parsed["language"]
        result = answers.answer(conn, question, lang, db.today_str(), text)
    return {**result, "language": lang if lang in answers.LANGS else "hi", "question": question}


MAX_AUDIO_BYTES = 5 * 1024 * 1024   # about 30 s of speech is well under 1 MB


@app.post("/api/transcribe")
def transcribe(audio: UploadFile = File(...)):
    """Recorded speech -> text with Sarvam. Needs SARVAM_API_KEY; the app uses browser speech without it."""
    if not config.SARVAM_API_KEY:
        raise HTTPException(status_code=400, detail="SARVAM_API_KEY not set. Using browser speech instead.")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="No audio was recorded. Please try again.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="That recording is too long. Say one entry at a time.")
    try:
        return ai.transcribe(data, audio.filename, audio.content_type)
    except ai.AIError as err:
        raise HTTPException(status_code=502, detail=str(err))


class AttendanceRow(BaseModel):
    trade: str | None = None
    count: float | str | None = None


class EntryIn(BaseModel):
    type: str | None = None
    amount: float | str | None = None
    person: str | None = None
    vendor: str | None = None
    item: str | None = None
    quantity: float | str | None = None
    unit: str | None = None
    category: str | None = None
    payment: str | None = None
    note: str | None = None
    attendance: list[AttendanceRow] | None = None
    spoken_text: str | None = None
    language: str | None = None
    date: str | None = None
    confirm: bool = False   # true = the user saw the warnings and chose "Save anyway"


@app.post("/api/entries", status_code=201)
def create_entry(body: EntryIn):
    data = body.model_dump()
    day = _check_date(data.pop("date"))
    confirmed = data.pop("confirm")
    try:
        entry = clean_entry(data)
    except EntryError as err:
        raise HTTPException(status_code=422, detail=str(err))
    with db.get_conn() as conn:
        warnings = [] if confirmed else save_warnings(conn, entry)
        if warnings:
            # 409: not saved yet. The app shows these and offers "Save anyway".
            raise HTTPException(status_code=409, detail={
                "message": " ".join(w["message"] for w in warnings), "warnings": warnings})
        return save_entry(conn, entry, day)


@app.get("/api/entries")
def get_entries(
    date: str | None = Query(default=None),
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    type: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=80),
):
    """All entries (and attendance rows), newest first. Filter by date, date range, type and name."""
    if type and type not in TYPES:
        raise HTTPException(status_code=400, detail="Unknown type.")
    with db.get_conn() as conn:
        return list_entries(
            conn, date=_optional_date(date), date_from=_optional_date(date_from),
            date_to=_optional_date(date_to), entry_type=type or None, q=q,
        )


@app.put("/api/entries/{entry_id}")
def edit_entry(entry_id: int, body: EntryIn):
    data = body.model_dump()
    new_date = data.pop("date")
    try:
        entry = clean_entry(data)
    except EntryError as err:
        raise HTTPException(status_code=422, detail=str(err))
    with db.get_conn() as conn:
        old = conn.execute("SELECT date FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if not old:
            raise HTTPException(status_code=404, detail="That entry was not found. It may have been deleted.")
        day = _check_date(new_date) if new_date else old["date"]
        try:
            return update_entry(conn, entry_id, entry, day)
        except EntryError as err:
            raise HTTPException(status_code=422, detail=str(err))


@app.delete("/api/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int):
    with db.get_conn() as conn:
        if conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="That entry was not found. It may have been deleted.")
    return Response(status_code=204)


class AttendanceIn(BaseModel):
    trade: str | None = None
    count: float | str | None = None
    date: str | None = None


@app.put("/api/attendance/{row_id}")
def edit_attendance(row_id: int, body: AttendanceIn):
    try:
        row = clean_attendance_row(body.model_dump())
    except EntryError as err:
        raise HTTPException(status_code=422, detail=str(err))
    with db.get_conn() as conn:
        old = fetch_attendance(conn, row_id)
        if not old:
            raise HTTPException(status_code=404, detail="That attendance record was not found.")
        day = _check_date(body.date) if body.date else old["date"]
        conn.execute(
            "UPDATE attendance SET date = ?, trade = ?, count = ? WHERE id = ?",
            (day, row["trade"], row["count"], row_id),
        )
        return fetch_attendance(conn, row_id)


@app.delete("/api/attendance/{row_id}", status_code=204)
def delete_attendance(row_id: int):
    with db.get_conn() as conn:
        if conn.execute("DELETE FROM attendance WHERE id = ?", (row_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="That attendance record was not found.")
    return Response(status_code=204)


# ---------------------------------------------------------------- people, summary, settings

@app.get("/api/workers")
def workers():
    """Workers with total advances, wages paid and days present (days their trade was on site)."""
    with db.get_conn() as conn:
        rows = reports.worker_advances(conn, db.today_str())
    return [
        {"id": r["id"], "name": r["name"], "trade": r["trade"], "total_advance": r["total"],
         "advance_today": r["today"], "advances": r["times"], "last_advance": r["last_date"],
         "total_wages": r["wages"], "days_present": r["days_present"]}
        for r in rows
    ]


@app.get("/api/vendors")
def vendors():
    """Vendors with total bought, paid back, and amount owed (udhaar minus payments)."""
    with db.get_conn() as conn:
        rows = reports.vendor_dues(conn)
    return [
        {"id": r["id"], "name": r["name"], "total_bought": r["bought"], "owed": r["owed"],
         "paid": r["paid"],
         "purchases": r["purchases"], "last_purchase": r["last_date"]}
        for r in rows
    ]


@app.get("/api/summary")
def daily_summary(date: str | None = Query(default=None), lang: str = Query(default="en")):
    """Short plain-text summary of a day, ready to share on WhatsApp."""
    day = _check_date(date)
    lang = (lang or "en").split("-")[0].lower()
    with db.get_conn() as conn:
        text = summary.daily_summary(conn, day, lang)
    return {"date": day, "language": lang if lang in summary.L else "en", "text": text}


class ResetIn(BaseModel):
    confirm: bool = False


@app.post("/api/demo/reset")
def demo_reset(body: ResetIn):
    """Demo only: erase the ledger and re-create the demo data. Off unless DEMO_RESET=on."""
    if not config.DEMO_RESET:
        raise HTTPException(status_code=403, detail="Reset is turned off on this server. "
                            "Set DEMO_RESET=on in the server settings to allow it.")
    if not body.confirm:
        raise HTTPException(status_code=400, detail="Send confirm: true to reset the demo data.")
    with db.get_conn() as conn:
        db.reset_demo(conn)
    return {"reset": True, "today": db.today_str()}


class SettingsIn(BaseModel):
    site_name: str | None = None


@app.get("/api/settings")
def get_settings():
    with db.get_conn() as conn:
        return {"site_name": db.site_name(conn), "site_name_default": config.SITE_NAME}


@app.put("/api/settings")
def put_settings(body: SettingsIn):
    name = " ".join((body.site_name or "").split())
    if not name:
        raise HTTPException(status_code=422, detail="Site name cannot be empty.")
    if len(name) > 60:
        raise HTTPException(status_code=422, detail="Site name is too long (60 letters at most).")
    with db.get_conn() as conn:
        db.set_setting(conn, "site_name", name)
        return {"site_name": db.site_name(conn), "site_name_default": config.SITE_NAME}
