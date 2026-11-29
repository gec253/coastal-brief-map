"""Ed t605u: Signature Helm Phase 1 chrome, cookie-gated /preview/helm-phase1 only.

Public output stays unchanged. The preview route 404s without the preview cookie
and, with it, renders the shared masthead, motto, navigation and theme tokens.
"""
from __future__ import annotations

import os
import re
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import helm_phase1  # noqa: E402
import server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEY = "localtest-000000000000000000"
ENV_KEYS = ("PREVIEW_KEY", "NAV_V2", "MORNING_BRIEF_ENABLED", "FRESHWATER_ENABLED",
            "PUBLIC_WHATS_BITING", "PUBLIC_RAMPS", "PUBLIC_RAMP_MAP", "PUBLIC_BYL")
LIVE = {
    "PUBLIC_WHATS_BITING": "1",
    "PUBLIC_RAMPS": "1",
    "MORNING_BRIEF_ENABLED": "1",
    "FRESHWATER_ENABLED": "1",
    "PUBLIC_BYL": "1",
}
MARKERS = (b"data-helm-phase1", b"hp1-mast", b"/preview/helm-phase1/chrome.css",
           b"data-helm-phase1-mast", b"hp1-flag")
PUBLIC_PATHS = (
    "/",
    "/?region=crystal-coast",
    "/?region=falls-lake",
    "/wind",
    "/radar",
    "/before-you-launch",
    "/before-you-launch/baa-gordon-s-myers-at-cedar-point",
)


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _req(self, path, env=None, cookie=None):
        saved = {k: os.environ.get(k) for k in ENV_KEYS}
        try:
            for k in ENV_KEYS:
                os.environ.pop(k, None)
            for k, v in (env or {}).items():
                os.environ[k] = v
            conn = HTTPConnection("127.0.0.1", self.port, timeout=90)
            conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
            r = conn.getresponse()
            body = r.read()
            conn.close()
            return r.status, body, r.getheader("X-Robots-Tag") or ""
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def _cookie(self):
        return "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))


