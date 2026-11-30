"""API tests for the Ledger screen: list, filter, search, edit and delete."""

import datetime
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()   # runs startup: schema + seed
        self.today_s = db.today_str()
        self.yesterday_s = (datetime.date.fromisoformat(self.today_s) - datetime.timedelta(days=1)).isoformat()

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        config.DB_PATH = self.old_path
        self.tmp.cleanup()

    def entries(self, **params):
        r = self.client.get("/api/entries", params=params)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def home(self):
        return self.client.get("/api/today").json()

    def find(self, rows, **match):
        for row in rows:
            if all(row.get(k) == v for k, v in match.items()):
                return row
        self.fail(f"no row matching {match}")

    # ------------------------------------------------------------ list and filters

    def test_lists_everything_newest_first(self):
        rows = self.entries()
        money = [r for r in rows if r["kind"] == "entry"]
        attendance = [r for r in rows if r["kind"] == "attendance"]
        self.assertEqual(len(money), 8)          # seed: 4 yesterday, 4 today
        self.assertEqual(len(attendance), 2)     # seed: mason, helper today
        dates = [r["date"] for r in rows]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertEqual(rows[0]["date"], self.today_s)

    def test_filter_by_date_and_range(self):
        rows = self.entries(date=self.yesterday_s)
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["date"] == self.yesterday_s for r in rows))
        self.assertEqual(len(self.entries(**{"from": self.yesterday_s, "to": self.today_s})), 10)
        self.assertEqual(self.entries(date="2001-01-01"), [])

    def test_filter_by_type(self):
        rows = self.entries(type="advance")
        self.assertEqual({r["person"] for r in rows}, {"Ramesh", "Suresh", "Lakshmi"})
        att = self.entries(type="attendance")
        self.assertEqual({(r["trade"], r["count"]) for r in att}, {("mason", 2), ("helper", 4)})

    def test_bad_filters(self):
        self.assertEqual(self.client.get("/api/entries", params={"type": "bribe"}).status_code, 400)
        self.assertEqual(self.client.get("/api/entries", params={"date": "2026-13-45"}).status_code, 400)
        self.assertEqual(self.client.get("/api/entries", params={"from": "yesterday"}).status_code, 400)

    def test_search_by_name(self):
        rows = self.entries(q="ramesh")
        self.assertTrue(rows)
        self.assertTrue(all(r["person"] == "Ramesh" for r in rows))
        # Vendor by short name, worker in Devanagari, and item.
        self.assertTrue(all(r["vendor"] == "Balaji Traders" for r in self.entries(q="Balaji")))
        self.assertEqual({r["person"] for r in self.entries(q="रमेश")}, {"Ramesh"})
        self.assertEqual({r["item"] for r in self.entries(q="cement")}, {"cement"})
        self.assertEqual(self.entries(q="nobody-like-this"), [])
        # LIKE wildcards are taken literally.
        self.assertEqual(self.entries(q="%"), [])

    def test_search_combined_with_type(self):
        self.assertEqual(self.entries(q="Ramesh", type="material"), [])

    # ------------------------------------------------------------ edit

    def test_edit_amount_updates_tiles(self):
        before = self.home()
        chai = self.find(self.entries(date=self.today_s), item="chai")
        r = self.client.put(f"/api/entries/{chai['id']}", json={
            "type": "expense", "amount": 150, "item": "chai", "category": "food", "payment": "cash"})
        self.assertEqual(r.status_code, 200, r.text)
        saved = r.json()
        self.assertEqual(saved["amount"], 150)
        self.assertEqual(saved["spoken_text"], "chai 120")       # what was heard is kept
        self.assertEqual(saved["created_at"], chai["created_at"])
        after = self.home()
        self.assertEqual(after["spent_today"], before["spent_today"] + 30)
        self.assertEqual(after["cash_in_hand"], before["cash_in_hand"] - 30)

    def test_edit_payment_to_upi_returns_cash(self):
        before = self.home()["cash_in_hand"]
        e = self.find(self.entries(type="advance", date=self.today_s), person="Ramesh")
        r = self.client.put(f"/api/entries/{e['id']}", json={
            "type": "advance", "amount": e["amount"], "person": "Ramesh", "payment": "upi"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.home()["cash_in_hand"], before + e["amount"])

    def test_edit_person_and_type(self):
        e = self.find(self.entries(type="advance", date=self.today_s), person="Ramesh")
        r = self.client.put(f"/api/entries/{e['id']}", json={
            "type": "advance", "amount": 500, "person": "Mahesh ji", "payment": "cash"})
        self.assertEqual(r.json()["person"], "Mahesh")           # new worker, honorific dropped
        r = self.client.put(f"/api/entries/{e['id']}", json={
            "type": "expense", "amount": 500, "person": "Mahesh", "item": "auto", "category": "transport"})
        body = r.json()
        self.assertEqual((body["type"], body["person"], body["category"]), ("expense", None, "transport"))

    def test_edit_moves_date(self):
        e = self.find(self.entries(date=self.today_s), item="chai")
        before = self.home()["spent_today"]
        r = self.client.put(f"/api/entries/{e['id']}", json={
            "type": "expense", "amount": 120, "item": "chai", "category": "food", "date": self.yesterday_s})
        self.assertEqual(r.json()["date"], self.yesterday_s)
        self.assertEqual(self.home()["spent_today"], before - 120)

    def test_edit_rejects_bad_input(self):
        e = self.entries(type="expense")[0]
        cases = [
            ({"type": "expense", "amount": 0}, 422, "Amount is missing"),
            ({"type": "advance", "amount": 10}, 422, "Who got the advance"),
            ({"type": "attendance", "attendance": [{"trade": "mason", "count": 2}]}, 422, "cannot be turned"),
            ({"type": "expense", "amount": 10, "date": "31-12-2026"}, 400, "YYYY-MM-DD"),
        ]
        for payload, code, message in cases:
            with self.subTest(payload=payload):
                r = self.client.put(f"/api/entries/{e['id']}", json=payload)
                self.assertEqual(r.status_code, code, r.text)
                self.assertIn(message, r.json()["detail"])
        r = self.client.put("/api/entries/99999", json={"type": "expense", "amount": 10})
        self.assertEqual(r.status_code, 404)

    # ------------------------------------------------------------ delete

    def test_delete_entry(self):
        before = self.home()
        e = self.find(self.entries(date=self.today_s, type="advance"), person="Ramesh")
        r = self.client.delete(f"/api/entries/{e['id']}")
        self.assertEqual(r.status_code, 204)
        after = self.home()
        self.assertEqual(after["spent_today"], before["spent_today"] - e["amount"])
        self.assertEqual(after["cash_in_hand"], before["cash_in_hand"] + e["amount"])
        self.assertNotIn(e["id"], [x["id"] for x in after["entries"]])
        self.assertEqual(self.client.delete(f"/api/entries/{e['id']}").status_code, 404)

    # ------------------------------------------------------------ attendance rows

    def test_edit_and_delete_attendance(self):
        mason = self.find(self.entries(type="attendance"), trade="mason")
        r = self.client.put(f"/api/attendance/{mason['id']}", json={"trade": "Mason", "count": "3"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["trade"], r.json()["count"]), ("mason", 3))
        self.assertEqual(self.home()["attendance"]["total"], 7)  # 3 mason + 4 helper

        for payload, message in (({"trade": "mason", "count": 0}, "above 0"), ({"count": 2}, "Which trade")):
            r = self.client.put(f"/api/attendance/{mason['id']}", json=payload)
            self.assertEqual(r.status_code, 422)
            self.assertIn(message, r.json()["detail"])

        self.assertEqual(self.client.delete(f"/api/attendance/{mason['id']}").status_code, 204)
        self.assertEqual(self.home()["attendance"]["total"], 4)
        self.assertEqual(self.client.delete(f"/api/attendance/{mason['id']}").status_code, 404)
        r = self.client.put("/api/attendance/99999", json={"trade": "x", "count": 1})
        self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main()
