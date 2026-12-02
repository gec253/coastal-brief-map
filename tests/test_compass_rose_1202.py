"""Ed t667u item 4 (2 Dec 2026): nautical compass rose CONCEPTS A and B, private preview only.

New tests only. They pin the preview needle geometry (both tips r70 to r71.2, red tip at from_deg, white
tip at (from + 180) % 360), the data-quality states, and that nothing public changes.
"""
from __future__ import annotations

import math
import os
import re
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import compass_rose as C  # noqa: E402
import helm_phase1 as H  # noqa: E402
import server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEY = "localtest-000000000000000000"
OBS = {"kind": "observed", "speed_kt": 11, "gust_kt": 15, "from_deg": 20, "station_name": "Fixture", "time": "6:48 AM ET"}
HARBOR = {"kind": "observed", "speed_kt": 8, "from_deg": 20, "station_name": "Harbor", "time": "6:40 AM ET"}


def _page(state, harbor=None, variant="a"):
    inner = H.render_wind_instrument(state, harbor=harbor, title="Wind now")
    html = "<html><head></head><body>%s</body></html>" % inner
    return inner, C.apply(html.encode(), variant).decode()


def _needle_tips(page: str, n: int = 0):
    """Rotated red and white tip coordinates of the n-th preview needle, from its own path data."""
    g = re.findall(r'<g class="cr-needle" data-from-deg="([-\d.]+)" data-arrow-deg="([-\d.]+)" transform="rotate\(([-\d.]+)\)">(.*?)</g>', page, re.S)[n]
    rot = float(g[2])
    red = re.search(r'class="cr-rl" d="M([-\d.]+) ([-\d.]+)', g[3])
    white = re.search(r'class="cr-wl" d="M([-\d.]+) ([-\d.]+)', g[3])
    pt = lambda m: C.rotate((float(m.group(1)), float(m.group(2))), rot)
    return float(g[0]), float(g[1]), pt(red), pt(white)


class NeedleGeometry(unittest.TestCase):
    def test_tips_between_r70_and_r71_2_both_variants_every_bearing(self):
        for v in C.VARIANTS:
            for deg in (0, 20, 45, 90, 137, 180, 225, 270, 315, 359):
                st = dict(OBS, from_deg=deg)
                _, page = _page(st, variant=v)
                frm, arrow, red, white = _needle_tips(page)
                stroke = 1.0 if v == "b" else 0.75  # B light outline is 2; A stays 1.5
                for tip in (red, white):
                    r = math.hypot(*tip)
                    self.assertGreaterEqual(r, 70.0 - 1e-6, (v, deg))
                    self.assertLessEqual(r + stroke, 71.2, (v, deg))

    def test_red_tip_is_from_deg_and_white_tip_is_downwind(self):
        for v in C.VARIANTS:
            for deg in (0, 20, 90, 200, 337, 359):
                _, page = _page(dict(OBS, from_deg=deg), variant=v)
                frm, arrow, red, white = _needle_tips(page)
                self.assertAlmostEqual(C.bearing_of(red), deg % 360, places=1, msg=(v, deg))
                self.assertAlmostEqual(C.bearing_of(white), (deg + 180) % 360, places=1, msg=(v, deg))
                self.assertEqual(frm, deg % 360)
                self.assertEqual(arrow, (deg + 180) % 360)

    def test_needle_is_a_double_pointed_lozenge_140_by_18_or_20(self):
        for v, w in (("a", 18.0), ("b", 20.0)):
            g = C.needle_points(v)
            self.assertEqual(math.dist(g["red_tip"], g["white_tip"]), 140.0)
            self.assertEqual(math.dist(g["left"], g["right"]), w)

    def test_tips_stay_inside_the_letter_ring(self):
        # Preview cardinals sit at r81.5, 22 px; cap-height inner edge is ~r73.8.
        # B's 2 px outline reaches r71, still inside. The public letter-clearance
        # test is unchanged (it only inspects helm_phase1.WI_ARROW).
        inner = C.CARDINAL_R - 22.0 * C.CAP_EM / 2.0
        self.assertGreater(inner, 72.0)
        self.assertLess(C.TIP_R + 1.0, inner)

    def test_rotation_of_point_matches_bearing_helper(self):
        self.assertAlmostEqual(C.bearing_of(C.rotate((0, -70), 90)), 90.0, places=6)
        self.assertAlmostEqual(C.bearing_of(C.rotate((0, 70), 90)), 270.0, places=6)


