"""Site PIN and usage limits.

With APP_PIN set, every /api/ call needs the site PIN once per browser. After the right PIN
the server sets a signed pass (cookie) that lasts a year, so the munshi opens the app straight
to the mic, at the site or at home. Changing APP_PIN signs every phone out.
With APP_PIN unset (the default, and a fresh clone) there is no PIN at all.

The usage limits stop a leaked link from burning through the Sarvam credits: past them the app
quietly uses browser speech and the rule parser instead.
"""

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque

from . import config, db

COOKIE = "vl_pass"
PASS_DAYS = 365
OPEN_PATHS = {"/api/session", "/api/pin", "/api/pin/lock"}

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


def pass_value() -> str:
    """The pass for the current PIN. A new PIN gives a new pass, so old phones are signed out.
    It is a signature, not the PIN: the PIN cannot be read back from it."""
    return hmac.new(_secret(), f"v1|{config.APP_PIN}".encode(), hashlib.sha256).hexdigest()


def is_unlocked(request) -> bool:
    if not pin_required():
        return True
    given = request.cookies.get(COOKIE) or ""
    return bool(given) and hmac.compare_digest(given, pass_value())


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
    return pin_required() and hmac.compare_digest((pin or "").strip().encode(), config.APP_PIN.encode())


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
        _ai_day.update(date="", count=0)
