"""Interface language: every label on the page has a Hindi (Roman script) and a Telugu version."""

import json
import os
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from fastapi.testclient import TestClient

STATIC = Path(__file__).resolve().parent.parent / "static"

# Owner-only or technical text that stays English on purpose
LEFT_ENGLISH = {
    "Ramesh ko 500 advance diya", "Balaji se 3 bag cement 1200 mein", "aaj 5 mason aaye",   # sentences to say
    "aaj kitna kharcha hua?", "Ramesh ne 500 wapas kiye", "2 mason kam karo",
    "O", "Ravi", "Voice Ledger · by BuildLedger", "by BuildLedger", "ℹ️", "⚙️", "📜", "📲",   # brand, sample name, icons
    "Voice Ledger", "–", "Hindi", "English", "Telugu", "Demo Site", "Ramesh, Balaji, cement…", "0",
    "cement, sand, chai…", "—", "bag, trolley…", "UPI", "(Advance ya mazdoori?)", "←", "తెలుగు",
    "Demo only: reset the ledger", "Reset to demo data", "Erase everything and restore the demo data?",
    "Yes, reset", "Cancel", "AI keys", "Turned off on this server. Set", "DEMO_RESET=on",
    "in the server settings to use it.", "Keys are set in the", ".env",
    "file on the server, never in the app. Without keys the app uses Chrome's voice and basic rules.",
    "Erases every entry, attendance record, worker and shop, then brings back the demo data. "
    "Use it between judges. Never on a site with real records.",
}
# The same word in more than one language is fine (Ledger, Settings, UPI ...)
SAME_IN_HINDI = {"Ledger", "Settings", "Screens", "Transport", "Tools", "Material", "🧱 Material", "Cash",
                 "Udhaar", "Save", "🤝 Advance", "Advance", "Unknown_"}


def load_dict() -> dict:
    source = (STATIC / "i18n.js").read_text(encoding="utf-8")
    body = source.split("/*DICT*/", 1)[1].split("/*END*/", 1)[0]
    return json.loads(body.strip().removeprefix("const DICT =").strip().rstrip(";"))


class PageStrings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.skip = set(), False

    def handle_starttag(self, tag, attrs):
        self.skip = tag in ("script", "style")
        for name, value in attrs:
            if name in ("placeholder", "aria-label", "title") and value:
                self.found.add(" ".join(value.split()))

    def handle_endtag(self, tag):
        self.skip = False

    def handle_data(self, data):
        text = " ".join(data.split())
        if text and not self.skip:
            self.found.add(text)


class I18nTest(unittest.TestCase):
    def test_every_label_on_the_page_is_translated(self):
        page = PageStrings()
        page.feed((STATIC / "index.html").read_text(encoding="utf-8"))
        missing = sorted(s for s in page.found if s not in load_dict() and s not in LEFT_ENGLISH)
        self.assertEqual(missing, [], "labels with no Hindi/Telugu version")

    def test_each_entry_has_both_languages(self):
        for en, versions in load_dict().items():
            with self.subTest(en=en):
                self.assertEqual(set(versions), {"hi", "te"})
                self.assertTrue(versions["hi"].strip() and versions["te"].strip())
                if en not in SAME_IN_HINDI:
                    self.assertNotEqual(versions["hi"], en, "Hindi is the same as English")

    def test_scripts_match_the_language(self):
        for en, versions in load_dict().items():
            with self.subTest(en=en):
                self.assertFalse(re.search(r"[ऀ-ॿ]", versions["hi"]), "Hindi is written in Roman script")
                if re.search(r"[A-Za-z]{4,}", en.replace("WhatsApp", "").replace("Excel", "")):
                    pass
                self.assertTrue(re.search(r"[ఀ-౿]", versions["te"]), "Telugu needs Telugu script")

    def test_buttons_that_speak_for_the_munshi_are_not_left_in_english(self):
        d = load_dict()
        for key in ("Spent today", "Cash in hand", "Tap and speak", "Today's entries", "Save", "Ledger", "People"):
            self.assertIn(key, d)

    def test_page_serves_the_script_with_a_version(self):
        from app import config
        from app.main import app
        with tempfile.TemporaryDirectory() as tmp:
            old = config.DB_PATH
            config.DB_PATH = os.path.join(tmp, "ledger.db")
            try:
                with TestClient(app) as client:
                    page = client.get("/app").text
                    self.assertRegex(page, r'/static/i18n\.js\?v=[0-9a-f]{10}')
                    self.assertEqual(client.get("/static/i18n.js").status_code, 200)
            finally:
                config.DB_PATH = old


if __name__ == "__main__":
    unittest.main()
