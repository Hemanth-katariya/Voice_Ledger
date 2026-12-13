"""Money must never be recorded wrongly and look certain: when a sentence is not clear, the app asks."""

import unittest
from unittest import mock

from app import ai, config
from app.parser import parse

WORKERS = [{"id": 1, "name": "Ramesh", "aliases": []}, {"id": 2, "name": "Suresh", "aliases": []},
           {"id": 3, "name": "Lakshmi", "aliases": []}]
VENDORS = [{"id": 1, "name": "Balaji Traders", "aliases": ["Balaji"]}]

HINDI_1_TO_99 = """ek do teen char paanch chhe saat aath nau das gyarah barah terah chaudah pandrah solah satrah
atharah unnis bees ikkis bais teis chaubis pachees chhabbis sattais atthais untees tees ikattis battis taintis
chauntis paintis chhattis saintis adtis untalis chalees iktalis bayalis taintalis chauvalis paintalis chhiyalis
saintalis adtalis unchas pachaas ikyavan bavan tirpan chauvan pachpan chhappan sattavan atthavan unsath saath
iksath basath tirsath chaunsath painsath chhiyasath sadsath adsath unhattar sattar ikhattar bahattar tihattar
chauhattar pachhattar chhihattar satattar athhattar unasi assi ikyasi bayasi tirasi chaurasi pachasi chhiyasi
sattasi atthasi navasi nabbe ikyanave banave tiranave chauranave pachanave chhiyanave sattanave atthanave
ninyanave""".split()


def rules(text):
    lang = "te-IN" if any(0x0C00 <= ord(c) <= 0x0C7F for c in text) else "hi-IN"
    return parse(text, lang, WORKERS, VENDORS)


def amount(text):
    result = rules(text)
    assert result["kind"] == "entries" and len(result["entries"]) == 1, (text, result)
    return result["entries"][0]["amount"]


class NumberWordsTest(unittest.TestCase):
    def test_every_hindi_number(self):
        self.assertEqual(len(HINDI_1_TO_99), 99)
        for n, word in enumerate(HINDI_1_TO_99, 1):
            with self.subTest(word=word):
                self.assertEqual(amount(f"Ramesh ko {word} sau advance diya"), n * 100)
                self.assertEqual(amount(f"Ramesh ko {word} hazaar advance diya"), n * 1000)

    def test_number_words(self):
        for text, want in {
            "रमेश को पचपन सौ एडवांस दिया": 5500, "रमेश को पैंतीस सौ एडवांस दिया": 3500,
            "रमेश को पचहत्तर सौ एडवांस दिया": 7500, "Ramesh ko do hazaar pachpan advance diya": 2055,
            "Ramesh ko paanch sau pachhattar advance diya": 575,
            "రమేష్ కి పదిహేను వందలు అడ్వాన్స్ ఇచ్చాను": 1500, "రమేష్ కి పన్నెండు వందలు అడ్వాన్స్ ఇచ్చాను": 1200,
            "రమేష్ కి ఇరవై ఐదు వందలు అడ్వాన్స్ ఇచ్చాను": 2500, "రమేష్ కి వెయ్యి ఐదు వందలు అడ్వాన్స్ ఇచ్చాను": 1500,
            "రమేష్ కి రెండు వందల యాభై అడ్వాన్స్ ఇచ్చాను": 250, "రమేష్ కి నూట యాభై అడ్వాన్స్ ఇచ్చాను": 150,
            "gave Ramesh two fifty advance": 250, "gave Ramesh twenty five hundred advance": 2500,
        }.items():
            with self.subTest(text=text):
                self.assertEqual(amount(text), want)

    def test_unknown_number_word_is_asked_not_guessed(self):
        for text in ("Ramesh ko pachpannn sau advance diya", "Ramesh ko zorba hazaar advance diya"):
            with self.subTest(text=text):
                entry = rules(text)["entries"][0]
                self.assertIsNone(entry["amount"])
                self.assertIn("amount", entry["missing"])

    def test_bare_hundred_still_works(self):
        self.assertEqual(amount("Ramesh ko sau advance diya"), 100)
        self.assertEqual(amount("Ramesh hazaar advance"), 1000)


