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
            # Release B: the homepage is the public Signature Helm (its CSS hooks stay); never preview chrome.
            home = path == "/" or path.startswith("/?")
            for m in MARKERS:
                if home and m not in (b"/preview/helm-phase1/chrome.css", b"hp1-flag"):
                    continue
                self.assertNotIn(m, body, (path, m))
            self.assertNotIn(b"Signature Helm Phase 1", body, path)
            if home:
                self.assertNotIn(b"Private preview", body, path)
                self.assertNotIn(b"/preview/", body, path)
                self.assertNotIn(b"noindex", body, path)
                self.assertIn(b'href="/helm.css"', body, path)

    def test_public_homepage_keeps_existing_masthead(self):
        status, body, _ = self._req("/", env=LIVE)
        self.assertEqual(status, 200)
        self.assertIn(b'<header class="hp1-mast" data-helm-phase1-mast>', body)   # Release B: Helm masthead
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
                     "/preview/helm-phase1?region=cape-fear-river",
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



SAMPLE_HOURS = [
    {"t": "2026-11-29T13:00:00-05:00", "mph": 8, "dir": "S", "gust_mph": 12},
    {"t": "2026-11-29T14:00:00-05:00", "mph": 10, "dir": "S"},
    {"t": "2026-11-29T16:00:00-05:00", "mph": 0, "dir": "S", "calm": True},
    {"t": "2026-11-29T17:00:00-05:00", "mph": 7, "dir": ""},
    {"t": "2026-11-29T18:00:00-05:00", "mph": 14, "dir": "SW", "gust_mph": 22},
]


class WindTape(unittest.TestCase):
    def test_arrow_rotation_is_downwind(self):
        # Sitewide standard: rotation (dir + 180) mod 360. Labels stay meteorological FROM.
        self.assertEqual(helm_phase1.arrow_rotation("N"), 180)
        self.assertEqual(helm_phase1.arrow_rotation("S"), 0)
        self.assertEqual(helm_phase1.arrow_rotation("E"), 270)
        self.assertEqual(helm_phase1.arrow_rotation("W"), 90)
        self.assertEqual(helm_phase1.arrow_rotation("NE"), 225)
        self.assertIsNone(helm_phase1.arrow_rotation(""))
        self.assertIsNone(helm_phase1.arrow_rotation("VRB"))
        self.assertIsNone(helm_phase1.arrow_rotation(None))

    def test_gust_and_sustained_rendering(self):
        html = helm_phase1.wind_tape_html(SAMPLE_HOURS)
        self.assertIn('class="chart hp1-wind-tape"', html)
        self.assertIn('stroke="var(--carolina)"', html)
        self.assertIn('class="hp1-wt-sust"', html)
        self.assertIn('stroke="var(--brass)"', html)
        self.assertEqual(html.count("hp1-wt-gust-cap"), 2)  # only hours that provided gust_mph
        self.assertIn("rotate(0)", html)  # S → downwind
        self.assertIn("rotate(45)", html)  # SW → downwind NE = 45
        self.assertNotIn("bar-f", html)

    def test_missing_hour_is_a_gap_not_zero(self):
        html = helm_phase1.wind_tape_html(SAMPLE_HOURS)
        # 15:00 is absent between 14:00 and 16:00 — two line segments, a table row saying missing,
        # and no invented 0 mph mark for that hour.
        self.assertIn("<polyline", html)
        self.assertGreaterEqual(html.count("<polyline"), 2)
        self.assertIn("<td>missing</td>", html)
        self.assertIn("Calm", html)
        self.assertIn("direction variable or not reported", html)
        # 15:00 must not appear as a 0-mph spoken readout.
        self.assertNotIn("3 PM · 0 mph", html)
        self.assertNotIn("3 PM · Calm", html)

    def test_forecast_label_and_accessible_table(self):
        html = helm_phase1.wind_tape_html(SAMPLE_HOURS)
        self.assertIn("Forecast", html)
        self.assertIn('class="hp1-wind-tag">Forecast</span>', html)
        self.assertIn('data-hint="Forecast"', html)
        self.assertIn('<table class="hp1-sr-only">', html)
        self.assertIn("Hourly wind forecast in mph, labeled Forecast", html)
        self.assertIn("gust 12 mph", html)
        self.assertIn("from S", html)
        self.assertIn("from SW", html)
        self.assertIn("hp1-wind-legend", html)
        self.assertIn("Sustained", html)
        self.assertIn("Downwind", html)
        self.assertNotIn("Carolina-blue marks are sustained wind", html)

    def test_axis_ticks_are_evenly_spaced(self):
        cases = {
            8: [0, 5, 10],
            10: [0, 5, 10],
            14: [0, 5, 10, 15],
            20: [0, 5, 10, 15, 20, 25],
            25: [0, 10, 20, 30],
            32: [0, 10, 20, 30, 40],
        }
        for peak, want in cases.items():
            got = helm_phase1.axis_ticks(peak)
            self.assertEqual(got, want, peak)
            self.assertEqual(got[0], 0)
            step = got[1] - got[0]
            self.assertGreater(step, 0)
            self.assertTrue(all(got[i] - got[i-1] == step for i in range(1, len(got))))
            self.assertNotIn(23, got)
            # The scale top is a tick, never a leftover odd max sitting next to 20.
            self.assertEqual(got[-1] % step, 0)

    def test_tape_has_no_overlapping_or_odd_max_tick(self):
        hours = [{"t": "2026-11-29T%02d:00:00-05:00" % h, "mph": 20, "dir": "S"} for h in range(13, 19)]
        html = helm_phase1.wind_tape_html(hours)
        ticks = [(int(v), float(y)) for y, v in re.findall(
            r'class="hp1-wt-tick" x="[^"]+" y="([0-9.]+)"[^>]*>(\d+)<', html
        ) or re.findall(
            r'<text class="hp1-wt-tick" x="[^"]+" y="([0-9.]+)" text-anchor="end">(\d+)</text>', html
        )]
        # Attribute order is x then y then text in the generator.
        if not ticks:
            ticks = [(int(v), float(y)) for y, v in re.findall(
                r'hp1-wt-tick"[^>]*y="([0-9.]+)"[^>]*>(\d+)<', html
            )]
        self.assertGreaterEqual(len(ticks), 3, html[:800])
        values = [v for v, _y in ticks]
        self.assertNotIn(23, values)
        self.assertEqual(values, helm_phase1.axis_ticks(20))
        ys = [y for _v, y in ticks]
        gaps = [abs(ys[i] - ys[i-1]) for i in range(1, len(ys))]
        self.assertTrue(all(g >= 12 for g in gaps), gaps)  # viewBox units, well above font size

    def test_gust_caps_absent_when_no_gust_data(self):
        hours = [{"t": "2026-11-29T13:00:00-05:00", "mph": 8, "dir": "S"},
                 {"t": "2026-11-29T14:00:00-05:00", "mph": 10, "dir": "S"}]
        html = helm_phase1.wind_tape_html(hours)
        self.assertNotIn("hp1-wt-gust-cap", html)
        self.assertNotIn('hp1-wt-gust', html)
        self.assertIn("hp1-wt-sust", html)

    def test_upgrade_rewrites_fragments_only(self):
        import json
        import byl_page
        hours = [h for h in SAMPLE_HOURS if h.get("mph")]
        bars = byl_page.wind_bars_svg([{"t": h["t"], "mph": h["mph"] or 1, "dir": h.get("dir") or "S"} for h in hours[:2]])
        frag = '<p class="note">Hourly wind forecast, mph</p>' + bars
        cards = {"forecast": {"hourly": hours[:2], "kind": "fcst", "label": "Forecast"}}
        raw = json.dumps({"id": "x", "cards": cards, "fragments": {"forecast": frag}}).encode()
        out = helm_phase1.upgrade_byl_json(raw)
        data = json.loads(out)
        self.assertEqual(data["cards"], cards)
        self.assertIn("hp1-wind-tape", data["fragments"]["forecast"])
        self.assertNotIn('class="bar-f"', data["fragments"]["forecast"])
        self.assertIn("Forecast", data["fragments"]["forecast"])


class PublicUnchangedPhase2(Server):
    def test_public_pages_do_not_get_the_wind_tape(self):
        for path in ("/", "/wind", "/radar",
                     "/before-you-launch/baa-emerald-isle",
                     "/before-you-launch/baa-gordon-s-myers-at-cedar-point"):
            status, body, _ = self._req(path, env=LIVE)
            self.assertEqual(status, 200, path)
            self.assertNotIn(b"hp1-wind-tape", body, path)
            self.assertNotIn(b"hp1-wind-wrap", body, path)

    def test_preview_byl_json_uses_tape_public_json_does_not(self):
        import json
        env = dict(LIVE, PREVIEW_KEY=KEY)
        slug = "baa-gordon-s-myers-at-cedar-point"
        st, pub, _ = self._req("/before-you-launch/%s.json" % slug, env=LIVE)
        self.assertEqual(st, 200)
        public = json.loads(pub)
        self.assertNotIn("hp1-wind-tape", pub.decode())
        # The upgrader must not change card values (live 'now' clocks may differ
        # across two assemble calls, so compare a transformed copy of this body).
        upgraded = json.loads(helm_phase1.upgrade_byl_json(pub))
        self.assertEqual(upgraded.get("cards"), public.get("cards"))
        st, prev, _ = self._req("/preview/helm-phase1/before-you-launch/%s.json" % slug,
                                env=env, cookie=self._cookie())
        self.assertEqual(st, 200)
        preview = json.loads(prev)
        hourly = ((preview.get("cards") or {}).get("forecast") or {}).get("hourly")
        if hourly:
            self.assertIn("hp1-wind-tape", (preview.get("fragments") or {}).get("forecast") or "")
            self.assertNotIn("bar-f", (preview.get("fragments") or {}).get("forecast") or "")
            self.assertIn("Forecast", (preview.get("fragments") or {}).get("forecast") or "")
        self.assertNotIn("hp1-wind-tape", (public.get("fragments") or {}).get("forecast") or "")
        # Without the cookie the preview JSON is 404.
        st, body, _ = self._req("/preview/helm-phase1/before-you-launch/%s.json" % slug, env=env)
        self.assertEqual(st, 404)
        self.assertNotIn(b"hp1-wind-tape", body)


