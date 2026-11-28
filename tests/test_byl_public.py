"""Public Before You Launch release behind PUBLIC_BYL (Ed t584u).

Flag off (the default): /before-you-launch is a plain 404 exactly like an unknown route, Find a Ramp and the
sitemap are byte-for-byte unchanged, and the cookie-gated preview keeps noindex, no-store and Vary: Cookie.
Flag on: canonical public pages with page-specific descriptions, Open Graph and Twitter tags, indexable HTML,
short public caching that never applies to pending JSON, its own cache isolated from the preview, a per-client
rate limit (429 with Retry-After), BYL entry points only on /ramps and the 79 supported ramp pages, and the
"Access status unverified" wording. The 10 unconfirmed-water ramps still withhold readings.
"""
from __future__ import annotations

import json
import os
import re
import threading
import unittest
import urllib.error
import urllib.request

import byl_data
import byl_page
import byl_public

SITES = byl_data.load_sites()
FALLS = "parks-falls-rolling-view"
KEY = "localtest-byl-key-000000000001"


class FlagParsing(unittest.TestCase):
    def test_default_off_and_opt_in_only(self):
        old = os.environ.pop("PUBLIC_BYL", None)
        try:
            self.assertFalse(byl_public.on())
            for v in ("", "0", "false", "off", "no", "2"):
                os.environ["PUBLIC_BYL"] = v
                self.assertFalse(byl_public.on(), v)
            for v in ("1", "true", "on", "yes", " TRUE "):
                os.environ["PUBLIC_BYL"] = v
                self.assertTrue(byl_public.on(), v)
        finally:
            os.environ.pop("PUBLIC_BYL", None)
            if old is not None:
                os.environ["PUBLIC_BYL"] = old


class Render(unittest.TestCase):
    def test_public_page_meta_and_no_private_wording(self):
        h = byl_page.render(FALLS, public=True)
        self.assertIn('<link rel="canonical" href="https://thecoastalbrief.com/before-you-launch/%s">' % FALLS, h)
        self.assertIn('content="index, follow"', h)
        self.assertNotIn("noindex", h)
        self.assertGreaterEqual(len(re.findall(r'property="og:', h)), 8)
        self.assertGreaterEqual(len(re.findall(r'name="twitter:', h)), 5)
        self.assertNotIn("/preview", h)
        vis = re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", h, flags=re.S))
        self.assertIsNone(re.search(r"\b(pilot|private)\b", vis, re.I))
        self.assertNotIn("pilot", h.split("<main", 1)[0].split("</head>", 1)[1])

    def test_preview_render_unchanged_default(self):
        h = byl_page.render(FALLS)
        self.assertIn('<meta name="robots" content="noindex, nofollow">', h)
        self.assertNotIn('rel="canonical"', h)
        self.assertIn('href="/preview/before-you-launch/byl.css"', h)

    def test_descriptions_unique_and_withheld_do_not_promise_water(self):
        descs = set()
        for sid, site in SITES.items():
            h = byl_page.render(sid, public=True)
            d = re.search(r'<meta name="description" content="([^"]+)"', h).group(1)
            descs.add(d)
            if site["water_class"] == "unresolved":
                self.assertNotIn("official water readings", d, sid)
                self.assertIn("not yet confirmed", h, sid)
        self.assertEqual(len(descs), len(SITES))
        self.assertEqual(sum(1 for s in SITES.values() if s["water_class"] == "unresolved"), 10)

    def test_public_index_lists_79_and_scopes_coverage(self):
        h = byl_page.index(SITES, byl_data.load_records(), public=True)
        self.assertEqual(len(set(re.findall(r'href="/before-you-launch/([a-z0-9-]+)"', h))), 79)
        self.assertIn("Other ramps in", h)
        self.assertNotIn("(private)", h)

    def test_resolve_public_paths_only(self):
        self.assertEqual(byl_page.resolve_request("/preview/before-you-launch/" + FALLS, public=True)[0], 404)
        self.assertEqual(byl_page.resolve_request("/before-you-launch/" + FALLS)[0], 404)
        self.assertEqual(byl_page.resolve_request("/before-you-launch/nope", public=True)[0], 404)