class Rendering(unittest.TestCase):
    def test_observed_replaces_arrow_and_rim_marker_keeps_bearing(self):
        old, page = _page(OBS, HARBOR, "a")
        self.assertIn("wi-arrow", old)
        self.assertNotIn('class="wi-arrow"', page)
        self.assertNotIn('class="wi-from-g"', page)
        self.assertEqual(page.count('class="cr-needle"'), 2)  # hero and harbor inset
        self.assertIn('data-from-deg="20"', page)
        # reading column and source line are the existing ones, byte for byte
        for frag in ('<p class="wi-spd">11<small>kt</small></p>', "NNE <span>20°</span>",
                     "From the North-Northeast", "Blowing South-Southwest", "6:48 AM ET"):
            self.assertIn(frag, old)
            self.assertIn(frag, page)

    def test_labels_and_aria(self):
        _, page = _page(OBS, None, "b")
        self.assertIn("<span>From</span>", page)
        self.assertIn("<span>Blowing to</span>", page)
        self.assertIn('class="cr-key"', page)
        self.assertIn("Wind from NNE 20 degrees, blowing toward SSW. Red needle tip marks where wind comes from.", page)
        self.assertIn("<title>", page)
        self.assertNotIn('class="wi-key"', page)
        self.assertNotIn("From (red tip)", page)

    def test_legend_has_no_separator_glyph(self):
        import html as _html
        _, page = _page(OBS, None, "b")
        m = re.search(r'<p class="cr-key"[^>]*>(.*?)</p>', page, re.S)
        self.assertIsNotNone(m)
        text = re.sub(r"<[^>]+>", "", m.group(1))
        text = _html.unescape(text)
        for g in ('·', '•', '–', '—', '-', '|', '/', ':', '∙', '⋅', '●', '○'):
            self.assertNotIn(g, text, g)
        self.assertIn("From", text)
        self.assertIn("Blowing to", text)
        self.assertNotIn("cr-key-dot", page)
        self.assertIn(".cr-key > span:first-of-type{margin-right:14px}", C.CSS)

    def test_face_is_stationary_and_unchanged(self):
        old, page = _page(OBS, None, "a")
        for frag in re.findall(r'<g class="wi-ticks">.*?</g>', old, re.S):
            self.assertIn(frag, page)
        self.assertIn('<circle class="wi-bezel" r="95"/><circle class="wi-face" r="91"/>', page)
        # letters are rewritten to r81.5 (cardinal) / r83 (intercardinal); the face itself does not rotate
        self.assertIn('x="0" y="-81.5">N</text>', page)
        self.assertEqual(len(re.findall(r'<g class="cr-needle"[^>]*transform="rotate', page)), 1)
        self.assertNotIn('class="wi-face" r="91" transform', page)

    def test_rose_a_points_and_radii(self):
        a = C.rose_a()
        self.assertEqual(a.count('class="cr-pl"'), 16)
        self.assertEqual(a.count('class="cr-ps"'), 16)
        self.assertIn('<circle class="cr-ring30" r="30"/>', a)
        reach = max(math.hypot(float(x), float(y)) for x, y in re.findall(r"M([-\d.]+) ([-\d.]+) L0 0", a))
        self.assertLessEqual(reach, 64.0 + 1e-6)

    def test_rose_b_geometry_facets_and_numerals(self):
        b = C.rose_b()
        self.assertEqual(b.count('class="cr-b-pl"'), 4)
        self.assertEqual(b.count('class="cr-b-ps"'), 4)
        self.assertEqual(b.count("cr-b-inter"), 4)
        self.assertIn('<circle class="cr-ring30" r="30"/>', b)
        self.assertEqual(len(re.findall(r"<text ", b)), 8)
        for n in ("030", "060", "120", "150", "210", "240", "300", "330"):
            self.assertIn(">%s<" % n, b)
        for n in (">000<", ">090<", ">180<", ">270<"):
            self.assertNotIn(n, b)
        # numerals sit at r76; CSS hides them under a 200 px dial
        self.assertIn('data-deg="30" data-r="76"', b)
        self.assertIn("@container (max-width:199px){.cr-deg{display:none}}", C.CSS)
        self.assertIn("stroke-width:1.5", C.CSS)
        self.assertLessEqual(C.rose_b_reach(), 70.0)
        reach = max(math.hypot(float(x), float(y)) for x, y in re.findall(r'class="cr-b-out[^"]*" d="M([-\d.]+) ([-\d.]+)', b))
        self.assertLessEqual(reach + 0.75, 70.0)

    def test_harbor_inset_gets_needle_only(self):
        _, page = _page(dict(OBS), HARBOR, "a")
        hb = page[page.index('class="wi-hb-dial"'):]
        hb = hb[:hb.index("</svg>")]
        self.assertIn('class="cr-needle"', hb)
        self.assertNotIn('class="cr-rose', hb)
        self.assertNotIn('class="cr-deg"', hb)
        self.assertEqual(hb.count("<text"), 1)  # N only


