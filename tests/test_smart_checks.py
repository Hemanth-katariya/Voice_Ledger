"""Smart checks before saving: an unusual price, and paying more cash than there is in hand.

The app asks for them with checks: true; a client that does not keeps the old behaviour.
Seed: cement was bought at 4,000 for 10 bags (400 a bag); cash in hand is 15,780.
"""

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import config


class SmartChecksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.cm = TestClient(app)
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH = self.old_path
        self.tmp.cleanup()

    def post(self, checks=True, **entry):
        return self.client.post("/api/entries", json={**entry, "checks": checks})

    def codes(self, response):
        self.assertEqual(response.status_code, 409, response.text)
        return [w["code"] for w in response.json()["detail"]["warnings"]]

    # ---- unusual rate

    def test_rate_far_above_the_usual(self):
        r = self.post(type="material", amount=40000, item="cement", quantity=10, unit="bag", vendor="Balaji", payment="credit")
        self.assertEqual(self.codes(r), ["rate_high"])
        detail = r.json()["detail"]
        self.assertEqual(detail["warnings"][0]["data"], {"item": "cement", "unit": "bag", "per": 4000, "usual": 400})
        self.assertIn("Cement at ₹4,000 a bag looks high", detail["message"])
        self.assertIn("usually costs about ₹400", detail["message"])

    def test_rate_far_below_the_usual(self):
        r = self.post(type="material", amount=100, item="cement", quantity=10, unit="bag", vendor="Balaji", payment="credit")
        self.assertEqual(self.codes(r), ["rate_low"])

    def test_normal_rate_is_fine(self):
        for amount in (3500, 4000, 6000):
            r = self.post(type="material", amount=amount, item="cement", quantity=10, unit="bag", vendor="Balaji", payment="credit")
            self.assertEqual(r.status_code, 201, r.text)

    def test_confirm_saves_it_anyway(self):
        r = self.client.post("/api/entries", json={"type": "material", "amount": 40000, "item": "cement", "quantity": 10,
                                                   "unit": "bag", "vendor": "Balaji", "payment": "credit",
                                                   "checks": True, "confirm": True})
        self.assertEqual(r.status_code, 201, r.text)

    def test_the_sites_own_history_beats_the_built_in_price(self):
        # steel has no built-in price for "bundle"; after two purchases at 500 a bundle, 5,000 is far off
        for amount in (500, 520):
            r = self.post(type="material", amount=amount, item="steel rod", quantity=1, unit="bundle", vendor="Balaji", payment="credit")
            self.assertEqual(r.status_code, 201, r.text)
        r = self.post(type="material", amount=5000, item="steel rod", quantity=1, unit="bundle", vendor="Balaji", payment="credit")
        self.assertEqual(self.codes(r), ["rate_high"])

    def test_nothing_to_compare_means_no_warning(self):
        r = self.post(type="material", amount=99999, item="tiles", quantity=1, unit="piece", vendor="Balaji", payment="credit")
        self.assertEqual(self.codes(r), ["large_amount"])             # only the old check
        r = self.post(type="material", amount=900, item="cement", vendor="Balaji", payment="credit")   # no quantity
        self.assertEqual(r.status_code, 201)

    # ---- cash

    def test_more_cash_than_in_hand(self):
        r = self.post(type="expense", amount=20000, item="jcb")
        self.assertEqual(self.codes(r), ["cash_low"])
        detail = r.json()["detail"]
        self.assertEqual(detail["warnings"][0]["data"], {"left": 15780})
        self.assertIn("Only ₹15,780 cash in hand", detail["message"])
        self.assertIn("Record the cash received first", detail["message"])

    def test_cash_exactly_enough_is_fine(self):
        self.assertEqual(self.post(type="expense", amount=15780, item="jcb").status_code, 201)

    def test_upi_credit_and_cash_in_are_not_cash_payments(self):
        self.assertEqual(self.post(type="expense", amount=20000, item="jcb", payment="upi").status_code, 201)
        self.assertEqual(self.post(type="cash_in", amount=90000, note="From owner", confirm=True).status_code, 201)

    def test_recording_cash_first_clears_the_warning(self):
        self.client.post("/api/entries", json={"type": "cash_in", "amount": 10000})
        self.assertEqual(self.post(type="expense", amount=20000, item="jcb").status_code, 201)

    def test_both_warnings_together_with_the_old_ones(self):
        r = self.post(type="material", amount=75000, item="cement", quantity=10, unit="bag", vendor="Balaji")
        self.assertEqual(self.codes(r), ["large_amount", "rate_high", "cash_low"])

    # ---- old clients

    def test_without_checks_the_old_behaviour_stays(self):
        r = self.post(checks=False, type="expense", amount=20000, item="jcb")
        self.assertEqual(r.status_code, 201)
        r = self.client.post("/api/entries", json={"type": "material", "amount": 40000, "item": "cement", "quantity": 10,
                                                   "unit": "bag", "vendor": "Balaji", "payment": "credit"})
        self.assertEqual(r.status_code, 201)


if __name__ == "__main__":
    unittest.main()
