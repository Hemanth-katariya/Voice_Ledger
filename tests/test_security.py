"""Security layers: owner and munshi logins, roles, hashed PINs, sessions, cross-site requests,
size limits, browser headers, the activity log and the public try-it box."""

import os
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient

from app import auth, config, db

OWNER_PIN = "4826"
MUNSHI_PIN = "7391"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (config.DB_PATH, config.APP_PIN, config.SARVAM_API_KEY, config.GEMINI_API_KEY)
        config.DB_PATH = os.path.join(self.tmp.name, "ledger.db")
        config.APP_PIN = OWNER_PIN
        config.SARVAM_API_KEY = config.GEMINI_API_KEY = ""
        auth.reset_counters()
        from app.main import app
        self.app = app
        self.cm = TestClient(app, base_url="https://testserver")
        self.owner = self.cm.__enter__()
        self.assertEqual(self.owner.post("/api/pin", json={"pin": OWNER_PIN}).status_code, 200)

    def tearDown(self):
        self.cm.__exit__(None, None, None)
        config.DB_PATH, config.APP_PIN, config.SARVAM_API_KEY, config.GEMINI_API_KEY = self.saved
        auth.reset_counters()
        self.tmp.cleanup()

    def add_munshi(self, name="Ravi", pin=MUNSHI_PIN):
        r = self.owner.post("/api/users", json={"name": name, "pin": pin})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def munshi_client(self, pin=MUNSHI_PIN):
        c = TestClient(self.app, base_url="https://testserver")
        r = c.post("/api/pin", json={"pin": pin})
        self.assertEqual(r.status_code, 200, r.text)
        return c


class LoginTest(Base):
    def test_owner_and_munshi_sign_in_with_their_own_pin(self):
        self.add_munshi()
        self.assertEqual(self.owner.get("/api/session").json()["user"], {"name": "Owner", "role": "owner"})
        m = self.munshi_client()
        self.assertEqual(m.get("/api/session").json()["user"], {"name": "Ravi", "role": "munshi"})

    def test_pin_is_stored_only_as_a_salted_hash(self):
        self.add_munshi()
        self.add_munshi("Kiran", "5093")
        conn = sqlite3.connect(config.DB_PATH)
        try:
            hashes = [r[0] for r in conn.execute("SELECT pin_hash FROM users")]
            dump = "\n".join(conn.iterdump())
        finally:
            conn.close()
        self.assertTrue(all(h.startswith("scrypt$") for h in hashes))
        self.assertNotIn(MUNSHI_PIN, dump)
        self.assertNotIn(OWNER_PIN, dump)                      # the owner PIN is never in the database
        self.assertNotIn("pin", str(self.owner.get("/api/users").json()).replace("logins_on", ""))

    def test_weak_or_reused_pins_are_refused(self):
        for pin in ("1234", "0000", "12", "abcd", "123456789", "5678", "9876"):
            with self.subTest(pin=pin):
                self.assertEqual(self.owner.post("/api/users", json={"name": "X", "pin": pin}).status_code, 422)
        self.assertEqual(self.owner.post("/api/users", json={"name": "X", "pin": OWNER_PIN}).status_code, 422)
        self.add_munshi()
        self.assertEqual(self.owner.post("/api/users", json={"name": "Y", "pin": MUNSHI_PIN}).status_code, 422)
        self.assertEqual(self.owner.post("/api/users", json={"name": "ravi", "pin": "5093"}).status_code, 422)

    def test_session_cookie_is_locked_down(self):
        r = TestClient(self.app, base_url="https://testserver").post("/api/pin", json={"pin": OWNER_PIN})
        cookie = r.headers["set-cookie"]
        for part in ("HttpOnly", "Secure", "SameSite=strict", "Max-Age=2592000"):
            self.assertIn(part, cookie)
        self.assertNotIn(OWNER_PIN, cookie)

    def test_a_forged_or_changed_session_does_not_open(self):
        good = self.owner.cookies.get(auth.COOKIE)
        c = TestClient(self.app, base_url="https://testserver")
        parts = good.split(".")
        for bad in (".".join(parts[:1] + ["5"] + parts[2:]),       # someone else's id, same signature
                    good[:-4] + "0000", "v2.0.0.1.1.abc", "x" * 64):
            c.cookies.set(auth.COOKIE, bad)
            self.assertEqual(c.get("/api/today").status_code, 401, bad)

    def test_old_sessions_expire(self):
        c = TestClient(self.app, base_url="https://testserver")
        payload = f"v2.0.0.1.{1_000_000}"               # issued long ago
        c.cookies.set(auth.COOKIE, f"{payload}.{auth._sign(payload)}")
        self.assertEqual(c.get("/api/today").status_code, 401)


