"""Ed t724u: Moon Phase instrument (preview only). New tests; no existing test changed."""
from __future__ import annotations

import os
import re
import sys
import threading
import unittest
from datetime import date, datetime
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brief_astro  # noqa: E402
import refine_moon_1204 as RM  # noqa: E402
import server  # noqa: E402

KEY = "localtest-000000000000000000"
NOW = datetime(2026, 12, 4, 9, 0, tzinfo=brief_astro.ET)

def _page_with_moon(now=NOW):
    import signature_helm
    led, _ = signature_helm.moon(now, "Beaufort Inlet")
    return ('<html><head></head><body><p class="hp1-flag">Preview</p><div class="hp3-panel"><div class="ledger">%s'
            '</div></div><main><p>x</p></main></body></html>' % led)


class MoonGeometry(unittest.TestCase):
    def test_waxing_is_lit_on_the_right_and_waning_on_the_left(self):
        # first arc runs top->bottom; sweep 1 passes the right limb, sweep 0 the left
        self.assertTrue(RM.lit_path(0.25, True).startswith("M100 22 A78 78 0 0 1 100 178"))
        self.assertTrue(RM.lit_path(0.25, False).startswith("M100 22 A78 78 0 0 0 100 178"))

    def test_terminator_ellipse_follows_the_fraction(self):
        def rx(p):
            return float(re.findall(r"A([\d.]+) 78 0 0 [01] 100 22Z", p)[0])
        self.assertEqual(rx(RM.lit_path(0.5, True)), 0.0)        # quarter: straight terminator
        self.assertEqual(rx(RM.lit_path(1.0, True)), 78.0)       # full
        self.assertAlmostEqual(rx(RM.lit_path(0.25, True)), 39.0)
        self.assertTrue(RM.lit_path(0.25, True).endswith("0 0 0 100 22Z"))   # crescent bulges toward the lit limb
        self.assertTrue(RM.lit_path(0.75, True).endswith("0 0 1 100 22Z"))   # gibbous bulges away
        self.assertTrue(RM.lit_path(0.25, False).endswith("0 0 1 100 22Z"))
        self.assertTrue(RM.lit_path(0.75, False).endswith("0 0 0 100 22Z"))

    def test_eight_samples_use_the_shared_phase_names(self):
        names = [RM.sample(s)["name"] for s, _f, _w in RM.SAMPLES]
        self.assertEqual(names, ["New Moon", "Waxing Crescent", "First Quarter", "Waxing Gibbous", "Full Moon",
                                 "Waning Gibbous", "Last Quarter", "Waning Crescent"])
        for s, f, w in RM.SAMPLES:
            self.assertEqual(RM.sample(s)["name"], brief_astro.phase_name(f, w))
        self.assertIsNone(RM.sample("blue-moon"))

    def test_svg_is_local_only(self):
        svg = RM.moon_svg(0.4, True, "x", "label")
        self.assertNotRegex(svg, r"https?:|xlink:href|<image")
        self.assertIn('role="img"', svg)


