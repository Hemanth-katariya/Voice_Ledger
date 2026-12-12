"""AI path tests with a fake HTTP layer: no real keys, no network.

Checks the fallback chain (Sarvam -> Gemini -> rules), that AI output gets the
same checks as the rule parser, and that keys never leak into responses.
"""

import json
import os
import tempfile
import unittest

import httpx
from fastapi.testclient import TestClient

from app import ai, config

SARVAM_KEY = "sk-test-sarvam-SECRET-123"
GEMINI_KEY = "gm-test-gemini-SECRET-456"
WORKERS = [{"id": 1, "name": "Ramesh", "aliases": "[]"}, {"id": 2, "name": "Suresh", "aliases": "[]"}]
VENDORS = [{"id": 1, "name": "Balaji Traders", "aliases": '["Balaji"]'}]


def sarvam_reply(obj, status=200):
    content = obj if isinstance(obj, str) else json.dumps(obj)
    return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})


def gemini_reply(obj, finish="STOP"):
    content = obj if isinstance(obj, str) else json.dumps(obj)
    return httpx.Response(200, json={"candidates": [
        {"content": {"parts": [{"text": content}]}, "finishReason": finish}]})


def entry(**kw):
    base = {"type": "expense", "amount": None, "person": None, "vendor": None, "item": None,
            "quantity": None, "unit": None, "category": None, "payment": "cash",
            "attendance": None, "note": None}
    return {**base, **kw}


class FakeHttp:
    """Routes requests by host to handler functions and records every request."""

    def __init__(self, sarvam=None, gemini=None, stt=None):
        self.handlers = {"chat": sarvam, "gemini": gemini, "stt": stt}
        self.requests = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        kind = "stt" if url.endswith("/speech-to-text") else "gemini" if "googleapis" in url else "chat"
        handler = self.handlers[kind]
        if handler is None:
            raise AssertionError(f"unexpected call to {kind}")
        return handler(request)


class AiTestBase(unittest.TestCase):
    def setUp(self):
        self.saved = (config.SARVAM_API_KEY, config.GEMINI_API_KEY, ai.make_client, config.RULES_FIRST)
        config.SARVAM_API_KEY, config.GEMINI_API_KEY = SARVAM_KEY, GEMINI_KEY
        config.RULES_FIRST = False   # these tests check the AI chain; RulesFirstTest checks the shortcut

    def tearDown(self):
        config.SARVAM_API_KEY, config.GEMINI_API_KEY, ai.make_client, config.RULES_FIRST = self.saved

    def use(self, fake: FakeHttp):
        ai.make_client = lambda timeout: httpx.Client(transport=httpx.MockTransport(fake), timeout=timeout)
        return fake

    def parse(self, text, language="hi-IN"):
        return ai.smart_parse(text, language, WORKERS, VENDORS)


