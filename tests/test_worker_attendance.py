"""Per-worker attendance, daily rates and wage settlement.

Seed (demo data): daily rates Ramesh 800, Suresh 800, Lakshmi 500. Days worked: Ramesh 2, Suresh 2,
Lakshmi 1.5 (a full day yesterday, a half day today). Advances: Ramesh 500, Suresh 1500, Lakshmi 300.
So still to pay: Ramesh 1,100, Suresh 100, Lakshmi 450.
"""

import os
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db
from app.parser import parse

WORKERS = [
    {"id": 1, "name": "Ramesh", "aliases": "[]"},
    {"id": 2, "name": "Suresh", "aliases": "[]"},
    {"id": 3, "name": "Lakshmi", "aliases": "[]"},
]


def command(text):
    result = parse(text, workers=WORKERS)
    assert result["kind"] == "command", f"{text!r} -> {result}"
    return result["command"]


class ParseTest(unittest.TestCase):
    def test_who_came(self):
        self.assertEqual(command("Ramesh aaj aaya"),
                         {"action": "mark_present", "people": [{"name": "Ramesh", "present": 1}], "amount": None})
        got = command("Ramesh aur Suresh aaye")["people"]
        self.assertEqual(got, [{"name": "Ramesh", "present": 1}, {"name": "Suresh", "present": 1}])

    def test_did_not_come_and_half_day(self):
        self.assertEqual(command("Lakshmi aaj nahi aayi")["people"], [{"name": "Lakshmi", "present": 0}])
        self.assertEqual(command("Ramesh aadha din")["people"], [{"name": "Ramesh", "present": 0.5}])
        self.assertEqual(command("Ramesh aaya aur Suresh nahi aaya")["people"],
                         [{"name": "Ramesh", "present": 1}, {"name": "Suresh", "present": 0}])

    def test_three_languages(self):
        self.assertEqual(command("रमेश आज आया")["people"][0]["name"], "Ramesh")
        self.assertEqual(command("లక్ష్మి వచ్చింది")["people"][0]["name"], "Lakshmi")
        self.assertEqual(command("Suresh came today")["people"], [{"name": "Suresh", "present": 1}])

    def test_daily_rate(self):
        self.assertEqual(command("Ramesh ki dihadi 800 hai"),
                         {"action": "set_rate", "name": "Ramesh", "amount": 800})
        self.assertEqual(command("set Suresh daily wage to 900")["amount"], 900)
        self.assertEqual(command("रमेश की दिहाड़ी 850 है")["amount"], 850)

    def test_payments_are_still_payments(self):
        for text, kind in (("Ramesh ko 800 dihadi di", "wage"), ("Ramesh ko 500 mazdoori", "wage"),
                           ("Suresh ki salary 8000 UPI se", "wage"), ("Ramesh ko 500 advance diya", "advance")):
            with self.subTest(text=text):
                result = parse(text, workers=WORKERS)
                self.assertEqual((result["kind"], result["entries"][0]["type"]), ("entries", kind))

    def test_unknown_names_and_trades_are_not_marked(self):
        self.assertEqual(parse("Raju aaj aaya", workers=WORKERS)["kind"], "unclear")   # never invent a name
        self.assertEqual(parse("aaj 5 mason aaye", workers=WORKERS)["entries"][0]["type"], "attendance")
        self.assertEqual(parse("Ramesh ko kitna dena hai", workers=WORKERS)["question"]["topic"], "worker_account")


class ApiBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY, config.DEMO_RESET)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.SARVAM_API_KEY = config.GEMINI_API_KEY = ""
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY, config.DEMO_RESET = self.saved
        self.tmp.cleanup()

    def workers(self):
        return {w["name"]: w for w in self.client.get("/api/workers").json()}

    def ask(self, text, language="hi-IN"):
        parsed = self.client.post("/api/parse", json={"text": text, "language": language}).json()
        self.assertEqual(parsed["kind"], "question", parsed)
        r = self.client.post("/api/ask", json={"text": text, "language": parsed["language"],
                                               "question": parsed["question"]})
        return r.json()["answer_text"]


