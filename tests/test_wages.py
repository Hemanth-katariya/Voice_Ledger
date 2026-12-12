"""Wages, shop payments, and asking "Advance ya mazdoori?" when the purpose is not said.

Money handed to a worker can be an advance or wages, and money handed to a shop
pays off udhaar. The parser must not file all of these as advances.
"""

import json
import os
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import ai, config, db
from app.entries import EntryError, clean_entry
from app.parser import parse
from tests.test_ai import AiTestBase, FakeHttp, entry, sarvam_reply

WORKERS = [{"id": 1, "name": "Ramesh", "aliases": "[]"}, {"id": 2, "name": "Suresh", "aliases": "[]"}]
VENDORS = [{"id": 1, "name": "Balaji Traders", "aliases": '["Balaji"]'}]


def first(text, **kw):
    result = parse(text, workers=WORKERS, vendors=VENDORS, **kw)
    assert result["kind"] == "entries", result
    return result["entries"][0]


class ParserTest(unittest.TestCase):
    def test_purpose_not_said_asks(self):
        for text in ("Ramesh ko 500 diya", "I paid 500 to Ramesh", "Ramesh ne 300 liye",
                     "dhai hazaar Ramesh ko UPI se"):
            with self.subTest(text=text):
                e = first(text)
                self.assertEqual((e["type"], e["person"]), ("advance", "Ramesh"))
                self.assertIn("type", e["missing"])

    def test_advance_said_does_not_ask(self):
        for text in ("Ramesh ko 500 advance diya", "Ramesh ko advance 500 de diya", "रमेश को 500 एडवांस दिया"):
            with self.subTest(text=text):
                e = first(text)
                self.assertEqual((e["type"], e["amount"], e["missing"]), ("advance", 500, []))

    def test_wages(self):
        cases = [
            ("Ramesh ko 500 mazdoori di", 500, "Ramesh", "cash"),
            ("रमेश को 500 मजदूरी दी", 500, "Ramesh", "cash"),       # not "500 labourers"
            ("Ramesh ka hafta 3000 diya", 3000, "Ramesh", "cash"),
            ("Suresh ki salary 8000 UPI se", 8000, "Suresh", "upi"),
            ("paid wages 700 to Suresh", 700, "Suresh", "cash"),
            ("రమేష్‌కు 500 కూలి", 500, "Ramesh", "cash"),
            ("Ramesh ka hisaab clear 2000", 2000, "Ramesh", "cash"),
        ]
        for text, amount, person, payment in cases:
            with self.subTest(text=text):
                e = first(text)
                self.assertEqual((e["type"], e["amount"], e["person"], e["payment"], e["missing"]),
                                 ("wage", amount, person, payment, []))

    def test_wage_person_missing(self):
        e = first("aaj 600 mazdoori di")
        self.assertEqual((e["type"], e["missing"]), ("wage", ["person"]))

    def test_shop_payments(self):
        cases = [
            ("Balaji Traders ko 5000 de diye", 5000, "Balaji Traders", "cash"),
            ("Balaji ko 5000 diye", 5000, "Balaji Traders", "cash"),
            ("Balaji ka udhaar chukaya 5000", 5000, "Balaji Traders", "cash"),
            ("Balaji ka 4000 udhaar chuka diya PhonePe se", 4000, "Balaji Traders", "upi"),
            ("Gupta Hardware ko 2000 diye", 2000, "Gupta Hardware", "cash"),   # new shop, by its name
        ]
        for text, amount, vendor, payment in cases:
            with self.subTest(text=text):
                e = first(text)
                self.assertEqual((e["type"], e["amount"], e["vendor"], e["person"], e["payment"], e["missing"]),
                                 ("shop_payment", amount, vendor, None, payment, []))

    def test_shop_payment_without_saved_shops(self):
        # The shop word in the name is enough, even before the shop is saved.
        e = parse("Balaji Traders ko 5000 de diye")["entries"][0]
        self.assertEqual((e["type"], e["vendor"]), ("shop_payment", "Balaji Traders"))

    def test_buying_from_a_shop_is_still_material(self):
        e = first("Balaji ko cement ke 3000 diye")
        self.assertEqual((e["type"], e["vendor"], e["item"]), ("material", "Balaji Traders", "cement"))

    def test_money_sent_to_site_is_cash_in(self):
        e = first("sir ne 20000 bheje")
        self.assertEqual((e["type"], e["amount"], e["note"]), ("cash_in", 20000, "From Sir"))

    def test_wage_question(self):
        q = parse("Ramesh ko kitni mazdoori di", workers=WORKERS)["question"]
        self.assertEqual(q, {"topic": "worker_advance", "name": "Ramesh"})
        # "hafte" (this week) with kharcha is still a spending question
        self.assertEqual(parse("is hafte kitna kharcha hua")["question"]["topic"], "spend_today")


