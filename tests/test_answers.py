"""Spoken answers to questions (/api/ask), against the seed data.

Seed, today:     advance Ramesh 500 (cash), sand 2500 from Sri Sai (cash), chai 120 (cash),
                 advance Suresh 1500 (UPI); attendance 2 mason + 4 helper.
Seed, yesterday: cash in 20000, cement 4000 from Balaji (udhaar), advance Lakshmi 300,
                 tractor hire 800.
"""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config
from app.answers import inr


class InrTest(unittest.TestCase):
    def test_indian_grouping(self):
        for n, s in [(0, "0"), (999, "999"), (1000, "1,000"), (4620, "4,620"), (150000, "1,50,000"),
                     (1234567, "12,34,567"), (-24360, "-24,360")]:
            self.assertEqual(inr(n), s)


class AskTest(unittest.TestCase):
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

    def ask(self, text, language="hi-IN"):
        r = self.client.post("/api/ask", json={"text": text, "language": language})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def ask_parsed(self, text, language="hi-IN"):
        """The app's real path: /api/parse first, then /api/ask with the parsed question."""
        parsed = self.client.post("/api/parse", json={"text": text, "language": language}).json()
        self.assertEqual(parsed["kind"], "question", parsed)
        r = self.client.post("/api/ask", json={"text": text, "language": parsed["language"],
                                               "question": parsed["question"]})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    # ------------------------------------------------------------ the five topics

    def test_spend_today_hindi(self):
        a = self.ask_parsed("aaj kitna kharcha hua")
        self.assertEqual(a["answer_text"],
                         "Aaj kul 4,620 rupaye kharch hue. Material 2,500, advance 2,000, baaki kharcha 120.")
        self.assertEqual(a["data"]["total"], 4620)

    def test_spend_matches_home_tile(self):
        tile = self.client.get("/api/today").json()["spent_today"]
        self.assertEqual(self.ask("aaj kitna kharcha hua")["data"]["total"], tile)

    def test_spend_yesterday(self):
        a = self.ask_parsed("कल कितना खर्चा हुआ")
        self.assertTrue(a["answer_text"].startswith("Kal kul 5,100 rupaye"), a["answer_text"])

    def test_spend_english_and_telugu(self):
        a = self.ask_parsed("how much did we spend today", "en-IN")
        self.assertEqual(a["language"], "en")
        self.assertTrue(a["answer_text"].startswith("Spending today: 4,620 rupees in total."), a["answer_text"])
        t = self.ask_parsed("ఈరోజు ఎంత ఖర్చు అయింది", "te-IN")
        self.assertEqual(t["language"], "te")
        self.assertIn("4,620 రూపాయలు", t["answer_text"])

    def test_cash_in_hand(self):
        a = self.ask_parsed("cash kitna bacha hai")
        self.assertEqual(a["answer_text"], "Abhi haath mein 15,780 rupaye cash hai.")
        self.assertEqual(a["data"]["cash_in_hand"], self.client.get("/api/today").json()["cash_in_hand"])

    def test_cash_short(self):
        self.client.post("/api/entries", json={"type": "expense", "amount": 20000, "item": "jcb", "payment": "cash"})
        a = self.ask("cash kitna bacha hai")
        self.assertEqual(a["answer_text"], "Cash 4,220 rupaye kam hai. Jitna cash mila, usse zyada kharch hua.")

    def test_worker_advance(self):
        a = self.ask_parsed("Ramesh ko total kitna advance diya")
        self.assertEqual(a["answer_text"], "Ramesh ko ab tak kul 500 rupaye advance diya, 1 baar. Aaj 500 rupaye.")
        e = self.ask_parsed("how much advance for Suresh", "en-IN")
        self.assertEqual(e["answer_text"], "Suresh has been given 1,500 rupees advance in total, once. Today 1,500.")

    def test_worker_advance_devanagari_name(self):
        a = self.ask_parsed("लक्ष्मी को कितना एडवांस दिया")
        self.assertEqual(a["data"]["name"], "Lakshmi")
        self.assertEqual(a["data"]["total"], 300)

    def test_all_advances_and_unknown_worker(self):
        a = self.ask_parsed("kitna advance diya")
        self.assertEqual(a["answer_text"], "Ab tak kul advance 2,300 rupaye: Suresh 1,500, Ramesh 500, Lakshmi 300.")
        b = self.ask_parsed("Raju ko kitna advance diya")
        self.assertEqual(b["answer_text"], "Raju naam ka koi worker nahi mila.")

    def test_vendor_due(self):
        a = self.ask_parsed("Balaji ka kitna baaki hai")
        self.assertEqual(a["answer_text"], "Balaji Traders ka 4,000 rupaye udhaar baaki hai.")
        b = self.ask_parsed("Sri Sai ka kitna udhaar hai")
        self.assertEqual(b["answer_text"], "Sri Sai Sand Supply ka koi udhaar baaki nahi hai.")
        c = self.ask_parsed("kitna udhaar baaki hai")
        self.assertEqual(c["answer_text"], "Sab dukaanon ka kul 4,000 rupaye udhaar baaki hai: Balaji Traders 4,000.")
        d = self.ask_parsed("how much do we owe Balaji", "en-IN")
        self.assertEqual(d["answer_text"], "You owe Balaji Traders 4,000 rupees.")

    def test_attendance(self):
        a = self.ask_parsed("aaj kitne log aaye")
        self.assertEqual(a["answer_text"], "Aaj 6 log aaye: 4 helper, 2 mason.")
        b = self.ask_parsed("kal kitne log aaye")
        self.assertEqual(b["answer_text"], "Kal ki haazri abhi nahi likhi gayi.")

    def test_help_for_other_questions(self):
        a = self.ask_parsed("kya haal hai")
        self.assertEqual(a["topic"], "help")
        self.assertIn("aaj kitna kharcha hua", a["answer_text"])

    def test_english_sentence_answered_in_english_even_with_hindi_setting(self):
        a = self.ask_parsed("how much cash is left", "hi-IN")
        self.assertEqual(a["answer_text"], "You have 15,780 rupees cash in hand.")
        b = self.ask_parsed("cash kitna bacha hai", "en-IN")      # Hindi words win
        self.assertEqual(b["language"], "hi")

    # ------------------------------------------------------------ bad input

    def test_entry_is_not_a_question(self):
        r = self.client.post("/api/ask", json={"text": "chai 120"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("not a question", r.json()["detail"])
        self.assertEqual(self.client.post("/api/ask", json={"text": "  "}).status_code, 400)

    def test_unknown_topic_gives_help(self):
        r = self.client.post("/api/ask", json={"question": {"topic": "weather"}, "language": "en"})
        self.assertEqual(r.json()["topic"], "help")


if __name__ == "__main__":
    unittest.main()
