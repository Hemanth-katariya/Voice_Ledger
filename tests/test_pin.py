"""Site PIN, AI usage limits and rules-first understanding."""

import os
import tempfile
import unittest

import httpx
from fastapi.testclient import TestClient

from app import ai, auth, config
from tests.test_ai import VENDORS, WORKERS, AiTestBase, FakeHttp, entry, sarvam_reply


class ApiTestBase(unittest.TestCase):
    pin = ""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.APP_PIN)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.APP_PIN = self.pin
        auth.reset_counters()
        from app.main import app
        self.cm = TestClient(app, base_url="https://testserver")
        self.client = self.cm.__enter__()

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.APP_PIN = self.saved
        auth.reset_counters()
        self.tmp.cleanup()


class NoPinTest(ApiTestBase):
    def test_no_pin_means_open(self):
        self.assertEqual(self.client.get("/api/session").json(),
                         {"pin_required": False, "unlocked": True, "user": {"name": "Owner", "role": "owner"}})
        self.assertEqual(self.client.get("/api/today").status_code, 200)
        self.assertFalse(self.client.get("/api/status").json()["pin_required"])


class PinTest(ApiTestBase):
    pin = "4321"

    def test_locked_without_the_pin(self):
        self.assertEqual(self.client.get("/api/session").json(), {"pin_required": True, "unlocked": False, "user": None})
        for method, url in (("GET", "/api/today"), ("GET", "/api/entries"), ("GET", "/api/status"),
                            ("GET", "/api/export.csv"), ("POST", "/api/parse"), ("POST", "/api/entries"),
                            ("DELETE", "/api/entries/1"), ("POST", "/api/transcribe")):
            r = self.client.request(method, url)
            self.assertEqual(r.status_code, 401, url)
            self.assertTrue(r.json()["pin"])
        # The page itself has no ledger data and still loads, to show the PIN screen.
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/app").status_code, 200)
        self.assertEqual(self.client.get("/manifest.webmanifest").status_code, 200)

    def test_wrong_pin(self):
        r = self.client.post("/api/pin", json={"pin": "1111"})
        self.assertEqual(r.status_code, 401)
        self.assertNotIn(auth.COOKIE, r.cookies)
        self.assertEqual(self.client.get("/api/today").status_code, 401)

    def test_right_pin_opens_and_is_remembered(self):
        r = self.client.post("/api/pin", json={"pin": " 4321 "})
        self.assertEqual(r.status_code, 200)
        cookie = r.headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("Secure", cookie)
        self.assertIn("Max-Age=2592000", cookie)          # 30 days
        self.assertIn("SameSite=strict", cookie)
        self.assertNotIn("4321", cookie)              # a signature, not the PIN
        self.assertEqual(self.client.get("/api/session").json()["unlocked"], True)
        self.assertEqual(self.client.get("/api/today").status_code, 200)
        r = self.client.post("/api/entries", json={"type": "expense", "amount": 120, "item": "chai"})
        self.assertEqual(r.status_code, 201)

    def test_changing_the_pin_signs_phones_out(self):
        self.client.post("/api/pin", json={"pin": "4321"})
        self.assertEqual(self.client.get("/api/today").status_code, 200)
        config.APP_PIN = "9999"
        self.assertEqual(self.client.get("/api/today").status_code, 401)

    def test_a_made_up_pass_does_not_open(self):
        self.client.cookies.set(auth.COOKIE, "0" * 64)
        self.assertEqual(self.client.get("/api/today").status_code, 401)

    def test_lock_this_phone(self):
        self.client.post("/api/pin", json={"pin": "4321"})
        self.assertEqual(self.client.post("/api/pin/lock").status_code, 200)
        self.client.cookies.clear()     # the browser drops the expired cookie
        self.assertEqual(self.client.get("/api/today").status_code, 401)

    def test_too_many_wrong_tries_wait(self):
        for _ in range(auth.TRIES_PER_DEVICE):
            self.assertEqual(self.client.post("/api/pin", json={"pin": "0000"}).status_code, 401)
        r = self.client.post("/api/pin", json={"pin": "4321"})     # even the right PIN must wait
        self.assertEqual(r.status_code, 429)
        self.assertIn("Wait", r.json()["detail"])
        # another device is not blocked by this one
        r = self.client.post("/api/pin", json={"pin": "4321"}, headers={"X-Forwarded-For": "10.0.0.9"})
        self.assertEqual(r.status_code, 200)

    def test_tries_from_everywhere_are_capped(self):
        for i in range(auth.TRIES_ALL):
            self.client.post("/api/pin", json={"pin": "0000"}, headers={"X-Forwarded-For": f"10.1.{i}.1"})
        r = self.client.post("/api/pin", json={"pin": "4321"}, headers={"X-Forwarded-For": "10.2.0.1"})
        self.assertEqual(r.status_code, 429)

    def test_forwarded_for_uses_the_address_caddy_added(self):
        # A caller cannot dodge the limit by sending its own X-Forwarded-For first.
        for i in range(auth.TRIES_PER_DEVICE):
            self.client.post("/api/pin", json={"pin": "0000"}, headers={"X-Forwarded-For": f"1.1.1.{i}, 10.0.0.5"})
        r = self.client.post("/api/pin", json={"pin": "4321"}, headers={"X-Forwarded-For": "8.8.8.8, 10.0.0.5"})
        self.assertEqual(r.status_code, 429)


