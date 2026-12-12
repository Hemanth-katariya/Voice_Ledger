"""Voice commands about the last entry: parsing only. The app asks before it changes anything."""

import unittest

from app.parser import parse
from tests.test_ai import AiTestBase, FakeHttp, sarvam_reply, entry


def command(text, **kw):
    result = parse(text, **kw)
    assert result["kind"] == "command", f"{text!r} -> {result}"
    assert result["entries"] == [] and result["question"] is None
    return result["command"]


class DeleteLastTest(unittest.TestCase):
    def test_delete_phrases(self):
        for text in ("last entry delete karo", "pichhli entry hatao", "galat entry", "undo",
                     "delete last", "delete the last entry", "remove last entry", "aakhri entry mita do",
                     "पिछली एंट्री हटाओ", "आखिरी एंट्री डिलीट करो", "చివరి ఎంట్రీ తొలగించు"):
            with self.subTest(text=text):
                self.assertEqual(command(text), {"action": "delete_last", "amount": None})


class EditAmountTest(unittest.TestCase):
    def test_edit_phrases(self):
        cases = {
            "nahi 600 tha": 600, "amount 600 karo": 600, "last entry 600 karo": 600,
            "no it was 600": 600, "change it to 750": 750, "नहीं 600 था": 600,
            "nahi paanch sau tha": 500, "pichhli entry dedh hazaar karo": 1500,
            "rakam 1,200 karo": 1200,
        }
        for text, amount in cases.items():
            with self.subTest(text=text):
                self.assertEqual(command(text), {"action": "edit_last_amount", "amount": amount})


class NotACommandTest(unittest.TestCase):
    def test_entries_stay_entries(self):
        for text in ("Ramesh ko 500 advance diya tha", "chai 120 karo", "tractor ka bhada 800",
                     "5 bag cement 2000 mein", "Ramesh ko 500 karo"):
            with self.subTest(text=text):
                self.assertEqual(parse(text)["kind"], "entries")

    def test_lone_words_and_numbers_do_nothing(self):
        for text in ("hatao", "delete", "600", "nahi", "galat"):
            with self.subTest(text=text):
                self.assertEqual(parse(text)["kind"], "unclear")

    def test_questions_are_not_commands(self):
        self.assertEqual(parse("last entry kitne ki thi")["kind"], "question")
        self.assertEqual(parse("aaj kitna kharcha hua")["kind"], "question")

    def test_attendance_is_not_a_command(self):
        self.assertEqual(parse("aaj 5 mason aaye")["entries"][0]["type"], "attendance")

    def test_every_result_has_a_command_key(self):
        self.assertIsNone(parse("chai 120")["command"])
        self.assertIsNone(parse("aaj kitna kharcha hua")["command"])
        self.assertIsNone(parse("hello")["command"])


class CommandWithKeysTest(AiTestBase):
    def test_command_is_answered_by_rules_without_calling_an_ai(self):
        fake = self.use(FakeHttp(sarvam=lambda r: sarvam_reply(
            {"kind": "entries", "entries": [entry(type="expense", amount=600)]})))
        result = self.parse("nahi 600 tha")
        self.assertEqual(result["kind"], "command")
        self.assertEqual(result["command"], {"action": "edit_last_amount", "amount": 600})
        self.assertEqual(fake.requests, [])


if __name__ == "__main__":
    unittest.main()
