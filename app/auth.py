"""Logins, roles and usage limits.

Two roles:
- owner: signs in with APP_PIN (set on the server, never stored in the database). Sees and
  changes everything, adds munshi logins, reads the activity log, exports the ledger.
- munshi: signs in with their own PIN, which the owner sets in Settings. Adds entries and can
  fix today's entries, but cannot change or delete earlier days, export, or change settings.

A PIN is never stored: munshi PINs are kept as salted scrypt hashes. After the right PIN the
server sets a signed session cookie (HttpOnly, Secure, SameSite=Strict) that lasts 30 days.
It is a signature over who you are, not the PIN. It stops working when:
- it is 30 days old;
- the owner removes that munshi, or presses "Sign out all phones";
- APP_PIN is changed.

With APP_PIN unset (the default, and a fresh clone) there is no login at all and everyone
is the owner, so the app opens straight to the mic as the hackathon rules require.

The usage limits stop a leaked link from burning through the Sarvam credits: past them the app
quietly uses browser speech and the rule parser instead.
"""

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import deque

from . import config, db

COOKIE = "vl_pass"
PASS_DAYS = 30
OPEN_PATHS = {"/api/session", "/api/pin", "/api/pin/lock", "/api/try"}
OWNER = {"id": 0, "name": "Owner", "role": "owner"}
ROLES = ("owner", "munshi")

# What only the owner may do: (method, path prefix). Everything else a munshi may do too.
OWNER_ONLY = (
    ("GET", "/api/export.csv"), ("POST", "/api/demo/reset"), ("PUT", "/api/settings"),
    ("POST", "/api/workers/rate"), ("PUT", "/api/workers/"), ("*", "/api/users"),
    ("GET", "/api/activity"), ("POST", "/api/sessions/revoke"),
)
OWNER_ONLY_WHY = {
    "/api/export.csv": "Only the owner can download the ledger.",
    "/api/demo/reset": "Only the owner can reset the data.",
    "/api/settings": "Only the owner can change the site settings.",
    "/api/workers/": "Only the owner can set daily rates.",
    "/api/workers/rate": "Only the owner can set daily rates.",
}


def owner_only(method: str, path: str) -> str | None:
    """The reason a munshi may not do this, or None if anyone signed in may."""
    for m, prefix in OWNER_ONLY:
        if (m == "*" or m == method) and path.startswith(prefix):
            return OWNER_ONLY_WHY.get(prefix, "Only the owner can do this.")
    return None

# Wrong PIN tries: a few per device, and a cap for everyone together so a 4-digit PIN
# cannot be guessed by trying from many places.
TRIES_PER_DEVICE = 5
TRIES_DEVICE_WINDOW = 10 * 60
TRIES_ALL = 50
TRIES_ALL_WINDOW = 60 * 60

_lock = threading.Lock()
_wrong: dict[str, deque] = {}
_wrong_all: deque = deque()
_ai_recent: dict[str, deque] = {}
_ai_day = {"date": "", "count": 0}


def pin_required() -> bool:
    return bool(config.APP_PIN)


_secret_cache: dict[str, bytes] = {}


def _secret() -> bytes:
    """A random signing secret kept in the database, made on first use."""
    cached = _secret_cache.get(config.DB_PATH)
    if cached:
        return cached
    with db.get_conn() as conn:
        value = db.get_setting(conn, "pass_secret")
        if not value:
            value = secrets.token_hex(32)
            db.set_setting(conn, "pass_secret", value)
    _secret_cache[config.DB_PATH] = value.encode()
    return _secret_cache[config.DB_PATH]


# ---------------------------------------------------------------- PINs

SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1, "dklen": 32}
WEAK_PINS = {"0000", "1111", "2222", "3333", "4444", "5555", "6666", "7777", "8888", "9999",
             "1234", "4321", "0123", "1212", "2580", "12345", "123456", "654321", "000000",
             "111111", "123123", "121212"}


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode(), salt=salt, **SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored: str) -> bool:
    try:
        kind, salt, digest = stored.split("$")
    except (AttributeError, ValueError):
        return False
    if kind != "scrypt":
        return False
    given = hashlib.scrypt((pin or "").encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(given.hex(), digest)


def pin_problem(pin: str) -> str | None:
    """Why this PIN is not good enough for a munshi login, or None."""
    if not re.fullmatch(r"\d{4,8}", pin or ""):
        return "A PIN is 4 to 8 digits."
    if pin in WEAK_PINS or len(set(pin)) == 1:
        return "That PIN is too easy to guess. Choose another."
    if "0123456789".find(pin) >= 0 or "9876543210".find(pin) >= 0:
        return "That PIN is too easy to guess. Choose another."
    return None


# ---------------------------------------------------------------- sessions

def _sign(payload: str) -> str:
    # APP_PIN is part of the key: changing it signs every phone out.
    return hmac.new(_secret(), f"{payload}|{config.APP_PIN}".encode(), hashlib.sha256).hexdigest()


def _epoch(conn) -> str:
    return db.get_setting(conn, "session_epoch") or "1"


def make_session(user: dict) -> str:
    """The cookie value for this user: who, which version of their login, when. Signed."""
    with db.get_conn() as conn:
        ver = 0
        if user["id"]:
            row = conn.execute("SELECT session_ver FROM users WHERE id = ?", (user["id"],)).fetchone()
            ver = row["session_ver"] if row else 0
        payload = f"v2.{user['id']}.{ver}.{_epoch(conn)}.{int(time.time())}"
    return f"{payload}.{_sign(payload)}"


def pass_value() -> str:
    """An owner session (kept for older callers and tests)."""
    return make_session(OWNER)


def current_user(request) -> dict | None:
    """Who is signed in on this browser, or None. With no APP_PIN everyone is the owner."""
    if not pin_required():
        return dict(OWNER)
    given = request.cookies.get(COOKIE) or ""
    parts = given.split(".")
    if len(parts) != 6 or parts[0] != "v2":
        return None
    payload, sig = ".".join(parts[:5]), parts[5]
    if not hmac.compare_digest(sig, _sign(payload)):
        return None
    try:
        uid, ver, issued = int(parts[1]), int(parts[2]), int(parts[4])
    except ValueError:
        return None
    if time.time() - issued > PASS_DAYS * 24 * 3600:
        return None
    with db.get_conn() as conn:
        if parts[3] != _epoch(conn):
            return None                             # "Sign out all phones" was pressed
        if uid == 0:
            return dict(OWNER)
        row = conn.execute("SELECT id, name, role, session_ver, active FROM users WHERE id = ?",
                           (uid,)).fetchone()
    if not row or not row["active"] or row["session_ver"] != ver:
        return None                                 # removed, or signed out by the owner
    return {"id": row["id"], "name": row["name"], "role": row["role"]}


def is_unlocked(request) -> bool:
    return current_user(request) is not None


def find_login(pin: str) -> dict | None:
    """The user this PIN belongs to: the owner (APP_PIN) or an active munshi."""
    pin = (pin or "").strip()
    if not pin or not pin_required():
        return None
    if hmac.compare_digest(pin.encode(), config.APP_PIN.encode()):
        return dict(OWNER)
    with db.get_conn() as conn:
        rows = conn.execute("SELECT id, name, role, pin_hash FROM users WHERE active = 1").fetchall()
    for row in rows:
        if verify_pin(pin, row["pin_hash"]):
            return {"id": row["id"], "name": row["name"], "role": row["role"]}
    return None


def pin_in_use(conn, pin: str) -> bool:
    if config.APP_PIN and hmac.compare_digest(pin.encode(), config.APP_PIN.encode()):
        return True
    return any(verify_pin(pin, r["pin_hash"])
               for r in conn.execute("SELECT pin_hash FROM users WHERE active = 1"))


def revoke_all(conn) -> None:
    """Every session made before now stops working."""
    db.set_setting(conn, "session_epoch", secrets.token_hex(4))


def client_id(request) -> str:
    """The caller's address. Behind Caddy the real one is the last X-Forwarded-For entry
    (Caddy adds it; anything before it came from the caller and could be made up)."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def is_https(request) -> bool:
    return request.headers.get("x-forwarded-proto", request.url.scheme) == "https"


def _prune(times: deque, window: float, now: float) -> None:
    while times and now - times[0] > window:
        times.popleft()


def wait_seconds(client: str) -> int:
    """Seconds this device must wait before another PIN try; 0 means it may try now."""
    now = time.monotonic()
    with _lock:
        _prune(_wrong_all, TRIES_ALL_WINDOW, now)
        mine = _wrong.get(client, deque())
        _prune(mine, TRIES_DEVICE_WINDOW, now)
        waits = []
        if len(mine) >= TRIES_PER_DEVICE:
            waits.append(TRIES_DEVICE_WINDOW - (now - mine[0]))
        if len(_wrong_all) >= TRIES_ALL:
            waits.append(TRIES_ALL_WINDOW - (now - _wrong_all[0]))
        return int(max(waits)) + 1 if waits else 0


def record_wrong(client: str) -> None:
    now = time.monotonic()
    with _lock:
        _wrong.setdefault(client, deque()).append(now)
        _wrong_all.append(now)


def check_pin(pin: str) -> bool:
    return find_login(pin) is not None


_try_recent: dict[str, deque] = {}
TRY_PER_MINUTE = 20


def try_allowed(client: str) -> bool:
    """The public "try a sentence" box on the landing page: a few per minute per device."""
    now = time.monotonic()
    with _lock:
        mine = _try_recent.setdefault(client, deque())
        _prune(mine, 60, now)
        if len(mine) >= TRY_PER_MINUTE:
            return False
        mine.append(now)
        if len(_try_recent) > 5000:                 # do not grow without end
            _try_recent.clear()
        return True


def ai_allowed(client: str) -> bool:
    """Count one AI call for this device. False once it passes the per-minute or per-day limit."""
    now = time.monotonic()
    today = db.today_str()
    with _lock:
        if _ai_day["date"] != today:
            _ai_day["date"], _ai_day["count"] = today, 0
        if _ai_day["count"] >= config.AI_LIMIT_PER_DAY:
            return False
        mine = _ai_recent.setdefault(client, deque())
        _prune(mine, 60, now)
        if len(mine) >= config.AI_LIMIT_PER_MINUTE:
            return False
        mine.append(now)
        _ai_day["count"] += 1
        return True


def reset_counters() -> None:
    """For tests."""
    with _lock:
        _wrong.clear()
        _wrong_all.clear()
        _ai_recent.clear()
        _try_recent.clear()
        _ai_day.update(date="", count=0)