class MoonInstrument(unittest.TestCase):
    def test_today_uses_the_shared_local_noon_reading_and_keeps_the_explanation(self):
        page = _page_with_moon()
        n = brief_astro.moon_at_local_noon(date(2026, 12, 4))
        out = RM.apply(page.encode(), {}, now=NOW).decode()
        self.assertIn('class="led mi" id="moon"', out)
        self.assertIn('<b class="mi-name">%s</b>' % n["name"], out)
        self.assertIn('<span class="mi-num">%d<small>%%</small>' % n["illuminationPct"], out)
        self.assertIn(brief_astro.NOON_LABEL, out)
        self.assertIn("Not a live fetch.", out)
        self.assertIn(RM.lit_path(n["fraction"], n["waxing"]), out)
        self.assertNotIn("SAMPLE", out.split("</head>", 1)[1].replace("Ed t724u", ""))
        self.assertEqual(out.count('id="moon"'), 1)

    def test_sample_is_labelled_and_names_todays_reading(self):
        out = RM.apply(_page_with_moon().encode(), {"moon_sample": ["full"]}, now=NOW).decode()
        self.assertIn("SAMPLE · not today’s moon", out)
        self.assertIn('<b class="mi-name">Full Moon</b>', out)
        n = brief_astro.moon_at_local_noon(date(2026, 12, 4))
        self.assertIn("Today’s reading is %s, %d%%." % (n["name"], n["illuminationPct"]), out)

    def test_disagreeing_reading_leaves_the_page_unchanged(self):
        page = _page_with_moon().replace("%", "", 0)
        wrong = re.sub(r"· \d+%</b>", "· 101%</b>", page).encode()
        self.assertIs(RM.apply(wrong, {}, now=NOW), wrong)

    def test_off_and_unavailable_states_are_unchanged(self):
        page = _page_with_moon().encode()
        self.assertIs(RM.apply(page, {"moon": ["off"]}, now=NOW), page)
        unav = (b'<html><head></head><body><div class="led"><span class="lk">MOON PHASE <i class="k off">UNAVAILABLE</i>'
                b'</span><b>\xe2\x80\x94</b><span class="ls">Moon phase could not be computed.</span></div></body></html>')
        self.assertIs(RM.apply(unav, {}, now=NOW), unav)

    def test_sheet_has_today_plus_eight_samples(self):
        out = RM.apply(_page_with_moon().encode(), {"moon_sheet": ["1"]}, now=NOW).decode()
        self.assertEqual(out.count('class="led mi'), 9)
        self.assertEqual(out.count("SAMPLE · not today’s moon"), 8)


class PreviewOnlyHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path, cookie=None):
        saved = os.environ.get("PREVIEW_KEY")
        os.environ["PREVIEW_KEY"] = KEY
        try:
            conn = HTTPConnection("127.0.0.1", self.port, timeout=90)
            conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
            r = conn.getresponse()
            body = r.read()
            conn.close()
            return r.status, body
        finally:
            if saved is None:
                os.environ.pop("PREVIEW_KEY", None)
            else:
                os.environ["PREVIEW_KEY"] = saved

    def test_preview_switches_need_the_cookie(self):
        for q in ("moon_sheet=1", "seas=tubes", "moon_sample=full"):
            st, _ = self._get("/preview/helm-phase1?region=crystal-coast&" + q)
            self.assertEqual(st, 404, q)

    def test_public_home_ignores_the_switches(self):
        # Ed t738ua0: public homes serve the approved moon + editorial refinements (and Seas Concept B on
        # saltwater only). The preview query switches are still ignored: no SAMPLE sheet, no preview banner.
        for rid, salt in (("crystal-coast", True), ("falls-lake", False), ("jordan-lake", False), ("neuse-river", False)):
            st, body = self._get("/?region=%s&moon_sheet=1&seas=tubes&moon_sample=full" % rid)
            self.assertEqual(st, 200, rid)
            for marker in (b"refine-moon", b"refine-edit", b"mi-svg"):
                self.assertIn(marker, body, (rid, marker))
            for marker in (b"refine-seas-b", b"sb-pair"):
                (self.assertIn if salt else self.assertNotIn)(marker, body, (rid, marker))
            for marker in (b"Ed t724u", b'class="k mi-sample"', b'class="sb-sheet-c"', b'class="mi-sheet"',
                           b"hp1-flag", b"Private preview", b"/preview/"):
                self.assertNotIn(marker, body, (rid, marker))
            self.assertEqual(body.count(b'class="led mi'), 1, rid)

    def test_gated_preview_draws_the_instrument(self):
        ck = "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))
        st, body = self._get("/preview/helm-phase1?region=crystal-coast&seas=tubes", ck)
        self.assertEqual(st, 200)
        self.assertIn(b'class="led mi" id="moon"', body)