class CacheRules(unittest.TestCase):
    def test_pending_json_never_cacheable(self):
        self.assertIsNone(byl_public.cache_control("/before-you-launch/x.json", "application/json", b'{"pending":["usgs"]}'))
        self.assertIsNone(byl_public.cache_control("/before-you-launch/x.json", "application/json", b"not json"))
        self.assertEqual(byl_public.cache_control("/before-you-launch/x.json", "application/json", b'{"pending":[]}'), "public, max-age=15")
        self.assertEqual(byl_public.cache_control("/before-you-launch/x", "text/html; charset=utf-8", b""), "public, max-age=300")
        self.assertEqual(byl_public.cache_control("/before-you-launch/byl.js", "text/javascript", b""), "public, max-age=3600")

    def test_micro_cache_expires(self):
        c = byl_public.MicroCache()
        c.put("k", 1, 10, now=100)
        self.assertEqual(c.get("k", now=105), 1)
        self.assertIsNone(c.get("k", now=111))


class Decorate(unittest.TestCase):
    def test_entry_only_on_supported_ramp_pages(self):
        body = b'<h1>x</h1><p class="rf-disclaimer">d</p><span class="badge">Status not stated</span>'
        out = byl_public.decorate_ramps("/ramps/" + FALLS, "text/html", body).decode()
        self.assertEqual(out.count('class="byl-entry"'), 1)
        self.assertIn('href="/before-you-launch/%s"' % FALLS, out)
        self.assertIn("Access status unverified", out)
        self.assertNotIn("Status not stated", out)
        other = byl_public.decorate_ramps("/ramps/not-a-byl-ramp", "text/html", body).decode()
        self.assertNotIn("before-you-launch", other)

    def test_list_banner_states_scope(self):
        out = byl_public.decorate_ramps("/ramps", "text/html", b'<h1>R</h1><p class="lead">L</p><form>').decode()
        self.assertEqual(out.count('class="byl-entry"'), 1)
        self.assertIn("79 supported ramps", out)
        self.assertIn("Not every ramp is covered", out)


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        os.environ["PREVIEW_KEY"] = KEY
        for k in ("PUBLIC_RAMPS", "PUBLIC_RAMP_MAP"):
            os.environ[k] = "1"
        cls._prev = os.environ.pop("PUBLIC_BYL", None)
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        cls.cookie = "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        os.environ.pop("PUBLIC_BYL", None)
        if cls._prev is not None:
            os.environ["PUBLIC_BYL"] = cls._prev

    def setUp(self):
        self.server.API_LIMITS.reset()
        byl_public.CACHE.clear()

    def tearDown(self):
        os.environ.pop("PUBLIC_BYL", None)

    def get(self, path, cookie=None):
        req = urllib.request.Request(self.base + path, headers={"Cookie": cookie} if cookie else {})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_flag_off_is_plain_404_like_unknown_route(self):
        for p in ("/before-you-launch", "/before-you-launch/", "/before-you-launch/" + FALLS,
                  "/before-you-launch/%s.json" % FALLS, "/before-you-launch/byl.css"):
            # Compared with an unknown route of the same shape (paths with a file extension go to the static handler).
            ext = os.path.splitext(p)[1]
            unknown = self.get("/no-such-route-xyz" + ext)
            self.assertEqual(unknown[0], 404)
            s, h, b = self.get(p)
            self.assertEqual(s, 404, p)
            self.assertEqual(b, unknown[2], p)
            self.assertEqual(h.get("Cache-Control"), unknown[1].get("Cache-Control"), p)

    def test_flag_off_ramps_and_sitemap_unchanged(self):
        s, _, ramps = self.get("/ramps")
        self.assertNotIn(b"before-you-launch", ramps)
        self.assertIn(b"Status not stated", ramps)
        _, _, d = self.get("/ramps/" + FALLS)
        self.assertNotIn(b"before-you-launch", d)
        _, _, sm = self.get("/sitemap.xml")
        self.assertNotIn(b"before-you-launch", sm)

    def test_flag_on_pages_headers_and_sitemap(self):
        os.environ["PUBLIC_BYL"] = "1"
        s, h, b = self.get("/before-you-launch/" + FALLS)
        self.assertEqual(s, 200)
        self.assertEqual(h.get("X-Robots-Tag"), "index, follow")
        self.assertEqual(h.get("Cache-Control"), "public, max-age=300")
        self.assertNotIn("Set-Cookie", h)
        self.assertNotIn(b"/preview", b)
        s, h, _ = self.get("/before-you-launch")
        self.assertEqual(s, 200)
        _, _, sm = self.get("/sitemap.xml")
        locs = re.findall(rb"<loc>([^<]+)", sm)
        self.assertEqual(sum(b"/before-you-launch" in l for l in locs), 80)
        os.environ.pop("PUBLIC_BYL")
        _, _, sm2 = self.get("/sitemap.xml")
        self.assertEqual(len(re.findall(rb"<loc>", sm2)), len(locs) - 80)

    def test_flag_on_ramps_integration_and_wording(self):
        os.environ["PUBLIC_BYL"] = "1"
        _, _, ramps = self.get("/ramps")
        self.assertEqual(ramps.count(b'class="byl-entry"'), 1)
        self.assertNotIn(b"Status not stated", ramps)
        _, _, d = self.get("/ramps/" + FALLS)
        self.assertIn(b'href="/before-you-launch/%s"' % FALLS.encode(), d)

    def test_pending_json_not_cached_and_complete_short_cache(self):
        os.environ["PUBLIC_BYL"] = "1"
        real = byl_page.resolve_request
        state = {"pending": ["usgs_hist"]}

        def fake(path, public=False):
            return 200, "application/json; charset=utf-8", json.dumps({"id": FALLS, "pending": state["pending"]})
        byl_page.resolve_request = fake
        try:
            s, h, b = self.get("/before-you-launch/%s.json" % FALLS)
            self.assertEqual(h.get("Cache-Control"), "no-store")
            self.assertEqual(h.get("X-Robots-Tag"), "noindex")
            state["pending"] = []
            s, h, b = self.get("/before-you-launch/%s.json" % FALLS)
            self.assertEqual(json.loads(b)["pending"], [], "a pending answer must not be served from cache")
            self.assertEqual(h.get("Cache-Control"), "public, max-age=15")
        finally:
            byl_page.resolve_request = real

    def test_cache_isolation_between_public_and_preview(self):
        os.environ["PUBLIC_BYL"] = "1"
        _, h1, b1 = self.get("/before-you-launch/" + FALLS)
        _, h2, b2 = self.get("/before-you-launch/" + FALLS, self.cookie)
        self.assertEqual(b1, b2)
        self.assertEqual(h2.get("X-Robots-Tag"), "index, follow")
        self.assertNotIn("Cookie", h2.get("Vary", ""))
        s, h3, b3 = self.get("/preview/before-you-launch/" + FALLS, self.cookie)
        self.assertEqual(s, 200)
        self.assertEqual(h3.get("Cache-Control"), "no-store")
        self.assertEqual(h3.get("Vary"), "Cookie")
        self.assertIn("noindex", h3.get("X-Robots-Tag"))
        self.assertNotIn(b'rel="canonical"', b3)
        self.assertEqual(self.get("/preview/before-you-launch/" + FALLS)[0], 404)

    def test_rate_limit_429(self):
        os.environ["PUBLIC_BYL"] = "1"
        old = byl_public.PER_IP_LIMIT
        byl_public.PER_IP_LIMIT = 3
        try:
            codes = [self.get("/before-you-launch/byl.css")[0] for _ in range(4)]
            self.assertEqual(codes, [200, 200, 200, 429])
            s, h, b = self.get("/before-you-launch/byl.css")
            self.assertGreaterEqual(int(h.get("Retry-After")), 1)
            self.assertEqual(h.get("Cache-Control"), "no-store")
            self.assertEqual(json.loads(b)["reason"], "rate_limit")
        finally:
            byl_public.PER_IP_LIMIT = old


if __name__ == "__main__":
    unittest.main()
