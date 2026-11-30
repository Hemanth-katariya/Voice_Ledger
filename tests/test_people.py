"""People, vendors, daily summary and settings APIs, against the seed data."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config


class PeopleSummarySettingsTest(unittest.TestCase):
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

    def by_name(self, rows):
        return {r["name"]: r for r in rows}

    # ------------------------------------------------------------ workers and vendors

    def test_workers(self):
        w = self.by_name(self.client.get("/api/workers").json())
        self.assertEqual(set(w), {"Ramesh", "Suresh", "Lakshmi"})
        self.assertEqual((w["Ramesh"]["total_advance"], w["Ramesh"]["advance_today"]), (500, 500))
        self.assertEqual((w["Lakshmi"]["total_advance"], w["Lakshmi"]["advance_today"]), (300, 0))
        # Seed attendance today: mason 2, helper 4 -> one day for each trade.
        self.assertEqual(w["Ramesh"]["days_present"], 1)
        self.assertEqual(w["Suresh"]["days_present"], 1)

    def test_worker_totals_follow_new_entries(self):
        self.client.post("/api/entries", json={"type": "advance", "amount": 700, "person": "Ramesh"})
        self.client.post("/api/entries", json={"type": "advance", "amount": 200, "person": "Mahesh"})
        w = self.by_name(self.client.get("/api/workers").json())
        self.assertEqual((w["Ramesh"]["total_advance"], w["Ramesh"]["advances"]), (1200, 2))
        self.assertEqual((w["Mahesh"]["total_advance"], w["Mahesh"]["trade"], w["Mahesh"]["days_present"]),
                         (200, None, 0))

    def test_vendors(self):
        v = self.by_name(self.client.get("/api/vendors").json())
        self.assertEqual((v["Balaji Traders"]["total_bought"], v["Balaji Traders"]["owed"]), (4000, 4000))
        self.assertEqual((v["Sri Sai Sand Supply"]["total_bought"], v["Sri Sai Sand Supply"]["owed"]), (2500, 0))
        self.client.post("/api/entries", json={"type": "material", "amount": 1500, "vendor": "Sri Sai",
                                               "item": "sand", "payment": "credit"})
        v = self.by_name(self.client.get("/api/vendors").json())
        self.assertEqual((v["Sri Sai Sand Supply"]["total_bought"], v["Sri Sai Sand Supply"]["owed"]), (4000, 1500))

    # ------------------------------------------------------------ daily summary

    def test_summary_english(self):
        body = self.client.get("/api/summary", params={"lang": "en"}).json()
        text = body["text"]
        self.assertTrue(text.startswith("*Demo Site* – "), text)
        for part in ("*Spent: ₹4,620*", "Material ₹2,500 · Advance ₹2,000 · Other ₹120",
                     "Cash in hand: ₹15,780", "Workers present: 6 (4 helper, 2 mason)",
                     "Udhaar owed to shops: ₹4,000 (Balaji Traders ₹4,000)", "*Entries (4)*",
                     "• Advance – Ramesh ₹500", "• Sand 1 trolley – Sri Sai Sand Supply ₹2,500",
                     "• Advance – Suresh ₹1,500 (UPI)"):
            self.assertIn(part, text)

    def test_summary_languages_and_days(self):
        hi = self.client.get("/api/summary", params={"lang": "hi-IN"}).json()
        self.assertEqual(hi["language"], "hi")
        self.assertIn("*Kharcha: ₹4,620*", hi["text"])
        te = self.client.get("/api/summary", params={"lang": "te"}).json()
        self.assertIn("ఖర్చు: ₹4,620", te["text"])
        today = self.client.get("/api/status").json()["today"]
        import datetime
        yday = (datetime.date.fromisoformat(today) - datetime.timedelta(days=1)).isoformat()
        y = self.client.get("/api/summary", params={"date": yday, "lang": "en"}).json()["text"]
        self.assertIn("Cash received: ₹20,000", y)
        self.assertIn("• Cement 10 bag – Balaji Traders ₹4,000 (udhaar)", y)
        self.assertIn("• Cash received (From owner) +₹20,000", y)
        empty = self.client.get("/api/summary", params={"date": "2001-01-01"}).json()["text"]
        self.assertIn("No entries.", empty)
        self.assertEqual(self.client.get("/api/summary", params={"date": "bad"}).status_code, 400)

    # ------------------------------------------------------------ settings

    def test_site_name_setting(self):
        self.assertEqual(self.client.get("/api/settings").json(),
                         {"site_name": "Demo Site", "site_name_default": "Demo Site"})
        r = self.client.put("/api/settings", json={"site_name": "  Kondapur   Tower B "})
        self.assertEqual(r.json()["site_name"], "Kondapur Tower B")
        self.assertEqual(self.client.get("/api/status").json()["site_name"], "Kondapur Tower B")
        self.assertEqual(self.client.get("/api/today").json()["site_name"], "Kondapur Tower B")
        saved = self.client.post("/api/entries", json={"type": "expense", "amount": 50, "item": "chai"}).json()
        self.assertEqual(saved["site"], "Kondapur Tower B")
        self.assertTrue(self.client.get("/api/summary").json()["text"].startswith("*Kondapur Tower B*"))

    def test_site_name_validation(self):
        self.assertEqual(self.client.put("/api/settings", json={"site_name": "   "}).status_code, 422)
        self.assertEqual(self.client.put("/api/settings", json={"site_name": "x" * 61}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