class States(unittest.TestCase):
    def test_calm_has_no_needle_and_never_zero_with_direction(self):
        old, page = _page({"kind": "calm", "calm": True, "speed_kt": 0, "station_name": "F", "time": "6:48 AM ET"}, None, "a")
        self.assertNotIn('class="cr-needle"', page)
        self.assertIn(">CALM</text>", page)
        self.assertIn('class="cr-rose', page)
        self.assertIn('<p class="wi-spd wi-spd-calm">Calm</p>', page)
        self.assertNotIn("0 kt", page)
        self.assertNotIn('class="cr-key"', page)

    def test_variable_has_no_needle_keeps_speed(self):
        _, page = _page({"kind": "variable", "variable": True, "speed_kt": 4, "station_name": "F"}, None, "b")
        self.assertNotIn('class="cr-needle"', page)
        self.assertIn(">VRB</text>", page)
        self.assertIn('<p class="wi-spd">4<small>kt</small></p>', page)
        self.assertIn("Variable", page)

    def test_unavailable_has_no_needle_no_rose_and_no_zero(self):
        for v in C.VARIANTS:
            _, page = _page({"kind": "unavailable", "station_name": "F"}, None, v)
            self.assertNotIn('class="cr-needle"', page)
            self.assertNotIn('class="cr-rose', page)
            self.assertNotIn('class="cr-deg"', page)
            self.assertIn("Wind reading unavailable", page)
            self.assertIn("cr-k-unavailable", page)
            self.assertNotRegex(page, r'<p class="wi-spd[^"]*">0')

    def test_forecast_and_stale_keep_their_kind(self):
        _, f = _page({"kind": "forecast", "speed_kt": 14, "from_deg": 235, "station_name": "NWS", "time": "valid 2:00 PM ET"}, None, "a")
        self.assertIn("cr-k-forecast", f)
        self.assertIn("wi-t-forecast", f)
        self.assertRegex(C.CSS, r"\.cr-k-forecast \.cr-ol\{stroke-width:2;stroke-dasharray:28 9")
        self.assertIn("fill-opacity:.25", C.CSS)
        self.assertIn('data-from-deg="235"', f)
        _, s = _page({"kind": "stale", "speed_kt": 9, "from_deg": 310, "age_min": 95, "station_name": "F"}, None, "b")
        self.assertIn("cr-k-stale", s)
        self.assertIn("wi-t-stale", s)
        self.assertIn(".cr-k-stale .cr-needle{opacity:.5}", C.CSS)


