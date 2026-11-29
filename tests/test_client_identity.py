"""Client identification and global ceilings for the shared rate limiter
(Ed t588u). Production behaviour measured Nov 29, 2026 against our own origin:
Cloudflare sets CF-Connecting-IP and answers 403 to client-supplied copies;
X-Forwarded-For / True-Client-IP / X-Real-IP from a client changed nothing."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

import ramp_finder
import server
import windgrid


def ident(headers=None, peer="10.1.2.3"):
    return server.client_identity(headers or {}, peer)


class ClientIdentity(unittest.TestCase):
    def test_cf_connecting_ip_is_the_client(self):
        self.assertEqual(ident({"CF-Connecting-IP": "203.0.113.5"}), ("203.0.113.5", "cf"))

    def test_cf_wins_over_any_xff_and_other_headers(self):
        h = {"CF-Connecting-IP": "203.0.113.5", "X-Forwarded-For": "9.9.9.9, 8.8.8.8",
             "True-Client-IP": "9.9.9.1", "X-Real-IP": "9.9.9.2"}
        self.assertEqual(ident(h)[0], "203.0.113.5")

    def test_cloudflare_range_client_is_kept_when_it_arrives_in_cf_header(self):
        # WARP / relay egress sits in Cloudflare ranges and is a real visitor.
        self.assertEqual(ident({"CF-Connecting-IP": "104.28.5.5"}), ("104.28.5.5", "cf"))

    def test_forged_leftmost_xff_is_ignored(self):
        h = {"X-Forwarded-For": "1.2.3.4, 203.0.113.7"}
        self.assertEqual(ident(h), ("203.0.113.7", "xff"))
        a = ident({"X-Forwarded-For": "1.1.1.1, 203.0.113.7"})
        b = ident({"X-Forwarded-For": "2.2.2.2, 203.0.113.7"})
        self.assertEqual(a, b)

    def test_private_and_cloudflare_hops_are_skipped_from_the_right(self):
        h = {"X-Forwarded-For": "6.6.6.6, 203.0.113.7, 172.70.1.1, 10.0.0.2, 100.64.0.9"}
        self.assertEqual(ident(h), ("203.0.113.7", "xff"))

    def test_untrusted_headers_are_never_used(self):
        self.assertEqual(ident({"True-Client-IP": "9.9.9.9", "X-Real-IP": "9.9.9.8"}), ("shared", "shared"))

    def test_garbage_and_private_cf_values_are_rejected(self):
        for bad in ("not-an-ip", "10.0.0.1", "127.0.0.1", "169.254.1.1", "999.1.1.1", "::1", "fd00::1", ""):
            self.assertEqual(ident({"CF-Connecting-IP": bad}), ("shared", "shared"), bad)

    def test_ipv6_clients_share_one_bucket_per_64(self):
        a = ident({"CF-Connecting-IP": "2001:db8:1:2:aaaa:bbbb:cccc:dddd"})
        b = ident({"CF-Connecting-IP": "2001:db8:1:2:1111:2222:3333:4444"})
        c = ident({"CF-Connecting-IP": "2001:db8:1:3::1"})
        self.assertEqual(a, ("2001:db8:1:2::/64", "cf"))
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_ipv4_mapped_ipv6_is_unwrapped(self):
        self.assertEqual(ident({"CF-Connecting-IP": "::ffff:203.0.113.5"})[0], "203.0.113.5")

    def test_peer_fallback(self):
        self.assertEqual(ident({}, "127.0.0.1"), ("127.0.0.1", "peer"))
        self.assertEqual(ident({}, "203.0.113.9"), ("203.0.113.9", "peer"))
        # A private peer is Render's own load balancer, not the visitor.
        for p in ("10.1.2.3", "172.16.0.4", "192.168.1.1", ""):
            self.assertEqual(ident({}, p), ("shared", "shared"), p)

    def test_client_ip_from_headers_returns_the_key(self):
        self.assertEqual(server.client_ip_from_headers({"CF-Connecting-IP": "203.0.113.5"}, "10.0.0.1"), "203.0.113.5")


class LimiterPins(unittest.TestCase):
    def test_global_keys_survive_eviction_flood(self):
        lim = server.SlidingWindowLimiter()
        lim.check("G:wind-grid", 5, 60)
        for i in range(8100):
            lim.check("wind-grid:ip%d" % i, 30, 60)
        self.assertIn("G:wind-grid", lim._hits)
        self.assertLessEqual(len(lim._hits), 8100)
        lim.check("byl-assemble", 5, 60)
        for i in range(8100):
            lim.check("x:%d" % i, 30, 60)
        self.assertIn("byl-assemble", lim._hits)


GRID = {"ok": True, "ahead": 0, "u": [], "v": []}


def _req(base, path, headers=None, data=None, method=None):
    req = urllib.request.Request(base + path, headers=dict(headers or {}), data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


class LimiterEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def setUp(self):
        server.API_LIMITS.reset()

    def get(self, path, headers=None):
        return _req(self.base, path, headers)

    def test_rotating_forged_leftmost_xff_cannot_reset_the_budget(self):
        with mock.patch.object(windgrid, "latest_grid", return_value=GRID):
            for i in range(server.API_WIND_GRID_LIMIT):
                h = {"X-Forwarded-For": "198.51.100.%d, 203.0.113.50" % (i + 1)}
                self.assertEqual(self.get("/api/wind-grid", h)[0], 200, i)
            st, h, _ = self.get("/api/wind-grid", {"X-Forwarded-For": "198.51.100.200, 203.0.113.50"})
            self.assertEqual(st, 429)
            self.assertGreaterEqual(int(h.get("Retry-After") or 0), 1)

    def test_other_headers_cannot_pick_the_bucket(self):
        with mock.patch.object(windgrid, "latest_grid", return_value=GRID):
            for i in range(server.API_WIND_GRID_LIMIT):
                h = {"CF-Connecting-IP": "203.0.113.60", "True-Client-IP": "9.9.9.%d" % i, "X-Real-IP": "8.8.8.%d" % i}
                self.assertEqual(self.get("/api/wind-grid", h)[0], 200, i)
            h = {"CF-Connecting-IP": "203.0.113.60", "True-Client-IP": "7.7.7.7"}
            self.assertEqual(self.get("/api/wind-grid", h)[0], 429)

    def test_shared_bucket_is_generous(self):
        # No CF header, loopback peer is the client in tests, so force shared via a private peer.
        with mock.patch.object(windgrid, "latest_grid", return_value=GRID), \
                mock.patch.object(server.Handler, "_client_identity", return_value=("shared", "shared")):
            n = server.API_WIND_GRID_LIMIT * server.SHARED_BUCKET_MULTIPLIER
            n = min(n, server.API_GLOBAL_CEILINGS["wind-grid"][0] - 1)
            for i in range(n):
                self.assertEqual(self.get("/api/wind-grid")[0], 200, i)

    def test_shared_networks_many_requests_under_the_per_client_limit(self):
        with mock.patch.object(windgrid, "latest_grid", return_value=GRID):
            for i in range(server.API_WIND_GRID_LIMIT):
                self.assertEqual(self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.70"})[0], 200)

    def test_global_ceiling_blocks_everyone_with_retry_after(self):
        ceilings = dict(server.API_GLOBAL_CEILINGS, **{"wind-grid": (5, 60)})
        with mock.patch.object(windgrid, "latest_grid", return_value=GRID), \
                mock.patch.object(server, "API_GLOBAL_CEILINGS", ceilings):
            for i in range(5):
                self.assertEqual(self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.%d" % (80 + i)})[0], 200)
            st, h, body = self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.99"})
            self.assertEqual(st, 429)
            self.assertGreaterEqual(int(h.get("Retry-After") or 0), 1)
            self.assertEqual(json.loads(body)["reason"], "rate_limit")
            # Other routes are unaffected by this route's ceiling.
            self.assertEqual(self.get("/api/health", {"CF-Connecting-IP": "203.0.113.99"})[0], 200)

    def test_client_over_its_own_limit_does_not_spend_the_global_ceiling(self):
        ceilings = dict(server.API_GLOBAL_CEILINGS, **{"wind-grid": (server.API_WIND_GRID_LIMIT + 2, 60)})
        with mock.patch.object(windgrid, "latest_grid", return_value=GRID), \
                mock.patch.object(server, "API_GLOBAL_CEILINGS", ceilings):
            for _ in range(server.API_WIND_GRID_LIMIT):
                self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.120"})
            for _ in range(20):  # hammering from one client: 429 on its own limit
                self.assertEqual(self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.120"})[0], 429)
            # Room left for two other visitors.
            self.assertEqual(self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.121"})[0], 200)
            self.assertEqual(self.get("/api/wind-grid", {"CF-Connecting-IP": "203.0.113.122"})[0], 200)

    def test_default_ceilings_exceed_per_client_limits_by_a_wide_margin(self):
        c = server.API_GLOBAL_CEILINGS
        self.assertGreaterEqual(c["wind-grid"][0], server.API_WIND_GRID_LIMIT * 20)
        self.assertGreaterEqual(c["wind-stations"][0], server.API_WIND_GRID_LIMIT * 20)
        self.assertGreaterEqual(c["radar-meta"][0], server.API_RADAR_META_LIMIT * 20)
        import byl_public
        self.assertGreaterEqual(c["byl-public"][0], byl_public.PER_IP_LIMIT * 10)
        self.assertGreaterEqual(c["radar-tile"][0], server.API_TILE_LIMIT * 5)

    def test_byl_public_429_is_unchanged(self):
        import byl_public
        # Per-client BYL limit still trips with Retry-After through the shared limiter.
        seen = []
        for _ in range(byl_public.PER_IP_LIMIT):
            ok, _r = server.API_LIMITS.check("byl-public:203.0.113.130", byl_public.PER_IP_LIMIT, byl_public.PER_IP_WINDOW)
            seen.append(ok)
        self.assertTrue(all(seen))
        ok, retry = server.API_LIMITS.check("byl-public:203.0.113.130", byl_public.PER_IP_LIMIT, byl_public.PER_IP_WINDOW)
        self.assertFalse(ok)
        self.assertGreaterEqual(retry, 1)
        self.assertEqual((byl_public.PER_IP_LIMIT, byl_public.PER_IP_WINDOW), (180, 60))
        self.assertEqual((byl_public.ASSEMBLE_LIMIT, byl_public.ASSEMBLE_WINDOW), (600, 60))

    def test_photo_submit_global_ceiling(self):
        import photos
        with mock.patch.object(server, "SUBMIT_GLOBAL_LIMIT", 1), \
                mock.patch.object(photos, "uploads_available", return_value=True), \
                mock.patch.object(photos, "handle_submit", return_value=(400, {"ok": False, "error": "x"})):
            first = _req(self.base, "/api/photos/submit", {"Content-Type": "application/json",
                         "Origin": self.base, "CF-Connecting-IP": "203.0.113.140"}, b"{}", "POST")
            self.assertNotEqual(first[0], 429)
            st, h, body = _req(self.base, "/api/photos/submit", {"Content-Type": "application/json",
                               "Origin": self.base, "CF-Connecting-IP": "203.0.113.141"}, b"{}", "POST")
            self.assertEqual(st, 429)
            self.assertGreaterEqual(int(h.get("Retry-After") or 0), 1)

    def test_feedback_submit_global_ceiling_and_per_client_limit_still_apply(self):
        import feedback
        feedback.reset_rate()
        with mock.patch.object(server, "SUBMIT_GLOBAL_LIMIT", 1):
            first = _req(self.base, "/api/feedback", {"Content-Type": "application/json",
                         "Origin": self.base, "CF-Connecting-IP": "203.0.113.150"}, b"{}", "POST")
            self.assertEqual(first[0], 400)  # empty message: validated, nothing stored
            st, _h, _b = _req(self.base, "/api/feedback", {"Content-Type": "application/json",
                              "Origin": self.base, "CF-Connecting-IP": "203.0.113.151"}, b"{}", "POST")
            self.assertEqual(st, 429)
        # Identity reaches the feedback limiter as the CF key, not a forged XFF.
        seen = []
        real = feedback.submit
        with mock.patch.object(feedback, "submit", side_effect=lambda d, ip, ua="": (seen.append(ip), (400, {"ok": False, "error": "x"}))[1]):
            _req(self.base, "/api/feedback", {"Content-Type": "application/json", "Origin": self.base,
                 "CF-Connecting-IP": "203.0.113.152", "X-Forwarded-For": "1.2.3.4"}, b"{}", "POST")
        self.assertEqual(seen, ["203.0.113.152"])


class RampNoticeLandmarks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ramp_finder.load_data()

    def test_every_aside_on_every_detail_page_has_a_unique_name(self):
        import re
        pages = 0
        for rec in self.data["records"]:
            html = ramp_finder.render_detail(self.data, rec)
            names = re.findall(r"<aside\b[^>]*>", html)
            labels = []
            for tag in names:
                m = re.search(r'aria-label="([^"]+)"', tag)
                self.assertIsNotNone(m, tag)
                labels.append(m.group(1))
            self.assertEqual(len(labels), len(set(labels)), (rec.get("slug"), labels))
            pages += 1
        self.assertGreater(pages, 50)

    def test_duplicate_notice_labels_get_numbered_names(self):
        ns = [{"category": "current_dated_notice", "label": "Dated notice", "text": "a"},
              {"category": "current_dated_notice", "label": "Dated notice", "text": "b"},
              {"category": "standing_caution", "label": "Caution", "text": "c"}]
        out = ramp_finder.notice_html(ns, {})
        self.assertIn('aria-label="Dated notice (1)"', out)
        self.assertIn('aria-label="Dated notice (2)"', out)
        self.assertIn('aria-label="Caution"', out)


if __name__ == "__main__":
    unittest.main()
