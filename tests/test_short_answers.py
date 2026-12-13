"""Short spoken answers on the confirm card: "paanch sau", "nahi, 600 tha", "Suresh ko".
Only what was said changes, so the munshi never has to say the whole entry again."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app.parser import read_answer

WORKERS = [{"name": "Ramesh", "aliases": []}, {"name": "Suresh", "aliases": []}]
VENDORS = [{"name": "Balaji Traders", "aliases": []}]


def answer(text, want_name=False):
    return read_answer(text, None, WORKERS, VENDORS, want_name)


class ReadAnswerTest(unittest.TestCase):
    def test_amounts(self):
        cases = {
            "600": 600, "600 tha": 600, "nahi, 600 tha": 600, "600 nahi 500": 500,
            "paanch sau": 500, "pandrah sau rupaye": 1500, "dhai hazaar": 2500,
            "छह सौ": 600, "नहीं, छह सौ था": 600, "ఆరు వందలు": 600,
        }
        for text, amount in cases.items():
            with self.subTest(text=text):
                self.assertEqual(answer(text)["amount"], amount)

    def test_a_count_is_not_money(self):
        self.assertIsNone(answer("5 bag")["amount"])
        self.assertIsNone(answer("2 mason")["amount"])

    def test_names(self):
        for text in ["Suresh ko", "nahi Suresh ko", "सुरेश को", "సురేష్ కి"]:
            with self.subTest(text=text):
                self.assertEqual(answer(text)["name"], "Suresh")
        self.assertEqual(answer("Balaji")["name"], "Balaji Traders")
        self.assertEqual(answer("Mahesh", want_name=True)["name"], "Mahesh")
        self.assertIsNone(answer("Mahesh")["name"])        # a new name only when one was asked for

    def test_type_and_payment(self):
        self.assertEqual(answer("mazdoori hai")["type"], "wage")
        self.assertEqual(answer("advance")["type"], "advance")
        self.assertEqual(answer("UPI se")["payment"], "upi")
        self.assertEqual(answer("cheque se diya")["payment"], "upi")
        self.assertEqual(answer("udhaar")["payment"], "credit")
        self.assertEqual(answer("UPI nahi cash")["payment"], "cash")
        self.assertIsNone(answer("600")["payment"])         # not said: the card keeps its own

    def test_full_correction_reads_every_part(self):
        a = answer("Suresh ko 600 mazdoori")
        self.assertEqual((a["amount"], a["name"], a["type"]), (600, "Suresh", "wage"))


class AnswerApiTest(unittest.TestCase):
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

    def test_endpoint_uses_saved_names(self):
        r = self.client.post("/api/answer", json={"text": "nahi, Lakshmi ko saat sau"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["amount"], r.json()["name"]), (700, "Lakshmi"))

    def test_empty_answer_is_not_an_error(self):
        r = self.client.post("/api/answer", json={"text": ""})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()["amount"])


if __name__ == "__main__":
    unittest.main()
