"""Parser tests. Run from the repo root with either:

    python -m unittest discover -s tests -v
    docker compose run --rm app python -m unittest discover -s tests -v
"""

import unittest

from app.names import match_name, name_key
from app.parser import parse

WORKERS = [
    {"id": 1, "name": "Ramesh", "aliases": "[]"},
    {"id": 2, "name": "Suresh", "aliases": "[]"},
    {"id": 3, "name": "Lakshmi", "aliases": []},
]
VENDORS = [
    {"id": 1, "name": "Balaji Traders", "aliases": '["Balaji"]'},
    {"id": 2, "name": "Sri Sai Sand Supply", "aliases": ["Sri Sai", "Sai Sand"]},
]


def one_entry(test, text, **kw):
    result = parse(text, **kw)
    test.assertEqual(result["kind"], "entries", f"{text!r} -> {result}")
    test.assertEqual(len(result["entries"]), 1, f"{text!r} -> {result}")
    test.assertEqual(result["source"], "rules")
    return result["entries"][0]


def question(test, text, **kw):
    result = parse(text, **kw)
    test.assertEqual(result["kind"], "question", f"{text!r} -> {result}")
    test.assertEqual(result["entries"], [])
    return result["question"]


class TestBriefSentences(unittest.TestCase):
    """The test table from the build brief. These must always pass."""

    def test_advance_roman(self):
        e = one_entry(self, "Ramesh ko 500 advance diya")
        self.assertEqual((e["type"], e["amount"], e["person"], e["payment"]),
                         ("advance", 500, "Ramesh", "cash"))
        self.assertEqual(e["missing"], [])

    def test_advance_devanagari(self):
        result = parse("रमेश को 500 एडवांस दिया")
        self.assertEqual(result["language"], "hi")
        e = result["entries"][0]
        self.assertEqual((e["type"], e["amount"], e["person"], e["payment"]),
                         ("advance", 500, "रमेश", "cash"))
        # With saved workers, the Devanagari name maps to the existing worker.
        e = one_entry(self, "रमेश को 500 एडवांस दिया", workers=WORKERS)
        self.assertEqual(e["person"], "Ramesh")

    def test_advance_number_words(self):
        e = one_entry(self, "Suresh ko pandrah sau advance")
        self.assertEqual((e["type"], e["amount"], e["person"]), ("advance", 1500, "Suresh"))

    def test_material_with_vendor(self):
        e = one_entry(self, "3 bag cement Balaji Traders se 1200 mein")
        self.assertEqual(e["type"], "material")
        self.assertEqual(e["amount"], 1200)
        self.assertEqual(e["item"], "cement")
        self.assertEqual(e["quantity"], 3)
        self.assertEqual(e["unit"], "bag")
        self.assertEqual(e["vendor"], "Balaji Traders")
        self.assertEqual(e["payment"], "cash")
        self.assertEqual(e["missing"], [])

    def test_material_on_credit_vendor_missing(self):
        e = one_entry(self, "ek trolley ret 2500 udhaar")
        self.assertEqual(e["type"], "material")
        self.assertEqual(e["amount"], 2500)
        self.assertEqual(e["item"], "sand")
        self.assertEqual(e["quantity"], 1)
        self.assertEqual(e["unit"], "trolley")
        self.assertEqual(e["payment"], "credit")
        self.assertIsNone(e["vendor"])
        self.assertIn("vendor", e["missing"])

    def test_expense_transport(self):
        e = one_entry(self, "tractor ka bhada 800")
        self.assertEqual((e["type"], e["amount"], e["category"]), ("expense", 800, "transport"))

    def test_expense_food(self):
        e = one_entry(self, "chai 120")
        self.assertEqual((e["type"], e["amount"], e["category"]), ("expense", 120, "food"))

    def test_cash_in(self):
        e = one_entry(self, "sir se 20000 cash mila")
        self.assertEqual((e["type"], e["amount"]), ("cash_in", 20000))

    def test_attendance(self):
        e = one_entry(self, "aaj 5 mason aur 8 helper aaye")
        self.assertEqual(e["type"], "attendance")
        self.assertEqual(e["attendance"], [{"trade": "mason", "count": 5},
                                           {"trade": "helper", "count": 8}])

    def test_advance_amount_missing(self):
        e = one_entry(self, "Ramesh ko advance diya")
        self.assertEqual((e["type"], e["person"]), ("advance", "Ramesh"))
        self.assertIsNone(e["amount"])
        self.assertEqual(e["missing"], ["amount"])

    def test_question_spend_today(self):
        q = question(self, "aaj kitna kharcha hua")
        self.assertEqual(q["topic"], "spend_today")

    def test_question_worker_advance(self):
        q = question(self, "Ramesh ko total kitna advance diya")
        self.assertEqual(q, {"topic": "worker_advance", "name": "Ramesh"})

    def test_question_vendor_due(self):
        q = question(self, "Balaji ka kitna baaki hai")
        self.assertEqual(q, {"topic": "vendor_due", "name": "Balaji"})
        # With saved vendors, "Balaji" resolves to the full vendor name.
        q = question(self, "Balaji ka kitna baaki hai", vendors=VENDORS)
        self.assertEqual(q["name"], "Balaji Traders")

    def test_advance_without_keyword_upi(self):
        e = one_entry(self, "dhai hazaar Ramesh ko UPI se")
        self.assertEqual((e["type"], e["amount"], e["person"], e["payment"]),
                         ("advance", 2500, "Ramesh", "upi"))


