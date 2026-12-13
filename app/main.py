"""Voice Ledger: FastAPI app serving the API and the static front end."""

import datetime
import hashlib
import re
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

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


UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
MAX_BODY = 64 * 1024                 # an entry is a few hundred bytes
MAX_AUDIO_BODY = 6 * 1024 * 1024     # /api/transcribe only


def _deny(status: int, detail: str, **extra) -> JSONResponse:
    return JSONResponse({"detail": detail, **extra}, status_code=status, headers={"Cache-Control": "no-store"})


@app.middleware("http")
async def site_pin(request, call_next):
    """Layer by layer, before any API code runs:
    1. Size: refuse bodies bigger than any real request (an entry, or 30 s of audio).
    2. Cross-site: a change (POST/PUT/DELETE) must come from this site's own pages. Another
       site cannot make a signed-in phone save or delete anything (CSRF).
    3. Login: with APP_PIN set, every /api/ call needs a signed-in user.
    4. Role: owner-only actions are refused for a munshi.
    The pages, script and icons stay public: they hold no ledger data."""
    path, method = request.url.path, request.method
    if path.startswith("/api/"):
        size = request.headers.get("content-length")
        limit = MAX_AUDIO_BODY if path == "/api/transcribe" else MAX_BODY
        if size and size.isdigit() and int(size) > limit:
            return _deny(413, "That request is too large.")
        if method in UNSAFE_METHODS:
            origin = request.headers.get("origin")
            host = request.headers.get("host", "")
            if origin and origin != "null" and urlparse(origin).netloc != host:
                return _deny(403, "Blocked: this request came from another website.")
            if request.headers.get("sec-fetch-site") == "cross-site":
                return _deny(403, "Blocked: this request came from another website.")
        user = auth.current_user(request) if path not in auth.OPEN_PATHS else None
        request.state.user = user
        if path not in auth.OPEN_PATHS:
            if user is None:
                return _deny(401, "Enter your PIN.", pin=True)
            why = auth.owner_only(method, path) if user["role"] != "owner" else None
            if why:
                return _deny(403, why, owner_only=True)
    return await call_next(request)


def _csp(https: bool) -> str:
    """Only this site's own files may run or load: no inline script, no outside script,
    no plugins, no framing. The microphone and the speech voice are browser features, not loads."""
    policy = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
              "media-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; "
              "base-uri 'none'; form-action 'self'; frame-ancestors 'none'; manifest-src 'self'")
    return policy + ("; upgrade-insecure-requests" if https else "")


@app.middleware("http")
async def no_stale_pages(request, call_next):
    """Make browsers check for a newer page and script on every load, so an update
    is never hidden behind an old cached app.js. Unchanged files still come back as
    a quick 304, so this costs almost nothing. Also sets the browser security headers."""
    response = await call_next(request)
    path = request.url.path
    if path in ("/", "/app") or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    https = auth.is_https(request)
    response.headers["Content-Security-Policy"] = _csp(https)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"          # nobody can put the ledger inside their page
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = ("microphone=(self), camera=(), geolocation=(), payment=(), "
                                              "usb=(), interest-cohort=()")
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    if https:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def _user(request: Request) -> dict:
    return getattr(request.state, "user", None) or auth.current_user(request) or dict(auth.OWNER)


def _log(conn, request: Request, action: str, detail: str = "", user: dict | None = None) -> None:
    db.log_activity(conn, user or _user(request), action, detail, auth.client_id(request))


def _munshi_may_change(request: Request, day: str) -> None:
    """A munshi fixes today's mistakes; earlier days are the owner's books."""
    if _user(request)["role"] != "owner" and day < db.today_str():
        raise HTTPException(status_code=403,
                            detail="Only the owner can change or delete entries from earlier days.")