class SettlementTest(ApiBase):
    def test_people_screen_numbers(self):
        w = self.workers()
        self.assertEqual((w["Ramesh"]["daily_rate"], w["Ramesh"]["days_worked"], w["Ramesh"]["earned"],
                          w["Ramesh"]["due"]), (800, 2, 1600, 1100))
        self.assertEqual((w["Suresh"]["earned"], w["Suresh"]["due"]), (1600, 100))
        self.assertEqual((w["Lakshmi"]["days_worked"], w["Lakshmi"]["earned"], w["Lakshmi"]["due"]), (1.5, 750, 450))

    def test_old_fields_are_still_there(self):
        w = self.workers()["Ramesh"]
        for key in ("id", "name", "trade", "total_advance", "advance_today", "advances", "last_advance",
                    "total_wages", "days_present"):
            self.assertIn(key, w)

    def test_wages_paid_reduce_the_amount_due(self):
        self.client.post("/api/entries", json={"type": "wage", "amount": 1000, "person": "Ramesh"})
        self.assertEqual(self.workers()["Ramesh"]["due"], 100)
        self.client.post("/api/entries", json={"type": "wage", "amount": 100, "person": "Ramesh"})
        self.assertEqual(self.workers()["Ramesh"]["due"], 0)
        self.assertIn("Hisaab barabar", self.ask("Ramesh ka hisaab"))
        self.client.post("/api/entries", json={"type": "wage", "amount": 50, "person": "Ramesh", "confirm": True})
        self.assertEqual(self.workers()["Ramesh"]["due"], -50)
        self.assertIn("50 rupaye zyada", self.ask("Ramesh ka hisaab"))

    def test_no_rate_means_no_amount_due(self):
        self.client.put(f"/api/workers/{self.workers()['Ramesh']['id']}/rate", json={"rate": None})
        w = self.workers()["Ramesh"]
        self.assertEqual((w["daily_rate"], w["earned"], w["due"]), (None, None, None))
        self.assertIn("Dihadi abhi set nahi hai", self.ask("Ramesh ka hisaab"))

    def test_answers_in_three_languages(self):
        self.assertEqual(self.ask("Suresh ka hisaab"),
                         "Suresh: 2 din x 800 = 1,600 rupaye. Advance 1,500, mazdoori 0. Abhi dena baaki: 100 rupaye.")
        self.assertEqual(self.ask("Lakshmi account", "en-IN"),
                         "Lakshmi: 1.5 days x 500 = 750 rupees. Advance 300, wages 0. Still to pay: 450 rupees.")
        te = self.ask("లక్ష్మి ఖాతా")
        self.assertIn("1.5 రోజులు x 500 = 750 రూపాయలు", te)
        self.assertIn("ఇంకా ఇవ్వాల్సింది: 450", te)


class SummaryTest(ApiBase):
    def test_summary_names_who_came_and_who_is_to_be_paid(self):
        text = self.client.get("/api/summary", params={"lang": "en"}).json()["text"]
        self.assertIn("Came: Lakshmi, Ramesh, Suresh", text)
        self.assertIn("Still to pay workers: ₹1,650 (Ramesh ₹1,100, Lakshmi ₹450, Suresh ₹100)", text)
        hi = self.client.get("/api/summary", params={"lang": "hi"}).json()["text"]
        self.assertIn("Mazdooron ko dena baaki: ₹1,650", hi)
        te = self.client.get("/api/summary", params={"lang": "te"}).json()["text"]
        self.assertIn("కార్మికులకు ఇంకా ఇవ్వాల్సింది: ₹1,650", te)

    def test_a_past_day_does_not_show_todays_dues(self):
        import datetime
        yday = (datetime.date.fromisoformat(db.today_str()) - datetime.timedelta(days=1)).isoformat()
        text = self.client.get("/api/summary", params={"date": yday, "lang": "en"}).json()["text"]
        self.assertIn("Came: Lakshmi, Ramesh, Suresh", text)
        self.assertNotIn("Still to pay workers", text)


class MarkAttendanceTest(ApiBase):
    def mark(self, people, **extra):
        return self.client.post("/api/worker-attendance", json={"people": people, **extra})

    def test_mark_full_and_half_day(self):
        r = self.mark([{"name": "Ramesh", "present": 0.5}])
        self.assertEqual(r.status_code, 200, r.text)
        today = self.client.get("/api/worker-attendance").json()["present"]
        self.assertEqual({p["name"]: p["present"] for p in today}["Ramesh"], 0.5)
        self.assertEqual(self.workers()["Ramesh"]["days_worked"], 1.5)

    def test_marking_twice_replaces_it(self):
        self.mark([{"name": "Ramesh", "present": 0.5}])
        self.mark([{"name": "Ramesh", "present": 1}])
        self.assertEqual(self.workers()["Ramesh"]["days_worked"], 2)

    def test_did_not_come_clears_the_mark(self):
        r = self.mark([{"name": "Ramesh", "present": 0}])
        self.assertEqual(r.json()["marked"], [{"name": "Ramesh", "present": 0}])
        self.assertEqual(self.workers()["Ramesh"]["days_worked"], 1)

    def test_a_past_day(self):
        yesterday = (__import__("datetime").date.fromisoformat(db.today_str())
                     - __import__("datetime").timedelta(days=3)).isoformat()
        self.mark([{"name": "Suresh", "present": 1}], date=yesterday)
        self.assertEqual(self.workers()["Suresh"]["days_worked"], 3)

    def test_bad_requests(self):
        self.assertEqual(self.mark([]).status_code, 422)
        self.assertEqual(self.mark([{"name": "", "present": 1}]).status_code, 422)
        self.assertEqual(self.mark([{"name": "Ramesh", "present": 2}]).status_code, 422)
        self.assertEqual(self.mark([{"name": "Ramesh", "present": 1}], date="2999-01-01").status_code, 422)
        self.assertEqual(self.mark([{"name": "Ramesh", "present": 1}], date="not-a-date").status_code, 400)
        self.assertEqual(self.workers()["Ramesh"]["days_worked"], 2)

    def test_phonetic_name_matches_the_saved_worker(self):
        self.mark([{"name": "रमेश", "present": 0.5}])
        self.assertEqual(len(self.workers()), 3)               # no new worker was made
        self.assertEqual(self.workers()["Ramesh"]["days_worked"], 1.5)


