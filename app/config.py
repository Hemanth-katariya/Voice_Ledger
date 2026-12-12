"""Settings read from environment variables at start. Every value is optional."""

import os


def _key(name: str) -> str:
    """Return the key, or "" if it is missing, blank, or still the .env.example placeholder."""
    value = (os.environ.get(name) or "").strip()
    if not value or value.lower().startswith("your-"):
        return ""
    return value


def _text(name: str, default: str) -> str:
    return (os.environ.get(name) or "").strip() or default


SARVAM_API_KEY = _key("SARVAM_API_KEY")
GEMINI_API_KEY = _key("GEMINI_API_KEY")
SITE_NAME = _text("SITE_NAME", "Demo Site")
DB_PATH = _text("DB_PATH", "/data/ledger.db")
# The "Reset to demo data" button erases the whole ledger, and the site has no login, so it is
# off unless the owner turns it on with DEMO_RESET=on.
DEMO_RESET = _text("DEMO_RESET", "").lower() in ("on", "1", "true", "yes")

# Model names, checked against the Sarvam and Gemini docs on 30 Nov 2026.
# Override them here if a provider renames or retires a model.
SARVAM_STT_MODEL = _text("SARVAM_STT_MODEL", "saaras:v4")
SARVAM_CHAT_MODEL = _text("SARVAM_CHAT_MODEL", "sarvam-105b")
GEMINI_MODEL = _text("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Seconds to wait for an AI service before falling back.
AI_TIMEOUT = 8.0
STT_TIMEOUT = 15.0
