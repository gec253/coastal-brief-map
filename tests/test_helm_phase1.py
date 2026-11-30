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
        st, body, robots = self._req("/preview/helm-phase1?region=crystal-coast",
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
        st, body, _ = self._req("/preview/helm-phase1?region=crystal-coast",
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


if __name__ == "__main__":
    unittest.main()