class RateTest(ApiBase):
    def test_set_rate_by_name(self):
        r = self.client.post("/api/workers/rate", json={"name": "Ramesh", "rate": 900})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["daily_rate"], r.json()["earned"], r.json()["due"]), (900, 1800, 1300))

    def test_set_rate_from_the_people_screen(self):
        wid = self.workers()["Lakshmi"]["id"]
        self.assertEqual(self.client.put(f"/api/workers/{wid}/rate", json={"rate": 600}).json()["daily_rate"], 600)
        self.assertEqual(self.client.put("/api/workers/9999/rate", json={"rate": 600}).status_code, 404)

    def test_bad_rates(self):
        for rate in (0, -5, 100001, None):
            with self.subTest(rate=rate):
                self.assertEqual(self.client.post("/api/workers/rate", json={"name": "Ramesh", "rate": rate}).status_code, 422)
        self.assertEqual(self.client.post("/api/workers/rate", json={"name": "", "rate": 800}).status_code, 422)
        self.assertEqual(self.workers()["Ramesh"]["daily_rate"], 800)


class ResetCoversAttendanceTest(ApiBase):
    def test_reset_restores_marks_and_rates(self):
        config.DEMO_RESET = True
        self.client.post("/api/worker-attendance", json={"people": [{"name": "Ramesh", "present": 0.5}]})
        self.client.post("/api/workers/rate", json={"name": "Ramesh", "rate": 1})
        self.assertEqual(self.client.post("/api/demo/reset", json={"confirm": True}).status_code, 200)
        w = self.workers()["Ramesh"]
        self.assertEqual((w["days_worked"], w["daily_rate"], w["due"]), (2, 800, 1100))


class MigrationTest(unittest.TestCase):
    """A database made before per-worker attendance has no daily_rate column or worker_attendance table."""

    OLD = """
    CREATE TABLE workers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, trade TEXT, aliases TEXT NOT NULL DEFAULT '[]');
    CREATE TABLE vendors (id INTEGER PRIMARY KEY, name TEXT NOT NULL, aliases TEXT NOT NULL DEFAULT '[]');
    CREATE TABLE entries (
        id INTEGER PRIMARY KEY, site TEXT NOT NULL, date TEXT NOT NULL, created_at TEXT NOT NULL,
        type TEXT NOT NULL CHECK (type IN ('advance', 'wage', 'material', 'expense', 'shop_payment', 'cash_in')),
        amount INTEGER NOT NULL, person_id INTEGER REFERENCES workers(id), vendor_id INTEGER REFERENCES vendors(id),
        item TEXT, quantity REAL, unit TEXT, category TEXT,
        payment TEXT NOT NULL DEFAULT 'cash' CHECK (payment IN ('cash', 'upi', 'credit')),
        note TEXT, spoken_text TEXT NOT NULL DEFAULT '', language TEXT);
    CREATE TABLE attendance (id INTEGER PRIMARY KEY, site TEXT NOT NULL, date TEXT NOT NULL, trade TEXT NOT NULL,
        count INTEGER NOT NULL, spoken_text TEXT NOT NULL DEFAULT '');
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    INSERT INTO workers (name, trade) VALUES ('Ramesh', 'mason');
    INSERT INTO entries (site, date, created_at, type, amount, person_id, spoken_text)
        VALUES ('Old Site', '2026-12-01', '2026-12-01T10:00:00+05:30', 'advance', 500, 1, 'Ramesh ko 500 advance');
    """

    def test_old_database_gets_the_new_column_and_table_and_keeps_its_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_path = config.DB_PATH
            config.DB_PATH = os.path.join(tmp, "ledger.db")
            try:
                conn = sqlite3.connect(config.DB_PATH)
                conn.executescript(self.OLD)
                conn.commit()
                conn.close()
                db.init_db()
                db.init_db()                                  # a second start changes nothing
                conn = sqlite3.connect(config.DB_PATH)
                columns = {r[1] for r in conn.execute("PRAGMA table_info(workers)")}
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                self.assertIn("daily_rate", columns)
                self.assertIn("worker_attendance", tables)
                self.assertEqual(conn.execute("SELECT name, daily_rate FROM workers").fetchall(), [("Ramesh", None)])
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0], 1)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM worker_attendance").fetchone()[0], 0)
                conn.close()
            finally:
                config.DB_PATH = old_path


if __name__ == "__main__":
    unittest.main()