class RoleTest(Base):
    def setUp(self):
        super().setUp()
        self.add_munshi()
        self.m = self.munshi_client()

    def test_munshi_can_record_and_read(self):
        r = self.m.post("/api/entries", json={"type": "advance", "amount": 500, "person": "Ramesh"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["created_by"], "Ravi")       # who said it is kept
        for url in ("/api/today", "/api/entries", "/api/workers", "/api/vendors", "/api/summary"):
            self.assertEqual(self.m.get(url).status_code, 200, url)

    def test_munshi_cannot_do_owner_things(self):
        for method, url, body in (("GET", "/api/export.csv", None), ("PUT", "/api/settings", {"site_name": "X"}),
                                  ("GET", "/api/users", None), ("POST", "/api/users", {"name": "Z", "pin": "5093"}),
                                  ("GET", "/api/activity", None), ("POST", "/api/sessions/revoke", None),
                                  ("POST", "/api/workers/rate", {"name": "Ramesh", "rate": 900}),
                                  ("PUT", "/api/workers/1/rate", {"rate": 900}), ("POST", "/api/demo/reset", {"confirm": True})):
            with self.subTest(url=url):
                r = self.m.request(method, url, json=body)
                self.assertEqual(r.status_code, 403, url)
                self.assertTrue(r.json()["owner_only"])

    def test_munshi_fixes_today_but_not_earlier_days(self):
        old = [e for e in self.owner.get("/api/entries").json() if e["kind"] == "entry" and e["date"] < db.today_str()]
        self.assertTrue(old, "the demo data has yesterday's entries")
        r = self.m.delete(f"/api/entries/{old[0]['id']}")
        self.assertEqual(r.status_code, 403)
        self.assertIn("owner", r.json()["detail"])
        mine = self.m.post("/api/entries", json={"type": "expense", "amount": 120, "item": "chai"}).json()
        self.assertEqual(self.m.put(f"/api/entries/{mine['id']}",
                                    json={"type": "expense", "amount": 150, "item": "chai"}).status_code, 200)
        # Moving today's entry back to an earlier day is changing an earlier day too.
        self.assertEqual(self.m.put(f"/api/entries/{mine['id']}", json={
            "type": "expense", "amount": 150, "item": "chai", "date": old[0]["date"]}).status_code, 403)
        self.assertEqual(self.m.delete(f"/api/entries/{mine['id']}").status_code, 204)
        self.assertEqual(self.owner.delete(f"/api/entries/{old[0]['id']}").status_code, 204)   # the owner can

    def test_removing_a_munshi_signs_their_phone_out(self):
        uid = next(u["id"] for u in self.owner.get("/api/users").json()["users"] if u["name"] == "Ravi")
        self.assertEqual(self.owner.delete(f"/api/users/{uid}").status_code, 204)
        self.assertEqual(self.m.get("/api/today").status_code, 401)
        self.assertEqual(TestClient(self.app, base_url="https://testserver")
                         .post("/api/pin", json={"pin": MUNSHI_PIN}).status_code, 401)

    def test_sign_out_all_phones_keeps_this_one(self):
        self.assertEqual(self.owner.post("/api/sessions/revoke").status_code, 200)
        self.assertEqual(self.m.get("/api/today").status_code, 401)
        self.assertEqual(self.owner.get("/api/today").status_code, 200)


class ActivityTest(Base):
    def test_who_did_what_is_logged(self):
        self.add_munshi()
        m = self.munshi_client()
        TestClient(self.app, base_url="https://testserver").post("/api/pin", json={"pin": "0001"})
        saved = m.post("/api/entries", json={"type": "advance", "amount": 500, "person": "Ramesh"}).json()
        m.delete(f"/api/entries/{saved['id']}")
        log = self.owner.get("/api/activity").json()
        actions = [(r["user_name"], r["action"]) for r in log["rows"]]
        for expected in (("Owner", "login"), ("Owner", "user_added"), ("Ravi", "login"), (None, "login_failed"),
                         ("Ravi", "entry_added"), ("Ravi", "entry_deleted")):
            self.assertIn(expected, actions)
        self.assertEqual(log["failed_last_day"], 1)
        added = next(r for r in log["rows"] if r["action"] == "entry_added")
        self.assertIn("advance ₹500 Ramesh", added["detail"])


class BrowserHardeningTest(Base):
    def test_security_headers(self):
        for path in ("/", "/app", "/api/today"):
            h = self.owner.get(path).headers
            with self.subTest(path=path):
                self.assertIn("default-src 'self'", h["content-security-policy"])
                self.assertIn("script-src 'self';", h["content-security-policy"])
                self.assertIn("frame-ancestors 'none'", h["content-security-policy"])
                self.assertEqual(h["x-frame-options"], "DENY")
                self.assertEqual(h["x-content-type-options"], "nosniff")
                self.assertIn("max-age=31536000", h["strict-transport-security"])
                self.assertIn("microphone=(self)", h["permissions-policy"])
                self.assertEqual(h["cross-origin-opener-policy"], "same-origin")

    def test_cross_site_changes_are_refused(self):
        body = {"type": "expense", "amount": 120, "item": "chai"}
        r = self.owner.post("/api/entries", json=body, headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)
        r = self.owner.post("/api/entries", json=body, headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(r.status_code, 403)
        r = self.owner.post("/api/entries", json=body, headers={"Origin": "https://testserver"})
        self.assertEqual(r.status_code, 201)                  # the site's own page is fine

    def test_oversized_requests_are_refused(self):
        r = self.owner.post("/api/parse", content=b"x" * (70 * 1024), headers={"Content-Type": "application/json"})
        self.assertEqual(r.status_code, 413)

    def test_no_api_map_and_robots(self):
        for path in ("/docs", "/openapi.json", "/redoc"):
            self.assertEqual(self.owner.get(path).status_code, 404, path)
        self.assertIn("Disallow: /api/", self.owner.get("/robots.txt").text)
        self.assertIn("Contact:", self.owner.get("/.well-known/security.txt").text)


class TryItTest(Base):
    def test_public_try_box_reads_nothing_and_saves_nothing(self):
        c = TestClient(self.app, base_url="https://testserver")    # not signed in
        before = len(self.owner.get("/api/entries").json())
        r = c.post("/api/try", json={"text": "Ramesh ko 500 advance diya"})
        self.assertEqual(r.status_code, 200)
        e = r.json()["entries"][0]
        self.assertEqual((e["type"], e["amount"], e["person"]), ("advance", 500, "Ramesh"))
        self.assertEqual(len(self.owner.get("/api/entries").json()), before)
        self.assertEqual(c.get("/api/today").status_code, 401)        # the ledger stays locked

    def test_try_box_is_rate_limited(self):
        c = TestClient(self.app, base_url="https://testserver")
        codes = [c.post("/api/try", json={"text": "chai 120"}).status_code for _ in range(auth.TRY_PER_MINUTE + 2)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(c.post("/api/try", json={"text": "x" * 300}).status_code, 422)


class OpenModeTest(unittest.TestCase):
    """No APP_PIN (a fresh clone): no login, everyone is the owner, nothing is blocked."""

    def test_open_mode(self):
        tmp = tempfile.TemporaryDirectory()
        saved = (config.DB_PATH, config.APP_PIN)
        config.DB_PATH, config.APP_PIN = os.path.join(tmp.name, "ledger.db"), ""
        try:
            from app.main import app
            with TestClient(app) as c:
                self.assertEqual(c.get("/app").status_code, 200)
                self.assertEqual(c.get("/api/session").json()["user"]["role"], "owner")
                self.assertEqual(c.get("/api/export.csv").status_code, 200)
                self.assertEqual(c.post("/api/users", json={"name": "R", "pin": "7391"}).status_code, 400)
        finally:
            config.DB_PATH, config.APP_PIN = saved
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
