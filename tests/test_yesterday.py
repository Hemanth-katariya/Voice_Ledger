"""'kal ...' entries are saved on yesterday's date, and 'who came' names the workers."""

import datetime
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config, db
from app.parser import parse


class WhenTest(unittest.TestCase):
    def test_kal_marks_every_entry_yesterday(self):
        for text in ("kal 3 mason aaye the", "Ramesh ko kal 500 advance diya", "chai 50 aur kal ka chai 30"):
            with self.subTest(text=text):
                self.assertTrue(all(e.get("when") == "yesterday" for e in parse(text)["entries"]))

    def test_today_and_plain_sentences_have_no_when(self):
        for text in ("Ramesh ko 500 advance diya", "aaj 5 mason aaye", "chai 120"):
            self.assertTrue(all("when" not in e for e in parse(text)["entries"]))

    def test_questions_about_kal_are_still_questions(self):
        q = parse("kal ka kharcha")
        self.assertEqual((q["kind"], q["question"]["day"]), ("question", "yesterday"))


class AskNamesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH = self.old
        self.tmp.cleanup()

    def ask(self, text, lang="hi-IN"):
        p = self.client.post("/api/parse", json={"text": text, "language": lang}).json()
        return self.client.post("/api/ask", json={"text": text, "language": p["language"], "question": p["question"]}).json()["answer_text"]

    def test_who_came_names_the_marked_workers(self):
        self.assertEqual(self.ask("aaj kaun kaun aaya"), "Aaj 6 log aaye: 4 helper, 2 mason. Naam: Lakshmi, Ramesh, Suresh.")
        self.assertIn("Marked present: Lakshmi, Ramesh, Suresh.", self.ask("who came today", "en-IN"))

    def test_how_many_does_not_list_names(self):
        self.assertEqual(self.ask("aaj kitne log aaye"), "Aaj 6 log aaye: 4 helper, 2 mason.")

    def test_entry_is_saved_on_the_date_the_app_sends(self):
        yesterday = (datetime.date.fromisoformat(db.today_str()) - datetime.timedelta(days=1)).isoformat()
        r = self.client.post("/api/entries", json={"type": "advance", "amount": 321, "person": "Ramesh", "date": yesterday})
        self.assertEqual(r.json()["date"], yesterday)


if __name__ == "__main__":
    unittest.main()