class MoonT725uRevisions(unittest.TestCase):
    """Ed t725u: dark-mode earthshine and tighter tablet/desktop card; geometry unchanged."""

    def test_dark_unlit_disc_is_visible_but_stays_dark(self):
        css = RM.MOON_CSS
        m = re.search(r'html\[data-theme="dark"\] \.mi-shade,html\.dark \.mi-shade\{fill:#([0-9A-F]{6});opacity:([0-9.]+)\}', css)
        self.assertIsNotNone(m)
        self.assertLess(sum(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)) / 3, 48)  # shade stays near-black
        self.assertGreaterEqual(float(m.group(2)), 0.75)
        self.assertLess(float(m.group(2)), 0.9)   # crater texture shows faintly through
        self.assertIn('html[data-theme="dark"] .mi-limb', css)

    def test_tablet_desktop_card_is_constrained(self):
        self.assertIn("@media (min-width:768px){.ledger>.led.mi{grid-column:span 2;max-width:520px}", RM.MOON_CSS)


class MoonT728uClearance(unittest.TestCase):
    def test_card_keeps_right_clearance_so_the_bezel_is_off_the_edge(self):
        self.assertIn("align-items:center;padding:6px 14px 6px 0}", RM.MOON_CSS)


class PublicReleaseT735u(unittest.TestCase):
    """Ed t735u: public Helm homes serve the frozen preview refinements; query switches stay ignored."""

    SHARED = (b"refine-moon", b"refine-edit", b"mi-svg")
    SEAS = (b"refine-seas-b", b"sb-pair")  # saltwater homes only; fresh has no seas card
    # CSS always mentions .mi-sample / .mi-sheet; these are the SAMPLE-sheet HTML hooks only.
    PREVIEW_ONLY = (b"Ed t724u", b"Private preview", b"/preview/", b"hp1-flag",
                    b'class="k mi-sample"', b'class="sb-sheet-c"', b'class="mi-sheet"')

    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path, cookie=None):
        saved = os.environ.get("PREVIEW_KEY")
        os.environ["PREVIEW_KEY"] = KEY
        try:
            conn = HTTPConnection("127.0.0.1", self.port, timeout=90)
            conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
            r = conn.getresponse()
            body = r.read()
            conn.close()
            return r.status, body
        finally:
            if saved is None:
                os.environ.pop("PREVIEW_KEY", None)
            else:
                os.environ["PREVIEW_KEY"] = saved

    def test_public_home_serves_the_approved_refinements(self):
        for rid, salt in (("crystal-coast", True), ("falls-lake", False)):
            st, body = self._get("/?region=" + rid)
            self.assertEqual(st, 200, rid)
            for marker in self.SHARED:
                self.assertIn(marker, body, (rid, marker))
            for marker in self.SEAS:
                (self.assertIn if salt else self.assertNotIn)(marker, body, (rid, marker))
            for bad in self.PREVIEW_ONLY:
                self.assertNotIn(bad, body, (rid, bad))
            self.assertIn(b'class="ft-fb"', body, rid)
            self.assertIn(b"data-feedback-open", body, rid)
            self.assertNotIn(b"<span>I.</span>", body, rid)
            self.assertNotIn(b"<span>II.</span>", body, rid)

    def test_public_home_still_ignores_preview_query_switches(self):
        for rid, salt in (("crystal-coast", True), ("falls-lake", False)):
            st, body = self._get(
                "/?region=%s&moon_sheet=1&seas=tubes&moon_sample=full&seas_sheet=1&edit=0" % rid)
            self.assertEqual(st, 200, rid)
            for marker in self.SHARED:
                self.assertIn(marker, body, (rid, marker))
            for marker in self.SEAS:
                (self.assertIn if salt else self.assertNotIn)(marker, body, (rid, marker))
            for bad in self.PREVIEW_ONLY:
                self.assertNotIn(bad, body, (rid, bad))
            self.assertEqual(body.count(b'class="led mi'), 1, rid)

    def test_cape_fear_stays_404_publicly(self):
        st, body = self._get("/?region=cape-fear-river")
        self.assertEqual(st, 404)
        for marker in self.SHARED + self.SEAS:
            self.assertNotIn(marker, body, marker)


if __name__ == "__main__":
    unittest.main()
