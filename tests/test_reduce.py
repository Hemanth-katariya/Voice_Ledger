"""Taking things back off:
- "2 mason kam karo" lowers today's mason count (the seed has 2 mason + 4 helper today).
- "Ramesh ne 500 wapas kiye" is cash in that also lowers Ramesh's advance total."""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app.parser import parse

WORKERS = [{"name": "Ramesh", "aliases": []}, {"name": "Suresh", "aliases": []}]


class ReduceAttendanceParseTest(unittest.TestCase):
    def test_reduce_sentences(self):
        for s, trade, n in [("2 mason kam karo", "mason", 2), ("aaj ki hazri se 2 helper ghatao", "helper", 2),
                            ("2 मिस्त्री कम करो", "mason", 2), ("reduce 2 masons", "mason", 2),
                            ("2 మేస్త్రీలు తగ్గించండి", "mason", 2), ("ek helper kam kar do", "helper", 1)]:
            with self.subTest(s=s):
                r = parse(s, None, WORKERS)
                self.assertEqual(r["kind"], "entries", r)
                e = r["entries"][0]
                self.assertEqual((e["type"], e.get("reduce")), ("attendance", True))
                self.assertEqual(e["attendance"], [{"trade": trade, "count": n}])
                self.assertTrue(r.get("final"))       # no AI: it would read "2 mason" as 2 came

    def test_not_a_reduce(self):
        r = parse("kam se kam 5 mason aaye", "hi")       # "at least 5": they came
        self.assertFalse(r["entries"][0].get("reduce"))
        self.assertEqual(r["entries"][0]["attendance"], [{"trade": "mason", "count": 5}])
        self.assertFalse(parse("aaj 5 mason aaye", "hi")["entries"][0].get("reduce"))
        self.assertEqual(parse("2 mason kam mat karo", "hi")["kind"], "unclear")
        self.assertEqual(parse("2 mason chale gaye", "hi").get("reason"), "left")


class ReturnedAdvanceParseTest(unittest.TestCase):
    def test_worker_gives_back(self):
        for s in ["Ramesh ne 500 wapas kiye", "रमेश ने 500 वापस किए", "Ramesh ne 500 advance wapas diya"]:
            with self.subTest(s=s):
                r = parse(s, None, WORKERS)
                e = r["entries"][0]
                self.assertEqual((e["type"], e["amount"], e["person"]), ("cash_in", 500, "Ramesh"))
                self.assertTrue(r.get("final"))

    def test_not_a_worker(self):
        self.assertIsNone(parse("Balaji se 500 wapas mile", None, WORKERS)["entries"][0]["person"])
        self.assertIsNone(parse("sir se 20000 cash mila", None, WORKERS)["entries"][0]["person"])


class ReduceAndReturnApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.SARVAM_API_KEY = config.GEMINI_API_KEY = ""
        from app.main import app
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY = self.saved
        self.tmp.cleanup()

    def masons_today(self):
        trades = self.client.get("/api/today").json()["attendance"]["by_trade"]
        return next((t["count"] for t in trades if t["trade"] == "mason"), 0)

    def save_parsed(self, text):
        parsed = self.client.post("/api/parse", json={"text": text, "language": "hi-IN"}).json()
        return self.client.post("/api/entries", json={**parsed["entries"][0], "spoken_text": text,
                                                      "confirm": True})

    def test_reduce_takes_off_newest_rows_first(self):
        self.client.post("/api/entries", json={"type": "attendance", "confirm": True,
                                               "attendance": [{"trade": "mason", "count": 3}]})
        self.assertEqual(self.masons_today(), 5)              # seed 2 + 3
        r = self.save_parsed("4 mason kam karo")
        self.assertEqual(r.status_code, 201, r.text)
        self.assertTrue(r.json()["reduced"])
        self.assertEqual(r.json()["attendance"], [{"trade": "mason", "count": 1, "removed": 4}])
        self.assertEqual(self.masons_today(), 1)
        rows = self.client.get("/api/entries", params={"type": "attendance"}).json()
        masons = [x for x in rows if x["trade"] == "mason"]
        self.assertEqual([x["count"] for x in masons], [1])  # the 3-row is gone, the seed row is 1
        self.assertEqual(masons[0]["edits"], 1)               # kept in the history

    def test_cannot_take_off_more_than_marked(self):
        r = self.save_parsed("5 mason kam karo")
        self.assertEqual(r.status_code, 422)
        self.assertIn("only 2 mason", r.json()["detail"])
        self.assertEqual(self.masons_today(), 2)              # nothing changed
        r = self.save_parsed("2 carpenter kam karo")
        self.assertEqual(r.status_code, 422)
        self.assertIn("no carpenter", r.json()["detail"])

    def test_returned_advance_lowers_advance_and_raises_cash(self):
        def ramesh():
            return next(w for w in self.client.get("/api/workers").json() if w["name"] == "Ramesh")
        self.client.post("/api/entries", json={"type": "advance", "amount": 1000, "person": "Ramesh",
                                               "confirm": True})
        before, cash_before = ramesh(), self.client.get("/api/today").json()["cash_in_hand"]
        r = self.save_parsed("Ramesh ne 500 wapas kiye")
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual((r.json()["type"], r.json()["person"]), ("cash_in", "Ramesh"))
        after = ramesh()
        self.assertEqual(after["total_advance"], before["total_advance"] - 500)
        self.assertEqual(after["advance_returned"], 500)
        self.assertEqual(self.client.get("/api/today").json()["cash_in_hand"], cash_before + 500)
        answer = self.client.post("/api/ask", json={"text": "Ramesh ko total kitna advance diya"}).json()
        self.assertEqual(answer["data"]["total"], after["total_advance"])

    def test_cash_in_does_not_create_workers(self):
        r = self.client.post("/api/entries", json={"type": "cash_in", "amount": 20000, "person": "Sir",
                                                   "confirm": True})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertIsNone(r.json()["person"])
        self.assertNotIn("Sir", [w["name"] for w in self.client.get("/api/workers").json()])


if __name__ == "__main__":
    unittest.main()
