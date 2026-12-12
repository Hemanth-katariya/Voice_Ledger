"""Voice navigation: "ledger kholo", "settings", "summary bhejo"."""

import unittest

from app.parser import parse


def command(text):
    result = parse(text)
    assert result["kind"] == "command", f"{text!r} -> {result}"
    return result["command"]


class NavigationTest(unittest.TestCase):
    def test_open_screens_in_three_languages(self):
        cases = {
            "ledger kholo": "ledger", "hisaab dikhao": "ledger", "open the ledger": "ledger",
            "लेजर खोलो": "ledger", "settings": "settings", "సెట్టింగ్స్ చూపించు": "settings",
            "home": "home", "go home": "home", "people dikhao": "people", "show workers": "people",
            "summary kholo": "summary", "सारांश दिखाओ": "summary",
        }
        for text, screen in cases.items():
            with self.subTest(text=text):
                got = command(text)
                self.assertEqual((got["action"], got["screen"]), ("open", screen))

    def test_share_summary(self):
        for text in ("summary bhejo", "WhatsApp pe bhejo", "send summary", "send summary on whatsapp",
                     "व्हाट्सएप पर भेजो", "సమ్మరీ పంపండి"):
            with self.subTest(text=text):
                self.assertEqual(command(text)["action"], "share_summary")

    def test_other_sentences_are_not_navigation(self):
        self.assertEqual(parse("aaj 5 log aaye")["entries"][0]["type"], "attendance")
        self.assertEqual(parse("aaj kitna kharcha hua")["kind"], "question")
        self.assertEqual(parse("chai 120")["kind"], "entries")
        self.assertEqual(parse("Ramesh ka hisaab dikhao", workers=[{"id": 1, "name": "Ramesh", "aliases": "[]"}])["kind"],
                         "question")                                             # about a person
        self.assertEqual(parse("hisaab")["kind"], "unclear")                       # ambiguous alone
        self.assertEqual(parse("share")["kind"], "unclear")


if __name__ == "__main__":
    unittest.main()