class CleanEntryTest(unittest.TestCase):
    def test_wage_needs_person(self):
        with self.assertRaises(EntryError):
            clean_entry({"type": "wage", "amount": 500})

    def test_shop_payment_needs_shop(self):
        with self.assertRaises(EntryError):
            clean_entry({"type": "shop_payment", "amount": 500})

    def test_no_udhaar_for_wages_or_shop_payments(self):
        with self.assertRaises(EntryError):
            clean_entry({"type": "wage", "amount": 500, "person": "Ramesh", "payment": "credit"})
        with self.assertRaises(EntryError):
            clean_entry({"type": "shop_payment", "amount": 500, "vendor": "Balaji", "payment": "credit"})

    def test_fields_that_do_not_belong_are_dropped(self):
        e = clean_entry({"type": "shop_payment", "amount": 500, "vendor": "Balaji", "person": "Ramesh",
                         "item": "cement", "quantity": 2})
        self.assertEqual((e["person"], e["vendor"], e["item"], e["quantity"]), (None, "Balaji", None, None))
        e = clean_entry({"type": "wage", "amount": 500, "person": "Ramesh", "vendor": "Balaji"})
        self.assertEqual((e["person"], e["vendor"]), ("Ramesh", None))


class ApiTest(unittest.TestCase):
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
        r = self.client.post("/api/entries", json={**entry, "confirm": True})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def by_name(self, url):
        return {r["name"]: r for r in self.client.get(url).json()}

    def test_shop_payment_lowers_udhaar_not_spending(self):
        before = self.client.get("/api/today").json()
        self.post(type="shop_payment", amount=1500, vendor="Balaji")
        after = self.client.get("/api/today").json()
        self.assertEqual(after["spent_today"], before["spent_today"])           # not new spending
        self.assertEqual(after["cash_in_hand"], before["cash_in_hand"] - 1500)  # but cash went out
        v = self.by_name("/api/vendors")["Balaji Traders"]
        self.assertEqual((v["owed"], v["paid"], v["total_bought"]), (2500, 1500, 4000))
        a = self.client.post("/api/ask", json={"text": "Balaji ka kitna baaki hai", "language": "hi"}).json()
        self.assertIn("2,500", a["answer_text"])

    def test_paying_more_than_owed(self):
        self.post(type="shop_payment", amount=5000, vendor="Balaji Traders")
        v = self.by_name("/api/vendors")["Balaji Traders"]
        self.assertEqual(v["owed"], -1000)
        a = self.client.post("/api/ask", json={"text": "Balaji ka kitna baaki hai", "language": "hi"}).json()
        self.assertEqual(a["answer_text"], "Balaji Traders ka koi udhaar baaki nahi hai.")
        summary = self.client.get("/api/summary").json()["text"]
        self.assertNotIn("Udhaar owed", summary)

    def test_wages_count_as_spending_not_advance(self):
        before = self.client.get("/api/today").json()
        self.post(type="wage", amount=3000, person="Ramesh", payment="upi")
        after = self.client.get("/api/today").json()
        self.assertEqual(after["spent_today"], before["spent_today"] + 3000)
        self.assertEqual(after["by_category"]["wage"], 3000)
        self.assertEqual(after["cash_in_hand"], before["cash_in_hand"])        # UPI, not cash
        w = self.by_name("/api/workers")["Ramesh"]
        self.assertEqual((w["total_advance"], w["total_wages"]), (500, 3000))
        a = self.client.post("/api/ask", json={"text": "Ramesh ko kitna advance diya", "language": "hi"}).json()
        self.assertIn("Mazdoori 3,000", a["answer_text"])
        a = self.client.post("/api/ask", json={"text": "aaj kitna kharcha hua", "language": "hi"}).json()
        self.assertIn("mazdoori 3,000", a["answer_text"])
        a = self.client.post("/api/ask", json={"text": "how much did we spend today", "language": "en"}).json()
        self.assertIn("wages 3,000", a["answer_text"])

    def test_ledger_filter_and_summary(self):
        self.post(type="wage", amount=700, person="Suresh")
        self.post(type="shop_payment", amount=1000, vendor="Balaji Traders")
        rows = self.client.get("/api/entries?type=wage").json()
        self.assertEqual([(r["type"], r["person"]) for r in rows], [("wage", "Suresh")])
        rows = self.client.get("/api/entries?type=shop_payment").json()
        self.assertEqual([(r["type"], r["vendor"]) for r in rows], [("shop_payment", "Balaji Traders")])
        text = self.client.get("/api/summary?lang=en").json()["text"]
        self.assertIn("Wages – Suresh ₹700", text)
        self.assertIn("Paid to shop – Balaji Traders ₹1,000", text)

    def test_parse_endpoint_uses_saved_shops(self):
        r = self.client.post("/api/parse", json={"text": "Balaji ko 5000 diye", "language": "hi"}).json()
        self.assertEqual((r["entries"][0]["type"], r["entries"][0]["vendor"]), ("shop_payment", "Balaji Traders"))

    def test_edit_advance_into_wages(self):
        row = self.post(type="advance", amount=400, person="Ramesh")
        r = self.client.put(f"/api/entries/{row['id']}", json={
            "type": "wage", "amount": 400, "person": "Ramesh", "date": row["date"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["type"], "wage")


class MigrationTest(unittest.TestCase):
    """A database made before this change only allowed four types. It must upgrade in place."""

    OLD_ENTRIES = """
    CREATE TABLE entries (
        id INTEGER PRIMARY KEY, site TEXT NOT NULL, date TEXT NOT NULL, created_at TEXT NOT NULL,
        type TEXT NOT NULL CHECK (type IN ('advance', 'material', 'expense', 'cash_in')),
        amount INTEGER NOT NULL, person_id INTEGER REFERENCES workers(id),
        vendor_id INTEGER REFERENCES vendors(id), item TEXT, quantity REAL, unit TEXT, category TEXT,
        payment TEXT NOT NULL DEFAULT 'cash' CHECK (payment IN ('cash', 'upi', 'credit')),
        note TEXT, spoken_text TEXT NOT NULL DEFAULT '', language TEXT
    );
    CREATE INDEX idx_entries_date ON entries(date);
    CREATE TABLE workers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, trade TEXT, aliases TEXT NOT NULL DEFAULT '[]');
    CREATE TABLE vendors (id INTEGER PRIMARY KEY, name TEXT NOT NULL, aliases TEXT NOT NULL DEFAULT '[]');
    INSERT INTO workers (name) VALUES ('Ramesh');
    INSERT INTO entries (site, date, created_at, type, amount, person_id, spoken_text)
        VALUES ('Old Site', '2026-12-01', '2026-12-01T10:00:00+05:30', 'advance', 500, 1, 'Ramesh ko 500 advance');
    """

    def test_old_database_upgrades_and_keeps_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_path = config.DB_PATH
            config.DB_PATH = os.path.join(tmp, "ledger.db")
            try:
                conn = sqlite3.connect(config.DB_PATH)
                conn.executescript(self.OLD_ENTRIES)
                conn.commit()
                conn.close()

                db.init_db()
                db.init_db()          # running again is harmless
                with db.get_conn() as conn:
                    rows = [dict(r) for r in conn.execute("SELECT type, amount, spoken_text FROM entries")]
                    self.assertEqual(rows, [{"type": "advance", "amount": 500,
                                             "spoken_text": "Ramesh ko 500 advance"}])
                    conn.execute(
                        "INSERT INTO entries (site, date, created_at, type, amount, person_id) "
                        "VALUES ('s', '2026-12-02', '2026-12-02T10:00:00', 'wage', 300, 1)")
                    index = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'idx_entries_date'").fetchone()
                    self.assertIsNotNone(index)
            finally:
                config.DB_PATH = old_path


class AiTest(AiTestBase):
    def run_sarvam(self, text, obj):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply(obj)))
        return ai.smart_parse(text, "hi-IN", WORKERS, VENDORS)

    def test_ai_advance_without_purpose_asks(self):
        e = self.run_sarvam("Ramesh ko 500 diya", {"kind": "entries", "entries": [
            entry(type="advance", amount=500, person="Ramesh")]})["entries"][0]
        self.assertEqual((e["type"], e["missing"]), ("advance", ["type"]))

    def test_ai_shop_called_a_worker_becomes_shop_payment(self):
        e = self.run_sarvam("Balaji ko 5000 diye", {"kind": "entries", "entries": [
            entry(type="advance", amount=5000, person="Balaji")]})["entries"][0]
        self.assertEqual((e["type"], e["vendor"], e["person"], e["missing"]),
                         ("shop_payment", "Balaji Traders", None, []))

    def test_ai_wage_and_udhaar_payment(self):
        result = self.run_sarvam("Ramesh ko 500 mazdoori aur Balaji ka udhaar 2000 chukaya", {
            "kind": "entries", "entries": [
                entry(type="wage", amount=500, person="Ramesh"),
                entry(type="shop_payment", amount=2000, vendor="Balaji", payment="credit")]})
        wage, paid = result["entries"]
        self.assertEqual((wage["type"], wage["person"], wage["missing"]), ("wage", "Ramesh", []))
        self.assertEqual((paid["type"], paid["vendor"], paid["payment"]), ("shop_payment", "Balaji Traders", "cash"))


if __name__ == "__main__":
    unittest.main()
