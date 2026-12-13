"""Saving: the same save sent twice, attendance said twice, odd dates, cash in hand and the daily backup."""

import glob
import os
import sqlite3
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

from fastapi.testclient import TestClient

from app import config, db


class SafeSavingTest(unittest.TestCase):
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

    def post(self, **entry):
        return self.client.post("/api/entries", json=entry)

    def today(self):
        return self.client.get("/api/today").json()

    def count(self):
        return len(self.client.get("/api/entries").json())

    def test_same_save_sent_twice_is_one_entry(self):
        before = self.count()
        entry = dict(type="advance", amount=777, person="Naya Banda", save_id="abc123", checks=True)
        first = self.post(**entry)
        with db.get_conn() as conn:          # the phone was offline for two hours before it tried again
            old = (db.now_ist() - timedelta(hours=2)).isoformat(timespec="seconds")
            conn.execute("UPDATE entries SET created_at = ? WHERE id = ?", (old, first.json()["id"]))
        for extra in ({}, {"confirm": True}):
            again = self.post(**entry, **extra)
            self.assertEqual((again.status_code, again.json()), (201, first.json()))
        self.assertEqual(self.count(), before + 1)

    def test_a_warning_does_not_use_up_the_save(self):
        entry = dict(type="material", amount=75000, item="steel rod", vendor="Balaji", save_id="big1")
        self.assertEqual(self.post(**entry).status_code, 409)
        self.assertEqual(self.post(**entry, confirm=True).json()["amount"], 75000)

    def test_attendance_sent_twice(self):
        before = self.today()["attendance"]["total"]
        entry = dict(type="attendance", attendance=[{"trade": "beldar", "count": 3}], save_id="att1", checks=True)
        self.assertEqual(self.post(**entry).json(), self.post(**entry).json())
        self.assertEqual(self.today()["attendance"]["total"], before + 3)

    def test_attendance_said_twice_is_asked(self):
        entry = dict(type="attendance", attendance=[{"trade": "beldar", "count": 2}], checks=True)
        self.assertEqual(self.post(**entry).status_code, 201)
        again = self.post(**entry)
        self.assertEqual(again.status_code, 409)
        warning = again.json()["detail"]["warnings"][0]
        self.assertEqual((warning["code"], warning["data"]),
                         ("attendance_again", {"marked": "2 beldar", "total": "4 beldar"}))
        self.assertEqual(self.post(**entry, confirm=True).status_code, 201)
        yesterday = (db.now_ist().date() - timedelta(days=1)).isoformat()
        self.assertEqual(self.post(**entry, date=yesterday).status_code, 201)     # another day

    def test_dates_that_cannot_be_right(self):
        for date in ("2099-01-01", "1990-01-01"):
            self.assertEqual(self.post(type="advance", amount=10, person="Ramesh", date=date).status_code, 422)

    def test_edit_to_a_large_amount_is_asked(self):
        saved = self.post(type="advance", amount=777, person="Ramesh").json()
        change = dict(type="advance", amount=77700, person="Ramesh", checks=True)
        self.assertEqual(self.client.put(f"/api/entries/{saved['id']}", json=change).status_code, 409)
        done = self.client.put(f"/api/entries/{saved['id']}", json={**change, "confirm": True})
        self.assertEqual(done.json()["amount"], 77700)

    def test_bank_money_is_not_in_the_cash_box(self):
        before = self.today()["cash_in_hand"]
        self.post(type="cash_in", amount=50000, payment="upi")
        self.assertEqual(self.today()["cash_in_hand"], before)
        self.post(type="cash_in", amount=1000, payment="cash")
        self.assertEqual(self.today()["cash_in_hand"], before + 1000)

    def test_worker_marked_by_name_is_counted(self):
        with db.get_conn() as conn:
            conn.execute("DELETE FROM attendance")
            conn.execute("DELETE FROM worker_attendance")
        self.client.post("/api/worker-attendance", json={"people": [{"name": "Ramesh", "present": 1}]})
        self.assertEqual(self.today()["attendance"], {"total": 1, "by_trade": [], "named": 1})

    def test_daily_backup(self):
        self.assertEqual(glob.glob(os.path.join(self.tmp.name, "backups", "*")), [])   # brand-new ledger
        self.post(type="advance", amount=5, person="Ramesh")
        files = glob.glob(os.path.join(self.tmp.name, "backups", "*"))
        self.assertEqual([os.path.basename(f) for f in files], [f"ledger-{db.today_str()}.db"])
        self.post(type="advance", amount=6, person="Ramesh")
        copy = sqlite3.connect(files[0])
        try:
            self.assertEqual(copy.execute("SELECT COUNT(*) FROM entries WHERE amount IN (5, 6)").fetchone()[0], 0)
            self.assertGreater(copy.execute("SELECT COUNT(*) FROM entries").fetchone()[0], 0)
        finally:
            copy.close()
        for n in range(1, 20):
            open(os.path.join(self.tmp.name, "backups", f"ledger-2020-01-{n:02d}.db"), "w").close()
        with mock.patch.object(db, "today_str", return_value="2099-01-01"):
            db.daily_backup()
        left = sorted(os.listdir(os.path.join(self.tmp.name, "backups")))
        self.assertEqual((len(left), left[-1]), (14, "ledger-2099-01-01.db"))
        db._backed_up.pop(config.DB_PATH, None)

    def test_api_map_is_not_public(self):
        for path in ("/docs", "/redoc", "/openapi.json"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get("/").headers["x-frame-options"], "DENY")


if __name__ == "__main__":
    unittest.main()
