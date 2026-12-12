"""More questions by voice: week, a date, an item or kind of spending, one worker's account,
the biggest spending, and what is owed. Against the seed data (see test_answers.py).

Seed, today:     advance Ramesh 500, sand 2500 (1 trolley, Sri Sai), chai 120, advance Suresh 1500.
Seed, yesterday: cash in 20000, cement 4000 (udhaar), advance Lakshmi 300, tractor hire 800.
"""

import datetime
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db
from app.parser import parse

WORKERS = [{"id": 1, "name": "Ramesh", "aliases": "[]"}, {"id": 2, "name": "Suresh", "aliases": "[]"}]
VENDORS = [{"id": 1, "name": "Balaji Traders", "aliases": '["Balaji"]'}]


def question(text, **kw):
    result = parse(text, workers=WORKERS, vendors=VENDORS, **kw)
    assert result["kind"] == "question", f"{text!r} -> {result}"
    return result["question"]


class ParseQuestionTest(unittest.TestCase):
    def test_periods(self):
        self.assertEqual(question("is hafte kitna kharcha hua")["day"], "week")
        self.assertEqual(question("how much did we spend this week")["day"], "week")
        self.assertEqual(question("ఈ వారం ఎంత ఖర్చు అయింది")["day"], "week")
        self.assertEqual(question("kal kitna")["day"], "yesterday")
        self.assertEqual(question("kal kitna")["topic"], "spend_today")
        q = question("12 tarikh ko kitna")
        self.assertEqual((q["topic"], q["day"], q["date_day"]), ("spend_today", "date", 12))
        self.assertEqual(question("15 तारीख को कितना खर्चा हुआ")["date_day"], 15)

    def test_by_item_or_kind(self):
        self.assertEqual(question("cement pe kitna kharcha hua")["item"], "cement")
        self.assertEqual(question("सीमेंट पर कितना खर्चा हुआ")["item"], "cement")
        self.assertEqual(question("material kitna aaya")["type"], "material")
        self.assertEqual(question("how much did we spend on cement")["topic"], "spend_item")
        self.assertEqual(question("tractor ka kitna kharcha hua")["category"], "transport")
        self.assertEqual(question("aaj cement kitna aaya")["day"], "today")

    def test_one_workers_account(self):
        for text in ("Ramesh ka hisaab", "Ramesh ka hisaab dikhao", "रमेश का हिसाब", "Ramesh ko kitna dena hai"):
            with self.subTest(text=text):
                q = question(text)
                self.assertEqual((q["topic"], q["name"]), ("worker_account", "Ramesh"))

    def test_biggest_spending(self):
        for text in ("sabse zyada kharcha kis pe hua", "what did we spend the most on", "सबसे ज्यादा खर्चा किस पर हुआ"):
            with self.subTest(text=text):
                self.assertEqual(question(text)["topic"], "top_spend")

    def test_old_questions_are_unchanged(self):
        self.assertEqual(question("aaj kitna kharcha hua"), {"topic": "spend_today", "name": None})
        self.assertEqual(question("Balaji ka kitna baaki hai"), {"topic": "vendor_due", "name": "Balaji Traders"})
        self.assertEqual(question("kitna udhaar baaki hai"), {"topic": "vendor_due", "name": None})
        self.assertEqual(question("aaj kitne mistri aaye hain")["topic"], "attendance_today")
        self.assertEqual(question("Ramesh ko kitna advance diya")["topic"], "worker_advance")
        self.assertEqual(parse("hisaab dikhao")["kind"], "command")      # no name: open the ledger


class AnswerMoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.SARVAM_API_KEY = config.GEMINI_API_KEY = ""
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.SARVAM_API_KEY, config.GEMINI_API_KEY = self.saved
        self.tmp.cleanup()

    def ask(self, text, language="hi-IN"):
        parsed = self.client.post("/api/parse", json={"text": text, "language": language}).json()
        self.assertEqual(parsed["kind"], "question", parsed)
        r = self.client.post("/api/ask", json={"text": text, "language": parsed["language"],
                                               "question": parsed["question"]})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    # ---- periods

    def test_week_total_in_three_languages(self):
        # today 4,620 + yesterday 5,100
        self.assertEqual(self.ask("is hafte kitna kharcha hua")["answer_text"],
                         "Is hafte kul 9,720 rupaye kharch hue. Material 6,500, advance 2,300, baaki kharcha 920.")
        self.assertEqual(self.ask("how much did we spend this week")["answer_text"],
                         "Spending this week: 9,720 rupees in total. Material 6,500, advances 2,300, other expenses 920.")
        te = self.ask("ఈ వారం ఎంత ఖర్చు అయింది")["answer_text"]
        self.assertIn("ఈ వారం మొత్తం 9,720", te)

    def test_yesterday_without_a_topic_word(self):
        a = self.ask("kal kitna")
        self.assertEqual(a["topic"], "spend_today")
        self.assertIn("5,100", a["answer_text"])

    def test_a_date(self):
        yesterday = datetime.date.fromisoformat(db.today_str()) - datetime.timedelta(days=1)
        a = self.ask(f"{yesterday.day} tarikh ko kitna")
        self.assertIn("5,100", a["answer_text"])
        self.assertEqual(a["data"]["date"], yesterday.isoformat())
        e = self.ask(f"how much did we spend on {yesterday.day} date")
        self.assertIn("5,100", e["answer_text"])
        self.assertIn(" on ", e["answer_text"])

    def test_a_date_with_nothing_spent(self):
        today = datetime.date.fromisoformat(db.today_str())
        empty = (today - datetime.timedelta(days=3)).day
        self.assertIn("koi kharcha nahi", self.ask(f"{empty} tarikh ko kitna")["answer_text"])

    def test_impossible_date(self):
        r = self.client.post("/api/ask", json={"language": "en", "question": {"topic": "spend_today", "day": "date", "date_day": 45}})
        self.assertIn("could not work out", r.json()["answer_text"])

    # ---- by item or kind

    def test_item(self):
        self.assertEqual(self.ask("cement pe kitna kharcha hua")["answer_text"],
                         "cement pe ab tak kul 4,000 rupaye kharch hue, 1 baar.")
        self.assertEqual(self.ask("how much did we spend on cement")["answer_text"],
                         "cement: 4,000 rupees spent so far, 1 times.")
        self.assertIn("4,000 రూపాయలు", self.ask("సిమెంట్ పై ఎంత ఖర్చు అయింది")["answer_text"])

    def test_item_today_only(self):
        self.assertIn("koi kharcha nahi", self.ask("aaj cement kitna aaya")["answer_text"])
        self.assertIn("2,500", self.ask("aaj ret kitna aaya")["answer_text"])

    def test_kind_and_category(self):
        self.assertEqual(self.ask("material kitna aaya")["answer_text"],
                         "material pe ab tak kul 6,500 rupaye kharch hue, 2 baar.")
        self.assertIn("800", self.ask("tractor ka kitna kharcha hua")["answer_text"])

    # ---- one worker

    def test_worker_account(self):
        # the demo data gives Ramesh a daily rate of 800 and two days worked
        self.assertEqual(self.ask("Ramesh ka hisaab")["answer_text"],
                         "Ramesh: 2 din x 800 = 1,600 rupaye. Advance 500, mazdoori 0. Abhi dena baaki: 1,100 rupaye.")
        self.assertEqual(self.ask("Ramesh account", "en-IN")["answer_text"],
                         "Ramesh: 2 days x 800 = 1,600 rupees. Advance 500, wages 0. Still to pay: 1,100 rupees.")
        self.assertIn("అడ్వాన్స్ 500", self.ask("రమేష్ ఖాతా")["answer_text"])

    def test_account_with_wages(self):
        self.client.post("/api/entries", json={"type": "wage", "amount": 700, "person": "Ramesh"})
        self.assertIn("mazdoori 700", self.ask("Ramesh ka hisaab")["answer_text"])

    # ---- biggest, and what is owed

    def test_biggest_spending(self):
        self.assertEqual(self.ask("sabse zyada kharcha kis pe hua")["answer_text"],
                         "Is hafte sabse zyada kharcha cement pe hua: 4,000 rupaye.")
        a = self.ask("what did we spend the most on", "en-IN")
        self.assertEqual(a["answer_text"], "The biggest spending this week was cement: 4,000 rupees.")
        self.assertEqual(a["data"]["what"], "cement")

    def test_biggest_today(self):
        a = self.ask("aaj sabse zyada kharcha kis pe hua", "en-IN")
        self.assertEqual(a["data"]["what"], "sand")

    def test_total_owed_to_all_shops(self):
        self.assertEqual(self.ask("kitna udhaar baaki hai")["answer_text"],
                         "Sab dukaanon ka kul 4,000 rupaye udhaar baaki hai: Balaji Traders 4,000.")

    def test_old_ask_body_without_new_fields_still_works(self):
        r = self.client.post("/api/ask", json={"question": {"topic": "spend_today", "name": None}, "language": "hi"})
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
