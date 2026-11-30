"""Save warnings: amounts over 50,000 and the same entry twice within 60 seconds."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config


class SaveWarningsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        config.DB_PATH = self.old_path
        self.tmp.cleanup()

    def post(self, **entry):
        return self.client.post("/api/entries", json=entry)

    def count(self):
        return len(self.client.get("/api/entries").json())

    def test_large_amount_needs_confirm(self):
        before = self.count()
        r = self.post(type="material", amount=75000, item="steel rod", vendor="Balaji")
        self.assertEqual(r.status_code, 409, r.text)
        detail = r.json()["detail"]
        self.assertEqual([w["code"] for w in detail["warnings"]], ["large_amount"])
        self.assertIn("₹75,000 is a large amount", detail["message"])
        self.assertEqual(self.count(), before)                # nothing saved yet
        r = self.post(type="material", amount=75000, item="steel rod", vendor="Balaji", confirm=True)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(self.count(), before + 1)

    def test_exactly_50000_is_fine(self):
        self.assertEqual(self.post(type="cash_in", amount=50000).status_code, 201)

    def test_duplicate_within_a_minute(self):
        first = self.post(type="advance", amount=400, person="Ramesh")
        self.assertEqual(first.status_code, 201)
        again = self.post(type="advance", amount=400, person="ramesh bhai")   # same person, other spelling
        self.assertEqual(again.status_code, 409, again.text)
        w = again.json()["detail"]["warnings"]
        self.assertEqual([x["code"] for x in w], ["duplicate"])
        self.assertIn("same advance of ₹400 for Ramesh", w[0]["message"])
        self.assertEqual(self.post(type="advance", amount=400, person="Ramesh", confirm=True).status_code, 201)

    def test_not_duplicates(self):
        self.assertEqual(self.post(type="advance", amount=400, person="Ramesh").status_code, 201)
        # Different amount, different person, different type, brand-new person: all fine.
        self.assertEqual(self.post(type="advance", amount=450, person="Ramesh").status_code, 201)
        self.assertEqual(self.post(type="advance", amount=400, person="Suresh").status_code, 201)
        self.assertEqual(self.post(type="expense", amount=400, item="auto").status_code, 201)
        self.assertEqual(self.post(type="advance", amount=400, person="Naveen").status_code, 201)

    def test_duplicate_expense_without_person(self):
        self.assertEqual(self.post(type="expense", amount=90, item="chai").status_code, 201)
        self.assertEqual(self.post(type="expense", amount=90, item="chai").status_code, 409)

    def test_both_warnings_at_once(self):
        self.assertEqual(self.post(type="cash_in", amount=60000).status_code, 409)
        self.post(type="cash_in", amount=60000, confirm=True)
        codes = [w["code"] for w in self.post(type="cash_in", amount=60000).json()["detail"]["warnings"]]
        self.assertEqual(codes, ["large_amount", "duplicate"])

    def test_attendance_has_no_warnings(self):
        rows = [{"trade": "mason", "count": 3}]
        self.assertEqual(self.post(type="attendance", attendance=rows).status_code, 201)
        self.assertEqual(self.post(type="attendance", attendance=rows).status_code, 201)

    def test_errors_still_come_first(self):
        r = self.post(type="advance", amount=90000)            # no person: a 422, not a warning
        self.assertEqual(r.status_code, 422)


if __name__ == "__main__":
    unittest.main()
