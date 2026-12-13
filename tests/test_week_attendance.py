"""Attendance over a week: 15 labour yesterday and 5 today is 20 worker-days, not today's 5.
The seed also has 2 mason + 4 helper today."""

import datetime
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app.parser import parse


class WeekAttendanceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.SARVAM_API_KEY = config.GEMINI_API_KEY = ""
        from app.main import app
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()
        self.today = self.client.get("/api/status").json()["today"]
        self.yesterday = (datetime.date.fromisoformat(self.today) - datetime.timedelta(days=1)).isoformat()
        for date, count in ((self.yesterday, 15), (self.today, 5)):
            r = self.client.post("/api/entries", json={
                "type": "attendance", "date": date, "attendance": [{"trade": "labour", "count": count}]})
            self.assertEqual(r.status_code, 201, r.text)

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY = self.saved
        self.tmp.cleanup()

    def ask(self, text, language="hi-IN"):
        parsed = self.client.post("/api/parse", json={"text": text, "language": language}).json()
        self.assertEqual(parsed["kind"], "question", (text, parsed))
        r = self.client.post("/api/ask", json={"text": text, "language": parsed["language"],
                                               "question": parsed["question"]})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_week_counts_every_day(self):
        for text, lang in [("how many labours attended this week", "en-IN"),
                           ("is hafte kitne log aaye", "hi-IN"), ("is hafte ki hazri", "hi-IN"),
                           ("ఈ వారం ఎంత మంది వచ్చారు", "te-IN")]:
            with self.subTest(text=text):
                a = self.ask(text, lang)
                self.assertEqual(a["topic"], "attendance_today")
                self.assertEqual(a["data"]["total"], 26)          # 15 yesterday + 5 + 6 seed today
                self.assertEqual([d["count"] for d in a["data"]["by_day"]], [15, 11])

    def test_week_answer_reads_each_day(self):
        y, t = datetime.date.fromisoformat(self.yesterday), datetime.date.fromisoformat(self.today)
        mon = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        a = self.ask("is hafte kitne log aaye")
        self.assertIn(f"kul 26 haaziri lagi: {y.day} {mon[y.month - 1]} ko 15, {t.day} {mon[t.month - 1]} ko 11",
                      a["answer_text"])

    def test_today_and_yesterday_are_single_days(self):
        self.assertEqual(self.ask("aaj kitne log aaye")["data"]["total"], 11)
        self.assertEqual(self.ask("kal kitne log aaye")["data"]["total"], 15)
        self.assertEqual(self.ask("kal ki hazri")["data"]["total"], 15)


class ShortQuestionsTest(unittest.TestCase):
    def test_hazri_and_hisaab_for_a_day_are_questions(self):
        for s, topic, day in [("kal ki hazri", "attendance_today", "yesterday"),
                              ("is hafte ki hazri", "attendance_today", "week"),
                              ("kal ka hisaab", "spend_today", "yesterday"),
                              ("aaj ka hisaab", "spend_today", None)]:
            with self.subTest(s=s):
                q = parse(s, "hi")
                self.assertEqual(q["kind"], "question", q)
                self.assertEqual((q["question"]["topic"], q["question"].get("day")), (topic, day))

    def test_entries_are_still_entries(self):
        self.assertEqual(parse("aaj 5 mason aaye", "hi")["kind"], "entries")
        self.assertEqual(parse("5 labours attended today", "en")["kind"], "entries")


if __name__ == "__main__":
    unittest.main()