class TestAmounts(unittest.TestCase):
    CASES = [
        ("chai 1,200", 1200),
        ("chai ₹500", 500),
        ("chai Rs.500", 500),
        ("chai 500rs", 500),
        ("chai 500/-", 500),
        ("chai paanch sau", 500),
        ("chai dhai hazaar", 2500),
        ("chai saade teen hazaar", 3500),
        ("chai ek hazaar paanch sau", 1500),
        ("chai do sau pachaas", 250),
        ("chai do lakh pachaas hazaar", 250000),
        ("chai sava sau", 125),
        ("chai paune do sau", 175),
        ("chai dedh sau", 150),
        ("chai 5 hazaar", 5000),
        ("chai 5k", 5000),
        ("chai 1,00,000", 100000),
        ("चाय डेढ़ हज़ार", 1500),
        ("चाय पाँच सौ रुपये", 500),
        ("चाय ५००", 500),
        ("tea five hundred", 500),
        ("tea two thousand five hundred", 2500),
        ("టీ రెండు వందలు", 200),
        ("టీ ఐదు వేలు", 5000),
    ]

    def test_amounts(self):
        for text, expected in self.CASES:
            with self.subTest(text=text):
                self.assertEqual(one_entry(self, text)["amount"], expected)

    def test_do_as_verb_is_not_a_number(self):
        e = one_entry(self, "Ramesh ko 500 de do")
        self.assertEqual((e["type"], e["amount"], e["person"]), ("advance", 500, "Ramesh"))

    def test_marked_amount_beats_bigger_number(self):
        e = one_entry(self, "2000 eent 9000 mein Balaji se")
        self.assertEqual(e["amount"], 9000)

    def test_roman_telugu_numbers_only_in_telugu(self):
        e = one_entry(self, "tea rendu vandalu", language="te-IN")
        self.assertEqual(e["amount"], 200)


