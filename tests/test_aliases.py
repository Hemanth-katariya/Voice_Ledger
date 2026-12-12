"""Learning from corrections: a spelling the munshi fixed on the confirm card is remembered."""

import json
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db
from app.entries import _similar
from app.parser import parse


class SimilarTest(unittest.TestCase):
    def test_spelling_slips_are_similar_other_people_are_not(self):
        for heard, saved in (("Rameez", "Ramesh"), ("Ramu", "Ramesh"), ("Sri Sai Supplies", "Sri Sai Sand Supply"),
                             ("Lakshmee", "Lakshmi")):
            with self.subTest(heard=heard):
                self.assertTrue(_similar(heard, saved))
        for heard, saved in (("Mahesh", "Ramesh"), ("Raju", "Ramesh"), ("Suresh", "Lakshmi")):
            with self.subTest(heard=heard):
                self.assertFalse(_similar(heard, saved))


class AliasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.DEMO_RESET)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.DEMO_RESET = self.saved
        self.tmp.cleanup()

    def save(self, heard_as=None, **entry):
        r = self.client.post("/api/entries", json={"spoken_text": "x", "heard_as": heard_as, **entry})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def aliases(self, kind, name):
        rows = self.client.get(f"/api/{kind}").json()
        with db.get_conn() as conn:
            table = "workers" if kind == "workers" else "vendors"
            row = conn.execute(f"SELECT aliases FROM {table} WHERE name = ?", (name,)).fetchone()
        return json.loads(row["aliases"])

    def parsed(self, text):
        return self.client.post("/api/parse", json={"text": text}).json()["entries"][0]

    def test_a_corrected_worker_name_is_remembered(self):
        self.assertNotEqual(self.parsed("Rameez ko 500 advance")["person"], "Ramesh")           # not understood yet
        self.save(type="advance", amount=500, person="Ramesh", heard_as={"person": "Rameez"})
        self.assertEqual(self.aliases("workers", "Ramesh"), ["Rameez"])
        self.assertEqual(self.parsed("Rameez ko 300 advance")["person"], "Ramesh")      # understood by itself now

    def test_a_corrected_shop_name_is_remembered(self):
        self.save(type="material", amount=900, item="pipe", vendor="Sri Sai Sand Supply",
                  heard_as={"vendor": "Sri Sai Supplies"})
        self.assertIn("Sri Sai Supplies", self.aliases("vendors", "Sri Sai Sand Supply"))

    def test_changing_to_a_different_person_teaches_nothing(self):
        self.save(type="advance", amount=500, person="Ramesh", heard_as={"person": "Suresh"})   # Suresh is another worker
        self.save(type="advance", amount=410, person="Ramesh", heard_as={"person": "Mahesh"})   # not a spelling of Ramesh
        self.assertEqual(self.aliases("workers", "Ramesh"), [])
        self.assertEqual(self.aliases("workers", "Suresh"), [])

    def test_an_unchanged_or_already_understood_name_teaches_nothing(self):
        self.save(type="advance", amount=500, person="Ramesh", heard_as={"person": "Ramesh"})
        self.save(type="advance", amount=410, person="Ramesh", heard_as={"person": "ramesh bhai"})
        self.save(type="advance", amount=420, person="Ramesh", heard_as={"person": "रमेश"})
        self.assertEqual(self.aliases("workers", "Ramesh"), [])

    def test_the_same_spelling_is_not_added_twice(self):
        for amount in (500, 510):
            self.save(type="advance", amount=amount, person="Ramesh", heard_as={"person": "Rameez"})
        self.assertEqual(self.aliases("workers", "Ramesh"), ["Rameez"])

    def test_a_misheard_item_word_is_remembered(self):
        # "cemnt" was not understood, so the card had no item; the munshi typed cement
        self.save(type="material", amount=2000, item="cement", quantity=5, unit="bag", vendor="Balaji Traders",
                  spoken_text="5 bag cemnt Balaji Traders se 2000", heard_as={"item": None, "vendor": "Balaji Traders"})
        with db.get_conn() as conn:
            self.assertEqual(dict(conn.execute("SELECT alias, item FROM item_aliases").fetchall()), {"cemnt": "cement"})
        again = self.parsed("3 bag cemnt Balaji Traders se 1200")
        self.assertEqual((again["type"], again["item"], again["amount"]), ("material", "cement", 1200))

    def test_an_item_alias_is_not_learned_from_an_unrelated_word(self):
        self.save(type="expense", amount=100, item="hammer", spoken_text="Raju ke liye kuch 100", heard_as={"item": None})
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM item_aliases").fetchone()[0], 0)

    def test_clients_without_heard_as_work_as_before(self):
        self.save(type="advance", amount=500, person="Ramesh")
        self.assertEqual(self.aliases("workers", "Ramesh"), [])

    def test_reset_forgets_learned_spellings(self):
        config.DEMO_RESET = True
        self.save(type="material", amount=2000, item="cement", quantity=5, unit="bag", vendor="Balaji Traders",
                  spoken_text="5 bag cemnt Balaji Traders se 2000", heard_as={"item": None})
        self.client.post("/api/demo/reset", json={"confirm": True})
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM item_aliases").fetchone()[0], 0)

    def test_parser_applies_item_aliases_only_when_given(self):
        self.assertEqual(parse("3 bag cemnt 1200 Balaji se", item_aliases={"cemnt": "cement"})["entries"][0]["item"], "cement")
        self.assertNotEqual(parse("3 bag cemnt 1200 Balaji se")["entries"][0]["item"], "cement")


if __name__ == "__main__":
    unittest.main()