class FallbackChainTest(AiTestBase):
    def test_sarvam_success(self):
        fake = self.use(FakeHttp(sarvam=lambda r: sarvam_reply({
            "kind": "entries", "language": "hi",
            "entries": [entry(type="advance", amount=500, person="रमेश")]})))
        result = self.parse("रमेश को 500 एडवांस दिया")
        self.assertEqual(result["source"], "sarvam")
        e = result["entries"][0]
        self.assertEqual((e["type"], e["amount"], e["person"], e["missing"]), ("advance", 500, "Ramesh", []))
        self.assertNotIn("ai_note", result)
        # Request shape: key in header only, JSON mode, thinking off.
        req = fake.requests[0]
        self.assertEqual(req.headers["api-subscription-key"], SARVAM_KEY)
        self.assertNotIn(SARVAM_KEY, str(req.url))
        body = json.loads(req.content)
        self.assertEqual(body["model"], config.SARVAM_CHAT_MODEL)
        self.assertEqual(body["response_format"], {"type": "json_object"})
        self.assertIsNone(body["reasoning_effort"])
        self.assertIn("Ramesh", body["messages"][0]["content"])   # known names are given to the model

    def test_sarvam_bad_json_then_gemini(self):
        fake = self.use(FakeHttp(
            sarvam=lambda r: sarvam_reply("Sure! Here is your entry: amount five hundred"),
            gemini=lambda r: gemini_reply({"kind": "entries", "language": "hi", "entries": [
                entry(type="material", amount=1200, item="Cement", quantity=3, unit="bag", vendor="Balaji")]}),
        ))
        result = self.parse("3 bag cement Balaji Traders se 1200 mein")
        self.assertEqual(result["source"], "gemini")
        e = result["entries"][0]
        self.assertEqual((e["item"], e["quantity"], e["unit"], e["vendor"]), ("cement", 3, "bag", "Balaji Traders"))
        self.assertEqual(result["ai_note"], "Sarvam AI did not return JSON. Used Gemini instead.")
        req = fake.requests[1]
        self.assertEqual(req.headers["x-goog-api-key"], GEMINI_KEY)
        self.assertNotIn(GEMINI_KEY, str(req.url))
        self.assertIn(config.GEMINI_MODEL, str(req.url))

    def test_both_fail_falls_back_to_rules(self):
        def timeout(request):
            raise httpx.ReadTimeout("slow", request=request)
        self.use(FakeHttp(sarvam=timeout, gemini=lambda r: httpx.Response(500, json={})))
        result = self.parse("Ramesh ko 500 advance diya")
        self.assertEqual(result["source"], "rules")
        self.assertEqual(result["entries"][0]["amount"], 500)
        self.assertIn("Sarvam AI took too long", result["ai_note"])
        self.assertIn("Gemini is having problems (500)", result["ai_note"])
        self.assertIn("Used basic rules", result["ai_note"])

    def test_rejected_key_message(self):
        self.use(FakeHttp(sarvam=lambda r: httpx.Response(403, json={"error": {"message": "bad key"}}),
                          gemini=lambda r: httpx.Response(429, json={})))
        result = self.parse("chai 120")
        self.assertEqual(result["source"], "rules")
        self.assertIn("Sarvam AI rejected the API key", result["ai_note"])
        self.assertIn("Gemini is busy", result["ai_note"])
        self.assertNotIn(SARVAM_KEY, json.dumps(result))

    def test_gemini_only(self):
        config.SARVAM_API_KEY = ""
        self.use(FakeHttp(gemini=lambda r: gemini_reply('```json\n{"kind":"entries","language":"en",'
                                                        '"entries":[{"type":"expense","amount":120,'
                                                        '"item":"chai","category":"food"}]}\n```')))
        result = self.parse("chai 120")
        self.assertEqual(result["source"], "gemini")
        self.assertEqual(result["entries"][0]["category"], "food")

    def test_gemini_cut_off_is_rejected(self):
        config.SARVAM_API_KEY = ""
        self.use(FakeHttp(gemini=lambda r: gemini_reply('{"kind": "entries", "entr', finish="MAX_TOKENS")))
        result = self.parse("chai 120")
        self.assertEqual(result["source"], "rules")
        self.assertIn("MAX_TOKENS", result["ai_note"])

    def test_no_keys_never_calls_out(self):
        config.SARVAM_API_KEY = config.GEMINI_API_KEY = ""
        fake = self.use(FakeHttp())
        result = self.parse("Ramesh ko 500 advance diya")
        self.assertEqual(result["source"], "rules")
        self.assertNotIn("ai_note", result)
        self.assertEqual(fake.requests, [])


class AiOutputChecksTest(AiTestBase):
    def run_sarvam(self, text, obj):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply(obj)))
        return self.parse(text)

    def test_invented_amount_is_dropped(self):
        result = self.run_sarvam("Ramesh ko advance diya", {"kind": "entries", "entries": [
            entry(type="advance", amount=500, person="Ramesh")]})
        e = result["entries"][0]
        self.assertIsNone(e["amount"])
        self.assertEqual(e["missing"], ["amount"])

    def test_bad_values_are_cleaned(self):
        result = self.run_sarvam("kuch 300 ka", {"kind": "entries", "language": "xx", "entries": [
            entry(type="bribe", amount="₹300", payment="barter", category="party", person="X")]})
        e = result["entries"][0]
        self.assertEqual((e["type"], e["amount"], e["payment"], e["category"], e["person"]),
                         ("expense", 300, "cash", "other", None))
        self.assertIn(result["language"], ("hi", "en"))

    def test_huge_amount_is_dropped(self):
        result = self.run_sarvam("chai 999999999", {"kind": "entries", "entries": [
            entry(type="expense", amount=999999999, item="chai", category="food")]})
        self.assertEqual(result["entries"][0]["missing"], ["amount"])

    def test_material_vendor_missing(self):
        result = self.run_sarvam("ek trolley ret 2500 udhaar", {"kind": "entries", "entries": [
            entry(type="material", amount=2500, item="sand", quantity=1, unit="trolley", payment="credit")]})
        e = result["entries"][0]
        self.assertEqual((e["payment"], e["missing"]), ("credit", ["vendor"]))

    def test_two_entries(self):
        result = self.run_sarvam("Ramesh ko 500 aur Suresh ko 300 advance", {"kind": "entries", "entries": [
            entry(type="advance", amount=500, person="Ramesh"), entry(type="advance", amount=300, person="suresh ji")]})
        self.assertEqual([(e["person"], e["amount"]) for e in result["entries"]], [("Ramesh", 500), ("Suresh", 300)])

    def test_attendance(self):
        result = self.run_sarvam("aaj 5 mason aur 8 helper aaye", {"kind": "entries", "entries": [
            entry(type="attendance", payment=None, attendance=[{"trade": "Mason", "count": 5},
                                                               {"trade": "helper", "count": "8"}])]})
        e = result["entries"][0]
        self.assertEqual(e["attendance"], [{"trade": "mason", "count": 5}, {"trade": "helper", "count": 8}])
        self.assertEqual(e["missing"], [])

    def test_question(self):
        result = self.run_sarvam("Balaji ka kitna baaki hai", {"kind": "question", "language": "hi",
                                                              "question": {"topic": "vendor_due", "name": "balaji"}})
        self.assertEqual(result["kind"], "question")
        self.assertEqual(result["question"], {"topic": "vendor_due", "name": "Balaji Traders"})

    def test_unknown_question_topic_falls_back(self):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply({"kind": "question", "question": {"topic": "weather"}}),
                          gemini=lambda r: httpx.Response(503, json={})))
        result = self.parse("aaj kitna kharcha hua")
        self.assertEqual((result["source"], result["question"]["topic"]), ("rules", "spend_today"))

    def test_empty_entries_falls_back(self):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply({"kind": "entries", "entries": "none"}),
                          gemini=lambda r: gemini_reply({"kind": "entries", "entries": []})))
        result = self.parse("chai 120")
        self.assertEqual(result["source"], "rules")