class TestMoreSentences(unittest.TestCase):
    def test_seed_sentences(self):
        cases = [
            ("10 bag cement Balaji Traders se 4000 mein udhaar",
             dict(type="material", amount=4000, quantity=10, unit="bag",
                  vendor="Balaji Traders", payment="credit")),
            ("Sri Sai Sand Supply se ek trolley ret 2500",
             dict(type="material", amount=2500, item="sand", quantity=1,
                  vendor="Sri Sai Sand Supply")),
            ("Lakshmi ko 300 advance diya", dict(type="advance", amount=300, person="Lakshmi")),
            ("Suresh ko pandrah sau advance UPI se",
             dict(type="advance", amount=1500, person="Suresh", payment="upi")),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                e = one_entry(self, text)
                for field, value in expected.items():
                    self.assertEqual(e[field], value, f"{field} in {e}")

    def test_devanagari_material(self):
        e = one_entry(self, "3 बोरी सीमेंट बालाजी ट्रेडर्स से 1200 में", vendors=VENDORS)
        self.assertEqual((e["type"], e["amount"], e["item"], e["quantity"], e["unit"], e["vendor"]),
                         ("material", 1200, "cement", 3, "bag", "Balaji Traders"))

    def test_devanagari_cash_in(self):
        e = one_entry(self, "सर से 20000 कैश मिला")
        self.assertEqual((e["type"], e["amount"]), ("cash_in", 20000))

    def test_devanagari_attendance(self):
        e = one_entry(self, "आज 3 मिस्त्री और 6 मजदूर आए")
        self.assertEqual(e["attendance"], [{"trade": "mason", "count": 3},
                                           {"trade": "labour", "count": 6}])

    def test_bhada_beats_material(self):
        e = one_entry(self, "cement ka bhada 300")
        self.assertEqual((e["type"], e["category"]), ("expense", "transport"))

    def test_unknown_type_defaults_to_other_expense(self):
        e = one_entry(self, "400 diye")
        self.assertEqual((e["type"], e["category"], e["amount"]), ("expense", "other", 400))

    def test_honorific_dropped(self):
        e = one_entry(self, "Ramesh bhai ko 700 advance")
        self.assertEqual(e["person"], "Ramesh")

    def test_english(self):
        e = one_entry(self, "paid 600 advance to Suresh")
        self.assertEqual((e["type"], e["amount"], e["person"]), ("advance", 600, "Suresh"))
        e = one_entry(self, "bought 5 bags cement from Balaji Traders for 2000")
        self.assertEqual((e["type"], e["amount"], e["quantity"], e["vendor"]),
                         ("material", 2000, 5, "Balaji Traders"))

    def test_telugu_advance(self):
        result = parse("రమేష్‌కు 500 అడ్వాన్స్", workers=WORKERS)
        self.assertEqual(result["language"], "te")
        e = result["entries"][0]
        self.assertEqual((e["type"], e["amount"], e["person"]), ("advance", 500, "Ramesh"))

    def test_more_questions(self):
        self.assertEqual(question(self, "kitna cash bacha hai")["topic"], "cash_in_hand")
        self.assertEqual(question(self, "aaj kitne log aaye")["topic"], "attendance_today")
        self.assertEqual(question(self, "आज कितना खर्चा हुआ")["topic"], "spend_today")
        self.assertEqual(question(self, "ఈరోజు ఖర్చు ఎంత")["topic"], "spend_today")
        self.assertEqual(question(self, "aaj ka kharcha kya hai")["topic"], "spend_today")

    def test_empty_text(self):
        self.assertEqual(parse("   ")["entries"], [])


class TestNameMatching(unittest.TestCase):
    def test_phonetic_keys(self):
        self.assertEqual(name_key("Ramesh"), name_key("रमेश"))
        self.assertEqual(name_key("Ramesh"), name_key("రమేష్"))
        self.assertEqual(name_key("Lakshmi"), name_key("लक्ष्मी"))
        self.assertEqual(name_key("Balaji"), name_key("बालाजी"))
        self.assertNotEqual(name_key("Ramesh"), name_key("Rajesh"))

    def test_match(self):
        self.assertEqual(match_name("ramesh", WORKERS)["name"], "Ramesh")
        self.assertEqual(match_name("Suresh ji", WORKERS)["name"], "Suresh")
        self.assertEqual(match_name("लक्ष्मी", WORKERS)["name"], "Lakshmi")
        self.assertEqual(match_name("Balaji", VENDORS)["name"], "Balaji Traders")
        self.assertEqual(match_name("Sri Sai", VENDORS)["name"], "Sri Sai Sand Supply")
        self.assertIsNone(match_name("Mahesh", WORKERS))
        self.assertIsNone(match_name(None, WORKERS))
        self.assertIsNone(match_name("bhai", WORKERS))

    def test_loose_match_needs_a_unique_hit(self):
        people = [{"name": "Raju"}, {"name": "Raja"}]
        self.assertIsNone(match_name("Raji", people))
        self.assertEqual(match_name("Raju", people)["name"], "Raju")
        self.assertEqual(match_name("बालाजी ट्रेडर्स", VENDORS)["name"], "Balaji Traders")


if __name__ == "__main__":
    unittest.main()