class AiLimitTest(AiTestBase):
    def setUp(self):
        super().setUp()
        self.saved_limits = (config.AI_LIMIT_PER_MINUTE, config.AI_LIMIT_PER_DAY, config.DB_PATH)
        self.tmp = tempfile.TemporaryDirectory()
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        auth.reset_counters()

    def tearDown(self):
        config.AI_LIMIT_PER_MINUTE, config.AI_LIMIT_PER_DAY, config.DB_PATH = self.saved_limits
        auth.reset_counters()
        self.tmp.cleanup()
        super().tearDown()

    def test_per_minute_and_per_day(self):
        config.AI_LIMIT_PER_MINUTE, config.AI_LIMIT_PER_DAY = 3, 5
        self.assertEqual([auth.ai_allowed("a") for _ in range(4)], [True, True, True, False])
        self.assertEqual([auth.ai_allowed("b") for _ in range(3)], [True, True, False])  # day total 5
        self.assertFalse(auth.ai_allowed("c"))

    def test_over_the_limit_uses_rules_without_calling_the_ai(self):
        fake = self.use(FakeHttp(sarvam=lambda r: sarvam_reply({"kind": "entries", "entries": []})))
        result = ai.smart_parse("chai 120", "hi", WORKERS, VENDORS, allow_ai=lambda: False)
        self.assertEqual(result["source"], "rules")
        self.assertEqual(result["entries"][0]["amount"], 120)
        self.assertIn("limit", result["ai_note"])
        self.assertEqual(fake.requests, [])

    def test_transcribe_over_the_limit(self):
        config.AI_LIMIT_PER_MINUTE = 1
        self.use(FakeHttp(stt=lambda r: httpx.Response(200, json={"transcript": "chai 120", "language_code": "hi-IN"})))
        from app.main import app
        with TestClient(app) as client:
            audio = {"audio": ("a.webm", b"\x1aE\xdf\xa3x", "audio/webm")}
            self.assertEqual(client.post("/api/transcribe", files=audio).status_code, 200)
            r = client.post("/api/transcribe", files=audio)
            self.assertEqual(r.status_code, 429)
            self.assertIn("browser speech", r.json()["detail"])


class RulesFirstTest(AiTestBase):
    def setUp(self):
        super().setUp()
        config.RULES_FIRST = True

    def sarvam_used(self, text):
        fake = self.use(FakeHttp(sarvam=lambda r: sarvam_reply(
            {"kind": "entries", "entries": [entry(type="expense", amount=1, category="other")]})))
        self.parse(text)
        return bool(fake.requests)

    def test_sure_sentences_skip_the_ai(self):
        for text in ("Ramesh ko 500 advance diya", "रमेश को 500 एडवांस दिया", "chai 120",
                     "3 bag cement Balaji Traders se 1200 mein", "aaj 5 mason aur 8 helper aaye",
                     "aaj kitna kharcha hua", "sir se 20000 cash mila"):
            self.assertFalse(self.sarvam_used(text), text)

    def test_unsure_sentences_ask_the_ai(self):
        for text in ("Mahesh ko 500 advance diya",        # not a saved worker
                     "Ramesh ko 500 diya",                 # advance or wages not said
                     "ek trolley ret 2500 udhaar",         # no shop named
                     "kuch 500 ka saaman",                 # "other" expense fallback
                     "Ramesh ko advance diya"):            # no amount
            self.assertTrue(self.sarvam_used(text), text)


if __name__ == "__main__":
    unittest.main()
