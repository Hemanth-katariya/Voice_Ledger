"""Whatever a mentor says (or the speech engine mishears), the app must not crash or save garbage."""

import os
import random
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app import lexicon as L
from app.parser import parse

WORKERS = [{"id": 1, "name": "Ramesh", "aliases": "[]"}, {"id": 2, "name": "Suresh", "aliases": "[]"}]
VENDORS = [{"id": 1, "name": "Balaji Traders", "aliases": '["Balaji"]'}]

KINDS = {"entries", "question", "command", "unclear"}
ENTRY_TYPES = {"advance", "wage", "material", "expense", "shop_payment", "cash_in", "attendance"}

NASTY = ["", " ", "...", "???", "₹", "0", "000", "-5", "1e9", "99999999999999999999", "NaN", "null", "undefined",
         "<script>alert(1)</script>", "'; DROP TABLE entries; --", "{{7*7}}", "%s%s%s", "\\", "\x00", "‮", "😀😀",
         "ramesh " * 200, "५" * 40, "ఒక" * 60, "ko ko ko", "aur aur", "aur", ",", ", ,", "500 aur", "aur 500",
         "Ramesh ko 500 aur", "kal kal kal", "0.5 0.5", "1,2,3,4", "12 tarikh tarikh", "saade", "sava sau sau sau"]


def vocabulary():
    words = set()
    for table in (L.HINDI_NUMBERS, L.ENGLISH_NUMBERS, L.TELUGU_NUMBERS):
        for ws in table.values():
            words.update(ws)
    for group in (L.ADVANCE_WORDS, L.WAGE_WORDS, L.SETTLE_WORDS, L.RECEIVED_WORDS, L.GOT_VERBS, L.MONEY_WORDS,
                  L.ATTENDANCE_WORDS, L.SPLIT_WORDS, L.DELETE_WORDS, L.LAST_WORDS, L.OPEN_WORDS, L.SHARE_WORDS,
                  L.HONORIFICS, L.PARTICLE_KO, L.PARTICLE_SE, L.PARTICLE_KA, L.QUESTION_WORDS, L.WEEK_WORDS,
                  L.DATE_WORDS, L.RATE_WORDS, L.HALF_DAY_WORDS, L.NO_WORDS_CMD, L.EDIT_CUE_WORDS):
        words.update(group)
    for table in (L.MATERIAL_ITEMS, L.UNITS, L.TRADES, L.VEHICLES):
        for ws in table.values():
            words.update(ws)
    words.update(["Ramesh", "Suresh", "Balaji", "Traders", "Raju", "500", "1200", "5", "0", "12", "₹", "UPI"])
    return sorted(words)


def check_shape(test, text, result):
    test.assertIn(result["kind"], KINDS, text)
    test.assertIsInstance(result["entries"], list, text)
    for e in result["entries"]:
        test.assertIn(e["type"], ENTRY_TYPES, text)
        if e["type"] != "attendance":
            amount = e["amount"]
            test.assertTrue(amount is None or (isinstance(amount, int) and 0 < amount <= 10_000_000), (text, amount))
        else:
            test.assertTrue(all(r["count"] > 0 for r in e["attendance"]), text)
        test.assertIsInstance(e["missing"], list, text)
    if result["kind"] == "question":
        test.assertTrue(result["question"]["topic"], text)
    if result["kind"] == "command":
        test.assertTrue(result["command"]["action"], text)


class ParserFuzzTest(unittest.TestCase):
    def test_random_sentences_never_crash_or_give_a_bad_shape(self):
        rng = random.Random(20261213)
        vocab = vocabulary()
        for _ in range(6000):
            text = " ".join(rng.choice(vocab) for _ in range(rng.randint(1, 9)))
            check_shape(self, text, parse(text, workers=WORKERS, vendors=VENDORS))

    def test_hostile_text(self):
        for text in NASTY:
            for lang in (None, "hi-IN", "te-IN", "en-IN"):
                with self.subTest(text=text[:30], lang=lang):
                    check_shape(self, text, parse(text, language=lang, workers=WORKERS, vendors=VENDORS))

    def test_random_characters(self):
        rng = random.Random(7)
        alphabet = "abcdefghij ,.0123456789₹ऀ-ॿఀ-౿-/\\'\"()[]{}%&=+*#@!?"
        chars = [chr(c) for c in range(0x900, 0x980)] + [chr(c) for c in range(0xC00, 0xC80)] + list(alphabet)
        for _ in range(3000):
            text = "".join(rng.choice(chars) for _ in range(rng.randint(1, 60)))
            check_shape(self, text, parse(text, workers=WORKERS, vendors=VENDORS))


class ApiFuzzTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.cm = TestClient(app, raise_server_exceptions=False)   # a crash shows up as a 500
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH = self.old
        self.tmp.cleanup()

    def test_parse_and_ask_never_return_500(self):
        for text in NASTY + ["a" * 499, "a" * 501]:
            for path in ("/api/parse", "/api/ask"):
                r = self.client.post(path, json={"text": text, "language": "hi-IN"})
                self.assertLess(r.status_code, 500, (path, text[:30], r.text[:200]))

    def test_save_with_garbage_is_refused_not_crashed(self):
        bad = [{}, {"type": "advance"}, {"type": "advance", "amount": "abc"}, {"type": "advance", "amount": -5},
               {"type": "advance", "amount": 1e99, "person": "x"}, {"type": "advance", "amount": 5, "person": "x" * 5000},
               {"type": "material", "amount": 5, "vendor": "y" * 300},
               {"type": "weird", "amount": 5}, {"type": "attendance", "attendance": [{"trade": "x", "count": "many"}]},
               {"type": "expense", "amount": 5, "date": "13/12/2026"}]
        for body in bad:
            r = self.client.post("/api/entries", json=body)
            self.assertIn(r.status_code, (400, 409, 422), (body, r.status_code, r.text[:150]))
        for raw in ('{"type": "expense", "amount": NaN}', '{"type": "expense", "amount": Infinity}'):
            r = self.client.post("/api/entries", content=raw, headers={"Content-Type": "application/json"})
            self.assertIn(r.status_code, (400, 409, 422), raw)
        self.assertEqual(len([e for e in self.client.get("/api/entries").json() if e["kind"] == "entry"]), 8)

    def test_new_endpoints_refuse_garbage(self):
        for path, body in (("/api/worker-attendance", {"people": [{"name": "Ramesh", "present": "lots"}]}),
                           ("/api/worker-attendance", {"people": [{"name": "x" * 500, "present": 1}] * 30}),
                           ("/api/workers/rate", {"name": "Ramesh", "rate": "abc"}),
                           ("/api/demo/reset", {"confirm": "maybe"})):
            r = self.client.post(path, json=body)
            self.assertLess(r.status_code, 500, (path, body, r.status_code))
        for raw in ('{"name": "Ramesh", "rate": Infinity}', '{"name": "Ramesh", "rate": NaN}', 'not json', '[]'):
            r = self.client.post("/api/workers/rate", content=raw, headers={"Content-Type": "application/json"})
            self.assertLess(r.status_code, 500, raw)
        self.assertEqual(self.client.get("/api/export.csv?q=" + "z" * 200).status_code, 422)
        self.assertEqual(self.client.get("/api/entries/999999/history").status_code, 200)


if __name__ == "__main__":
    unittest.main()
