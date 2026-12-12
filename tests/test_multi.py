"""Two or more entries said in one sentence, with no AI key."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app.parser import parse

WORKERS = [
    {"id": 1, "name": "Ramesh", "aliases": "[]"},
    {"id": 2, "name": "Suresh", "aliases": "[]"},
    {"id": 3, "name": "Lakshmi", "aliases": "[]"},
]


def entries(text, **kw):
    result = parse(text, **kw)
    assert result["kind"] == "entries", result
    return result["entries"]


def brief(e):
    return (e["type"], e["amount"], e["person"])


class SplitTest(unittest.TestCase):
    def test_type_said_once_covers_both_names(self):
        got = entries("Raju ko 700 aur Suresh ko 300 advance")
        self.assertEqual([brief(e) for e in got], [("advance", 700, "Raju"), ("advance", 300, "Suresh")])
        self.assertTrue(all(e["missing"] == [] for e in got))

    def test_type_at_the_start_or_middle_covers_the_others(self):
        got = entries("Ramesh ko 500 advance diya aur Suresh ko 300 diya")
        self.assertEqual([e["type"] for e in got], ["advance", "advance"])
        self.assertTrue(all("type" not in e["missing"] for e in got))

    def test_each_part_keeps_its_own_type(self):
        got = entries("Ramesh ko 500 advance, Suresh ko 300 mazdoori")
        self.assertEqual([brief(e) for e in got], [("advance", 500, "Ramesh"), ("wage", 300, "Suresh")])

    def test_expenses(self):
        got = entries("chai 120 aur tractor ka bhada 800")
        self.assertEqual([(e["type"], e["amount"], e["category"]) for e in got],
                         [("expense", 120, "food"), ("expense", 800, "transport")])

    def test_three_entries(self):
        self.assertEqual(len(entries("chai 60 aur khana 200 aur auto 100")), 3)

    def test_comma_and_english_and_devanagari(self):
        self.assertEqual(len(entries("chai 50, khana 200")), 2)
        got = entries("gave Ramesh 500 and Lakshmi 300 as advance", workers=WORKERS)
        self.assertEqual([brief(e) for e in got], [("advance", 500, "Ramesh"), ("advance", 300, "Lakshmi")])
        got = entries("रमेश को 500 और सुरेश को 300 एडवांस", workers=WORKERS)
        self.assertEqual([brief(e) for e in got], [("advance", 500, "Ramesh"), ("advance", 300, "Suresh")])

    def test_unknown_type_is_still_asked_for_each(self):
        got = entries("Ramesh ko 500 aur Suresh ko 300")
        self.assertEqual([e["missing"] for e in got], [["type"], ["type"]])

    def test_a_money_entry_and_an_attendance_entry(self):
        got = entries("aaj 5 mason aaye aur Ramesh ko 500 advance")
        self.assertEqual([e["type"] for e in got], ["attendance", "advance"])

    def test_language_is_the_whole_sentences(self):
        self.assertEqual(parse("Raju ko 700 aur Suresh ko 300 advance")["language"], "hi")

    # ---- things that must stay one entry

    def test_attendance_with_two_trades_is_one_entry(self):
        got = entries("aaj 5 mason aur 8 helper aaye")
        self.assertEqual(len(got), 1)
        self.assertEqual(len(got[0]["attendance"]), 2)

    def test_thousands_comma_is_not_a_split(self):
        self.assertEqual(len(entries("Ramesh ko 1,200 advance")), 1)
        self.assertEqual(len(entries("sir se 1,00,000 cash mila")), 1)

    def test_part_without_its_own_amount_is_not_a_split(self):
        self.assertEqual(len(entries("chai aur samosa 120")), 1)
        self.assertEqual(len(entries("Ramesh aur Suresh ko 500 advance")), 1)
        self.assertEqual(len(entries("5 bag cement aur 3 bag ret 4000 Balaji Traders se")), 1)

    def test_quantity_is_not_an_amount(self):
        got = entries("cement 5 bag aur sariya 20 kg 3000 Balaji Traders se")
        self.assertEqual(len(got), 1)

    def test_questions_are_not_split(self):
        self.assertEqual(parse("aaj kitna kharcha hua aur cash kitna hai")["kind"], "question")

    def test_single_entry_sentences_are_unchanged(self):
        for text in ("Ramesh ko 500 advance diya", "chai 120", "sir se 20000 cash mila"):
            self.assertEqual(len(entries(text)), 1)


class MultiApiTest(unittest.TestCase):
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

    def test_parse_route_returns_both_and_both_can_be_saved(self):
        r = self.client.post("/api/parse", json={"text": "Raju ko 700 aur Suresh ko 300 advance"})
        body = r.json()
        self.assertEqual(body["kind"], "entries")
        self.assertEqual(len(body["entries"]), 2)
        before = len(self.client.get("/api/entries").json())
        for e in body["entries"]:
            saved = self.client.post("/api/entries", json={**e, "spoken_text": "x", "language": "hi"})
            self.assertEqual(saved.status_code, 201, saved.text)
        self.assertEqual(len(self.client.get("/api/entries").json()), before + 2)


if __name__ == "__main__":
    unittest.main()
