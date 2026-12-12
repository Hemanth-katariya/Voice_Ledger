"""CSV export for the owner or accountant."""

import csv
import io
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db
from app.export import indian_date


class ExportTest(unittest.TestCase):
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

    def get(self, query=""):
        r = self.client.get("/api/export.csv" + query)
        self.assertEqual(r.status_code, 200, r.text)
        return r

    def rows(self, query=""):
        text = self.get(query).content.decode("utf-8-sig")
        return list(csv.reader(io.StringIO(text)))

    def test_file_is_excel_friendly(self):
        r = self.get()
        self.assertTrue(r.content.startswith(b"\xef\xbb\xbf"))                     # UTF-8 BOM
        self.assertIn("text/csv", r.headers["content-type"])
        self.assertIn("attachment", r.headers["content-disposition"])
        self.assertIn(".csv", r.headers["content-disposition"])

    def test_indian_dates_and_all_seed_rows(self):
        rows = self.rows()
        self.assertEqual(rows[0][:4], ["Date", "Time", "Type", "Person or shop"])
        body = rows[1:]
        self.assertEqual(len(body), len(self.client.get("/api/entries").json()))   # entries + attendance
        today = db.today_str()
        self.assertTrue(any(r[0] == indian_date(today) for r in body))
        self.assertTrue(all(len(r[0]) == 10 and r[0][2] == "/" for r in body))

    def test_oldest_first(self):
        dates = [r[0].split("/")[::-1] for r in self.rows()[1:]]
        self.assertEqual(dates, sorted(dates))

    def test_the_range_filters_like_the_ledger(self):
        today = db.today_str()
        only_today = self.rows(f"?from={today}&to={today}")[1:]
        self.assertTrue(only_today)
        self.assertTrue(all(r[0] == indian_date(today) for r in only_today))
        self.assertEqual(len(self.rows("?type=advance")[1:]), 3)                   # Lakshmi, Ramesh, Suresh
        self.assertLess(len(only_today), len(self.rows()[1:]))

    def test_amounts_names_and_spoken_text(self):
        rows = self.rows("?type=advance")[1:]
        ramesh = next(r for r in rows if r[3] == "Ramesh")
        self.assertEqual((ramesh[2], ramesh[9], ramesh[11]), ("Advance", "500", "Ramesh ko 500 advance diya"))

    def test_hindi_and_telugu_survive(self):
        self.client.post("/api/entries", json={"type": "expense", "amount": 40, "item": "चाय", "note": "రమేష్ కోసం",
                                               "spoken_text": "चाय 40"})
        rows = self.rows("?q=चाय")[1:]
        self.assertEqual((rows[0][4], rows[0][10]), ("चाय", "రమేష్ కోసం"))

    def test_a_spoken_formula_is_not_run_by_the_spreadsheet(self):
        self.client.post("/api/entries", json={"type": "expense", "amount": 40, "item": "formulatest", "note": "=1+1",
                                               "spoken_text": "@SUM(A1)"})
        row = self.rows("?q=formulatest")[1:][0]
        self.assertEqual((row[10], row[11]), ("'=1+1", "'@SUM(A1)"))

    def test_edited_column(self):
        e = self.client.post("/api/entries", json={"type": "expense", "amount": 40, "item": "snacks"}).json()
        self.client.put(f"/api/entries/{e['id']}", json={"type": "expense", "amount": 50, "item": "snacks"})
        self.assertEqual(self.rows("?q=snacks")[1][12], "yes")

    def test_bad_requests(self):
        self.assertEqual(self.client.get("/api/export.csv?from=nope").status_code, 400)
        self.assertEqual(self.client.get("/api/export.csv?type=weird").status_code, 400)
        self.assertEqual(self.client.get("/api/export.csv?from=2026-12-10&to=2026-12-01").status_code, 400)

    def test_empty_range_is_just_the_header(self):
        self.assertEqual(len(self.rows("?from=2001-01-01&to=2001-01-02")), 1)

    def test_more_than_500_rows(self):
        for i in range(520):
            self.client.post("/api/entries", json={"type": "expense", "amount": 10 + i, "item": "bulk"})
        self.assertEqual(len(self.rows("?q=bulk")) - 1, 520)


if __name__ == "__main__":
    unittest.main()
