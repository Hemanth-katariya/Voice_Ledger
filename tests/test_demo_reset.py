"""POST /api/demo/reset: one tap back to the demo ledger. Off unless DEMO_RESET=on."""

import os
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db


class DemoResetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.DEMO_RESET)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.DEMO_RESET = True
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.DEMO_RESET = self.saved
        self.tmp.cleanup()

    def snapshot(self):
        today = self.client.get("/api/today").json()
        return (today["spent_today"], today["cash_in_hand"], today["attendance"]["total"],
                len(today["entries"]),
                sorted(w["name"] for w in self.client.get("/api/workers").json()),
                sorted(v["name"] for v in self.client.get("/api/vendors").json()))

    def junk(self):
        for e in ({"type": "expense", "amount": 999, "item": "junk"},
                  {"type": "advance", "amount": 4000, "person": "Mentor Ji"},
                  {"type": "material", "amount": 700, "vendor": "Junk Traders", "item": "cement"},
                  {"type": "attendance", "attendance": [{"trade": "mason", "count": 9}]}):
            self.assertEqual(self.client.post("/api/entries", json={**e, "confirm": True}).status_code, 201)

    def test_reset_restores_the_seed_totals(self):
        before = self.snapshot()
        self.junk()
        self.assertNotEqual(self.snapshot(), before)
        r = self.client.post("/api/demo/reset", json={"confirm": True})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.snapshot(), before)

    def test_reset_keeps_the_site_name(self):
        self.client.put("/api/settings", json={"site_name": "Judge Site"})
        self.client.post("/api/demo/reset", json={"confirm": True})
        self.assertEqual(self.client.get("/api/settings").json()["site_name"], "Judge Site")

    def test_reset_needs_confirm(self):
        self.junk()
        before = self.snapshot()
        self.assertEqual(self.client.post("/api/demo/reset", json={}).status_code, 400)
        self.assertEqual(self.client.post("/api/demo/reset", json={"confirm": False}).status_code, 400)
        self.assertEqual(self.snapshot(), before)

    def test_reset_is_off_by_default(self):
        config.DEMO_RESET = False
        self.junk()
        before = self.snapshot()
        r = self.client.post("/api/demo/reset", json={"confirm": True})
        self.assertEqual(r.status_code, 403)
        self.assertIn("DEMO_RESET", r.json()["detail"])
        self.assertEqual(self.snapshot(), before)

    def test_status_says_whether_reset_is_on(self):
        self.assertTrue(self.client.get("/api/status").json()["demo_reset"])
        config.DEMO_RESET = False
        self.assertFalse(self.client.get("/api/status").json()["demo_reset"])

    def test_reset_twice_is_fine(self):
        before = self.snapshot()
        for _ in range(2):
            self.assertEqual(self.client.post("/api/demo/reset", json={"confirm": True}).status_code, 200)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
