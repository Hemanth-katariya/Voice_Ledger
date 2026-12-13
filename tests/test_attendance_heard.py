"""Attendance as speech-to-text actually hears it: "2 मौसम आए" is 2 masons, and
"2 mason chale gaye" (they left) must never be saved as 2 present."""

import unittest

from app.parser import parse


def att(text):
    r = parse(text, "hi")
    if r["kind"] != "entries":
        return r["kind"], r.get("reason")
    return r["entries"][0]["type"], r["entries"][0]["attendance"]


class MisheardTradeTest(unittest.TestCase):
    def test_mausam_after_a_number_is_mason(self):
        for s in ["2 मौसम आए", "aaj 2 mausam aaye", "2 मोसम आये"]:
            with self.subTest(s=s):
                self.assertEqual(att(s), ("attendance", [{"trade": "mason", "count": 2}]))

    def test_weather_alone_is_not_attendance(self):
        self.assertEqual(att("aaj mausam kharab hai"), ("unclear", None))


class LeftIsNotPresentTest(unittest.TestCase):
    def test_left_is_asked_not_saved(self):
        for s in ["2 mason chale gaye", "2 मौसम चले गए।", "2 मेसन चले गए",
                  "aaj 5 mason aaye aur 2 chale gaye", "2 masons left", "2 mason vellipoyaru"]:
            with self.subTest(s=s):
                self.assertEqual(att(s), ("unclear", "left"))

    def test_came_still_works(self):
        self.assertEqual(att("aaj 5 mason aaye"), ("attendance", [{"trade": "mason", "count": 5}]))
        self.assertEqual(att("ఈరోజు 3 హెల్పర్లు వచ్చారు"), ("attendance", [{"trade": "helper", "count": 3}]))

    def test_money_with_chala_gaya_is_untouched(self):
        r = parse("tractor wala chala gaya 800 diya", "hi")
        self.assertEqual((r["kind"], r["entries"][0]["amount"]), ("entries", 800))


class ShortDeliveryTest(unittest.TestCase):
    """"2 bag cement kam aaya" is a complaint, not a purchase: saving it would cut cash in hand."""

    def test_short_delivery_is_not_saved(self):
        for s in ["बालाजी ट्रेडर से 2 बैग सीमेंट कम आया।", "Balaji se 2 bag cement kam aaya",
                  "2 bags cement came short", "2 సిమెంట్ బస్తాలు తక్కువ వచ్చాయి"]:
            with self.subTest(s=s):
                r = parse(s, "hi")
                self.assertEqual((r["kind"], r.get("reason")), ("unclear", "short"))

    def test_a_purchase_with_a_price_still_saves(self):
        r = parse("3 bag cement 1200 mein, 2 bag kam aaya", "hi")
        self.assertEqual((r["entries"][0]["type"], r["entries"][0]["amount"]), ("material", 1200))
        r = parse("Balaji Traders se 8 bag cement 3200 mein", "hi")
        self.assertEqual((r["entries"][0]["amount"], r["entries"][0]["vendor"]), (3200, "Balaji Traders"))


class BankWithdrawalTest(unittest.TestCase):
    """"ATM se 10000 nikale": the notes go into the cash box, so cash in hand goes up."""

    def test_withdrawal_is_cash_in_cash(self):
        for s in ["ATM se 10000 nikale", "bank se 20000 nikale", "बैंक से 5000 निकाले"]:
            with self.subTest(s=s):
                e = parse(s, "hi")["entries"][0]
                self.assertEqual((e["type"], e["payment"]), ("cash_in", "cash"))

    def test_money_sent_by_bank_is_not_cash(self):
        e = parse("malik ne bank transfer se 50000 bheje", "hi")["entries"][0]
        self.assertEqual((e["type"], e["payment"]), ("cash_in", "upi"))


if __name__ == "__main__":
    unittest.main()