class PublicUnchanged(Server):
    def test_public_pages_have_no_phase1_chrome(self):
        for path in PUBLIC_PATHS:
            status, body, robots = self._req(path, env=LIVE)
            self.assertEqual(status, 200, path)
            for m in MARKERS:
                self.assertNotIn(m, body, (path, m))
            self.assertNotIn(b"Signature Helm Phase 1", body, path)

    def test_public_homepage_keeps_existing_masthead(self):
        status, body, _ = self._req("/", env=LIVE)
        self.assertEqual(status, 200)
        self.assertIn(b'<header class="bridge">', body)
        self.assertIn(b"Know the Water. Live the Coast.", body)
        self.assertIn(b"The Coastal Brief", body)

    def test_wrong_cookie_does_not_unlock_preview(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, _ = self._req("/preview/helm-phase1", env=env, cookie="cb_preview=nope")
        self.assertEqual(status, 404)
        self.assertNotIn(b"data-helm-phase1", body)


class PreviewGate(Server):
    def test_preview_is_404_without_cookie(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        for path in ("/preview/helm-phase1",
                     "/preview/helm-phase1?region=falls-lake",
                     "/preview/helm-phase1/chrome.css",
                     "/preview/helm-phase1/before-you-launch",
                     "/preview/helm-phase1/before-you-launch/baa-gordon-s-myers-at-cedar-point"):
            status, body, _ = self._req(path, env=env)
            self.assertEqual(status, 404, path)
            for m in MARKERS:
                self.assertNotIn(m, body, path)

    def test_preview_homepage_renders_chrome(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, robots = self._req("/preview/helm-phase1?region=crystal-coast",
                                         env=env, cookie=self._cookie())
        self.assertEqual(status, 200)
        self.assertIn("noindex", robots.lower())
        self.assertIn(b"data-helm-phase1", body)
        self.assertRegex(body, rb"<html[^>]*\bdata-helm-phase1\b")
        self.assertIn(b'<header class="hp1-mast"', body)
        self.assertIn(b"The Coastal Brief", body)
        self.assertIn(b"Know the Water. Live the Coast.", body)
        self.assertIn(b"/branding/favicon.svg", body)
        self.assertIn(b'href="/preview/helm-phase1/chrome.css"', body)
        self.assertIn(b"noindex, nofollow", body)
        self.assertIn(b'class="skip"', body)
        self.assertIn(b'href="/wind"', body)
        self.assertIn(b'href="/radar"', body)
        self.assertIn(b"Find a Ramp", body)
        self.assertIn(b"Before You Launch", body)
        self.assertIn(b"Catch Wall", body)
        self.assertIn(b"Coastal Life", body)
        self.assertIn(b"Morning Brief", body)
        self.assertIn(b'data-cb-theme-control', body)
        self.assertIn(b'role="radiogroup" aria-label="Color theme"', body)
        self.assertNotIn(b'<header class="bridge">', body)
        # Body instruments and official-warning chrome stay on the page.
        self.assertIn(b'id="helm"', body)
        self.assertTrue(b"class=\"haz" in body or b"class='haz" in body or b"haz" in body)

    def test_freshwater_preview_renders(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, _ = self._req("/preview/helm-phase1?region=falls-lake",
                                    env=env, cookie=self._cookie())
        self.assertEqual(status, 200)
        self.assertIn(b"data-helm-phase1", body)
        self.assertIn(b"Know the Water. Live the Coast.", body)
        nav = re.search(rb'<nav class="hp1-wide".*?</nav>', body, re.S)
        self.assertIsNotNone(nav)
        self.assertIn(b'aria-current="page">Freshwater</a>', nav.group(0))
        self.assertIn(b'id="helm"', body)

    def test_byl_preview_renders_and_keeps_theme_and_warnings(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        path = "/preview/helm-phase1/before-you-launch/baa-gordon-s-myers-at-cedar-point"
        status, body, robots = self._req(path, env=env, cookie=self._cookie())
        self.assertEqual(status, 200)
        self.assertIn("noindex", robots.lower())
        self.assertIn(b"data-helm-phase1", body)
        self.assertRegex(body, rb"<html[^>]*\bdata-helm-phase1\b")
        self.assertIn(b'href="/before-you-launch/byl.css"', body)
        self.assertIn(b"Know the Water. Live the Coast.", body)
        self.assertIn(b'data-t="auto"', body)
        self.assertIn(b'class="skip"', body)
        self.assertNotIn(b'<header class="mast">', body)
        # Official notices / warning chrome from the live page remain below the new masthead.
        self.assertTrue(b"official" in body.lower() or b"warning" in body.lower()
                        or b"advisory" in body.lower() or b"haz" in body.lower(),
                        "expected official notices or warnings on the BYL preview")
        # Driving directions control is not in the masthead and must remain in the trip bar.
        self.assertIn(b"Driving directions", body)

    def test_css_is_cookie_gated_and_has_tokens(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, _ = self._req("/preview/helm-phase1/chrome.css", env=env)
        self.assertEqual(status, 404)
        status, body, _ = self._req("/preview/helm-phase1/chrome.css", env=env, cookie=self._cookie())
        self.assertEqual(status, 200)
        self.assertIn(b"--carolina:", body)
        self.assertIn(b"--brass:", body)
        self.assertIn(b"--page:", body)
        self.assertIn(b"--carolina-deep:", body)
        self.assertIn(b"prefers-reduced-motion", body)
        self.assertIn(b"min-height:44px", body)
        self.assertIn(b"white-space:nowrap", body)


class ApplyHelpers(unittest.TestCase):
    def test_unknown_markup_is_returned_unchanged(self):
        src = b"<html><body>no header here</body></html>"
        self.assertEqual(helm_phase1.apply_home(src, "crystal-coast"), src)
        self.assertIs(helm_phase1.apply_home(src, "crystal-coast"), src)

    def test_apply_is_idempotent(self):
        src = (b'<!DOCTYPE html><html><head></head><body><header class="bridge">'
               b'</header><main id="helm"></main></body></html>')
        once = helm_phase1.apply_home(src, "crystal-coast")
        self.assertIn(b"data-helm-phase1", once)
        self.assertEqual(helm_phase1.apply_home(once, "crystal-coast"), once)


if __name__ == "__main__":
    unittest.main()