class ApiWithKeysTest(AiTestBase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = config.DB_PATH
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        from app.main import app
        self.client_cm = TestClient(app)
        self.client = self.client_cm.__enter__()

    def tearDown(self):
        self.client_cm.__exit__(None, None, None)
        config.DB_PATH = self.old_path
        self.tmp.cleanup()
        super().tearDown()

    def test_status_shows_modes_not_keys(self):
        body = self.client.get("/api/status").text
        self.assertNotIn(SARVAM_KEY, body)
        self.assertNotIn(GEMINI_KEY, body)
        status = json.loads(body)
        self.assertEqual(status["keys"], {"sarvam": True, "gemini": True})
        self.assertEqual(status["modes"], {"speech": "sarvam", "understanding": "sarvam+gemini"})

    def test_parse_endpoint_uses_ai(self):
        self.use(FakeHttp(sarvam=lambda r: sarvam_reply({"kind": "entries", "entries": [
            entry(type="expense", amount=120, item="chai", category="food")]})))
        r = self.client.post("/api/parse", json={"text": "chai 120", "language": "hi-IN"})
        self.assertEqual(r.json()["source"], "sarvam")

    def test_transcribe(self):
        seen = {}

        def stt(request):
            seen["body"] = request.content
            seen["key"] = request.headers.get("api-subscription-key")
            return httpx.Response(200, json={"request_id": "x", "transcript": "  रमेश को 500  एडवांस दिया ",
                                             "language_code": "hi-IN", "language_probability": 0.98})
        self.use(FakeHttp(stt=stt))
        r = self.client.post("/api/transcribe",
                             files={"audio": ("speech.webm", b"\x1aE\xdf\xa3fake-webm", "audio/webm;codecs=opus")})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json(), {"text": "रमेश को 500 एडवांस दिया", "language": "hi-IN", "source": "sarvam"})
        self.assertEqual(seen["key"], SARVAM_KEY)
        self.assertIn(b"saaras:v4", seen["body"])
        self.assertIn(b'name="language_code"\r\n\r\nunknown', seen["body"])
        self.assertIn(b"Content-Type: audio/webm\r\n", seen["body"])   # codec part removed

    def test_transcribe_errors(self):
        self.use(FakeHttp(stt=lambda r: httpx.Response(403, json={"error": {"message": "Invalid key"}})))
        r = self.client.post("/api/transcribe", files={"audio": ("a.webm", b"x", "audio/webm")})
        self.assertEqual(r.status_code, 502)
        self.assertIn("rejected the API key", r.json()["detail"])
        self.assertNotIn(SARVAM_KEY, r.text)

        r = self.client.post("/api/transcribe", files={"audio": ("a.webm", b"", "audio/webm")})
        self.assertEqual(r.status_code, 400)

    def test_transcribe_without_key(self):
        config.SARVAM_API_KEY = ""
        r = self.client.post("/api/transcribe", files={"audio": ("a.webm", b"x", "audio/webm")})
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.json()["detail"].startswith("SARVAM_API_KEY not set"))


if __name__ == "__main__":
    unittest.main()