class NotDoneTest(unittest.TestCase):
    def test_not_given_or_not_yet_is_not_an_entry(self):
        for text in ("Ramesh ko 500 advance nahi diya", "Ramesh ko 500 nahi diya advance", "Ramesh ko advance nahi diya",
                     "रमेश को 500 एडवांस नहीं दिया", "రమేష్ కి 500 అడ్వాన్స్ ఇవ్వలేదు", "did not give Ramesh 500 advance",
                     "didn't pay Ramesh 500", "Ramesh ko 500 advance dena hai", "kal Ramesh ko 500 dena hai",
                     "रमेश को 500 देना है", "రమేష్ కి 500 ఇవ్వాలి", "Ramesh ko 500 dunga", "will give Ramesh 500 advance",
                     "have to pay Balaji 5000", "Ramesh ko 500 chahiye", "aaj 5 mason nahi aaye", "kal 5 mason aayenge"):
            with self.subTest(text=text):
                result = rules(text)
                self.assertEqual((result["kind"], result.get("reason")), ("unclear", "not_done"))

    def test_one_part_happened(self):
        result = rules("Ramesh ko 500 advance diya aur Suresh ko 300 nahi diya")
        self.assertEqual([(e["person"], e["amount"]) for e in result["entries"]], [("Ramesh", 500)])

    def test_a_no_that_is_not_about_the_payment(self):
        for text, want in {"nahi nahi Ramesh ko 600 advance diya": 600, "Ramesh ko 500 nahi 600 advance diya": 600,
                           "Ramesh ko 600 nahi 500 advance diya": 500, "रमेश को 800 नहीं 700 एडवांस दिया": 700,
                           "రమేష్ కి 600 కాదు 500 అడ్వాన్స్ ఇచ్చాను": 500}.items():
            with self.subTest(text=text):
                self.assertEqual(amount(text), want)

    def test_which_amount(self):
        result = rules("Ramesh ko 500 ya 600 advance diya")
        self.assertIsNone(result["entries"][0]["amount"])
        self.assertTrue(result["final"])


class PriceEachTest(unittest.TestCase):
    def test_price_times_quantity(self):
        for text in ("Balaji se 10 bag cement 350 per bag", "Balaji se 10 bag cement 350 rupaye bag",
                     "Balaji se 10 bag cement 350 ka ek bag", "Balaji se 10 bag cement ek bag 350 ka",
                     "Balaji se 10 bag cement 350 ke hisaab se", "Balaji se 10 bag cement 350 ke rate se",
                     "bought 10 bags cement from Balaji 350 each", "बालाजी से 10 बोरी सीमेंट 350 रुपये बोरी",
                     "Balaji se 10 bag cement 350 per bag total 3500"):
            with self.subTest(text=text):
                entry = rules(text)["entries"][0]
                self.assertEqual((entry["amount"], entry["quantity"], entry["unit"]), (3500, 10, "bag"))
                self.assertEqual(entry["calc"], "10 bag × ₹350 = ₹3,500")

    def test_totals_are_left_alone(self):
        for text, want in {"3 bag cement Balaji se 1200 mein": 1200, "ek trolley ret 2500": 2500, "1 bag cement 350": 350,
                           "10 bag cement 3500 rupaye": 3500, "ek bag cement 350 ka": 350, "10 bag cement 3500 ka": 3500}.items():
            with self.subTest(text=text):
                entry = rules(text)["entries"][0]
                self.assertEqual(entry["amount"], want)
                self.assertNotIn("calc", entry)

    def test_cannot_work_it_out_so_ask(self):
        for text in ("Balaji se cement 350 per bag", "Balaji se 2 trolley ret 50 per kg",
                     "Balaji se 10 bag cement 350 per bag total 3000"):
            with self.subTest(text=text):
                self.assertIn("amount", rules(text)["entries"][0]["missing"])