class Colours(unittest.TestCase):
    def test_palette_matches_spec(self):
        # Shared red tokens (t671u) plus A's retained ivory shade, B's light white shade, and dark ivory.
        for c in ("#A3202B", "#7E1820", "#E5524A", "#BC3E37", "#FFFFFF", "#E9E4D8", "#DCD5C6",
                  "#0B2A3D", "#F6F1E7", "#D9D2C2", "#C4A36A", "#7A5C24", "#E0C48A"):
            self.assertIn(c, C.CSS)
        self.assertIn("--wi-red:", C.CSS)
        self.assertIn("--wi-red-shade:", C.CSS)
        self.assertIn("fill:var(--brass)}.cr-pin{fill:var(--navy)}", C.CSS)  # brass hub, navy pin
        self.assertIn(".cr-spine{stroke:var(--cr-edge);stroke-width:.75", C.CSS)
        self.assertIn(".cr-b .cr-ol{stroke-width:2}", C.CSS)



    def test_questionable_and_related_pass_through(self):
        inst = H.wi_quality_chip(H.render_wind_instrument(dict(OBS, kind="related"), HARBOR), True)
        for v in C.VARIANTS:
            page = C.apply(("<html><head></head><body>%s</body></html>" % inst).encode(), v).decode()
            self.assertIn("Questionable reading", page)
            self.assertIn("wi-t-related", page)
            self.assertIn("Related station", page)
            self.assertIn("NNE <span>20°</span>", page)
            self.assertIn("6:48 AM ET", page)
            self.assertIn('class="cr-needle"', page)
            self.assertIn("Harbor", page)


class LettersAndNumerals(unittest.TestCase):
    def test_preview_cardinal_letters_are_ink_at_r81_5(self):
        _, page = _page(OBS, None, "b")
        m = re.search(r'<text class="wi-cd" x="([-\d.]+)" y="([-\d.]+)">N</text>', page)
        self.assertAlmostEqual(math.hypot(float(m.group(1)), float(m.group(2))), C.CARDINAL_R, places=1)
        self.assertIn(".cr-dial .wi-cd,.cr-dial .wi-cards text,.cr-dial .wi-cards text:first-child{"
                      'font:700 22px/1 "Barlow Condensed",sans-serif;fill:var(--ink)}', C.CSS)
        self.assertIn('.cr-dial .wi-cd-i{font-size:13px;font-weight:600;fill:var(--ink2)}', C.CSS)
        # N is never coloured red (the first-child brass rule is overridden)
        self.assertIn("text:first-child{font:700 22px/1", C.CSS)
        self.assertNotIn(".wi-cd{fill:var(--wi-red)", C.CSS)

    def test_preview_letter_clearance_for_the_new_needle(self):
        inner = min(math.hypot(*p) for name in ("N", "NE", "E", "W") for p in C.letter_box(name))
        self.assertGreater(inner, C.TIP_R + 1.0)

    def test_numeral_inner_edge_at_least_r72_and_no_letter_overlap(self):
        for deg in C.numeral_degrees():
            self.assertGreaterEqual(C.numeral_inner_r(deg), 72.0, deg)
            corners = C.numeral_box(deg)
            self.assertGreaterEqual(min(math.hypot(*p) for p in corners), 72.0, deg)
            for name in ("N", "NE", "E", "SE", "S", "SW", "W", "NW"):
                self.assertFalse(C.boxes_overlap(corners, C.letter_box(name)), (deg, name))
        # ticks stay at r83 (numerals' outer edge is short of them, so they were not pushed to r84)
        _, page = _page(dict(OBS, from_deg=30), None, "b")
        self.assertIn('x1="23.29" y1="-86.93" x2="21.48" y2="-80.17"', page)  # 15° major tick, inner r83
        self.assertIn('data-deg="30"', page)


