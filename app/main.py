"""Voice Ledger: FastAPI app serving the API and the static front end."""

import datetime
import hashlib
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, answers, auth, config, db, export, parser, reports, summary
from .names import match_name
from .entries import (
    ENTRY_SELECT, TYPES, EntryError, clean_attendance_row, clean_entry, fetch_attendance,
    ATTENDANCE_FIELDS, LARGE_AMOUNT, _find_or_create, changed, claim_save, finish_save, large_amount_warning, fetch_entry, history_for, learn_from_correction,
    list_entries, load_item_aliases, load_people, record_history, save_entry, save_warnings, update_entry,
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


# No /docs or /openapi.json: the site is public, and nobody needs a map of its API.
app = FastAPI(title="Voice Ledger", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def site_pin(request, call_next):
    """With APP_PIN set, the ledger and the AI need the site PIN (once per browser).
    The page, script and icons stay public: they hold no ledger data."""
    path = request.url.path
    if (path.startswith("/api/") and path not in auth.OPEN_PATHS
            and not auth.is_unlocked(request)):
        return JSONResponse({"detail": "Enter the site PIN.", "pin": True}, status_code=401,
                            headers={"Cache-Control": "no-store"})
    return await call_next(request)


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
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"          # nobody can put the ledger inside their page
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _versioned(name: str) -> str:
    """'/static/app.js?v=<content hash>': a new URL whenever the file changes, so no
    browser can keep running an old copy after an update."""
    digest = hashlib.sha1((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def home():
    page = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    for name in ("i18n.js", "app.js", "style.css"):
        page = page.replace(f'"/static/{name}"', f'"{_versioned(name)}"')
    return HTMLResponse(page)


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest():
    """Lets a phone add the app to its home screen."""
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json",
                        headers={"Cache-Control": "no-cache"})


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
        "pin_required": auth.pin_required(),
        "modes": {
            "speech": "sarvam" if sarvam else "browser",
            "understanding": understanding,
        },
    }


# ---------------------------------------------------------------- site PIN

class PinIn(BaseModel):
    pin: str = ""


@app.get("/api/session")
def session(request: Request):
    return {"pin_required": auth.pin_required(), "unlocked": auth.is_unlocked(request)}


@app.post("/api/pin")
def enter_pin(body: PinIn, request: Request, response: Response):
    """Right PIN -> a signed pass for this browser, kept for a year."""
    if not auth.pin_required():
        return {"unlocked": True}
    client = auth.client_id(request)
    wait = auth.wait_seconds(client)
    if wait:
        minutes = max(1, round(wait / 60))
        raise HTTPException(status_code=429,
                            detail=f"Too many wrong tries. Wait {minutes} minute{'s' if minutes > 1 else ''} and try again.")
    if not auth.check_pin(body.pin):
        auth.record_wrong(client)
        raise HTTPException(status_code=401, detail="Wrong PIN. Try again.")
    response.set_cookie(auth.COOKIE, auth.pass_value(), max_age=auth.PASS_DAYS * 24 * 3600,
                        httponly=True, samesite="lax", secure=auth.is_https(request), path="/")
    return {"unlocked": True}


@app.post("/api/pin/lock")
def lock(request: Request, response: Response):
    """Sign this browser out (Settings > Lock this phone)."""
    response.delete_cookie(auth.COOKIE, path="/", httponly=True, samesite="lax", secure=auth.is_https(request))
    return {"unlocked": not auth.pin_required()}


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


def _entry_date(date: str | None) -> str:
    """The date of a new or changed entry. A day ahead is allowed: the phone's clock may be off."""
    day = datetime.date.fromisoformat(_check_date(date))
    today = db.now_ist().date()
    if day > today + datetime.timedelta(days=1):
        raise HTTPException(status_code=422, detail="That date is in the future. Please check it.")
    if day < today - datetime.timedelta(days=366):
        raise HTTPException(status_code=422, detail="That date is more than a year ago. Please check it.")
    return day.isoformat()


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
        named = reports.named_present(conn, day)
        site = db.site_name(conn)

    return {
        "date": day,
        "site_name": site,
        "spent_today": sum(by_category.values()),
        "by_category": by_category,
        "cash_in_hand": cash_in_hand,
        # "5 mason aaye" and "Ramesh aaya" may be the same people, so the two are not added up
        "attendance": {"total": max(sum(t["count"] for t in trades), named), "by_trade": trades, "named": named},
        "entries": entries,
    }


# ---------------------------------------------------------------- parse and save

class ParseIn(BaseModel):
    text: str = ""
    language: str | None = None


@app.post("/api/parse")
def parse_sentence(body: ParseIn, request: Request):
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Nothing was heard. Please speak or type again.")
    if len(text) > 500:
        raise HTTPException(status_code=400, detail="That is too long. Say one entry at a time.")
    with db.get_conn() as conn:
        workers = load_people(conn, "workers")
        vendors = load_people(conn, "vendors")
        item_aliases = load_item_aliases(conn)
    # Sarvam -> Gemini -> rules; with no keys this is the rule parser straight away.
    client = auth.client_id(request)
    return ai.smart_parse(text, body.language, workers, vendors, item_aliases,
                          allow_ai=lambda: auth.ai_allowed(client))


class AnswerIn(BaseModel):
    text: str = ""
    language: str | None = None
    want_name: bool = False


@app.post("/api/answer")
def read_short_answer(body: AnswerIn):
    """A short answer on the confirm card ("paanch sau", "nahi, 600 tha", "Suresh ko"):
    only the boxes it names. Rules only, no AI call."""
    text = body.text.strip()[:200]
    with db.get_conn() as conn:
        workers = load_people(conn, "workers")
        vendors = load_people(conn, "vendors")
    return parser.read_answer(text, body.language, workers, vendors, body.want_name)


class QuestionIn(BaseModel):
    topic: str | None = None
    name: str | None = None
    day: str | None = None
    date_day: int | None = None
    item: str | None = None
    type: str | None = None
    category: str | None = None
    names: bool | None = None


class AskIn(BaseModel):
    text: str = ""
    language: str | None = None
    question: QuestionIn | None = None


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    """Answer a question. Send the parsed question from /api/parse, or just the text."""
    text = body.text.strip()
    with db.get_conn() as conn:
        if body.question and body.question.topic:
            question = body.question.model_dump()
            lang = (body.language or "hi").split("-")[0].lower()
        else:
            if not text:
                raise HTTPException(status_code=400, detail="Ask a question, for example: aaj kitna kharcha hua?")
            client = auth.client_id(request)
            parsed = ai.smart_parse(text[:500], body.language, load_people(conn, "workers"),
                                    load_people(conn, "vendors"), allow_ai=lambda: auth.ai_allowed(client))
            if parsed["kind"] != "question":
                raise HTTPException(status_code=400,
                                    detail="That sounds like an entry, not a question. Tap the mic to add it.")
            question, lang = parsed["question"], parsed["language"]
        result = answers.answer(conn, question, lang, db.today_str(), text)
    return {**result, "language": lang if lang in answers.LANGS else "hi", "question": question}


MAX_AUDIO_BYTES = 5 * 1024 * 1024   # about 30 s of speech is well under 1 MB


@app.post("/api/transcribe")
def transcribe(request: Request, audio: UploadFile = File(...)):
    """Recorded speech -> text with Sarvam. Needs SARVAM_API_KEY; the app uses browser speech without it."""
    if not config.SARVAM_API_KEY:
        raise HTTPException(status_code=400, detail="SARVAM_API_KEY not set. Using browser speech instead.")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="No audio was recorded. Please try again.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="That recording is too long. Say one entry at a time.")
    if not auth.ai_allowed(auth.client_id(request)):
        raise HTTPException(status_code=429, detail="Voice AI limit reached for now. Using browser speech instead.")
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
    reduce: bool = False    # attendance only: take these counts off the day ("2 mason kam karo")
    spoken_text: str | None = None
    language: str | None = None
    date: str | None = None
    heard_as: dict | None = None   # what the parser filled in before the munshi changed it
    confirm: bool = False   # true = the user saw the warnings and chose "Save anyway"
    save_id: str | None = Field(default=None, max_length=64)   # the phone's id for this Save tap
    checks: bool = False    # true = also warn about an unusual price or not enough cash in hand


@app.post("/api/entries", status_code=201)
def create_entry(body: EntryIn):
    data = body.model_dump()
    day = _entry_date(data.pop("date"))
    save_id = data.pop("save_id")
    confirmed = data.pop("confirm")
    smart = data.pop("checks")
    heard_as = data.pop("heard_as")
    try:
        entry = clean_entry(data)
    except EntryError as err:
        raise HTTPException(status_code=422, detail=str(err))
    db.daily_backup()
    with db.get_conn() as conn:
        already = claim_save(conn, save_id) if save_id else None
        if already:
            return already                 # the phone sent this save twice
        warnings = [] if confirmed else save_warnings(conn, entry, smart, day)
        if warnings:
            # 409: not saved yet. The app shows these and offers "Save anyway".
            raise HTTPException(status_code=409, detail={
                "message": " ".join(w["message"] for w in warnings), "warnings": warnings})
        try:
            saved = save_entry(conn, entry, day)
        except EntryError as err:            # "2 mason kam karo" with only 1 mason marked
            raise HTTPException(status_code=422, detail=str(err))
        learn_from_correction(conn, saved, heard_as)
        if save_id:
            finish_save(conn, save_id, saved)
        return saved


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


@app.get("/api/export.csv")
def export_csv(
    date: str | None = Query(default=None),
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    type: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=80),
):
    """The ledger as a spreadsheet file (same filters as the ledger). Oldest first, dates as DD/MM/YYYY."""
    if type and type not in TYPES:
        raise HTTPException(status_code=400, detail="Unknown type.")
    first, last = _optional_date(date_from), _optional_date(date_to)
    if first and last and first > last:
        raise HTTPException(status_code=400, detail="The start date is after the end date.")
    with db.get_conn() as conn:
        rows = list_entries(conn, date=_optional_date(date), date_from=first, date_to=last,
                            entry_type=type or None, q=q, limit=100_000)
    name = f"voice-ledger_{first or date or 'all'}_{last or date or 'all'}.csv"
    return Response(content=export.to_csv(rows), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.put("/api/entries/{entry_id}")
def edit_entry(entry_id: int, body: EntryIn):
    data = body.model_dump()
    new_date = data.pop("date")
    db.daily_backup()
    try:
        entry = clean_entry(data)
    except EntryError as err:
        raise HTTPException(status_code=422, detail=str(err))
    with db.get_conn() as conn:
        old = conn.execute("SELECT date FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if not old:
            raise HTTPException(status_code=404, detail="That entry was not found. It may have been deleted.")
        day = _entry_date(new_date) if new_date and new_date != old["date"] else old["date"]
        before = fetch_entry(conn, entry_id)
        if (body.checks and not body.confirm and entry["type"] != "attendance"
                and entry["amount"] > LARGE_AMOUNT and entry["amount"] != before["amount"]):
            raise HTTPException(status_code=409, detail={
                "message": "Large amount", "warnings": [large_amount_warning(entry["amount"])]})
        try:
            updated = update_entry(conn, entry_id, entry, day)
        except EntryError as err:
            raise HTTPException(status_code=422, detail=str(err))
        if before and updated and changed(before, updated):
            record_history(conn, entry_id, "edit", before)
        return updated


@app.delete("/api/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int):
    db.daily_backup()
    with db.get_conn() as conn:
        before = fetch_entry(conn, entry_id)
        if conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="That entry was not found. It may have been deleted.")
        if before:
            record_history(conn, entry_id, "delete", before)
    return Response(status_code=204)


@app.get("/api/entries/{entry_id}/history")
def entry_history(entry_id: int):
    """Earlier versions of one entry (before each edit, and before it was deleted), newest first."""
    with db.get_conn() as conn:
        return history_for(conn, entry_id)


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
        day = _entry_date(body.date) if body.date and body.date != old["date"] else old["date"]
        conn.execute(
            "UPDATE attendance SET date = ?, trade = ?, count = ? WHERE id = ?",
            (day, row["trade"], row["count"], row_id),
        )
        updated = fetch_attendance(conn, row_id)
        if changed(old, updated, ATTENDANCE_FIELDS):
            record_history(conn, row_id, "edit", old, source="attendance")
        return updated


@app.delete("/api/attendance/{row_id}", status_code=204)
def delete_attendance(row_id: int):
    with db.get_conn() as conn:
        before = fetch_attendance(conn, row_id)
        if conn.execute("DELETE FROM attendance WHERE id = ?", (row_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="That attendance record was not found.")
        if before:
            record_history(conn, row_id, "delete", before, source="attendance")
    return Response(status_code=204)


@app.get("/api/attendance/{row_id}/history")
def attendance_history(row_id: int):
    with db.get_conn() as conn:
        return history_for(conn, row_id, source="attendance")


# ---------------------------------------------------------------- people, summary, settings

@app.get("/api/workers")
def workers():
    """Workers with total advances, wages paid and days present (days their trade was on site)."""
    with db.get_conn() as conn:
        rows = reports.worker_advances(conn, db.today_str())
    return [
        {"id": r["id"], "name": r["name"], "trade": r["trade"], "total_advance": r["total"],
         "advance_returned": r["returned"],
         "advance_today": r["today"], "advances": r["times"], "last_advance": r["last_date"],
         "total_wages": r["wages"], "days_present": r["days_present"],
         "daily_rate": r["daily_rate"], "days_worked": r["days_worked"],
         "earned": r["earned"], "due": r["due"]}
        for r in rows
    ]


MAX_RATE = 100_000   # a daily rate above this is surely a mishearing


class PersonPresent(BaseModel):
    name: str = ""
    present: float = 1


class PresenceIn(BaseModel):
    people: list[PersonPresent] = []
    date: str | None = None
    spoken_text: str | None = None


@app.post("/api/worker-attendance")
def mark_worker_attendance(body: PresenceIn):
    """Mark who came: present 1 = full day, 0.5 = half day, 0 = did not come (clears the mark)."""
    if not 1 <= len(body.people) <= 20:
        raise HTTPException(status_code=422, detail="Say whose attendance to mark.")
    day = _check_date(body.date)
    if day > db.today_str():
        raise HTTPException(status_code=422, detail="Attendance cannot be marked for a future day.")
    spoken = " ".join((body.spoken_text or "").split())[:200]
    marked = []
    with db.get_conn() as conn:
        for p in body.people:
            name = " ".join(p.name.split())[:80]
            if not name:
                raise HTTPException(status_code=422, detail="A name is missing.")
            if p.present not in (0, 0.5, 1):
                raise HTTPException(status_code=422, detail="Present must be 1 (full day), 0.5 (half day) or 0.")
            if p.present == 0:
                match = match_name(name, load_people(conn, "workers"))
                if match:
                    conn.execute("DELETE FROM worker_attendance WHERE worker_id = ? AND date = ?",
                                 (match["id"], day))
                    marked.append({"name": match["name"], "present": 0})
                continue
            worker_id = _find_or_create(conn, "workers", name)
            conn.execute(
                "INSERT INTO worker_attendance (worker_id, date, present, spoken_text) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(worker_id, date) DO UPDATE SET present = excluded.present, "
                "spoken_text = excluded.spoken_text",
                (worker_id, day, p.present, spoken))
            marked.append({"name": conn.execute("SELECT name FROM workers WHERE id = ?",
                                                (worker_id,)).fetchone()["name"], "present": p.present})
    return {"date": day, "marked": marked}


@app.get("/api/worker-attendance")
def get_worker_attendance(date: str | None = Query(default=None)):
    """Who was marked present on a day (default today)."""
    day = _check_date(date)
    with db.get_conn() as conn:
        rows = conn.execute(
            "SELECT w.id AS worker_id, w.name, a.present FROM worker_attendance a "
            "JOIN workers w ON w.id = a.worker_id WHERE a.date = ? ORDER BY w.name", (day,))
        return {"date": day, "present": [dict(r) for r in rows]}


class RateIn(BaseModel):
    name: str | None = None
    rate: float | None = None


def _clean_rate(value, allow_none: bool = False) -> int | None:
    if value is None and allow_none:
        return None
    if value is None or value != value or not 0 < value <= MAX_RATE:
        raise HTTPException(status_code=422, detail=f"A daily rate is between 1 and {MAX_RATE:,} rupees.")
    return int(round(value))


def _worker_row(conn, worker_id: int) -> dict:
    row = next(r for r in reports.worker_advances(conn, db.today_str()) if r["id"] == worker_id)
    return {"id": row["id"], "name": row["name"], "daily_rate": row["daily_rate"],
            "days_worked": row["days_worked"], "earned": row["earned"], "due": row["due"]}


@app.post("/api/workers/rate")
def set_rate_by_name(body: RateIn):
    """Set a worker's daily rate by name (used by "Ramesh ki dihadi 800 hai")."""
    name = " ".join((body.name or "").split())[:80]
    if not name:
        raise HTTPException(status_code=422, detail="Say whose daily rate to set.")
    rate = _clean_rate(body.rate)
    with db.get_conn() as conn:
        worker_id = _find_or_create(conn, "workers", name)
        conn.execute("UPDATE workers SET daily_rate = ? WHERE id = ?", (rate, worker_id))
        return _worker_row(conn, worker_id)


@app.put("/api/workers/{worker_id}/rate")
def set_rate(worker_id: int, body: RateIn):
    """Set (or clear, with null) a worker's daily rate from the People screen."""
    rate = _clean_rate(body.rate, allow_none=True)
    with db.get_conn() as conn:
        if not conn.execute("SELECT 1 FROM workers WHERE id = ?", (worker_id,)).fetchone():
            raise HTTPException(status_code=404, detail="That worker was not found.")
        conn.execute("UPDATE workers SET daily_rate = ? WHERE id = ?", (rate, worker_id))
        return _worker_row(conn, worker_id)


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
