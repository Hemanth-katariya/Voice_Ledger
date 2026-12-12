"""Sentences that are not ledger entries must come back as "unclear", never an empty card."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app.parser import parse
from tests.test_ai import AiTestBase, FakeHttp, entry, sarvam_reply

WORKERS = [{"id": 1, "name": "Ramesh", "aliases": "[]"}, {"id": 2, "name": "Suresh", "aliases": "[]"}]

UNCLEAR = [
    "hello", "namaste", "good morning", "thank you", "Raju aaj nahi aaya",
    "mausam bahut accha hai", "Ramesh kahan hai", "bulao Ramesh ko", "testing testing one two",
    "okay bye", "kuch nahi",
    "नमस्ते", "राजू आज नहीं आया", "हलो", "హలో", "ఎలా ఉన్నారు",
    "!!!", "...",
]

STILL_ENTRIES = [
    ("Ramesh ko 500 advance diya", "advance"),
    ("Ramesh ko advance diya", "advance"),        # amount missing: the app asks for it
    ("chai 120", "expense"),
    ("tractor bhada", "expense"),                 # no amount, but clearly an expense
    ("Ramesh ko diya", "advance"),                # money given to a name: ask how much
    ("400 diye", "expense"),
    ("sir se cash mila", "cash_in"),
    ("5 bag cement", "material"),
    ("500 rupaye", "expense"),
]


class UnclearParserTest(unittest.TestCase):
    def test_not_entries_are_unclear(self):
        for text in UNCLEAR:
            with self.subTest(text=text):
                result = parse(text, workers=WORKERS)
                self.assertEqual(result["kind"], "unclear", result)
                self.assertEqual(result["entries"], [])
                self.assertIsNone(result["question"])

    def test_a_saved_worker_not_coming_is_attendance_not_unclear(self):
        # Since per-worker attendance: a known name + "nahi aaya" is a real command.
        result = parse("Ramesh aaj nahi aaya", workers=WORKERS)
        self.assertEqual(result["command"]["action"], "mark_present")

    def test_language_is_still_reported(self):
        self.assertEqual(parse("నమస్తే")["language"], "te")
        self.assertEqual(parse("नमस्ते")["language"], "hi")

    def test_unplaceable_question_is_a_help_question(self):
        # The app shows these the same way as "unclear": examples of what to say.
        for text in ("kya haal hai", "what is your name"):
            with self.subTest(text=text):
                result = parse(text)
                self.assertEqual((result["kind"], result["question"]["topic"]), ("question", "help"))

    def test_real_entries_are_unaffected(self):
        for text, entry_type in STILL_ENTRIES:
            with self.subTest(text=text):
                result = parse(text, workers=WORKERS)
                self.assertEqual(result["kind"], "entries", result)
                self.assertEqual(result["entries"][0]["type"], entry_type)

    def test_a_missing_amount_is_asked_not_unclear(self):
        e = parse("Ramesh ko advance diya", workers=WORKERS)["entries"][0]
        self.assertEqual(e["missing"], ["amount"])

    def test_questions_are_still_questions(self):
        self.assertEqual(parse("aaj kitna kharcha hua")["kind"], "question")

    def test_huge_numbers_are_not_amounts(self):
        e = parse("Ramesh ko 9876543210 advance")["entries"][0]
        self.assertIsNone(e["amount"])
        self.assertIn("amount", e["missing"])


class UnclearApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH = self.old_path
        self.tmp.cleanup()

    def test_parse_route_returns_unclear(self):
        r = self.client.post("/api/parse", json={"text": "hello", "language": "en-IN"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["kind"], "unclear")

    def test_nothing_is_saved_for_unclear(self):
        before = len(self.client.get("/api/entries").json())
        self.client.post("/api/parse", json={"text": "hello"})
        self.assertEqual(len(self.client.get("/api/entries").json()), before)


class UnclearAiTest(AiTestBase):
    def test_ai_empty_card_for_hello_becomes_unclear(self):
        fake = self.use(FakeHttp(sarvam=lambda r: sarvam_reply(
            {"kind": "entries", "entries": [entry(type="expense", category="other")]})))
        result = self.parse("hello")
        self.assertEqual(result["kind"], "unclear")
        self.assertEqual(result["source"], "sarvam")
        self.assertEqual(len(fake.requests), 1)

    def test_ai_entry_with_an_amount_is_kept(self):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply(
            {"kind": "entries", "entries": [entry(type="expense", amount=120, category="food")]})))
        self.assertEqual(self.parse("chai 120")["kind"], "entries")

    def test_rules_answer_when_the_ai_gives_up(self):
        # Hindi heard by Chrome set to English: the AI gives up, the rules know these spellings
        for reply in ({"kind": "unclear"}, {"kind": "question", "question": {"topic": "help"}}):
            self.use(FakeHttp(sarvam=lambda r, reply=reply: sarvam_reply(reply)))
            result = self.parse("Rameshco Pancho Dia", "en-IN")
            self.assertEqual(result["kind"], "entries", result)
            self.assertEqual(result["source"], "rules")
            self.assertEqual(result["entries"][0]["amount"], 500)
            self.assertEqual(result["entries"][0]["person"], "Ramesh")

    def test_ai_unclear_stays_unclear_when_rules_also_unclear(self):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply({"kind": "unclear"})))
        self.assertEqual(self.parse("mausam bahut accha hai")["kind"], "unclear")


if __name__ == "__main__":
    unittest.main()