class SharedPaymentTest(unittest.TestCase):
    def people(self, text):
        return [(e["person"], e["amount"]) for e in rules(text)["entries"]]

    def test_one_amount_two_people_is_asked(self):
        for text in ("Ramesh aur Suresh ko 500 advance diya", "रमेश और सुरेश को 500 एडवांस दिया",
                     "gave 500 advance to Ramesh and Suresh"):
            with self.subTest(text=text):
                self.assertEqual(self.people(text), [("Ramesh", None), ("Suresh", None)])

    def test_said_clearly(self):
        self.assertEqual(self.people("Ramesh aur Suresh ko 500 500 advance diya"), [("Ramesh", 500), ("Suresh", 500)])
        self.assertEqual(self.people("Ramesh aur Suresh ko 500 aur 300 advance diya"), [("Ramesh", 500), ("Suresh", 300)])
        self.assertEqual(self.people("Ramesh, Suresh aur Lakshmi ko 500-500 advance diya"),
                         [("Ramesh", 500), ("Suresh", 500), ("Lakshmi", 500)])

    def test_still_one_entry(self):
        self.assertEqual(len(rules("chai aur samosa 120")["entries"]), 1)
        self.assertEqual(len(rules("Gupta and Sons ko 5000 diye")["entries"]), 1)


class BankAndReturnsTest(unittest.TestCase):
    def test_bank_money_is_not_cash(self):
        for text in ("Ramesh ko 500 advance cheque se diya", "Ramesh ko 500 advance bank transfer kiya",
                     "Balaji ko 5000 NEFT kiya", "रमेश को 500 एडवांस चेक से दिया"):
            with self.subTest(text=text):
                self.assertEqual(rules(text)["entries"][0]["payment"], "upi")

    def test_cash_from_the_bank(self):
        entry = rules("bank se 20000 cash nikala")["entries"][0]
        self.assertEqual((entry["type"], entry["amount"], entry["payment"]), ("cash_in", 20000, "cash"))

    def test_money_returned(self):
        for text in ("Ramesh ne 500 wapas kiya", "Ramesh se 500 wapas mila", "रमेश ने 500 वापस किया"):
            with self.subTest(text=text):
                entry = rules(text)["entries"][0]
                self.assertEqual((entry["type"], entry["amount"], entry["note"]), ("cash_in", 500, "Returned by Ramesh"))


class CrossCheckTest(unittest.TestCase):
    """RULES_FIRST is on here: the AI is asked only when the rules are not sure."""

    def ask(self, text, **reply):
        data = {"kind": "entries", "language": "hi", "entries": [{"type": "advance", "person": "Mahesh",
                "payment": "cash", **reply}], "question": None}
        call = mock.Mock(return_value=data)
        with mock.patch.object(config, "SARVAM_API_KEY", "k"), mock.patch.object(config, "GEMINI_API_KEY", ""), \
                mock.patch.object(config, "RULES_FIRST", True), \
                mock.patch.object(ai, "PROVIDERS", (("sarvam", "SARVAM_API_KEY", call),)):
            return ai.smart_parse(text, "hi-IN", WORKERS, VENDORS), call

    def test_both_heard_the_same(self):
        result, call = self.ask("Mahesh ko 800 advance diya", amount=800)
        self.assertEqual((result["source"], result["entries"][0]["amount"]), ("sarvam", 800))
        self.assertEqual(call.call_count, 1)

    def test_different_amounts_are_asked(self):
        entry = self.ask("Mahesh ko 800 advance diya", amount=8000)[0]["entries"][0]
        self.assertIsNone(entry["amount"])
        self.assertEqual(entry["missing"], ["amount"])

    def test_ai_knows_a_word_the_rules_do_not(self):
        entry = self.ask("Mahesh ko pachpannn sau advance diya", amount=5500)[0]["entries"][0]
        self.assertEqual(entry["amount"], 5500)

    def test_cheque_is_not_cash_even_if_the_ai_says_so(self):
        self.assertEqual(self.ask("Mahesh ko 800 advance cheque se diya", amount=800)[0]["entries"][0]["payment"], "upi")

    def test_ai_is_not_asked_when_nothing_happened(self):
        result, call = self.ask("Mahesh ko 800 advance nahi diya", amount=800)
        self.assertEqual((result["kind"], result["reason"]), ("unclear", "not_done"))
        self.assertEqual(call.call_count, 0)
        result, call = self.ask("Ramesh aur Mahesh ko 800 advance diya", amount=800)
        self.assertEqual(([e["amount"] for e in result["entries"]], call.call_count), ([None, None], 0))
        self.assertNotIn("final", result)


if __name__ == "__main__":
    unittest.main()
