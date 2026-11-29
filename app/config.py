"""Settings read from environment variables at start. Every value is optional."""

import os


def _key(name: str) -> str:
    """Return the key, or "" if it is missing, blank, or still the .env.example placeholder."""
    value = (os.environ.get(name) or "").strip()
    if not value or value.lower().startswith("your-"):
        return ""
    return value


SARVAM_API_KEY = _key("SARVAM_API_KEY")
GEMINI_API_KEY = _key("GEMINI_API_KEY")
SITE_NAME = (os.environ.get("SITE_NAME") or "").strip() or "Demo Site"
DB_PATH = (os.environ.get("DB_PATH") or "").strip() or "/data/ledger.db"
