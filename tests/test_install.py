"""The app can be added to a phone's home screen: manifest, icons, and the tags that point to them."""

import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import config

STATIC = Path(__file__).resolve().parent.parent / "static"


def png_size(data: bytes):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


class InstallTest(unittest.TestCase):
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

    def test_manifest_is_served_and_valid(self):
        r = self.client.get("/manifest.webmanifest")
        self.assertEqual(r.status_code, 200)
        self.assertIn("manifest+json", r.headers["content-type"])
        m = r.json()
        self.assertEqual((m["start_url"], m["scope"], m["display"]), ("/app", "/", "standalone"))   # the app, not the landing page
        self.assertTrue(m["name"] and m["short_name"] and m["theme_color"] and m["background_color"])
        sizes = {(i["sizes"], i["purpose"]) for i in m["icons"]}
        self.assertIn(("192x192", "any"), sizes)
        self.assertIn(("512x512", "any"), sizes)
        self.assertIn(("512x512", "maskable"), sizes)

    def test_every_icon_exists_with_the_size_it_claims(self):
        for icon in self.client.get("/manifest.webmanifest").json()["icons"]:
            r = self.client.get(icon["src"])
            self.assertEqual(r.status_code, 200, icon["src"])
            w, h = icon["sizes"].split("x")
            self.assertEqual(png_size(r.content), (int(w), int(h)), icon["src"])
        self.assertEqual(png_size((STATIC / "icons" / "apple-touch-icon.png").read_bytes()), (180, 180))

    def test_page_links_the_manifest_and_icon(self):
        page = self.client.get("/app").text
        self.assertIn('rel="manifest" href="/manifest.webmanifest"', page)
        self.assertIn("apple-touch-icon", page)

    def test_no_service_worker_is_registered(self):
        # A broken service worker can lock everyone out of the live site, so there is none.
        self.assertNotIn("serviceWorker", (STATIC / "app.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
