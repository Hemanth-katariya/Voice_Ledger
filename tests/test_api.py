"""API tests for parse and save, against a temporary database.

Run from the repo root:
    python -m unittest discover -s tests -v
"""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()   # runs startup: schema + seed

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        config.DB_PATH = self.old_path
        self.tmp.cleanup()

    def today(self):
        return self.client.get("/api/today").json()

    # ------------------------------------------------------------ parse

    def test_parse_matches_saved_worker(self):
        r = self.client.post("/api/parse", json={"text": "रमेश को 500 एडवांस दिया", "language": "hi-IN"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["kind"], "entries")
        self.assertEqual(body["source"], "rules")
        e = body["entries"][0]
        self.assertEqual((e["type"], e["amount"], e["person"]), ("advance", 500, "Ramesh"))

    def test_parse_empty_text(self):
        r = self.client.post("/api/parse", json={"text": "   "})
        self.assertEqual(r.status_code, 400)
        self.assertIn("Nothing was heard", r.json()["detail"])

    def test_parse_question(self):
        body = self.client.post("/api/parse", json={"text": "aaj kitna kharcha hua"}).json()
        self.assertEqual(body["kind"], "question")
        self.assertEqual(body["question"]["topic"], "spend_today")

    # ------------------------------------------------------------ save

    def test_save_advance_existing_worker_updates_tiles(self):
        before = self.today()
        r = self.client.post("/api/entries", json={
            "type": "advance", "amount": 700, "person": "ramesh bhai", "payment": "cash",
            "spoken_text": "Ramesh bhai ko 700 advance", "language": "hi"})
        self.assertEqual(r.status_code, 201, r.text)
        saved = r.json()
        self.assertEqual((saved["person"], saved["person_id"], saved["amount"]), ("Ramesh", 1, 700))
        self.assertEqual(saved["spoken_text"], "Ramesh bhai ko 700 advance")

        after = self.today()
        self.assertEqual(after["spent_today"], before["spent_today"] + 700)
        self.assertEqual(after["cash_in_hand"], before["cash_in_hand"] - 700)
        self.assertEqual(after["entries"][0]["id"], saved["id"])   # newest first

    def test_save_new_worker_is_created(self):
        r = self.client.post("/api/entries", json={"type": "advance", "amount": 200, "person": "Mahesh"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["person"], "Mahesh")
        self.assertGreater(r.json()["person_id"], 3)

    def test_credit_material_does_not_touch_cash(self):
        before = self.today()
        r = self.client.post("/api/entries", json={
            "type": "material", "amount": 2500, "item": "sand", "quantity": 1, "unit": "trolley",
            "vendor": "Balaji", "payment": "credit"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["vendor"], "Balaji Traders")
        after = self.today()
        self.assertEqual(after["cash_in_hand"], before["cash_in_hand"])
        self.assertEqual(after["spent_today"], before["spent_today"] + 2500)

    def test_cash_in_adds_to_cash(self):
        before = self.today()
        r = self.client.post("/api/entries", json={"type": "cash_in", "amount": 5000})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.today()["cash_in_hand"], before["cash_in_hand"] + 5000)

    def test_save_attendance(self):
        before = self.today()["attendance"]["total"]
        r = self.client.post("/api/entries", json={
            "type": "attendance", "attendance": [{"trade": "mason", "count": 5}, {"trade": "helper", "count": 8}],
            "spoken_text": "aaj 5 mason aur 8 helper aaye"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.today()["attendance"]["total"], before + 13)

    def test_rejects_bad_entries(self):
        cases = [
            ({"type": "advance", "person": "Ramesh"}, "Amount is missing"),
            ({"type": "advance", "amount": 500}, "Who got the advance"),
            ({"type": "expense", "amount": 0}, "Amount is missing"),
            ({"type": "expense", "amount": 50, "payment": "barter"}, "Payment must be"),
            ({"type": "bribe", "amount": 50}, "Choose a type"),
            ({"type": "attendance", "attendance": []}, "at least one trade"),
            ({"type": "expense", "amount": 999999999}, "too big"),
        ]
        for payload, message in cases:
            with self.subTest(payload=payload):
                r = self.client.post("/api/entries", json=payload)
                self.assertEqual(r.status_code, 422, r.text)
                self.assertIn(message, r.json()["detail"])

    def test_expense_category_defaults_to_other(self):
        r = self.client.post("/api/entries", json={"type": "expense", "amount": 90, "category": "weird"})
        self.assertEqual(r.json()["category"], "other")


if __name__ == "__main__":
    unittest.main()