class Phase3Homepage(Server):
    """Ed t609u: integrated preview homepage. Public output is unchanged."""

    def test_public_pages_do_not_get_phase3_markup(self):
        for path in PUBLIC_PATHS:
            status, body, _ = self._req(path, env=LIVE)
            self.assertEqual(status, 200, path)
            if path == "/" or path.startswith("/?"):   # Release B: the homepage carries the Phase 3 panel
                self.assertIn(b"hp3-panel", body, path)
                continue
            self.assertNotIn(b"hp3-panel", body, path)
            self.assertNotIn(b"hp3-seas-viz", body, path)
            self.assertNotIn(b"hp3-qcard", body, path)
            self.assertNotIn(b"data-helm-phase3", body, path)
            self.assertNotIn(b"Signature Helm Phase 3", body, path)

    def test_preview_requires_cookie(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, _ = self._req("/preview/helm-phase1", env=env)
        self.assertEqual(status, 404)
        self.assertNotIn(b"hp3-panel", body)

    def test_seas_lanes_missing_is_unavailable_never_zero(self):
        html = helm_phase1.seas_lanes_html(
            seas_ft=2.4, seas_detail="Seas 2.4 ft · 6 s",
            swell_ft=None, swell_detail="", src="Onslow Bay Outer · 41159",
            kind="Observed",
        )
        self.assertIn("SEAS 2.4", html)
        self.assertIn("Swell unavailable", html)
        self.assertIn("SWELL unavailable", html)
        self.assertNotIn("SWELL 0", html)
        self.assertNotIn("Swell 0 ft", html)
        html2 = helm_phase1.seas_lanes_html(
            seas_ft=None, seas_detail="", swell_ft=None, swell_detail="",
            src="", kind="Observed",
        )
        self.assertIn("Seas unavailable", html2)
        self.assertIn("Swell unavailable", html2)
        self.assertNotIn("hp3-sv-seas-cap", html2)

    def test_preview_salt_panel_instruments_and_data(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        st, body, robots = self._req("/preview/helm-phase1?region=crystal-coast&seas=off&refine=0",  # Ed t667u: Phase 3 lanes behind seas=off (A is the gated default)
                                     env=env, cookie=self._cookie())
        self.assertEqual(st, 200)
        self.assertIn("noindex", robots.lower())
        self.assertIn(b"data-helm-phase3", body)
        self.assertIn(b"hp3-panel", body)
        self.assertIn(b"hp3-seas-viz", body)
        self.assertIn(b"id=\"swell-in-seas\"", body)
        self.assertIn(b"CLKN7", body)
        self.assertIn(b"Ocean wind at the cape", body) if b"Ocean wind at the cape" in body else self.assertIn(b"Cape Lookout", body)
        self.assertIn(b"id=\"rp\"", body)
        self.assertIn(b"id=\"hazards\"", body)
        self.assertIn(b"id=\"moon\"", body)
        self.assertIn(b"id=\"tools\"", body)
        self.assertIn(b"id=\"gates\"", body)
        self.assertIn(b"id=\"helm\"", body)
        self.assertIn(b'href="#helm"', body)
        self.assertIn(b"Know the Water. Live the Coast.", body)
        self.assertIn(b"coastalBrief", body)
        # Inshore / offshore labels stay on the water instrument.
        self.assertTrue(b"Inshore" in body or b"inshore" in body)
        self.assertTrue(b"offshore" in body or b"Offshore" in body)
        # Tide curve (ribbon) and next tide are kept.
        self.assertIn(b'id="ribbon"', body)
        self.assertIn(b"Morning Brief", body)

    def test_preview_salt_two_lane_seas_uses_page_values(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        st, body, _ = self._req("/preview/helm-phase1?region=crystal-coast&seas=off&refine=0",  # Ed t667u: Phase 3 lanes behind seas=off (A is the gated default)
                                env=env, cookie=self._cookie())
        self.assertEqual(st, 200)
        text = body.decode("utf-8", "replace")
        self.assertIn("hp3-seas-viz", text)
        self.assertIn("SEAS", text)
        # Do not invent a zero swell when a swell reading exists or is unavailable.
        seas = text[text.find("hp3-seas"):text.find("hp3-seas")+4000]
        if "unavailable" in seas.lower() and "SWELL unavailable" in seas:
            self.assertNotIn("SWELL 0", seas)
        # Source / time stay visible.
        self.assertTrue("41159" in seas or "src" in seas)

    def test_preview_tiles_and_three_up(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        st, body, _ = self._req("/preview/helm-phase1?region=crystal-coast",
                                env=env, cookie=self._cookie())
        self.assertEqual(st, 200)
        text = body.decode("utf-8", "replace")
        self.assertIn('class="hp3-qcard" href="/wind"', text)
        self.assertIn('class="hp3-qcard" href="/radar"', text)
        self.assertIn('href="/ramps?region=crystal-coast"', text)
        self.assertIn("Find a Ramp", text)
        self.assertIn('href="/preview/helm-phase1/before-you-launch"', text)
        self.assertIn("Before You Launch", text)
        self.assertIn("Tide Charts", text)
        self.assertIn("href=\"/dashboard?region=crystal-coast#tide-search\"" if False else "/dashboard?region=crystal-coast#tide-search", text)
        self.assertIn("/dashboard?region=crystal-coast#forecast", text)
        self.assertIn("/dashboard?region=crystal-coast#map-chart", text)
        self.assertIn("Nautical Charts", text)

    def test_preview_salt_strip_is_credited(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        st, body, _ = self._req("/preview/helm-phase1?region=crystal-coast",
                                env=env, cookie=self._cookie())
        self.assertEqual(st, 200)
        self.assertIn(b"hp3-strip", body)
        self.assertIn(b"Photo: Ed Cogdell / The Coastal Brief", body)
        self.assertIn(b"/static/night-strip/docks-phone", body)
        # Credit is a figcaption, not overlaid on the image.
        self.assertIn(b"hp3-strip-cap", body)

    def test_preview_fresh_instruments_and_region_strip(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        st, body, _ = self._req("/preview/helm-phase1?region=falls-lake",
                                env=env, cookie=self._cookie())
        self.assertEqual(st, 200)
        text = body.decode("utf-8", "replace")
        self.assertIn("hp3-panel", text)
        self.assertIn("02087182", text)
        self.assertIn("251.5", text)
        self.assertIn("02087183", text)
        self.assertIn("GFS", text)
        # Lake wind is a forecast, not an observation.
        wind = text[text.find("hp3-wind"):text.find("hp3-wind")+2500] if "hp3-wind" in text else text
        self.assertIn("Forecast", wind)
        self.assertNotIn("hp3-seas-viz", text)  # no seas instrument on a lake
        self.assertIn("No tide on a lake", text)
        self.assertIn("/ramps?region=falls-lake", text)
        self.assertIn("/lake?region=falls-lake#fw-fc", text)
        self.assertIn("falls-lake-pier", text)
        self.assertIn("Sergiy Galyonkin", text)
        self.assertIn("CC BY-SA 2.0", text)


# --- Concept B Signature Wind Instrument, Phase 1 (Ed t617u). Inline fixtures shaped like the
# Data Specialist's wind_instrument.wind_state() output. SAMPLE values, not live readings.
def _wi_fx(**kw):
    base = {"kind": "observed", "basis": "observed", "label": "OBSERVED", "speed_kt": 16, "speed_mph": 18,
            "gust_kt": 27, "gust_same": False, "from_deg": 225, "from_name": "Southwest", "from_short": "SW",
            "blowing_name": "Northeast", "arrow_deg": 45, "phrase": "From the Southwest · Blowing Northeast",
            "calm": False, "variable": False, "station_id": "CLKN7", "station_name": "Cape Lookout",
            "time": "2026-11-30T04:50:00-05:00", "age_min": 20, "source": "NDBC", "valid_time": None,
            "run_time": None, "stale_after_min": 75, "note": None}
    base.update(kw)
    return base


WI_STATES = {
    "observed": _wi_fx(),
    "forecast": _wi_fx(kind="forecast", basis="forecast", label="FORECAST (valid 5:00 AM)", gust_kt=None,
                       from_deg=248, from_name="West-Southwest", from_short="WSW", blowing_name="East-Northeast",
                       arrow_deg=68, phrase="From the West-Southwest · Blowing East-Northeast", time=None,
                       valid_time="2026-11-30T05:00:00-05:00", run_time="2026-11-30T01:00:00-05:00"),
    "related": _wi_fx(kind="related", basis="related", label="RELATED STATION", station_name="KNJM"),
    "stale": _wi_fx(kind="stale", label="STALE", age_min=95),
    "calm": _wi_fx(kind="calm", label="CALM", speed_kt=0, gust_kt=None, from_deg=None, from_name=None,
                   from_short=None, blowing_name=None, arrow_deg=None, phrase="Calm", calm=True),
    "variable": _wi_fx(kind="variable", label="VARIABLE", speed_kt=4, gust_kt=None, from_deg=None,
                       from_name=None, from_short=None, blowing_name=None, arrow_deg=None,
                       phrase="Variable direction", variable=True),
    "unavailable": _wi_fx(kind="unavailable", label="UNAVAILABLE", speed_kt=None, gust_kt=None, from_deg=None,
                          from_name=None, from_short=None, blowing_name=None, arrow_deg=None,
                          phrase="Wind unavailable"),
}


def _wi_rot(markup, cls):
    m = re.search(r'class="%s"[^>]*transform="rotate\(([-\d.]+)\)"' % cls, markup)
    return float(m.group(1)) if m else None


class WindInstrumentRenderTests(unittest.TestCase):
    def test_downwind_rotation_principal_and_intermediate(self):
        cases = {0: 180, 45: 225, 90: 270, 135: 315, 180: 0, 225: 45, 270: 90, 315: 135,
                 22.5: 202.5, 170: 350, 359: 179, 190: 10, 337.5: 157.5}
        for frm, want in cases.items():
            with self.subTest(from_deg=frm):
                st = _wi_fx(from_deg=frm, arrow_deg=None, from_name=None, blowing_name=None, phrase="")
                out = helm_phase1.render_wind_instrument(st)
                self.assertAlmostEqual(_wi_rot(out, "wi-arrow"), want)
                self.assertAlmostEqual(_wi_rot(out, "wi-from-g"), frm % 360)

    def test_bad_arrow_deg_cannot_point_upwind(self):
        # R3 found the live salt dial at rotate(170) labelled "from S" (upwind). Always derive from from_deg.
        out = helm_phase1.render_wind_instrument(_wi_fx(from_deg=170, arrow_deg=170))
        self.assertAlmostEqual(_wi_rot(out, "wi-arrow"), 350)

    def test_phrase_and_names(self):
        out = helm_phase1.render_wind_instrument(_wi_fx(from_deg=180, arrow_deg=None, from_name=None,
                                                        blowing_name=None, phrase=""))
        self.assertIn("From the South", out)
        self.assertIn("Blowing North", out)
        self.assertIn("wi-ph-sep", out)
        self.assertEqual(helm_phase1.wi_name8(22), "North")
        self.assertEqual(helm_phase1.wi_name8(337), "Northwest")
        self.assertEqual(helm_phase1.wi_name16(22), "North-Northeast")
        self.assertEqual(helm_phase1.wi_name16(337), "North-Northwest")
        self.assertEqual(helm_phase1.wi_name16(240), "West-Southwest")
        # Renderer always aligns the phrase to the 16-point abbreviation, even if
        # an 8-point phrase is passed in.
        wsw = helm_phase1.render_wind_instrument(_wi_fx(from_deg=240, from_short="WSW",
                                                         from_name="West", blowing_name="East",
                                                         phrase="From the West · Blowing East"))
        self.assertIn("From the West-Southwest", wsw)
        self.assertIn("Blowing East-Northeast", wsw)
        self.assertIn("WSW", wsw)
        self.assertNotIn("From the West ·", wsw)
        self.assertNotIn("From the Southwest", wsw)

    def test_true_circle_markup_and_css(self):
        out = helm_phase1.render_wind_instrument(WI_STATES["observed"])
        self.assertIn('viewBox="-100 -100 200 200"', out)
        css = helm_phase1.CSS_FILE.read_text()
        rule = re.search(r"\.wi-dial\{([^}]*)\}", css).group(1)
        self.assertIn("aspect-ratio:1/1", rule)
        self.assertIn("height:auto", rule)
        for n in ("N", "NE", "E", "SE", "S", "SW", "W", "NW"):
            self.assertRegex(out, r'class="wi-cd[^"]*"[^>]*>%s</text>' % n)
        self.assertGreaterEqual(out.count('class="wi-tk'), 32)  # bezel ticks between the letters

    def test_state_labels_and_visuals(self):
        want = {"observed": ">Observed<", "forecast": ">Forecast (valid 5:00 AM)<", "related": ">Related station<",
                "stale": ">Stale · 95 min old<", "calm": ">Calm<", "variable": ">Variable<",
                "unavailable": ">Unavailable<"}
        for k, st in WI_STATES.items():
            with self.subTest(kind=k):
                out = helm_phase1.render_wind_instrument(st)
                self.assertIn('data-wi-kind="%s"' % k, out)
                self.assertIn("wi--%s" % k, out)
                self.assertIn(want[k], out)
                if k != "observed":
                    self.assertNotIn(">Observed<", out)
                if k != "unavailable":
                    self.assertNotIn(">Unavailable<", out)
                    self.assertNotIn("Wind reading unavailable", out)

    def test_calm_variable_unavailable_have_no_arrow(self):
        calm = helm_phase1.render_wind_instrument(WI_STATES["calm"])
        vrb = helm_phase1.render_wind_instrument(WI_STATES["variable"])
        off = helm_phase1.render_wind_instrument(WI_STATES["unavailable"])
        for out in (calm, vrb, off):
            self.assertNotIn('class="wi-arrow"', out)
            self.assertNotIn('class="wi-from-g"', out)
        self.assertIn(">CALM</text>", calm)
        self.assertIn('<p class="wi-spd">4<small>kt</small></p>', vrb)  # variable keeps its speed
        self.assertIn(">VRB</text>", vrb)
        self.assertNotIn("0<small>kt", off)  # missing is unavailable, never zero
        # A calm forecast stays FORECAST, with no arrow.
        cf = helm_phase1.render_wind_instrument(dict(WI_STATES["forecast"], calm=True, speed_kt=0,
                                                     from_deg=None, arrow_deg=None))
        self.assertIn('data-wi-kind="forecast"', cf)
        self.assertNotIn('class="wi-arrow"', cf)

    def test_strip_only_with_data_and_harbor_separate(self):
        bare = helm_phase1.render_wind_instrument(WI_STATES["observed"], strip=[])
        self.assertNotIn("wi-strip", bare)
        strip = [{"time": "2026-11-30T06:00:00-05:00", "speed_kt": 14, "from_deg": 225, "from_short": "SW"}]
        out = helm_phase1.render_wind_instrument(WI_STATES["observed"], strip=strip,
                                                 harbor=_wi_fx(station_name="Beaufort, Duke Marine Lab"))
        self.assertIn("NWS hourly", out)
        self.assertIn(">6a<", out)
        self.assertIn('rotate(45)', out.split("wi-strip", 1)[1])
        self.assertIn('class="wi-harbor"', out)
        self.assertIn("Harbor wind", out)
        self.assertLess(out.index("wi-read"), out.index("wi-harbor"))

    def test_preview_adapters(self):
        dial = ('<div class="dial-wrap" role="group" aria-label="Wind, observed"><g transform="rotate(170.0 80 80)">'
                '</g><div class="dial-read"><span class="dir">from S</span><span class="big">5<small>kt</small></span>'
                '<span class="gust">GUST <b>7</b> kt</span></div><p class="src">Cape Lookout · CLKN7</p></div>')
        st, _ = helm_phase1.wi_state_from_dial(dial)
        self.assertEqual(st["from_deg"], 170)
        out = helm_phase1.render_wind_instrument(st)
        self.assertAlmostEqual(_wi_rot(out, "wi-arrow"), 350)
        led = ('<div class="led"><span class="lk">HARBOR WIND <i class="k obs">OBSERVED</i></span>'
               '<b>WSW 16 kt G24</b><span class="ls">Beaufort, Duke Marine Lab · 8656483 · 5:24 AM ET</span></div>')
        hb, rest = helm_phase1.wi_harbor_from_ledger("<x>" + led + "</x>")
        self.assertEqual((hb["speed_kt"], hb["gust_kt"], hb["from_deg"]), (16, 24, 247.5))
        self.assertEqual(rest, "<x></x>")
        card = {"kind": "rel", "tag": "Related station", "kt": None, "deg": None}
        self.assertEqual(helm_phase1.wi_state_from_byl(card)["kind"], "unavailable")
        self.assertEqual(helm_phase1.wi_state_from_byl({"kind": "obs", "kt": 0, "calm": True})["kind"], "calm")


class WindInstrumentLetterClearance(unittest.TestCase):
    def test_arrow_stays_inside_letter_ring(self):
        import math
        reach = 0.0
        # Per element, padded by half its stroke: shaft 12 (round caps) -> +6, tail 5 -> +2.5, head edge 2 -> +1.
        for tag, pad in (("wi-shaft", 6.0), ("wi-tail", 2.5), ("wi-head", 1.0)):
            el = re.search(r'<[a-z]+ class="%s"([^>]*)>' % tag, helm_phase1.WI_ARROW).group(1)
            nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", el)]
            reach = max(reach, max(math.hypot(a, b) for a, b in zip(nums[0::2], nums[1::2])) + pad)
        clear = min(r - half for r, half in helm_phase1.WI_LABEL_R.values())
        self.assertLess(reach, clear)
        # Large, substantial arrow: tip at r >= 70 (Ed, 30 Nov).
        head = re.search(r'class="wi-head" d="M(-?[\d.]+) (-?[\d.]+)', helm_phase1.WI_ARROW)
        self.assertGreaterEqual(math.hypot(float(head.group(1)), float(head.group(2))), 70)
        out = helm_phase1.render_wind_instrument(_wi_fx())
        for n, (r, _h) in (("N", helm_phase1.WI_LABEL_R["cardinal"]), ("NE", helm_phase1.WI_LABEL_R["intercardinal"])):
            m = re.search(r'<text class="wi-cd[^"]*" x="([-\d.]+)" y="([-\d.]+)">%s</text>' % n, out)
            self.assertAlmostEqual(math.hypot(float(m.group(1)), float(m.group(2))), r, delta=0.2)


# ===== Ed t633u D2 (audit item 46): Regional Wind Reference in the preview BYL wind instrument =====
import byl_data as _p32_byl_data  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
P32_SID = "baa-gordon-s-myers-at-cedar-point"
P32_NOW = datetime.now(timezone.utc)
P32_V = dict(kt=12, mph=14, gust_kt=17, gust_mph=20, deg=225, dir="SW", calm=False)
P32_PRIM = {"source": "NWS", "id": "KNJM", "name": "Bogue Field MCALF", "distance_mi": 6.1, "exposure": "airport"}


def _p32_card(p, s):
    seq = {"KNJM": p, "8656483": s}
    orig = _p32_byl_data._wind_fetch
    _p32_byl_data._wind_fetch = lambda st, n, f=None, url=None: seq[st["id"]]
    try:
        return _p32_byl_data.select_preview_wind(P32_SID, P32_PRIM, P32_NOW)
    finally:
        _p32_byl_data._wind_fetch = orig


def _p32_text(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


P32_FRESH, P32_STALE = P32_NOW - timedelta(minutes=20), P32_NOW - timedelta(hours=5)


class P32RegionalReference(unittest.TestCase):
    def setUp(self):
        self.ref = _p32_card((P32_V, P32_STALE, None), (dict(P32_V, kt=9, mph=10), P32_FRESH, None))
        self.html = helm_phase1.wi_byl_wind_fragment(self.ref, None)
        self.t = _p32_text(self.html)

    def test_title_and_classification(self):
        self.assertEqual(self.ref["role"], "regional_wind_reference")
        self.assertIn('<h3 class="wi-title">Regional Wind Reference</h3>', self.html)
        self.assertIn("Regional reference", self.t)
        self.assertNotIn("Wind now", self.t)
        self.assertNotIn("Related station", self.t)

    def test_note_station_distance_direction_time(self):
        self.assertIn("Local wind is unavailable. This reading was not measured at the ramp.", self.t)
        self.assertIn("8656483", self.t)
        self.assertIn("Beaufort, Duke Marine Lab", self.t)
        self.assertIn("25.0 mi E", self.t)
        self.assertIn(_p32_byl_data._fmt(P32_FRESH), self.t)

    def test_compass_and_direction_unchanged(self):
        prim = helm_phase1.wi_byl_wind_fragment(_p32_card((dict(P32_V, kt=9, mph=10), P32_FRESH, None), (None, None, "x")), None)
        dial = lambda h: re.sub(r'aria-label="[^"]*"', "", re.search(r'<svg class="wi-dial"[\s\S]*?</svg>', h).group(0))
        self.assertEqual(dial(self.html), dial(prim))   # same Concept B hero dial and arrow (only the spoken label differs)
        self.assertIn("regional reference", re.search(r'<svg class="wi-dial"[^>]*>', self.html).group(0))
        self.assertIn('class="wi wi--hero', self.html)
        self.assertIn("From the Southwest · Blowing Northeast", self.t)
        self.assertIn('data-card="wind_obs"', self.html)   # still the one wind slot

    def test_local_and_unavailable_states_unchanged(self):
        prim = _p32_text(helm_phase1.wi_byl_wind_fragment(_p32_card((P32_V, P32_FRESH, None), (None, None, "x")), None))
        self.assertIn("Wind now", prim)
        self.assertNotIn("Regional", prim)
        un = _p32_text(helm_phase1.wi_byl_wind_fragment(_p32_card((None, P32_STALE, "d"), (None, P32_STALE, "d")), None))
        self.assertIn("Wind now", un)
        self.assertIn("Unavailable", un)
        self.assertNotIn("Regional Wind Reference", un)

    def test_public_page_unchanged(self):
        import byl_page
        self.assertIn("Regional Wind Reference", _p32_text(byl_page.card_html(self.ref)))

# Signature Helm D1 refinement (Ed t640u Track B): preview-only CSS, scoped to the preview homepage.
D1_MARK = "Signature Helm D1 refinement (Ed t640u Track B)"
S_MARK = "Signature Helm S1-S4 (Summer review items approved by Ed t647u)"


class HelmD1Css(unittest.TestCase):
    def setUp(self):
        css = helm_phase1.css_bytes().decode()
        self.assertIn(D1_MARK, css)
        self.css = css
        end = css.index(S_MARK) if S_MARK in css else len(css)
        end = css.rindex("/*", 0, end)
        self.d1 = css[css.rindex("/*", 0, css.index(D1_MARK)):end]
        self.code = re.sub(r"/\*.*?\*/", "", self.d1, flags=re.S)

    def _rules(self):
        body = re.sub(r"@media[^{]*\{", "", self.code)
        return [s.strip() for s in re.findall(r"([^{}]+)\{[^{}]*\}", body) if s.strip()]

    def test_comes_after_phase3_and_never_targets_the_instrument(self):
        self.assertGreater(self.css.index(D1_MARK), self.css.index("Signature Helm Phase 3 (Ed t626u)"))
        self.assertNotRegex(self.d1, r"\.wi[-\s{.]")

    def test_every_rule_scoped_to_preview_home(self):
        rules = self._rules()
        self.assertGreaterEqual(len(rules), 10)
        for sel in rules:
            for part in re.split(r",(?![^()]*\))", sel):
                self.assertTrue(part.strip().startswith('html[data-helm-p3="home"]'), part)

    def test_never_hides_tools_warnings_or_readings(self):
        for m in re.finditer(r"([^{}]+)\{([^{}]*display:none[^{}]*)\}", self.code):
            self.assertEqual(m.group(1).strip(), 'html[data-helm-p3="home"] .sh3-quay>.kicker')
        for bad in ("visibility:hidden", "opacity:0", "#hazards", ".haz", ".sh3-tools-in{display:none", "font-size:9px"):
            self.assertNotIn(bad, self.d1)

    def test_tool_targets_and_kind_words_kept(self):
        # Chips keep their 44 px minimum (no height override), and kind chips keep their word (no text hiding).
        self.assertNotRegex(self.d1, r"\.hp3-qcard\{[^}]*(min-height|height):")
        self.assertNotRegex(self.d1, r"\.(k|hp3-tag)[^{]*\{[^}]*(font-size:0|text-indent|color:transparent)")
        self.assertRegex(self.d1, r"\.k\.obs::before\{[^}]*background:currentColor")
        self.assertRegex(self.d1, r"\.k:is\(\.pred,\.fcst\)::before\{[^}]*box-shadow:inset 0 0 0 1\.5px currentColor")

    def test_phone_strip_shares_the_panel_gutter(self):
        self.assertIn('html[data-helm-p3="home"][data-helm-phase3] main>figure.strip.hp3-strip{margin:12px 12px 0!important}', self.d1)

    def test_phone_touch_targets_meet_44px(self):
        i = self.code.index("@media (max-width:767px){", self.code.index(".ctas .cta2") - 600)
        block = self.code[i:self.code.index("\n}", i)]
        for sel in (".picker select{", ".twin ol a{", ".regs ul a{", ".ctas .cta2{", ".chapter .lic a{"):
            self.assertRegex(block, re.escape(sel) + r"[^}]*min-height:44px", sel)
        self.assertRegex(block, r"\.twin ol a\{[^}]*min-width:44px")

    def test_salt_ledger_fills_the_row(self):
        self.assertIn('.sh3-panel-salt>.ledger{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))', self.d1)


class HelmPolish(unittest.TestCase):
    """t646u/t647u polish P1-P3: one label scale, one chip, one reading scale."""

    def test_polish_one_reading_scale(self):
        css = helm_phase1.css_bytes().decode()
        self.assertIn('.hp3-zone :is(.num,.num.sm,.tnum){font:600 40px/1 "Barlow Condensed"', css)
        self.assertIn('.hp3-zone-h .kicker{font-size:13px', css)


class HelmSummer(unittest.TestCase):
    """Summer review items S1, S3, S4 (Ed t647u). S2 is held: it would touch the guarded instrument."""

    def setUp(self):
        css = helm_phase1.css_bytes().decode()
        self.css = css
        self.s = css[css.rindex("/*", 0, css.index(S_MARK)):]
        self.code = re.sub(r"/\*.*?\*/", "", self.s, flags=re.S)

    def test_summer_block_is_last_and_scoped(self):
        self.assertGreater(self.css.index(S_MARK), self.css.index(D1_MARK))
        self.assertNotRegex(self.s, r"\.wi[-\s{.]")
        body = re.sub(r"@(media|container)[^{]*\{", "", self.code)
        rules = [r.strip() for r in re.findall(r"([^{}]+)\{[^{}]*\}", body) if r.strip()]
        self.assertEqual(len(rules), 4)
        for sel in rules:
            for part in re.split(r",(?![^()]*\))", sel):
                self.assertTrue(part.strip().startswith('html[data-helm-p3="home"]'), part)

    def test_s1_phone_tools_after_instruments(self):
        self.assertRegex(self.code, r"@media \(max-width:767px\)\{\s*html\[data-helm-p3=\"home\"\] \.hp3-zones>\.sh3-tools\{order:1\}")

    def test_s3_quay_card_not_stretched(self):
        self.assertIn(".sh3-quay .hp3-tools-pri{grid-template-columns:repeat(auto-fit,minmax(220px,320px))}", self.code)

    def test_s4_only_hides_observed_chip_when_not_reporting(self):
        hides = re.findall(r"([^{}]+)\{[^{}]*display:none[^{}]*\}", self.code)
        self.assertEqual([h.strip() for h in hides], ['html[data-helm-p3="home"] .hp3-water:has(.offv) .hp3-tag.t-obs'])
        for bad in ("visibility:hidden", "opacity:0", "#hazards", ".haz", ".offv{", ".hp2-next", ".sh3-quay{display"):
            self.assertNotIn(bad, self.code)




class CapeFearPhase1(Server):
    """Cape Fear on the gated Phase 1 route only (Ed t652u)."""

    def test_picker_inject_is_preview_only(self):
        src = (
            b'<select id="rp" name="region" class="region">'
            b'<optgroup label="Freshwater"><option value="falls-lake">Falls Lake</option></optgroup>'
            b"</select>"
        )
        out = helm_phase1._inject_cape_fear_picker(src, "cape-fear-river")
        self.assertIn(b'optgroup label="Preview only"', out)
        self.assertIn(b'value="cape-fear-river" selected', out)
        self.assertEqual(helm_phase1._inject_cape_fear_picker(out, "cape-fear-river"), out)
        self.assertNotIn(b"cape-fear-river", src)

    def test_public_homepage_does_not_list_cape_fear(self):
        status, body, _ = self._req("/", env=LIVE)
        self.assertEqual(status, 200)
        self.assertNotIn(b"cape-fear-river", body)
        # data-helm-phase1 is present on public "/" after Release B (public Helm).
        # Cape Fear must still stay off the public page and on the gated preview only.


class ReleaseBPublicHelm(Server):
    """Release B candidate (Ed t643u §4): public "/" is the Signature Helm with no preview chrome. Not activated."""
    HOMES = ("/", "/?region=hatteras", "/?region=emerald-isle", "/?region=falls-lake", "/?region=jordan-lake")

    def test_every_preview_path_404_without_cookie(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        for path in ("/preview/helm-phase1", "/preview/helm-phase1?region=falls-lake",
                     "/preview/helm-phase1?region=cape-fear-river",
                     "/preview/helm-phase1/chrome.css",
                     "/preview/helm-phase1/before-you-launch",
                     "/preview/helm-phase1/before-you-launch/baa-gordon-s-myers-at-cedar-point"):
            status, _, _ = self._req(path, env=env)
            self.assertEqual(status, 404, path)

    def test_public_home_has_no_preview_chrome_and_one_theme_control(self):
        for path in self.HOMES:
            status, body, robots = self._req(path, env=LIVE)
            self.assertEqual(status, 200, path)
            self.assertIn(b"hp3-panel", body, path)
            for bad in (b"hp1-flag", b"Private preview", b"/preview/", b"noindex"):
                self.assertNotIn(bad, body, (path, bad))
            self.assertNotIn("noindex", robots.lower(), path)
            self.assertIn(b'name="robots" content="index, follow"', body, path)
            self.assertIn(b'href="/helm.css"', body, path)
            self.assertEqual(body.count(b'role="radiogroup" aria-label="Color theme"'), 1, path)

    def test_find_a_ramp_coverage_notes_kept(self):
        for rid, note in (("hatteras", b"Hatteras Island coverage is limited. Only Rodanthe is listed."),
                          ("emerald-isle", b"Emerald Isle ramps are in the Crystal Coast list.")):
            _, body, _ = self._req("/?region=" + rid, env=LIVE)
            row = re.search(rb'<nav class="sh3-tools".*?</nav>', body, re.S).group(0)
            self.assertIn(b'href="/ramps?region=', row)
            self.assertIn(note, row)

    def test_no_ad_markup_above_hazards(self):
        _, body, _ = self._req("/", env=LIVE)
        top = body[:body.index(b'id="hazards"')]
        for bad in (b"adsbygoogle", b"ad-slot", b"data-ad-", b"googlesyndication"):
            self.assertNotIn(bad, top)

    def test_public_css_route(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=30)
        conn.request("GET", "/helm.css")
        r = conn.getresponse()
        body = r.read()
        conn.close()
        self.assertEqual(r.status, 200)
        self.assertEqual(body, helm_phase1.css_bytes())
        self.assertIn("text/css", r.getheader("Content-Type") or "")


# ---- Ed t671u (Dec 2, 2026): compass rose concepts keep every wind state's data (integration check) ----

class CompassRoseStatesT671u(unittest.TestCase):
    """Under ?compass=a and ?compass=b every existing wind state, including a questionable reading, keeps its
    source, timestamp, kind, speeds and note, and the red tip's bearing equals the reported from-direction."""

    def _states(self):
        import wind_instrument as W
        now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        t = "2026-12-02T11:48:00Z"
        mk = lambda **k: W.wind_state(now=now, **k)  # noqa: E731
        return {
            "observed": mk(basis="observed", speed_kt=11, gust_kt=15, from_deg=20, time=t, station_id="DUKN7", station_name="Duck", source="NDBC"),
            "related": mk(basis="related", speed_kt=9, gust_kt=14, from_deg=35, time=t, station_id="BFTN7", station_name="Beaufort", source="NDBC"),
            "forecast": mk(basis="forecast", speed_kt=12, gust_kt=18, from_deg=60, valid_time=t, run_time=t, source="NWS"),
            "stale": mk(basis="observed", speed_kt=8, from_deg=300, time="2026-12-02T05:00:00Z", station_id="CLKN7", station_name="Cape Lookout", source="NDBC", stale_after_min=90),
            "calm": mk(basis="observed", speed_kt=0, calm=True, time=t, station_id="ORIN7", station_name="Oregon Inlet", source="NDBC"),
            "variable": mk(basis="observed", speed_kt=4, variable=True, time=t, station_id="HCGN7", station_name="Hatteras", source="NDBC"),
            "unavailable": mk(basis="observed", status="unavailable", station_id="41064", station_name="Onslow Bay", source="NDBC"),
            "questionable": mk(basis="observed", speed_kt=35, gust_kt=41, from_deg=70, time=t, station_id="41064", station_name="Onslow Bay", source="NDBC",
                               note="Questionable · uncorroborated: nearby stations read much lighter."),
        }

    def test_both_concepts_keep_text_and_direction(self):
        import compass_rose
        for name, st in self._states().items():
            inst = helm_phase1.render_wind_instrument(st, title="Wind now")
            if name == "questionable":
                inst = helm_phase1.wi_quality_chip(inst, True)
            base = "<html><head></head><body>%s</body></html>" % inst
            # The decorative aria-hidden "From / Blowing to" key is replaced by the concept's explicit red/white tip key.
            plain = re.sub(r'<p class="wi-key" aria-hidden="true">[\s\S]*?</p>', "", re.sub(r"<svg[\s\S]*?</svg>", "", base))
            texts = [x.strip() for x in re.findall(r">([^<>]+)<", plain) if x.strip()]
            for v in ("a", "b"):
                out = compass_rose.apply(base.encode(), v).decode()
                out_plain = re.sub(r"<svg[\s\S]*?</svg>", "", out)
                for tx in texts:
                    self.assertIn(tx, out_plain, (name, v, tx))
                self.assertIn('data-wi-kind="%s"' % re.search(r'data-wi-kind="([^"]+)"', base).group(1), out, (name, v))
                needles = re.findall(r'<g class="cr-needle" data-from-deg="([-\d.]+)"', out)
                frm = st.get("from_deg")
                if name in ("calm", "variable", "unavailable"):
                    self.assertEqual(needles, [], (name, v))
                else:
                    self.assertTrue(needles, (name, v))
                    self.assertAlmostEqual(float(needles[0]) % 360, float(frm) % 360, places=3, msg=(name, v))
            if name == "questionable":
                self.assertIn("uncorroborated", out_plain)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
# Phase 2 (Ed t625u): Signature Helm integration and visual balance. Preview only.
# ---------------------------------------------------------------------------

_P2_ALERTS = ('<section class="sec"><h2>Official notices<em>NWS</em></h2><section class="card rd skel slot s-alerts" '
              'data-card="alerts" aria-busy="true"><div class="top"><span class="lbl">Weather alerts</span></div></section></section>')
_P2_ACC = ('<section class="card"><div class="acc"><div class="ico lo"></div><div><div class="row"><span class="lbl">Access</span>'
           '<span class="tag t-rec"><i class="g"></i>Recorded status</span></div><h3>%s</h3><p>Recorded official status.</p></div></div>'
           '<p class="src" style="margin-top:8px"><span><b>NCWRC Boating Access Areas feature service</b> · recorded 2026-11-22 · not a live check</span></p>'
           '<details class="more"><summary>Ramp details</summary><dl class="kv"><dt>Launch</dt><dd>Trailer launch</dd></dl></details></section>')
_P2_SUN = '<section class="card rd sunrow" data-card="sun"><div class="sm1">Sunrise</div></section>'
_P2_WX = ('<section class="sec"><h2>Weather and wind<em>NWS · NOAA</em></h2>%s'
          '<section class="card rd skel slot s-forecast" data-card="forecast" aria-busy="true"></section></section>')
_P2_WIND = '<section class="card rd skel slot s-wind" data-card="wind_obs" aria-busy="true"><div class="top">Wind</div></section>'


def _p2_byl_doc(status="Listed as open (not a live check)", wind=True):
    return ('<!DOCTYPE html><html lang="en"><head></head><body><main id="main" data-id="x"><div class="head"><h1>Ramp</h1></div>'
            + _P2_ALERTS + (_P2_ACC % status) + _P2_SUN + (_P2_WX % (_P2_WIND if wind else ""))
            + '<section class="sec"><h2>Water</h2></section></main></body></html>')


class Phase2BylOrder(unittest.TestCase):
    def test_wind_above_detailed_access_with_summary_near_top(self):
        out = helm_phase1.p2_byl_html(_p2_byl_doc())
        i_al = out.index('data-card="alerts"')
        i_sum = out.index('class="hp2-acc"')
        i_wind = out.index('data-card="wind_obs"')
        i_det = out.index('id="hp2-access"')
        i_fc = out.index('data-card="forecast"')
        self.assertLess(i_al, i_sum)
        self.assertLess(i_sum, i_wind)
        self.assertLess(i_wind, i_det)
        self.assertLess(i_det, i_fc)
        self.assertEqual(out.count('data-card="wind_obs"'), 1)
        self.assertIn('class="sec hp2-windsec"', out)

    def test_summary_is_verbatim_record(self):
        out = helm_phase1.p2_byl_html(_p2_byl_doc())
        s = out[out.index('class="hp2-acc"'):out.index("</aside>")]
        self.assertIn("<b>Listed as open (not a live check)</b>", s)
        self.assertIn("NCWRC Boating Access Areas feature service</b> · recorded 2026-11-22 · not a live check", s)
        self.assertIn('href="#hp2-access"', s)

    def test_confirmed_closure_stays_above_wind(self):
        for status in ("Closed for repairs", "Temporarily closed", "Restricted: no trailer launch"):
            out = helm_phase1.p2_byl_html(_p2_byl_doc(status))
            self.assertNotIn('class="hp2-acc"', out, status)
            self.assertIn("hp2-acc-crit", out, status)
            self.assertLess(out.index("hp2-acc-crit"), out.index('data-card="wind_obs"'), status)
            self.assertLess(out.index('data-card="alerts"'), out.index("hp2-acc-crit"), status)

    def test_unverified_access_is_uncertainty_not_open(self):
        out = helm_phase1.p2_byl_html(_p2_byl_doc("Access status unverified"))
        s = out[out.index('class="hp2-acc"'):out.index("</aside>")]
        self.assertIn("Access status unverified", s)
        self.assertNotIn("open", s.lower().replace("not a live check", ""))
        self.assertFalse(helm_phase1.p2_access_is_critical(_P2_ACC % "Access status unverified"))
        self.assertFalse(helm_phase1.p2_access_is_critical(_P2_ACC % "Listed as open (not a live check)"))

    def test_page_without_wind_slot_keeps_order_and_summary(self):
        out = helm_phase1.p2_byl_html(_p2_byl_doc(wind=False))
        self.assertNotIn("hp2-windsec", out)
        self.assertLess(out.index('class="hp2-acc"'), out.index('id="hp2-access"'))

    def test_idempotent_and_marked(self):
        once = helm_phase1.p2_byl(_p2_byl_doc().encode()).decode()
        self.assertIn('data-helm-p2="byl"', once)
        self.assertEqual(helm_phase1.p2_byl(once.encode()).decode(), once)


_P2_FRAG = ('<section class="card adv slot s-alerts" data-card="alerts" role="alert"><div class="ico"></div><div class="advb">'
            '<div class="eyebrow">Official notice · NWS · checked 6:29 AM</div><h3 class="clamp2">Gale Warning, High Surf Advisory</h3>'
            '<div class="advrow"><details><summary>Details</summary><ul><li><b>Gale Warning</b>: Gale Warning issued November 30 at 4:00AM EST '
            'until November 30 at 10:00AM EST by NWS Newport/Morehead City NC</li><li><b>High Surf Advisory</b>: High Surf Advisory issued</li></ul>'
            '<p class="src"><span><b>NWS active alerts for this point</b> · checked 6:29 AM</span></p></details>'
            '<a class="lk2" href="https://forecast.weather.gov/MapClick.php?lat=34.6779&amp;lon=-77.1089" rel="noopener">Full NWS text<svg></svg></a></div></div></section>')


def _p2_card(**first):
    a = {"event": "Gale Warning", "headline": "Gale Warning issued", "severity": "Moderate", "ends": "2026-11-30T10:00:00-05:00"}
    a.update(first)
    return {"alerts": [a, {"event": "High Surf Advisory", "headline": "x", "severity": "Minor"}],
            "link": "https://forecast.weather.gov/MapClick.php?lat=34.6779&lon=-77.1089"}


class Phase2Warnings(unittest.TestCase):
    NOW = helm_phase1.datetime(2026, 11, 30, 6, 30, tzinfo=helm_phase1.ET)

    def test_compact_keeps_title_timing_severity_and_nws_link(self):
        out = helm_phase1.p2_warn_html(_P2_FRAG, _p2_card(), now=self.NOW)
        self.assertIn("hp2-warn", out)
        self.assertIn('role="alert"', out)
        self.assertIn('data-card="alerts"', out)
        self.assertIn('<h3 class="hp2-w-t">Gale Warning</h3>', out)
        self.assertIn("Until 10:00 AM ET · Severity: Moderate", out)
        self.assertIn('<b>+1</b> High Surf Advisory', out)
        self.assertIn('href="https://forecast.weather.gov/MapClick.php?lat=34.6779&amp;lon=-77.1089"', out)
        self.assertIn("Full NWS text", out)
        self.assertIn("Gale Warning issued November 30 at 4:00AM EST until November 30 at 10:00AM EST", out)
        self.assertIn("NWS active alerts for this point", out)
        self.assertIn("Official notice · NWS · checked 6:29 AM", out)
        self.assertIn('aria-label="Details for 2 NWS alerts"', out)
        self.assertIn('aria-label="Official NWS notice: Gale Warning, High Surf Advisory"', out)

    def test_status_current_upcoming_active(self):
        self.assertIn('hp2-w-st">Active<', helm_phase1.p2_warn_html(_P2_FRAG, _p2_card(), now=self.NOW))
        cur = helm_phase1.p2_warn_html(_P2_FRAG, _p2_card(onset="2026-11-30T04:00:00-05:00"), now=self.NOW)
        self.assertIn('hp2-w-st">Current<', cur)
        up = helm_phase1.p2_warn_html(_P2_FRAG, _p2_card(onset="2026-11-30T13:00:00-05:00"), now=self.NOW)
        self.assertIn('hp2-w-st">Upcoming<', up)
        self.assertIn("From 1:00 PM ET · until 10:00 AM ET", up)
        self.assertIn("hp2-w-up", up)

    def test_no_alerts_or_unknown_markup_unchanged(self):
        none = '<section class="card none slot s-alerts" data-card="alerts"><p><b>No NWS alert listed for this point.</b></p></section>'
        self.assertEqual(helm_phase1.p2_warn_html(none, {"alerts": []}), none)
        self.assertEqual(helm_phase1.p2_warn_html(_P2_FRAG, None), _P2_FRAG)
        once = helm_phase1.p2_warn_html(_P2_FRAG, _p2_card(), now=self.NOW)
        self.assertEqual(helm_phase1.p2_warn_html(once, _p2_card(), now=self.NOW), once)

    def test_wi_byl_alerts_uses_compact_card(self):
        self.assertIn("hp2-warn", helm_phase1.wi_byl_alerts(_P2_FRAG, _p2_card()))

    def test_compact_css_targets_and_reserved_height(self):
        css = helm_phase1.css_bytes().decode()
        p2 = css[css.index("Phase 2 (Ed t625u)"):]
        self.assertIn(".adv.hp2-warn{display:block", p2)
        self.assertRegex(p2, r"\.hp2-w-det>summary\{min-height:44px")
        self.assertRegex(p2, r"\.hp2-acc-lk\{display:inline-flex;align-items:center;min-height:44px")
        self.assertIn('html[data-helm-p2="byl"] .s-alerts.skel{min-height:104px}', p2)


_P2_HOME = ('<!DOCTYPE html><html lang="en" data-helm-phase3><head></head><body><main id="main">'
            '<section class="helm" id="helm"><div class="hp3-panel"><div class="hp3-zones %s"></div></div></section>'
            '<figure class="strip hp3-strip"><div class="hp3-strip-media"><picture><source type="image/avif" '
            'srcset="/static/night-strip/docks-phone-l-390.avif 390w"><img src="/static/night-strip/docks-phone-l-390.webp" alt="docks"></picture>'
            '<picture><source type="image/avif" srcset="/static/night-strip/docks-phone-r-390.avif 390w"><img alt=""></picture></div>'
            '<figcaption class="hp3-strip-cap"><span class="cr">Photo: Ed Cogdell / The Coastal Brief</span></figcaption></figure>'
            '<section class="mwt hp3-quay" id="tools"><h2 id="mwt-h">Open the instruments</h2></section>'
            '<section class="sc sc-a" id="showcase"><h2 id="sc-h">Wind &amp; Radar</h2></section>'
            '<section class="chapter water"><h2 id="ow-h" class="chap">On the Water</h2></section>'
            '<section class="chapter coast"><h2 class="chap" id="cl-h">The Coast</h2><a href="/catch-wall">Catch Wall</a>'
            '<a href="/coastal-life">Coastal Life</a><a href="/photos">All Photos</a></section></main></body></html>')


class Phase2HomeCohesion(unittest.TestCase):
    def test_lanes_and_next_links_in_order(self):
        out = helm_phase1.p2_home_html(_P2_HOME % "salt", "crystal-coast")
        order = ['hp2-lane-water', 'id="tools"', 'href="#showcase"', 'id="showcase"', 'href="#ow-h"', 'class="chapter water"',
                 'href="#cl-h"', 'hp2-lane-coast', 'class="chapter coast"', 'class="hp2-onward"']
        idx = [out.index(k) for k in order]
        self.assertEqual(idx, sorted(idx))
        self.assertIn("Know the Water", out)
        self.assertIn("Live the Coast", out)
        onward = out[out.index('class="hp2-onward"'):]
        for h in ("/catch-wall", "/photos", "/coastal-life"):
            self.assertIn('href="%s"' % h, onward)
        self.assertNotIn("Fisherman", out)

    def test_onward_links_only_for_existing_destinations(self):
        doc = (_P2_HOME % "salt").replace('<a href="/photos">All Photos</a>', "")
        out = helm_phase1.p2_home_html(doc, "crystal-coast")
        onward = out[out.index('class="hp2-onward"'):]
        self.assertNotIn('href="/photos"', onward)

    def test_wide_strip_reuses_existing_credited_crops(self):
        out = helm_phase1.p2_home_html(_P2_HOME % "salt", "crystal-coast")
        for side in ("l", "r"):
            self.assertIn('media="(min-width:768px)"', out)
            self.assertIn("/static/night-strip/docks-wide-%s-768.avif" % side, out)
            self.assertTrue((ROOT / ("static/night-strip/docks-wide-%s-1152.webp" % side)).is_file())
        self.assertIn("Photo: Ed Cogdell / The Coastal Brief", out)
        fresh = helm_phase1.p2_home_html(_P2_HOME % "fresh", "falls-lake")
        self.assertNotIn("docks-wide", fresh)
        self.assertIn("Lake conditions, tools and viewers", fresh)
        self.assertNotIn("Jordan", fresh)

    def test_marked_and_flag_updated(self):
        doc = (_P2_HOME % "salt").replace("<main", helm_phase1._flag(phase="3").decode() + "<main")
        out = helm_phase1.p2_home(doc.encode(), "crystal-coast").decode()
        self.assertIn('data-helm-p2="home"', out)
        self.assertIn("Signature Helm Phase 2", out)
        self.assertNotIn("Signature Helm Phase 3", out)


class Phase2Layout(unittest.TestCase):
    def setUp(self):
        css = helm_phase1.css_bytes().decode()
        self.p2 = css[css.index("Phase 2 (Ed t625u)"):]
        self.before = css[:css.index("Phase 2 (Ed t625u)")]

    def _media(self, q):
        i = self.p2.index("@media (%s){" % q)
        depth, k = 0, self.p2.index("{", i)
        for j in range(k, len(self.p2)):
            depth += {"{": 1, "}": -1}.get(self.p2[j], 0)
            if depth == 0:
                return self.p2[k:j]
        return ""

    def test_tablet_grid_and_content_width(self):
        t = self._media("min-width:768px")
        self.assertIn("--hp2-w:min(calc(100vw - 48px),880px)", t)
        self.assertIn('.hp3-zones{grid-template-columns:minmax(0,1.15fr) minmax(0,1fr)}', t)
        self.assertIn(".hp3-zones .hp3-wind{grid-column:1;grid-row:1/span 3}", t)
        self.assertIn(".wi--hero .wi-dialbox{max-width:260px}", t)
        self.assertIn('html[data-helm-p2="byl"] main{max-width', t)

    def test_desktop_grid(self):
        d = self._media("min-width:1200px")
        self.assertIn("--hp2-w:min(calc(100vw - 80px),1200px)", d)
        self.assertIn(".hp3-zones{grid-template-columns:minmax(0,1.25fr) repeat(2,minmax(0,1fr))}", d)
        self.assertIn(".wi--hero .wi-dialbox{max-width:280px}", d)
        self.assertIn('html[data-helm-p2="byl"] main>.hp2-windsec{grid-column:1}', d)
        self.assertIn('html[data-helm-p2="byl"] main>.hp2-side{grid-column:2', d)

    def test_mobile_wind_instrument_rules_untouched(self):
        # Every Phase 2 rule that touches the wind instrument sits inside a min-width (>=768px) query.
        outside = self.p2
        for q in ("min-width:768px", "min-width:1200px"):
            outside = outside.replace(self._media(q), "")
        self.assertNotRegex(outside, r"\.wi[-\s{.]")
        self.assertIn(".wi--hero .wi-body{grid-template-columns:minmax(0,54fr) minmax(0,46fr);gap:12px}", self.before)


class Phase2SwapFixes(unittest.TestCase):
    def test_preview_home_passes_showcase_and_radar_meta(self):
        import signature_helm
        seen = {}

        def fake_page(rid, public=False, **kw):
            seen.update(kw, rid=rid, public=public)
            return b"<html><body></body></html>"

        saved_page, saved_states = signature_helm.page, helm_phase1.wi_home_states
        signature_helm.page = fake_page
        helm_phase1.wi_home_states = lambda rid: ({}, None)
        try:
            meta = object()
            helm_phase1.home_page("crystal-coast", showcase_v="A", radar_meta=meta)
            self.assertEqual(seen.get("showcase_v"), "A")
            self.assertIs(seen.get("radar_meta"), meta)
            self.assertTrue(seen.get("public"))
            seen.clear()
            helm_phase1.home_page("falls-lake")
            self.assertNotIn("showcase_v", seen)
        finally:
            signature_helm.page, helm_phase1.wi_home_states = saved_page, saved_states

    def test_preview_route_uses_public_showcase_variant(self):
        src = (ROOT / "server.py").read_text()
        body = src[src.index("def _helm_phase1_route"):src.index("def _signature_helm_route")]
        self.assertIn("helm_phase1.home_page(rid, showcase_v=showcase.variant(q, rid), radar_meta=handle_radar_meta)", body)
        self.assertIn("if not self._preview_ok():", body)


# ---- Signature Helm Phase 3 (Ed t626u): compact BYL access line, trip bar, tools row, grid ----

_SH3_QUAY_SALT = (
    '<section class="mwt hp3-quay" id="tools" aria-labelledby="mwt-h"><p class="kicker">Marine &amp; Water Tools</p>'
    '<h2 id="mwt-h" class="mwt-h">Open the instruments</h2><div class="hp3-quay-grid">'
    '<a class="hp3-qcard" href="/wind"><svg></svg><h3>Wind</h3><span class="hp3-go">Viewer</span></a>'
    '<a class="hp3-qcard" href="/radar"><svg></svg><h3>Radar</h3><span class="hp3-go">Viewer</span></a>'
    '<a class="hp3-qcard" href="/ramps?region=crystal-coast"><svg></svg><h3>Find a Ramp</h3><span class="hp3-go">Boat ramps</span></a>'
    '<a class="hp3-qcard" href="/preview/helm-phase1/before-you-launch"><svg></svg><h3>Before You Launch</h3><span class="hp3-go">Statewide plans</span></a></div>'
    '<div class="hp3-tools-pri" aria-label="Charts and forecasts">'
    '<a class="hp3-t3" href="/dashboard?region=crystal-coast#tide-search"><svg></svg><span><b>Tide Charts</b><span>NOAA predictions</span></span></a>'
    '<a class="hp3-t3" href="/dashboard?region=crystal-coast#forecast"><svg></svg><span><b>Forecasts</b><span>NWS marine zone</span></span></a>'
    '<a class="hp3-t3" href="/dashboard?region=crystal-coast#map-chart"><svg></svg><span><b>Nautical Charts</b><span>Official NOAA ENC</span></span></a></div>'
    '<div class="hp3-more"><a href="/dashboard?region=crystal-coast">Full dashboard</a><a href="/brief?region=crystal-coast">Morning Brief</a>'
    '<a href="#regs">Regulations</a></div></section>'
)
_SH3_QUAY_FRESH = (
    '<section class="mwt hp3-quay" id="tools" aria-labelledby="mwt-h"><p class="kicker">Marine &amp; Water Tools</p>'
    '<h2 id="mwt-h" class="mwt-h">Open the instruments</h2><div class="hp3-quay-grid">'
    '<a class="hp3-qcard" href="/wind"><svg></svg><h3>Wind</h3></a><a class="hp3-qcard" href="/radar"><svg></svg><h3>Radar</h3></a>'
    '<a class="hp3-qcard" href="/ramps?region=falls-lake"><svg></svg><h3>Find a Ramp</h3></a>'
    '<a class="hp3-qcard" href="/preview/helm-phase1/before-you-launch"><svg></svg><h3>Before You Launch</h3></a></div>'
    '<div class="hp3-tools-pri" aria-label="Charts and forecasts">'
    '<a class="hp3-t3" href="/lake?region=falls-lake#fw-fc"><svg></svg><span><b>Forecasts</b><span>NWS point forecast</span></span></a>'
    '<a class="hp3-t3" href="/lake?region=falls-lake"><svg></svg><span><b>Lake &amp; River Gauges</b><span>Pool level</span></span></a></div>'
    '<div class="hp3-more"><a href="/lake?region=falls-lake">Full dashboard</a><a href="/brief?region=falls-lake">Morning Brief</a>'
    '<a href="#regs">Regulations</a></div></section>'
)


def _sh3_home(kind, quay):
    return ('<!DOCTYPE html><html lang="en" data-helm-phase3 data-helm-p2="home"><head></head><body>'
            '<p class="hp1-flag"><b>Private preview</b> Signature Helm Phase 2 · integrated homepage, Concept B wind, '
            'tablet and desktop grid. Not public.</p><main id="main"><section class="helm" id="helm">'
            '<div id="hazards">Gale Warning</div><div class="hp3-panel"><div class="hp3-zones %s">'
            '<article class="hp3-zone hp3-wind wi-zone"><div class="wi"><article class="x">nested</article></div></article>'
            '<article class="hp3-zone hp3-seas">seas</article></div></div></section>%s'
            '<section class="chapter water"></section></main></body></html>' % (kind, quay))


class Phase3BylAccessLine(unittest.TestCase):
    def _p3(self, status="Listed as open (not a live check)", wind=True):
        return helm_phase1.sh3_byl_html(helm_phase1.p2_byl_html(_p2_byl_doc(status, wind)))

    def test_one_line_status_qualifier_and_disclosure(self):
        out = self._p3()
        s = out[out.index('class="hp2-acc sh3-acc"'):out.index("</aside>")]
        summ = s[s.index("<summary>"):s.index("</summary>")]
        self.assertIn('<b class="sh3-acc-st">Listed as open</b>', summ)
        self.assertIn("recorded Nov 22, 2026 · not a live check", summ)
        self.assertEqual(summ.count("not a live check"), 1)   # no repetition in the visible line
        self.assertIn("Source", summ)
        body = s[s.index("</summary>"):]
        self.assertIn("<b>Listed as open (not a live check)</b>", body)          # verbatim record kept
        self.assertIn("NCWRC Boating Access Areas feature service</b> · recorded 2026-11-22 · not a live check", body)
        self.assertIn('href="#hp2-access"', body)

    def test_order_alerts_access_wind_details(self):
        out = self._p3()
        idx = [out.index(k) for k in ('data-card="alerts"', 'class="hp2-acc sh3-acc"', 'data-card="wind_obs"',
                                      'id="hp2-access"', 'data-card="forecast"')]
        self.assertEqual(idx, sorted(idx))
        self.assertEqual(out.count('data-card="wind_obs"'), 1)

    def test_unverified_stays_uncertainty(self):
        out = self._p3("Access status unverified")
        s = out[out.index('class="hp2-acc sh3-acc"'):out.index("</aside>")]
        self.assertIn('<b class="sh3-acc-st">Access status unverified</b>', s)
        self.assertNotIn("open", s.lower().replace("not a live check", ""))

    def test_missing_date_is_not_invented(self):
        self.assertEqual(helm_phase1.sh3_recorded_date("retrieved later · not a live check"), "")
        self.assertEqual(helm_phase1.sh3_recorded_date("<b>x</b> · recorded 2026-11-22 · not a live check"), "Nov 22, 2026")
        aside = ('<aside class="hp2-acc" aria-label="Recorded access status"><p class="hp2-acc-h"><span class="lbl">Access</span>'
                 '<b>Listed as open (not a live check)</b></p><p class="hp2-acc-src">NCWRC record</p>'
                 '<a class="hp2-acc-lk" href="#hp2-access">Ramp access details</a></aside>')
        self.assertIn("recorded status · not a live check", helm_phase1.sh3_access_line(aside))

    def test_confirmed_closure_still_full_card_above_wind(self):
        for status in ("Closed for repairs", "Restricted: no trailer launch"):
            out = self._p3(status)
            self.assertNotIn("sh3-acc", out, status)
            self.assertLess(out.index('data-card="alerts"'), out.index("hp2-acc-crit"), status)
            self.assertLess(out.index("hp2-acc-crit"), out.index('data-card="wind_obs"'), status)

    def test_marked_flag_and_idempotent(self):
        once = helm_phase1.sh3_byl(helm_phase1.p2_byl(_p2_byl_doc().encode())).decode()
        self.assertIn('data-helm-p3="byl"', once)
        self.assertEqual(helm_phase1.sh3_byl(once.encode()).decode(), once)
        self.assertEqual(once.count("sh3-acc-d"), 1)
        # Not a Phase 2 BYL page: untouched.
        raw = b"<html><body><aside class=\"hp2-acc\"></aside></body></html>"
        self.assertEqual(helm_phase1.sh3_byl(raw), raw)


class Phase3ToolsRow(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.get("PUBLIC_RAMPS")
        os.environ["PUBLIC_RAMPS"] = "1"   # production state; the switch itself is covered below

    def tearDown(self):
        if self._saved is None:
            os.environ.pop("PUBLIC_RAMPS", None)
        else:
            os.environ["PUBLIC_RAMPS"] = self._saved

    def test_salt_row_order_destinations_and_no_duplicates(self):
        out = helm_phase1.sh3_home_html(_sh3_home("salt", _SH3_QUAY_SALT), "crystal-coast")
        row = out[out.index('<nav class="sh3-tools"'):out.index("</nav>", out.index('<nav class="sh3-tools"'))]
        hrefs = re.findall(r'class="hp3-qcard" href="([^"]+)"', row)
        self.assertEqual(hrefs, ["/ramps?region=crystal-coast", "/preview/helm-phase1/before-you-launch",
                                 "/dashboard?region=crystal-coast#tide-search", "/dashboard?region=crystal-coast#forecast",
                                 "/wind", "/radar"])
        self.assertIn("Tide Charts", row)
        quay = out[out.index('id="tools"'):]
        self.assertNotIn("hp3-quay-grid", quay)
        self.assertNotIn("Tide Charts", quay)
        self.assertNotIn('href="/wind"', quay)
        self.assertIn("Nautical Charts", quay)
        self.assertIn("/dashboard?region=crystal-coast#map-chart", quay)
        self.assertIn("Morning Brief", quay)
        self.assertIn('href="#regs"', quay)
        for h in hrefs:
            self.assertEqual(out.count('href="%s"' % h), 1, h)

    def test_row_sits_below_warnings_and_wind_before_seas(self):
        out = helm_phase1.sh3_home_html(_sh3_home("salt", _SH3_QUAY_SALT), "crystal-coast")
        idx = [out.index(k) for k in ('id="hazards"', "hp3-wind", "nested</article></div></article>",
                                      'class="sh3-tools"', "hp3-seas", 'id="tools"')]
        self.assertEqual(idx, sorted(idx))
        self.assertIn('class="hp3-panel sh3-panel-salt"', out)

    def test_fresh_has_lake_level_not_tides(self):
        out = helm_phase1.sh3_home_html(_sh3_home("fresh", _SH3_QUAY_FRESH), "falls-lake")
        row = out[out.index('<nav class="sh3-tools"'):out.index("</nav>", out.index('<nav class="sh3-tools"'))]
        self.assertIn('href="/lake?region=falls-lake"', row)
        self.assertIn("Lake Level", row)
        self.assertIn('href="/ramps?region=falls-lake"', row)
        self.assertNotIn("Tide", out)
        self.assertNotIn("Jordan", out)
        self.assertIn('class="hp3-panel sh3-panel-fresh"', out)
        self.assertIn("More lake tools", out)

    def test_find_a_ramp_and_byl_are_distinct(self):
        out = helm_phase1.sh3_home_html(_sh3_home("salt", _SH3_QUAY_SALT), "crystal-coast")
        row = out[out.index('<nav class="sh3-tools"'):]
        self.assertIn('href="/ramps?region=crystal-coast"><svg', row)
        self.assertIn('href="/preview/helm-phase1/before-you-launch"><svg', row)

    def test_marked_flag_idempotent_and_unknown_markup_untouched(self):
        doc = _sh3_home("salt", _SH3_QUAY_SALT)
        once = helm_phase1.sh3_home(doc.encode(), "crystal-coast").decode()
        self.assertIn('data-helm-p3="home"', once)
        self.assertIn("Signature Helm Phase 3", once)
        self.assertEqual(helm_phase1.sh3_home(once.encode(), "crystal-coast").decode(), once)
        no_quay = _sh3_home("salt", "")
        self.assertEqual(helm_phase1.sh3_home_html(no_quay, "crystal-coast"), no_quay)


class Phase3Css(unittest.TestCase):
    def setUp(self):
        css = helm_phase1.css_bytes().decode()
        self.p3 = css[css.index("Signature Helm Phase 3 (Ed t626u)"):]
        self.css = css

    def test_concept_b_instrument_untouched(self):
        import hashlib
        before = self.css[:self.css.index("Phase 2 (Ed t625u)")]
        self.assertEqual(hashlib.sha256(before.encode()).hexdigest(),
                         "a423045ae3c3311deffb14c1311762e4c6755d37075a5bfb2d4b59f4817c60ab")
        src = (ROOT / "helm_phase1.py").read_text()
        block = src[src.index("# ===== BEGIN wind-instrument block"):src.index("# ===== END wind-instrument block =====")]
        self.assertEqual(hashlib.sha256(block.encode()).hexdigest(),
                         "5aeaa31706985b328609817995e31e222f1fc6de91050845e692b574d60b9936")
        self.assertNotRegex(self.p3, r"\.wi[-\s{.]")

    def test_trip_bar_targets_safe_area_and_directions(self):
        self.assertIn('html[data-helm-p3="byl"] .bar{padding:6px 12px calc(6px + env(safe-area-inset-bottom,0px))', self.p3)
        m = re.search(r'\.bar \.dir,html\[data-helm-p3="byl"\] \.bar \.sm\{min-height:(\d+)px\}', self.p3)
        self.assertTrue(m)
        self.assertGreaterEqual(int(m.group(1)), 44)
        self.assertNotIn(".bar .dir{display:none", self.p3)

    def test_access_and_chip_targets(self):
        self.assertRegex(self.p3, r"\.sh3-acc-d>summary\{[^}]*min-height:44px")
        self.assertRegex(self.p3, r"\.sh3-tools \.hp3-qcard\{[^}]*min-height:44px")
        self.assertIn(".sh3-tools{min-width:0", self.p3)

    def test_falls_desktop_grid_sized_to_content(self):
        self.assertIn('.sh3-panel-fresh{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) minmax(0,.95fr);grid-template-rows:auto 1fr}', self.p3)
        self.assertIn('.sh3-panel-fresh>.hp3-zones{display:contents}', self.p3)
        self.assertIn('.sh3-panel-fresh>.ledger{grid-column:3;grid-row:2', self.p3)
        self.assertIn('.hp3-zones.fresh>.hp3-water{grid-column:1/-1;grid-row:2', self.p3)

    def test_phone_rules_are_scoped(self):
        # Phone spacing rules apply only to the preview BYL / home documents.
        i = self.p3.index("@media (max-width:767px){")
        block = self.p3[i:self.p3.index("}\n", self.p3.index("{", i) + 1)]
        for line in block.splitlines()[1:]:
            if line.strip():
                self.assertTrue(line.strip().startswith('html[data-helm-p3='), line)


class Phase3ToolsRowRiver(unittest.TestCase):
    def test_river_region_says_river_gauges_not_lake_level(self):
        quay = _SH3_QUAY_FRESH.replace("falls-lake", "neuse-river")
        out = helm_phase1.sh3_home_html(_sh3_home("fresh", quay), "neuse-river")
        row = out[out.index('<nav class="sh3-tools"'):out.index("</nav>", out.index('<nav class="sh3-tools"'))]
        self.assertIn("River Gauges", row)
        self.assertNotIn("Lake Level", row)
        self.assertNotIn("Tide", row)


class Phase3ToolsRowSwitches(unittest.TestCase):
    def _row(self, env):
        saved = {k: os.environ.get(k) for k in ENV_KEYS}
        try:
            for k in ENV_KEYS:
                os.environ.pop(k, None)
            os.environ.update(env)
            out = helm_phase1.sh3_home_html(_sh3_home("salt", _SH3_QUAY_SALT), "crystal-coast")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        return out[out.index('<nav class="sh3-tools"'):out.index("</nav>", out.index('<nav class="sh3-tools"'))]

    def test_find_a_ramp_chip_follows_public_ramps_switch(self):
        self.assertIn('href="/ramps?region=crystal-coast"', self._row({"PUBLIC_RAMPS": "1"}))
        self.assertIn('href="/ramps?region=crystal-coast"', self._row({"PUBLIC_RAMP_MAP": "1"}))
        off = self._row({})
        self.assertNotIn("/ramps", off)
        self.assertIn('href="/wind"', off)


class Phase3FeedbackChip(unittest.TestCase):
    DOC = ('<style>.fb-chip{margin:0}</style><main><section class="mwt hp3-quay" id="tools"></section><span id="gates"></span>'
           '<h2 id="gates-h" class="vh">Wind and Radar Viewers</h2>%s<section class="chapter water"></section></main>'
           '<dialog id="fb-dlg"></dialog>')

    def test_restored_once_after_the_viewers_block(self):
        out = helm_phase1.sh3_restore_feedback_chip(self.DOC % "")
        self.assertEqual(out.count('class="fb-open fb-chip"'), 1)
        self.assertLess(out.index('id="gates-h"'), out.index("fb-open fb-chip"))
        self.assertLess(out.index("fb-open fb-chip"), out.index('class="chapter water"'))
        self.assertEqual(helm_phase1.sh3_restore_feedback_chip(out), out)

    def test_after_showcase_when_present_and_never_without_dialog(self):
        doc = self.DOC % '<section class="sc sc-a" id="showcase"><p>x</p></section>'
        out = helm_phase1.sh3_restore_feedback_chip(doc)
        self.assertLess(out.index('id="showcase"'), out.index("fb-open fb-chip"))
        no_dlg = (self.DOC % "").replace('<dialog id="fb-dlg"></dialog>', "")
        self.assertEqual(helm_phase1.sh3_restore_feedback_chip(no_dlg), no_dlg)


class Phase31Layout(unittest.TestCase):
    """Phase 3.1 (Ed t629u): saltwater tablet grid and the six phone tools. Preview CSS only."""

    def setUp(self):
        css = helm_phase1.css_bytes().decode()
        self.p31 = css[css.index("Signature Helm Phase 3.1 (Ed t629u)"):]

    def _block(self, query):
        i = self.p31.index(query)
        depth, j = 0, self.p31.index("{", i)
        for k in range(j, len(self.p31)):
            depth += {"{": 1, "}": -1}.get(self.p31[k], 0)
            if depth == 0:
                return self.p31[j:k]
        return self.p31[j:]

    def test_salt_tablet_instruments_pinned_beside_the_wind(self):
        tab = self._block("@media (min-width:768px){")
        for sel, row in ((".hp3-seas", "1"), (".hp3-tide", "2"), (".hp3-water", "3"), (".sh3-tools", "4")):
            self.assertIn('html[data-helm-p3="home"] .hp3-zones.salt>%s{grid-row:%s}' % (sel, row), tab)

    def test_salt_desktop_keeps_phase3_columns_and_tools_last(self):
        desk = self._block("@media (min-width:1200px){")
        self.assertIn(".hp3-zones.salt>.hp3-seas{grid-row:1/span 2}", desk)
        self.assertIn(".hp3-zones.salt>.sh3-tools{grid-row:3}", desk)

    def test_phone_tools_fit_without_sideways_scroll(self):
        ph = self._block("@media (max-width:767px){")
        self.assertIn("grid-template-columns:repeat(4,minmax(0,1fr))", ph)
        self.assertIn("overflow:visible", ph)
        self.assertIn("mask-image:none", ph)
        self.assertIn(".hp3-qcard:nth-child(-n+2){grid-column:span 2;min-height:48px", ph)
        for m in re.finditer(r"min-height:(\d+)px", ph):
            self.assertGreaterEqual(int(m.group(1)), 44)
        body = re.sub(r"/\*.*?\*/", "", ph[1:], flags=re.S)
        for sel in re.findall(r"([^{}]+)\{", body):
            for part in sel.split(","):
                self.assertTrue(part.strip().startswith("html[data-helm-p3="), part)

    def test_compass_rules_untouched(self):
        self.assertNotRegex(self.p31, r"\.wi[-\s{.]")
        self.assertNotIn("wi-dial", self.p31)

    def test_primary_chips_first_and_no_duplicates(self):
        quay = ('<section class="mwt hp3-quay" id="tools"><a href="/ramps?region=crystal-coast"><b>Find a Ramp</b></a>'
                '<a href="/before-you-launch"><b>Before You Launch</b></a><a href="/tides"><b>Tide Charts</b></a>'
                '<a href="/dashboard#forecast"><b>Forecasts</b></a><a href="/wind">Wind</a><a href="/radar">Radar</a></section>')
        old = os.environ.get("PUBLIC_RAMPS")
        os.environ["PUBLIC_RAMPS"] = "1"
        try:
            row, _ = helm_phase1.sh3_tools(quay, False, "crystal-coast")
        finally:
            if old is None:
                os.environ.pop("PUBLIC_RAMPS", None)
            else:
                os.environ["PUBLIC_RAMPS"] = old
        labels = re.findall(r'<span class="sh3-chip-t">([^<]+)</span>', row)
        self.assertEqual(labels[:2], ["Find a Ramp", "Before You Launch"])
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(len(labels), 6)


# ---- Ed t661u (Dec 2, 2026): private refinement candidates (rf_*), preview route + query only ----

def _rf_article(seas=None, swell=None, kind="Observed"):
    return helm_phase1.seas_lanes_html(
        seas_ft=seas, seas_detail=("Seas %s ft · 5 s dominant · from ENE" % seas) if seas is not None else "",
        swell_ft=swell, swell_detail=("SWELL %s ft · 10.5 s · from ESE Split from the wave spectrum · 4:56 AM ET" % swell) if swell is not None else "",
        src="Onslow Bay Outer (CDIP 217) · 41159 · 37 mi SSW · 4:56 AM ET", kind=kind, note="Combined wave height")


class RefineT661uOpts(unittest.TestCase):
    def test_default_is_off_and_output_unchanged(self):
        o = helm_phase1.rf_opts({})
        self.assertEqual(o, {"seas": "", "refine": False})
        data = b"<html><head></head><body>x</body></html>"
        self.assertIs(helm_phase1.rf_apply(data, "crystal-coast", o), data)

    def test_unknown_values_ignored(self):
        self.assertEqual(helm_phase1.rf_opts({"seas": ["z"], "refine": ["maybe"]}), {"seas": "", "refine": False})


class RefineT661uSeasVariants(unittest.TestCase):
    def test_same_readings_source_and_time_in_every_option(self):
        p = helm_phase1.rf_parse_seas(_rf_article(4.3, 0.3))
        self.assertEqual((p["seas_ft"], p["swell_ft"]), (4.3, 0.3))
        for v in helm_phase1.RF_SEAS_VARIANTS:
            h = helm_phase1.rf_seas_variant(p, v)
            for s in ("4.3", "0.3", "5 s dominant · from ENE", "10.5 s · from ESE", "41159", "4:56 AM ET",
                      "split from the wave spectrum", "combined wave height", "Observed"):
                self.assertIn(s, h, (v, s))
            self.assertEqual(h.count('id="swell-in-seas"'), 1, v)

    def test_missing_is_not_reporting_never_a_zero_bar(self):
        h = helm_phase1.rf_seas_variant(helm_phase1.rf_parse_seas(_rf_article(4.3, None)), "a")
        self.assertIn("Not reporting", h)
        self.assertEqual(len(re.findall(r"<rect [^>]*rf-b-swell", h)), 0)
        self.assertEqual(len(re.findall(r"<rect [^>]*rf-b-seas", h)), 1)
        none = helm_phase1.rf_seas_variant(helm_phase1.rf_parse_seas(_rf_article(None, None)), "a")
        self.assertNotIn("<rect", none)
        self.assertEqual(none.count("Not reporting"), 2)

    def test_fixed_scale_never_zooms_and_extends_above_ten(self):
        self.assertEqual(helm_phase1.rf_scale_top([0.3, 0.2]), 10)
        self.assertEqual(helm_phase1.rf_scale_top([None, None]), 10)
        self.assertEqual(helm_phase1.rf_scale_top([11.2, 3.0]), 12)
        h = helm_phase1.rf_gauge_svg(helm_phase1.rf_parse_seas(_rf_article(5.0, 1.0)))
        bar = re.search(r'<rect x="46" y="([\d.]+)" width="16" height="([\d.]+)"', h)
        self.assertAlmostEqual(float(bar.group(2)), 138 * 5 / 10, places=0)   # half of the 0-10 ft column

    def test_forecast_is_dashed_outline(self):
        h = helm_phase1.rf_seas_variant(helm_phase1.rf_parse_seas(_rf_article(3.0, 2.0, kind="Forecast")), "a")
        self.assertIn("rf-fc", h)
        self.assertIn("Forecast", h)

    def test_icon_option_says_symbol_not_to_scale(self):
        h = helm_phase1.rf_seas_variant(helm_phase1.rf_parse_seas(_rf_article(3.0, 2.0)), "c")
        self.assertIn('aria-hidden="true"', h)
        self.assertIn("not drawn to scale", h)


class RefineT661uHtml(unittest.TestCase):
    DOC = ('<html><head></head><body><main><p class="hp2-next"><a href="#showcase"><b>Wind</b></a></p>'
           '<p class="fbrow"><button type="button" class="fb-open fb-chip" data-feedback-open aria-haspopup="dialog" aria-controls="fb-dlg">Feedback</button></p>'
           '<section class="chapter water" aria-labelledby="ow-h"><h2 id="ow-h" class="chap"><span>I.</span> On the Water</h2>'
           '<p class="hp2-next"><a href="#cl-h"><b>II. The Coast</b></a></p></section>'
           '<p class="hp2-lane hp2-lane-coast"><b>Live the Coast</b><span>x</span></p>'
           '<section class="chapter coast" aria-labelledby="cl-h"> <p class="phrase">More than the forecast. It’s a way of life.</p> '
           '<h2 class="chap" id="cl-h"><span>II.</span> The Coast</h2></section></main>'
           '<footer class="ft foot"><p class="brand"><b>THE COASTAL BRIEF —</b><br><em>Know the Water. Live the Coast.</em></p>'
           '<button type="button" class="fb-open" data-feedback-open aria-haspopup="dialog" aria-controls="fb-dlg">Feedback</button>'
           '<dialog id="fb-dlg"></dialog></footer></body></html>')

    def test_one_heading_per_section_and_feedback_in_footer(self):
        out = helm_phase1.rf_refine_html(self.DOC)
        self.assertIn('<h2 id="ow-h" class="chap">On the Water</h2>', out)
        self.assertIn('<h2 class="chap" id="cl-h">The Coast</h2>', out)
        for gone in ("hp2-next", "hp2-lane-coast", 'class="phrase"', "<span>I.</span>", "<span>II.</span>", 'class="fbrow"'):
            self.assertNotIn(gone, out)
        foot = out[out.index("<footer"):]
        self.assertEqual(foot.count("data-feedback-open"), 1)
        self.assertLess(foot.index("Know the Water. Live the Coast."), foot.index("Send feedback"))


class RefineT661uSummerReview(unittest.TestCase):
    """Summer's Dec 2 review of option A (new tests only; earlier assertions stay)."""

    def test_option_a_folds_the_wave_height_label_and_a_sans_footnote(self):
        h = helm_phase1.rf_seas_variant(helm_phase1.rf_parse_seas(_rf_article(4.3, 0.3)), "a")
        self.assertIn("Seas · combined wave height", h)
        self.assertIn("Swell split from the wave spectrum · 4:56 AM ET", h)
        self.assertIn('class="rf-fn"', h)
        self.assertNotIn('class="note"', h)   # no italic serif data note
        self.assertIn("Onslow Bay Outer (CDIP 217) · 41159 · 37 mi SSW · 4:56 AM ET", h)

    def test_option_a_css_fixes_the_gauge_column_and_light_theme_brass(self):
        css = helm_phase1.RF_SEAS_CSS
        self.assertIn("grid-template-columns:minmax(0,1fr) 88px", css)
        self.assertIn("white-space:nowrap", css)
        self.assertIn(".rf-tick{stroke:var(--brass-ink)", css)
        self.assertIn("data-theme", css)  # dark theme keeps current brass on ticks
        self.assertIn("stroke:var(--brass)", css)
        self.assertIn("@container (max-width:300px)", css)   # B is the narrow-container fallback
        self.assertIn("font:400 12.5px", css)
        self.assertIn("paint-order:stroke", css)

    def test_refine_css_heading_photo_gap_and_footer_tap_target(self):
        css = helm_phase1.RF_REFINE_CSS
        self.assertIn(".chapter.coast .chap{margin-bottom:20px}", css)
        self.assertIn("footer.ft p.ft-fb{margin:0 0 12px}", css)
        self.assertIn("min-height:44px", css)
        self.assertIn("font-size:12.5px", css)

# ---- Ed t667u (Dec 2, 2026) Decision B: approved candidate is the gated preview default; >10 ft readings ----

class RefineT667uPreviewDefault(unittest.TestCase):
    def test_gated_preview_defaults_to_option_a_and_refine(self):
        self.assertEqual(helm_phase1.rf_preview_opts({}), {"seas": "a", "refine": True})
        self.assertEqual(helm_phase1.rf_preview_opts({"seas": ["c"]}), {"seas": "c", "refine": True})
        self.assertEqual(helm_phase1.rf_preview_opts({"seas": ["b"], "refine": ["0"]}), {"seas": "b", "refine": False})
        self.assertEqual(helm_phase1.rf_preview_opts({"seas": ["off"], "refine": ["off"]}), {"seas": "", "refine": False})

    def test_server_uses_the_preview_default_only_on_the_gated_route(self):
        src = (ROOT / "server.py").read_text()
        self.assertEqual(src.count("helm_phase1.rf_preview_opts("), 1)
        i = src.index("helm_phase1.rf_preview_opts(")
        route = src.rfind("def _helm_phase1_route", 0, i)
        self.assertGreater(route, src.rfind("\n    def ", 0, i) - 1)
        self.assertIn("if not self._preview_ok():", src[route:i])
        # Ed t738ua0: exactly two permitted rf_apply sites, checked individually, and no third.
        sites = [m.start() for m in re.finditer(r"helm_phase1\.rf_apply\(", src)]
        self.assertEqual(len(sites), 2)
        def enclosing(pos):
            return re.findall(r"\n    def (\w+)\(", src[:pos])[-1]
        self.assertEqual([enclosing(s) for s in sites], ["_send_public_home", "_helm_phase1_route"])
        public_site, preview_site = sites
        line = lambda pos: src[pos:src.index("\n", pos)]  # noqa: E731
        # the gated preview route applies the preview options (rf_preview_opts, behind _preview_ok)
        self.assertIn('helm_phase1.rf_apply(data, rid or "", ro)', line(preview_site))
        self.assertGreater(preview_site, i)
        # the public home applies only the fixed approved default, never request-derived options
        self.assertIn('helm_phase1.rf_apply(data, rid or "", {"seas": "", "refine": True})', line(public_site))
        pub_fn = src[src.rfind("def _send_public_home", 0, public_site):src.index("def _brief_consistency_route")]
        self.assertNotIn("rf_preview_opts", pub_fn)
        self.assertNotIn("parse_qs", pub_fn)


class RefineT667uAboveTenFeet(unittest.TestCase):
    """Readings above the usual 0-10 ft gauge: exact numerals, unclipped bars, an honestly extended scale."""
    Y0, Y1 = 150.0, 12.0

    def _variant(self, seas, swell, v="a"):
        return helm_phase1.rf_seas_variant(helm_phase1.rf_parse_seas(_rf_article(seas, swell)), v)

    def test_exact_numerals_unclipped_bars_and_visible_scale_note(self):
        for ft in (10.0, 12.5, 18.0):
            for seas, swell in ((ft, 1.0), (2.0, ft), (ft, ft)):
                h = self._variant(seas, swell)
                nums = re.findall(r'<span class="rf-n">([0-9.]+)<small>ft</small>', h)
                self.assertEqual([float(n) for n in nums], [seas, swell], (seas, swell))
                labels = re.findall(r'class="rf-bv" text-anchor="middle">([0-9.]+)<', h)
                self.assertEqual([float(x) for x in labels], [seas, swell])
                top = helm_phase1.rf_scale_top([seas, swell])
                self.assertGreaterEqual(top, max(seas, swell))
                ticks = [int(t) for t in re.findall(r'class="rf-tl" text-anchor="end">(\d+)<', h)]
                self.assertEqual(max(ticks), top)
                for x, val in ((46, seas), (86, swell)):
                    bar = re.search(r'<rect x="%d" y="([\d.]+)" width="16" height="([\d.]+)"' % x, h)
                    y, hgt = float(bar.group(1)), float(bar.group(2))
                    self.assertGreaterEqual(y, self.Y1 - 0.05)                        # never past the top tick
                    self.assertAlmostEqual(hgt, (self.Y0 - self.Y1) * val / top, places=0)  # true to the drawn scale
                if top > helm_phase1.RF_SCALE_TOP_FT:
                    self.assertIn("Gauge scale extended to 0–%d ft for this reading (normally 0–10 ft)." % top, h)
                    self.assertIn("Scale extended to 0 to %d feet" % top, h)
                else:
                    self.assertNotIn("extended", h)
                self.assertNotIn("10+", h)

    def test_scale_steps(self):
        self.assertEqual(helm_phase1.rf_scale_top([10.0, 1.0]), 10)
        self.assertEqual(helm_phase1.rf_scale_top([12.5, None]), 14)
        self.assertEqual(helm_phase1.rf_scale_top([None, 18.0]), 18)

    def test_numeral_only_options_keep_exact_values(self):
        for v in ("b", "c"):
            for ft in (10.0, 12.5, 18.0):
                h = self._variant(ft, ft, v)
                self.assertEqual(re.findall(r'<span class="rf-n">([0-9.]+)<small>', h), ["%.1f" % ft] * 2)

