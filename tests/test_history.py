"""Audit trail: the old version of an entry is kept on every edit and delete."""

import os
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.DEMO_RESET)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()
        r = self.client.post("/api/entries", json={"type": "advance", "amount": 500, "person": "Ramesh",
                                                   "spoken_text": "Ramesh ko 500 advance diya"})
        self.entry = r.json()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.DEMO_RESET = self.saved
        self.tmp.cleanup()

    def edit(self, **changes):
        body = {k: self.entry[k] for k in ("type", "amount", "person", "vendor", "item", "quantity", "unit",
                                            "category", "payment", "note", "date")}
        body.update(changes)
        return self.client.put(f"/api/entries/{self.entry['id']}", json=body)

    def history(self):
        return self.client.get(f"/api/entries/{self.entry['id']}/history").json()

    def listed(self):
        rows = self.client.get("/api/entries").json()
        return next(r for r in rows if r["kind"] == "entry" and r["id"] == self.entry["id"])

    def test_new_entries_have_no_history(self):
        self.assertEqual(self.history(), [])
        self.assertEqual(self.listed()["edits"], 0)

    def test_edit_keeps_the_old_row(self):
        self.assertEqual(self.edit(amount=600).status_code, 200)
        h = self.history()
        self.assertEqual(len(h), 1)
        self.assertEqual((h[0]["kind"], h[0]["old"]["amount"], h[0]["old"]["person"]), ("edit", 500, "Ramesh"))
        self.assertEqual(h[0]["old"]["spoken_text"], "Ramesh ko 500 advance diya")
        self.assertRegex(h[0]["changed_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30$")   # IST
        self.assertEqual(self.listed()["edits"], 1)

    def test_every_edit_is_kept_newest_first(self):
        self.edit(amount=600)
        self.edit(amount=700)
        self.edit(person="Suresh")
        h = self.history()
        self.assertEqual([x["old"]["amount"] for x in h], [700, 600, 500])
        self.assertEqual(self.listed()["edits"], 3)

    def test_saving_without_a_change_is_not_an_edit(self):
        self.edit()
        self.assertEqual(self.history(), [])

    def test_delete_keeps_the_old_row(self):
        self.assertEqual(self.client.delete(f"/api/entries/{self.entry['id']}").status_code, 204)
        h = self.history()
        self.assertEqual((h[0]["kind"], h[0]["old"]["amount"]), ("delete", 500))
        self.assertEqual(self.client.delete(f"/api/entries/{self.entry['id']}").status_code, 404)
        self.assertEqual(len(self.history()), 1)            # a failed delete leaves no extra record

    def test_the_voice_edit_path_is_recorded_too(self):
        self.edit(amount=650)                                # "nahi 650 tha" does a PUT like this
        self.assertEqual(self.history()[0]["old"]["amount"], 500)

    def test_attendance_edit_and_delete(self):
        row = next(r for r in self.client.get("/api/entries").json() if r["kind"] == "attendance")
        r = self.client.put(f"/api/attendance/{row['id']}", json={"trade": row["trade"], "count": row["count"] + 3})
        self.assertEqual(r.status_code, 200)
        self.client.delete(f"/api/attendance/{row['id']}")
        h = self.client.get(f"/api/attendance/{row['id']}/history").json()
        self.assertEqual([x["kind"] for x in h], ["delete", "edit"])
        self.assertEqual(h[1]["old"]["count"], row["count"])
        self.assertEqual(h[0]["old"]["count"], row["count"] + 3)

    def test_history_does_not_change_the_old_response_fields(self):
        row = self.listed()
        for key in ("id", "date", "created_at", "type", "amount", "person", "vendor", "item", "payment",
                    "spoken_text", "language", "kind"):
            self.assertIn(key, row)

    def test_reset_clears_the_history(self):
        config.DEMO_RESET = True
        self.edit(amount=600)
        self.client.post("/api/demo/reset", json={"confirm": True})
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM entry_history").fetchone()[0], 0)


class MigrationTest(unittest.TestCase):
    def test_old_database_gets_the_table_and_keeps_its_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_path = config.DB_PATH
            config.DB_PATH = os.path.join(tmp, "ledger.db")
            try:
                conn = sqlite3.connect(config.DB_PATH)
                conn.executescript("""
                    CREATE TABLE workers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, trade TEXT, aliases TEXT NOT NULL DEFAULT '[]');
                    CREATE TABLE vendors (id INTEGER PRIMARY KEY, name TEXT NOT NULL, aliases TEXT NOT NULL DEFAULT '[]');
                    CREATE TABLE entries (id INTEGER PRIMARY KEY, site TEXT NOT NULL, date TEXT NOT NULL, created_at TEXT NOT NULL,
                        type TEXT NOT NULL CHECK (type IN ('advance', 'wage', 'material', 'expense', 'shop_payment', 'cash_in')),
                        amount INTEGER NOT NULL, person_id INTEGER, vendor_id INTEGER, item TEXT, quantity REAL, unit TEXT,
                        category TEXT, payment TEXT NOT NULL DEFAULT 'cash', note TEXT, spoken_text TEXT NOT NULL DEFAULT '', language TEXT);
                    INSERT INTO entries (site, date, created_at, type, amount, spoken_text)
                        VALUES ('Old', '2026-12-01', '2026-12-01T10:00:00+05:30', 'expense', 90, 'chai 90');
                """)
                conn.commit()
                conn.close()
                db.init_db()
                db.init_db()
                conn = sqlite3.connect(config.DB_PATH)
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                self.assertIn("entry_history", tables)
                self.assertEqual(conn.execute("SELECT amount FROM entries").fetchall(), [(90,)])
                conn.close()
            finally:
                config.DB_PATH = old_path


if __name__ == "__main__":
    unittest.main()