def _versioned(name: str) -> str:
    """'/static/app.js?v=<content hash>': a new URL whenever the file changes, so no
    browser can keep running an old copy after an update."""
    digest = hashlib.sha1((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"


def _page(file: str, assets: tuple[str, ...]) -> HTMLResponse:
    page = (STATIC_DIR / file).read_text(encoding="utf-8")
    for name in assets:
        page = page.replace(f'"/static/{name}"', f'"{_versioned(name)}"')
    return HTMLResponse(page)


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def landing():
    """The public product page: what it is, how it works, a live try-it box, security."""
    return _page("landing.html", ("landing.css", "landing.js"))


@app.get("/app", include_in_schema=False, response_class=HTMLResponse)
def home():
    """The ledger app itself (sign-in first when APP_PIN is set)."""
    return _page("index.html", ("i18n.js", "app.js", "style.css"))


@app.get("/robots.txt", include_in_schema=False)
def robots():
    return Response("User-agent: *\nAllow: /$\nDisallow: /app\nDisallow: /api/\n", media_type="text/plain")


@app.get("/.well-known/security.txt", include_in_schema=False)
def security_txt():
    """Where to report a security problem (RFC 9116)."""
    expires = (db.now_ist() + datetime.timedelta(days=180)).strftime("%Y-%m-%dT00:00:00.000Z")
    return Response(
        "Contact: https://github.com/Hemanth-katariya/Voice_Ledger/security/advisories/new\n"
        f"Expires: {expires}\nPreferred-Languages: en, hi, te\n", media_type="text/plain")


# A few made-up names so the public try-it box can match "Ramesh" and "Balaji" without
# reading anyone's real ledger.
TRY_WORKERS = [{"name": n, "aliases": []} for n in ("Ramesh", "Suresh", "Lakshmi")]
TRY_VENDORS = [{"name": n, "aliases": []} for n in ("Balaji Traders", "Sri Sai Sand Supply")]


class TryIn(BaseModel):
    text: str = Field(default="", max_length=200)
    language: str | None = Field(default=None, max_length=10)


@app.post("/api/try")
def try_sentence(body: TryIn, request: Request):
    """The landing page's "try a sentence" box. Public, so it is walled off: basic rules only
    (no AI call, no cost), made-up names, nothing read from or written to the ledger,
    and a few tries a minute per device."""
    if not auth.try_allowed(auth.client_id(request)):
        raise HTTPException(status_code=429, detail="Too many tries. Wait a minute and try again.")
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Type or say a sentence first.")
    result = parser.parse(text, body.language, workers=TRY_WORKERS, vendors=TRY_VENDORS)
    return {k: v for k, v in result.items() if k not in ("unsure", "final")}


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


def _public_user(user: dict | None) -> dict | None:
    return {"name": user["name"], "role": user["role"]} if user else None


def _set_session(response: Response, request: Request, user: dict) -> None:
    response.set_cookie(auth.COOKIE, auth.make_session(user), max_age=auth.PASS_DAYS * 24 * 3600,
                        httponly=True, samesite="strict", secure=auth.is_https(request), path="/")


@app.get("/api/session")
def session(request: Request):
    user = auth.current_user(request)
    return {"pin_required": auth.pin_required(), "unlocked": user is not None, "user": _public_user(user)}


@app.post("/api/pin")
def enter_pin(body: PinIn, request: Request, response: Response):
    """Right PIN -> a signed session for this browser, kept for 30 days.
    The PIN says who you are: the owner's PIN or one munshi's PIN."""
    if not auth.pin_required():
        return {"unlocked": True, "user": _public_user(auth.OWNER)}
    client = auth.client_id(request)
    wait = auth.wait_seconds(client)
    if wait:
        minutes = max(1, round(wait / 60))
        raise HTTPException(status_code=429,
                            detail=f"Too many wrong tries. Wait {minutes} minute{'s' if minutes > 1 else ''} and try again.")
    user = auth.find_login(body.pin[:12])
    if not user:
        auth.record_wrong(client)
        with db.get_conn() as conn:
            db.log_activity(conn, None, "login_failed", "Wrong PIN", client)
        raise HTTPException(status_code=401, detail="Wrong PIN. Try again.")
    with db.get_conn() as conn:
        if user["id"]:
            conn.execute("UPDATE users SET last_login = ? WHERE id = ?",
                         (db.now_ist().isoformat(timespec="seconds"), user["id"]))
        db.log_activity(conn, user, "login", "", client)
    _set_session(response, request, user)
    return {"unlocked": True, "user": _public_user(user)}


@app.post("/api/pin/lock")
def lock(request: Request, response: Response):
    """Sign this browser out (Settings > Sign out)."""
    user = auth.current_user(request)
    if user and auth.pin_required():
        with db.get_conn() as conn:
            db.log_activity(conn, user, "logout", "", auth.client_id(request))
    response.delete_cookie(auth.COOKIE, path="/", httponly=True, samesite="strict", secure=auth.is_https(request))
    return {"unlocked": not auth.pin_required()}


# ---------------------------------------------------------------- team (owner only)

class UserIn(BaseModel):
    name: str = Field(default="", max_length=60)
    pin: str = Field(default="", max_length=12)


def _user_rows(conn) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT id, name, role, created_at, last_login FROM users WHERE active = 1 ORDER BY id")]


@app.get("/api/users")
def list_users():
    """The owner and every munshi login. PINs are never sent back, not even hashed."""
    with db.get_conn() as conn:
        return {"logins_on": auth.pin_required(),
                "users": [{"id": 0, "name": "Owner", "role": "owner", "created_at": None, "last_login": None}]
                + _user_rows(conn)}


@app.post("/api/users", status_code=201)
def add_user(body: UserIn, request: Request):
    """Add a munshi login with their own PIN."""
    if not auth.pin_required():
        raise HTTPException(status_code=400, detail="Logins are off. Set APP_PIN on the server to turn them on.")
    name = " ".join(body.name.split())
    pin = body.pin.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Add the munshi's name.")
    problem = auth.pin_problem(pin)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    with db.get_conn() as conn:
        if conn.execute("SELECT COUNT(*) FROM users WHERE active = 1").fetchone()[0] >= 20:
            raise HTTPException(status_code=422, detail="At most 20 munshi logins.")
        if conn.execute("SELECT 1 FROM users WHERE active = 1 AND LOWER(name) = LOWER(?)", (name,)).fetchone():
            raise HTTPException(status_code=422, detail="There is already a login with that name.")
        if auth.pin_in_use(conn, pin):
            raise HTTPException(status_code=422, detail="That PIN is already used. Choose another.")
        user_id = conn.execute(
            "INSERT INTO users (name, role, pin_hash, created_at) VALUES (?, 'munshi', ?, ?)",
            (name, auth.hash_pin(pin), db.now_ist().isoformat(timespec="seconds"))).lastrowid
        _log(conn, request, "user_added", f"Munshi login for {name}")
        row = conn.execute("SELECT id, name, role, created_at, last_login FROM users WHERE id = ?",
                           (user_id,)).fetchone()
        return dict(row)


@app.delete("/api/users/{user_id}", status_code=204)
def remove_user(user_id: int, request: Request):
    """Remove a munshi login. Their phones are signed out at once."""
    with db.get_conn() as conn:
        row = conn.execute("SELECT name FROM users WHERE id = ? AND active = 1", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="That login was not found.")
        conn.execute("UPDATE users SET active = 0, session_ver = session_ver + 1 WHERE id = ?", (user_id,))
        _log(conn, request, "user_removed", f"Munshi login for {row['name']}")
    return Response(status_code=204)


@app.post("/api/sessions/revoke")
def revoke_sessions(request: Request, response: Response):
    """Sign out every phone (a lost phone, a munshi who left). This phone stays signed in."""
    with db.get_conn() as conn:
        auth.revoke_all(conn)
        _log(conn, request, "signed_out_all", "Every other phone was signed out")
    _set_session(response, request, _user(request))
    return {"revoked": True}


ACTIVITY_LABELS = {
    "login": "Signed in", "login_failed": "Wrong PIN", "logout": "Signed out",
    "entry_added": "Added", "entry_edited": "Changed", "entry_deleted": "Deleted",
    "attendance_edited": "Changed attendance", "attendance_deleted": "Deleted attendance",
    "attendance_reduced": "Reduced attendance", "user_added": "Login added",
    "user_removed": "Login removed", "signed_out_all": "Signed out all phones",
    "settings_changed": "Settings changed", "rate_set": "Daily rate set",
    "export": "Downloaded the ledger", "demo_reset": "Reset to demo data",
}


@app.get("/api/activity")
def activity(limit: int = Query(default=100, ge=1, le=500)):
    """The newest lines of the activity log, newest first."""
    with db.get_conn() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, at, user_name, role, action, detail, ip FROM activity ORDER BY id DESC LIMIT ?", (limit,))]
        failed = conn.execute("SELECT COUNT(*) FROM activity WHERE action = 'login_failed' AND at >= ?",
                              ((db.now_ist() - datetime.timedelta(days=1)).isoformat(timespec="seconds"),)
                              ).fetchone()[0]
    for r in rows:
        r["label"] = ACTIVITY_LABELS.get(r["action"], r["action"])
    return {"rows": rows, "failed_last_day": failed}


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


def _describe(entry: dict) -> str:
    """One short line for the activity log: "advance ₹500 Ramesh", "attendance 5 mason"."""
    if entry.get("type") == "attendance":
        rows = ", ".join(f"{r['count']} {r['trade']}" for r in entry.get("attendance") or [])
        return f"attendance {rows}"
    who = entry.get("person") or entry.get("vendor") or entry.get("item") or ""
    return f"{entry.get('type')} ₹{entry.get('amount')} {who}".strip()


@app.post("/api/entries", status_code=201)
def create_entry(body: EntryIn, request: Request):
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
        user = _user(request)
        if entry["type"] == "attendance" and entry.get("reduce"):
            _munshi_may_change(request, day)
        try:
            saved = save_entry(conn, entry, day, by=user["name"])
        except EntryError as err:            # "2 mason kam karo" with only 1 mason marked
            raise HTTPException(status_code=422, detail=str(err))
        action = "attendance_reduced" if saved.get("reduced") else "entry_added"
        _log(conn, request, action, f"{_describe(entry)} · {day}")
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
    request: Request,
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
        _log(conn, request, "export", f"{len(rows)} rows")
    name = f"voice-ledger_{first or date or 'all'}_{last or date or 'all'}.csv"
    return Response(content=export.to_csv(rows), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.put("/api/entries/{entry_id}")
def edit_entry(entry_id: int, body: EntryIn, request: Request):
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
        _munshi_may_change(request, min(old["date"], day))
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
            _log(conn, request, "entry_edited", f"#{entry_id}: {_describe(before)} → {_describe(updated)}")
        return updated


@app.delete("/api/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int, request: Request):
    db.daily_backup()
    with db.get_conn() as conn:
        before = fetch_entry(conn, entry_id)
        if before:
            _munshi_may_change(request, before["date"])
        if conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="That entry was not found. It may have been deleted.")
        if before:
            record_history(conn, entry_id, "delete", before)
            _log(conn, request, "entry_deleted", f"#{entry_id}: {_describe(before)} · {before['date']}")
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
def edit_attendance(row_id: int, body: AttendanceIn, request: Request):
    try:
        row = clean_attendance_row(body.model_dump())
    except EntryError as err:
        raise HTTPException(status_code=422, detail=str(err))
    with db.get_conn() as conn:
        old = fetch_attendance(conn, row_id)
        if not old:
            raise HTTPException(status_code=404, detail="That attendance record was not found.")
        day = _entry_date(body.date) if body.date and body.date != old["date"] else old["date"]
        _munshi_may_change(request, min(old["date"], day))
        conn.execute(
            "UPDATE attendance SET date = ?, trade = ?, count = ? WHERE id = ?",
            (day, row["trade"], row["count"], row_id),
        )
        updated = fetch_attendance(conn, row_id)
        if changed(old, updated, ATTENDANCE_FIELDS):
            record_history(conn, row_id, "edit", old, source="attendance")
            _log(conn, request, "attendance_edited",
                 f"{old['count']} {old['trade']} → {updated['count']} {updated['trade']} · {updated['date']}")
        return updated


@app.delete("/api/attendance/{row_id}", status_code=204)
def delete_attendance(row_id: int, request: Request):
    with db.get_conn() as conn:
        before = fetch_attendance(conn, row_id)
        if before:
            _munshi_may_change(request, before["date"])
        if conn.execute("DELETE FROM attendance WHERE id = ?", (row_id,)).rowcount == 0:
            raise HTTPException(status_code=404, detail="That attendance record was not found.")
        if before:
            record_history(conn, row_id, "delete", before, source="attendance")
            _log(conn, request, "attendance_deleted", f"{before['count']} {before['trade']} · {before['date']}")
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
def set_rate_by_name(body: RateIn, request: Request):
    """Set a worker's daily rate by name (used by "Ramesh ki dihadi 800 hai")."""
    name = " ".join((body.name or "").split())[:80]
    if not name:
        raise HTTPException(status_code=422, detail="Say whose daily rate to set.")
    rate = _clean_rate(body.rate)
    with db.get_conn() as conn:
        worker_id = _find_or_create(conn, "workers", name)
        conn.execute("UPDATE workers SET daily_rate = ? WHERE id = ?", (rate, worker_id))
        _log(conn, request, "rate_set", f"{name}: ₹{rate} a day")
        return _worker_row(conn, worker_id)


@app.put("/api/workers/{worker_id}/rate")
def set_rate(worker_id: int, body: RateIn, request: Request):
    """Set (or clear, with null) a worker's daily rate from the People screen."""
    rate = _clean_rate(body.rate, allow_none=True)
    with db.get_conn() as conn:
        if not conn.execute("SELECT 1 FROM workers WHERE id = ?", (worker_id,)).fetchone():
            raise HTTPException(status_code=404, detail="That worker was not found.")
        conn.execute("UPDATE workers SET daily_rate = ? WHERE id = ?", (rate, worker_id))
        _log(conn, request, "rate_set", f"worker #{worker_id}: {'₹' + str(rate) + ' a day' if rate else 'cleared'}")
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
def demo_reset(body: ResetIn, request: Request):
    """Demo only: erase the ledger and re-create the demo data. Off unless DEMO_RESET=on."""
    if not config.DEMO_RESET:
        raise HTTPException(status_code=403, detail="Reset is turned off on this server. "
                            "Set DEMO_RESET=on in the server settings to allow it.")
    if not body.confirm:
        raise HTTPException(status_code=400, detail="Send confirm: true to reset the demo data.")
    with db.get_conn() as conn:
        db.reset_demo(conn)
        _log(conn, request, "demo_reset")
    return {"reset": True, "today": db.today_str()}


class SettingsIn(BaseModel):
    site_name: str | None = None


@app.get("/api/settings")
def get_settings():
    with db.get_conn() as conn:
        return {"site_name": db.site_name(conn), "site_name_default": config.SITE_NAME}


@app.put("/api/settings")
def put_settings(body: SettingsIn, request: Request):
    name = " ".join((body.site_name or "").split())
    if not name:
        raise HTTPException(status_code=422, detail="Site name cannot be empty.")
    if len(name) > 60:
        raise HTTPException(status_code=422, detail="Site name is too long (60 letters at most).")
    with db.get_conn() as conn:
        db.set_setting(conn, "site_name", name)
        _log(conn, request, "settings_changed", f"Site name: {name}")
        return {"site_name": db.site_name(conn), "site_name_default": config.SITE_NAME}