class Isolation(unittest.TestCase):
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

    def _cookie(self):
        return "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))

    def test_compass_query_needs_the_preview_cookie(self):
        st, _ = self._get("/preview/helm-phase1?region=crystal-coast&compass=a")
        self.assertEqual(st, 404)

    def test_public_pages_ignore_the_compass_query(self):
        for p in ("/?region=crystal-coast&compass=a", "/wind?compass=b"):
            st, body = self._get(p)
            self.assertNotIn(b'class="cr-needle"', body, p)
            self.assertNotIn(b"cr-compass", body, p)
            self.assertNotIn(b"compass rose concept", body.lower(), p)

    def test_preview_default_unchanged_and_query_opts_in(self):
        ck = self._cookie()
        st0, b0 = self._get("/preview/helm-phase1?region=crystal-coast", ck)
        self.assertEqual(st0, 200)
        self.assertNotIn(b'class="cr-needle"', b0)
        self.assertNotIn(b"cr-compass", b0)
        for v in ("a", "b"):
            st, b = self._get("/preview/helm-phase1?region=crystal-coast&compass=" + v, ck)
            self.assertEqual(st, 200)
            self.assertIn(b'class="cr-needle"', b)
            self.assertIn(b"cr-%s " % v.encode(), b)
        st, bx = self._get("/preview/helm-phase1?region=crystal-coast&compass=zzz", ck)
        self.assertNotIn(b'class="cr-needle"', bx)

    def test_shared_instrument_code_is_not_edited_or_imported_by_it(self):
        src = (ROOT / "helm_phase1.py").read_text()
        self.assertNotIn("compass_rose", src)
        self.assertIn('WI_ARROW = (', src)
        inner = H.render_wind_instrument(OBS, HARBOR)
        self.assertNotIn("cr-", inner)
        self.assertIn('class="wi-arrow"', inner)

    def test_server_imports_the_module_lazily_behind_the_query(self):
        src = (ROOT / "server.py").read_text()
        self.assertNotRegex(src, r"(?m)^import compass_rose")
        self.assertEqual(src.count("import compass_rose"), 1)
        for m in re.finditer(r"import compass_rose", src):
            self.assertIn("compass", src[max(0, m.start() - 160):m.start()])


class HubCompassLinksT675u(Isolation):
    """Ed t675u: the gated /preview hub lists the two compass concepts and the current instrument,
    plus every other Dec 2 approved preview. Markup only; the Helm default still carries seas=a / refine."""

    LINKS = (
        ("Concept A — Classic Nautical Rose",
         "/preview/helm-phase1?region=crystal-coast&compass=a"),
        ("Concept B — Mariner’s Card",
         "/preview/helm-phase1?region=crystal-coast&compass=b"),
        ("Current Wind Instrument — for comparison",
         "/preview/helm-phase1?region=crystal-coast"),
    )

    def test_hub_is_404_without_the_cookie(self):
        self.assertEqual(self._get("/preview")[0], 404)

    def test_hub_lists_the_three_compass_links_and_approved_previews(self):
        st, body = self._get("/preview", self._cookie())
        self.assertEqual(st, 200)
        text = body.decode()
        self.assertIn("noindex", text)
        for label, href in self.LINKS:
            self.assertIn(label, text)
            self.assertIn('href="%s"' % href.replace("&", "&amp;"), text)
        self.assertIn("Signature Helm", text)
        self.assertIn('href="/preview/brief-consistency?region=crystal-coast"', text)
        self.assertIn("Morning Brief · consistency preview", text)
        self.assertIn('href="/lake?region=cape-fear-river"', text)
        self.assertIn("Cape Fear River /lake", text)
        self.assertIn("Auto theme", text)
        self.assertIn("no separate Auto-theme URL", text)

    def test_hub_links_are_gated_and_helm_default_includes_refinements(self):
        for label, href in self.LINKS:
            self.assertEqual(self._get(href)[0], 404, href)
            st, body = self._get(href, self._cookie())
            self.assertEqual(st, 200, href)
            self.assertIn(b"rf-seas-a", body, href)
            self.assertIn(b"hp-refine", body, href)
            self.assertIn(b"Send feedback", body, href)
            if "compass=a" in href:
                self.assertIn(b"cr-needle", body)
                self.assertIn(b"cr-a ", body)
            elif "compass=b" in href:
                self.assertIn(b"cr-needle", body)
                self.assertIn(b"cr-b ", body)
            else:
                self.assertNotIn(b"cr-needle", body)
                self.assertNotIn(b"cr-compass", body)


if __name__ == "__main__":
    unittest.main()
