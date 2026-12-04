"""Ed t667u item 4 (2 Dec 2026): nautical compass rose CONCEPTS A and B, private preview only.

New tests only. They pin the preview needle geometry (both tips r70 to r71.2, red tip at from_deg, white
tip at (from + 180) % 360), the data-quality states, the Helm preview Before You Launch wind card (Wave 1, Ed t676u),
related-station / regional-reference labeling beside the B dial and trip-bar scroll room (Ed t677u), and that nothing public changes.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import threading
import unittest
from datetime import datetime
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import compass_rose as C  # noqa: E402
import helm_phase1 as H  # noqa: E402
import server  # noqa: E402
from tests._clock import freeze_modules  # noqa: E402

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


def _circ_diff(a: float, b: float) -> float:
    """Signed minimal angular difference a - b in degrees, in [-180, 180): 0 and 360 are the same bearing."""
    return ((a - b + 180.0) % 360.0) - 180.0


def _assert_bearing(testcase, actual: float, expected: float, msg=None):
    """Circular version of assertAlmostEqual(actual, expected, places=1): the same tolerance (rounds to 0.0 at one
    decimal place, i.e. under 0.05 degrees), but measured as the minimal angle around the compass (Ed t709u)."""
    testcase.assertAlmostEqual(_circ_diff(actual, expected), 0.0, places=1, msg=msg)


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




# ---- Ed t676u Wave 1: frozen B on the Helm preview Before You Launch wind card ----

def _byl_card(**kw):
    card = dict(kind="rel", kt=11, mph=13, gust_kt=15, gust_mph=17, deg=20, dir="NNE",
                calm=False, station_name="Bogue Field MCALF", station_id="KNJM",
                source="NWS ASOS KNJM", time="2026-12-02T06:48:00-05:00", when="6:48 AM ET")
    card.update(kw)
    return card


def _byl_json(card, variant="b"):
    raw = json.dumps({"id": "x", "cards": {"wind_obs": card},
                      "fragments": {"wind_obs": "<section>old</section>"}}).encode()
    rw = (lambda h, v=variant: C.rewrite(h, v)) if variant else None
    return json.loads(H.upgrade_byl_json(raw, rewrite_wind=rw))


# Fixture card time is 2026-12-02T06:48:00-05:00 (displayed as "6:48 AM ET").
# helm_phase1.wi_byl_fragment / wi_byl_wind_fragment pass datetime.now(timezone.utc)
# into wind_instrument.from_byl_card, which marks a reading unavailable once its
# age exceeds conditions.MAX_AGE_H (12 hours). Freeze that now() so these tests
# stay within the window regardless of the real date (Ed t688u).
_BYL_FIXTURE_NOW = datetime.fromisoformat("2026-12-02T07:00:00-05:00")


class BylWave1(unittest.TestCase):
    def setUp(self):
        freeze_modules(self, _BYL_FIXTURE_NOW, "helm_phase1")

    def test_upgrade_rewrites_wind_obs_before_dumps_and_keeps_source_and_time(self):
        card = _byl_card()
        out = _byl_json(card, "b")
        self.assertEqual(out["cards"]["wind_obs"], card)
        frag = out["fragments"]["wind_obs"]
        self.assertIn("Bogue Field MCALF", frag)
        self.assertIn("KNJM", frag)
        self.assertIn("NWS ASOS KNJM", frag)
        self.assertIn("6:48 AM ET", frag)
        self.assertIn("cr-needle", frag)
        self.assertIn("cr-b", frag)
        frm, arrow, red, white = _needle_tips(frag)
        self.assertAlmostEqual(C.bearing_of(red), 20.0, places=1)
        self.assertAlmostEqual(C.bearing_of(white), 200.0, places=1)
        self.assertEqual(frm, 20.0)
        self.assertEqual(arrow, 200.0)
        for tip in (red, white):
            r = math.hypot(*tip)
            self.assertGreaterEqual(r, 70.0 - 1e-6)
            self.assertLessEqual(r + 1.0, 71.2)

    def test_without_the_hook_the_fragment_stays_the_current_instrument(self):
        frag = _byl_json(_byl_card(), variant="")["fragments"]["wind_obs"]
        self.assertIn('class="wi-dial"', frag)
        self.assertNotIn("cr-needle", frag)
        self.assertIn('class="wi-arrow"', frag)

    def test_states_keep_source_timestamp_and_needle_rules(self):
        cases = {
            "related": _byl_card(),
            "stale": _byl_card(kind="stale"),
            "calm": _byl_card(kt=0, mph=0, deg=None, dir=None, calm=True, gust_kt=None, gust_mph=None),
            "variable": _byl_card(kt=6, mph=7, deg=None, dir=None, calm=False, gust_kt=None, gust_mph=None),
            "unavailable": _byl_card(kind="unav", kt=None, mph=None, deg=None, dir=None, gust_kt=None, gust_mph=None),
            "questionable": _byl_card(quality="questionable"),
        }
        for name, card in cases.items():
            frag = _byl_json(card, "b")["fragments"]["wind_obs"]
            self.assertIn("Bogue Field MCALF", frag, name)
            self.assertIn("NWS ASOS KNJM", frag, name)
            if name != "unavailable":
                self.assertIn("6:48 AM ET", frag, name)
            needles = re.findall(r'<g class="cr-needle" data-from-deg="([-\d.]+)"', frag)
            if name in ("calm", "variable", "unavailable"):
                self.assertEqual(needles, [], name)
                self.assertNotIn("0 kt", frag.lower().replace(">", "") if False else frag, name)
                self.assertNotIn(">0</", frag, name)
            else:
                self.assertTrue(needles, name)
                self.assertAlmostEqual(float(needles[0]) % 360, 20.0, places=3, msg=name)
            if name == "calm":
                self.assertIn("CALM", frag)
                self.assertNotIn("cr-needle", frag)
            if name == "variable":
                self.assertIn("VRB", frag)
                self.assertIn("6", frag)  # speed kept
            if name == "unavailable":
                self.assertIn("cr-k-unavailable", frag)
                self.assertNotIn("cr-rose", frag)
            if name == "stale":
                self.assertIn("cr-k-stale", frag)
            if name == "questionable":
                self.assertIn("Questionable reading", frag)

    def test_forecast_instrument_in_a_byl_fragment_keeps_kind(self):
        # BYL wind_obs is a station reading, but the same rewrite must preserve a forecast dial
        # if one is ever present (hourly strip stays forecast; no math changes).
        st = {"kind": "forecast", "speed_kt": 12, "gust_kt": 18, "from_deg": 60,
              "station_name": "NWS", "source": "NWS", "valid_time": "2026-12-02T12:00:00-05:00"}
        inner = H.render_wind_instrument(st, title="Wind now")
        out = C.rewrite(inner, "b")
        self.assertIn("cr-k-forecast", out)
        self.assertIn("NWS", out)
        frm, arrow, red, white = _needle_tips(out)
        self.assertAlmostEqual(C.bearing_of(red), 60.0, places=1)
        self.assertAlmostEqual(C.bearing_of(white), 240.0, places=1)

    def test_apply_injects_css_on_a_shell_with_no_dial(self):
        shell = ('<html><head></head><body><p class="hp1-flag"><b>Private preview</b> '
                 'Before You Launch</p><section data-card="wind_obs">loading</section></body></html>')
        out = C.apply(shell.encode(), "b").decode()
        self.assertIn('id="cr-compass"', out)
        self.assertIn("Compass rose concept B, Mariner&#x27;s Card", out)
        self.assertNotIn('<g class="cr-needle"', out)
        # invalid variant is a no-op, including on a shell
        self.assertEqual(C.apply(shell.encode(), ""), shell.encode())
        self.assertEqual(C.apply(shell.encode(), "zzz"), shell.encode())

    def test_related_station_labeling_stays_visible_beside_the_b_dial(self):
        """A Cedar Point-style related-station reading must not look like a measurement at the ramp.
        Station name, distance, the Related station tag, and the not-at-the-ramp note stay in the
        same wind card as the frozen B dial after rewrite (visible text, not only SVG aria)."""
        card = _byl_card(
            source="NWS ASOS KNJM · Bogue Field MCALF, 4.7 mi",
            note="Measured at the station, not at the ramp. Airport anemometer over land.",
        )
        hours = [
            {"t": "2026-12-02T10:00:00-05:00", "mph": 12, "dir": "NNE"},
            {"t": "2026-12-02T11:00:00-05:00", "mph": 14, "dir": "N"},
        ]
        frag = C.rewrite(H.wi_byl_wind_fragment(card, hours), "b")
        self.assertIn("cr-b", frag)
        self.assertIn("cr-needle", frag)
        self.assertIn('data-card="wind_obs"', frag)
        # Visible chrome next to the dial — strip the SVG so aria/title cannot satisfy these.
        visible = re.sub(r"<svg[\s\S]*?</svg>", " ", frag)
        self.assertIn("Related station", visible)
        self.assertIn("wi-t-related", visible)
        self.assertIn("Bogue Field MCALF", visible)
        self.assertIn("KNJM", visible)
        self.assertIn("4.7 mi", visible)
        self.assertIn("Measured at the station, not at the ramp", visible)
        # Hourly forecast, when present, stays in that same card.
        self.assertTrue("wi-strip" in frag or "hourly" in frag.lower())

    def test_regional_reference_is_not_presented_as_wind_at_the_ramp(self):
        """When local wind is unavailable and a distant station is used, the B rewrite must keep
        the Regional Wind Reference title, distance, and the stronger not-at-the-ramp note."""
        card = _byl_card(
            kind="ref",
            role="regional_wind_reference",
            station_name="Beaufort, Duke Marine Lab",
            station_id="8656483",
            source="NOAA CO-OPS 8656483 · Beaufort, Duke Marine Lab, 25.0 mi E",
            note="Measured at Beaufort, Duke Marine Lab, 25.0 mi E of this ramp, at the east end of Bogue Sound.",
        )
        frag = C.rewrite(H.wi_byl_wind_fragment(card, None), "b")
        self.assertIn("cr-b", frag)
        visible = re.sub(r"<svg[\s\S]*?</svg>", " ", frag)
        self.assertIn("Regional Wind Reference", visible)
        self.assertNotIn("Related station", visible)
        self.assertNotIn(">Wind now<", frag)
        self.assertIn("Beaufort, Duke Marine Lab", visible)
        self.assertIn("8656483", visible)
        self.assertIn("25.0 mi", visible)
        self.assertIn("Local wind is unavailable. This reading was not measured at the ramp.", visible)
        self.assertIn("wi-card-ref", frag)

    def test_byl_trip_bar_leaves_scroll_room_for_content_above_it(self):
        """The Helm preview BYL trip bar is sticky at the bottom. main already has padding-bottom
        from --barh; Phase 3 chrome must not zero that padding (so hourly forecast can scroll
        fully into view above the bar). Live 390 WebKit confirmation is reported separately."""
        byl = (ROOT / "preview/before-you-launch/byl.css").read_text()
        chrome = (ROOT / "preview/helm-phase1/chrome.css").read_text()
        js = (ROOT / "preview/before-you-launch/byl.js").read_text()
        self.assertRegex(byl, r"\.bar\{[^}]*position:sticky")
        self.assertRegex(byl, r"\.bar\{[^}]*bottom:0")
        self.assertRegex(
            byl,
            r"main\{[^}]*padding-bottom:calc\(var\(--barh,76px\) \+ env\(safe-area-inset-bottom,0px\) \+ 16px\)",
        )
        self.assertIn("--barh", js)
        self.assertNotRegex(
            chrome,
            r'html\[data-helm-p3="byl"\][^{}]*main\{[^}]*padding-bottom:\s*0',
        )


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

    def _get(self, path, cookie=None, extra=None):
        saved = os.environ.get("PREVIEW_KEY")
        os.environ["PREVIEW_KEY"] = KEY
        try:
            conn = HTTPConnection("127.0.0.1", self.port, timeout=90)
            headers = {}
            if cookie:
                headers["Cookie"] = cookie
            if extra:
                headers.update(extra)
            conn.request("GET", path, headers=headers)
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

    def _stable_public(self, body: bytes) -> bytes:
        """Two back-to-back public homepage renders can differ in rotating photo URLs
        (Supabase vs local catch-wall media). Blank those so a compass query can be
        compared for identity of everything else."""
        body = re.sub(rb'https://[^"]+\.supabase\.co/[^"]+', b'', body)
        body = re.sub(rb'/catch-wall-media/[^"]+', b'', body)
        return body

    def test_public_home_and_byl_stay_byte_identical_with_compass_query(self):
        # Ed t699u: freeze the inputs of the two compared renders instead of normalising their
        # output. (1) One fixed clock, shared by every application module that reads
        # datetime.now(), so "8:49 AM ET" vs "8:50 AM ET" and the tide plot geometry (anchored to
        # now) cannot differ between the two renders. (2) Every upstream HTTP fetch is recorded on
        # first use and replayed afterwards, errors included, so both renders get identical
        # readings, tides, alerts and photo lists. Nothing below touches the comparison or any
        # assertion, and no application code changes. Patches reach the renders because the server
        # runs in-process on a thread (see setUpClass).
        import contextlib
        import email.message
        import io
        import threading as _th
        import urllib.error
        import urllib.request
        from unittest import mock
        from tests._clock import _frozen

        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        fixed_now = datetime.now().astimezone()   # read once, before any patch, then held fixed
        for mod_name in ("alert_status", "brief", "brief_format", "brief_preview", "byl_data",
                         "conditions", "feedback", "freshwater", "helm_phase1", "homepage_boot",
                         "photo_rotation", "photos", "preview_copy", "river_alerts", "river_gate",
                         "server", "signature_helm", "sprint_home", "whats_biting", "wind_stations"):
            stack.enter_context(mock.patch(mod_name + ".datetime", _frozen(fixed_now)))

        real_urlopen = urllib.request.urlopen
        recorded, lock = {}, _th.Lock()

        class _Replay(io.BytesIO):
            def __init__(self, url, status, headers, body):
                super().__init__(body)
                self.url, self.status, self.code, self.headers = url, status, status, headers

            def getcode(self):
                return self.status

            def geturl(self):
                return self.url

            def info(self):
                return self.headers

        def replaying_urlopen(req, data=None, timeout=None, *a, **kw):
            key = (getattr(req, "full_url", req), getattr(req, "data", None) or data,
                   req.get_method() if hasattr(req, "get_method") else "GET")
            with lock:
                hit = recorded.get(key)
            if hit is None:
                try:
                    with real_urlopen(req, data, timeout, *a, **kw) as r:
                        hdrs = email.message.Message()
                        for k, v in r.headers.items():
                            hdrs[k] = v
                        hit = ("ok", getattr(r, "status", 200), hdrs, r.read())
                except urllib.error.HTTPError as e:
                    hit = ("http", e.code, e.reason, e.headers, e.read() or b"")
                except BaseException as e:   # timeouts, DNS, resets: replay the same failure
                    hit = ("err", e)
                with lock:
                    hit = recorded.setdefault(key, hit)
            if hit[0] == "ok":
                return _Replay(key[0], hit[1], hit[2], hit[3])
            if hit[0] == "http":
                raise urllib.error.HTTPError(key[0], hit[1], hit[2], hit[3], io.BytesIO(hit[4]))
            raise hit[1]

        for target in ("urllib.request.urlopen", "server.urlopen", "wind_stations.urlopen",
                       "photos.urlopen", "catch_wall_public.urlopen", "windgrid.urlopen"):
            stack.enter_context(mock.patch(target, replaying_urlopen))

        saved = os.environ.get("PUBLIC_BYL")
        os.environ["PUBLIC_BYL"] = "1"
        try:
            pairs = (
                ("/", "/?compass=b"),
                ("/?region=crystal-coast", "/?region=crystal-coast&compass=b"),
                ("/before-you-launch", "/before-you-launch?compass=b"),
                ("/before-you-launch/baa-gordon-s-myers-at-cedar-point",
                 "/before-you-launch/baa-gordon-s-myers-at-cedar-point?compass=b"),
            )
            for a, b in pairs:
                sa, ba = self._get(a)
                sb, bb = self._get(b)
                self.assertEqual(sa, sb, (a, b, sa, sb))
                self.assertNotIn(b'class="cr-needle"', ba, a)
                self.assertNotIn(b"cr-compass", ba, a)
                self.assertNotIn(b"compass rose concept", ba.lower(), a)
                if a.startswith("/before-you-launch"):
                    self.assertEqual(ba, bb, (a, b))
                else:
                    self.assertEqual(self._stable_public(ba), self._stable_public(bb), (a, b))
        finally:
            if saved is None:
                os.environ.pop("PUBLIC_BYL", None)
            else:
                os.environ["PUBLIC_BYL"] = saved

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

    def test_helm_byl_shell_and_json_opt_in_with_cookie_and_flag(self):
        _freeze_clock_and_replay_upstream(self)   # fixed clock, replayed wind inputs (Ed t709u)
        ck = self._cookie()
        slug = "baa-gordon-s-myers-at-cedar-point"
        html = "/preview/helm-phase1/before-you-launch/" + slug
        js = html + ".json"
        # No cookie: 404 even with the flag.
        st, _ = self._get(html + "?compass=b")
        self.assertEqual(st, 404)
        st, _ = self._get(js + "?compass=b")
        self.assertEqual(st, 404)
        # Cookie, no flag: current instrument, no preview CSS.
        st, shell = self._get(html, ck)
        self.assertEqual(st, 200)
        self.assertNotIn(b"cr-compass", shell)
        self.assertNotIn(b"cr-needle", shell)
        st, j0 = self._get(js, ck)
        self.assertEqual(st, 200)
        self.assertNotIn(b"cr-needle", j0)
        self.assertNotIn(b"cr-compass", j0)
        # Cookie + flag: CSS on the shell even before the dial arrives; JSON fragment is rewritten.
        st, shell_b = self._get(html + "?compass=b", ck)
        self.assertEqual(st, 200)
        self.assertIn(b'id="cr-compass"', shell_b)
        self.assertIn(b"Compass rose concept B, Mariner&#x27;s Card", shell_b)
        st, jb = self._get(js + "?compass=b", ck)
        self.assertEqual(st, 200)
        data = json.loads(jb)
        frag = (data.get("fragments") or {}).get("wind_obs") or ""
        self.assertIn("wi-dial", frag)
        # A directed reading becomes B; calm / variable / unavailable keep their state and never
        # invent a needle. Source and time in the card are unchanged.
        card = (data.get("cards") or {}).get("wind_obs") or {}
        if "cr-needle" in frag:
            self.assertIn("cr-b", frag)
            frm, arrow, red, white = _needle_tips(frag)
            _assert_bearing(self, C.bearing_of(red), frm)
            _assert_bearing(self, C.bearing_of(white), (frm + 180) % 360)
        else:
            self.assertTrue(
                ("CALM" in frag) or ("VRB" in frag) or ("cr-k-unavailable" in frag) or ("wi--unavailable" in frag),
                frag[:400],
            )
        if card.get("source"):
            self.assertIn(str(card["source"]).split()[0], frag)
        if card.get("when"):
            self.assertIn(card["when"], frag)

    def test_byl_json_honors_compass_on_the_page_referer(self):
        # byl.js requests pathname.json with no query; the browser sends the page URL as Referer.
        _freeze_clock_and_replay_upstream(self)   # fixed clock, replayed wind inputs (Ed t709u)
        ck = self._cookie()
        slug = "baa-gordon-s-myers-at-cedar-point"
        js = "/preview/helm-phase1/before-you-launch/%s.json" % slug
        page = "http://127.0.0.1:%s/preview/helm-phase1/before-you-launch/%s?compass=b" % (self.port, slug)
        st, body = self._get(js, ck, extra={"Referer": page})
        self.assertEqual(st, 200)
        frag = (json.loads(body).get("fragments") or {}).get("wind_obs") or ""
        self.assertIn("wi-dial", frag)
        if "cr-needle" in frag:
            self.assertIn("cr-b", frag)
            frm, arrow, red, white = _needle_tips(frag)
            _assert_bearing(self, C.bearing_of(red), frm)
            _assert_bearing(self, C.bearing_of(white), (frm + 180) % 360)
        else:
            self.assertTrue(
                ("CALM" in frag) or ("VRB" in frag) or ("cr-k-unavailable" in frag) or ("wi--unavailable" in frag),
                frag[:400],
            )
        # A referer from a different path must not opt the JSON in.
        st, other = self._get(js, ck, extra={"Referer": "http://127.0.0.1:%s/preview/helm-phase1?compass=b" % self.port})
        self.assertEqual(st, 200)
        self.assertNotIn(b"cr-needle", other)
        # Private pages send Referrer-Policy: no-referrer, so the HTML shell also sets
        # a path-scoped cb_compass cookie that the JSON request will carry.
        st, cookied = self._get(js, ck + "; cb_compass=b")
        self.assertEqual(st, 200)
        frag = (json.loads(cookied).get("fragments") or {}).get("wind_obs") or ""
        self.assertTrue(
            ("cr-needle" in frag) or ("CALM" in frag) or ("VRB" in frag) or ("cr-k-unavailable" in frag),
            frag[:200],
        )
        if "cr-needle" in frag:
            self.assertIn("cr-b", frag)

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
        self.assertEqual(src.count("import compass_rose"), 2)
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
            self.assertIn(b"sb-pair", body, href)            # Ed t728u: Concept B (twin tubes) is the default instrument
            self.assertNotIn(b"rf-seas-a", body, href)       # Ed t728u: Concept A is no longer the default (still selectable: ?seas=a)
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


class ArrowPointers(unittest.TestCase):
    """Ed t685u: two preview-only arrow pointers. Existing diamond tests above are unchanged."""

    GOLD_CSS = "93f3208dfab1ea1bed4966472a8dfc85f730e19ac80dc0fb56d9269035b9322e"
    GOLD_NEEDLE_A = "a8c33764dad4fbb5cfc48edd010389143dc59bf9c0e11f1ad84dc5552a1e9b41"
    GOLD_NEEDLE_B = "1d98e51f8feb305cb07cbdc4dcf4447dedf45d6650c82e82fe9715f281e408ee"
    GOLD_APPLY_A = "7e3a0dbf100e52888f44e922d728d15fef0ef2a0a634211941f6615f130212fd"
    GOLD_APPLY_B = "b2c7f21757bfe6c30581a7229527b3e804c8bba510688d311dab78721a925117"

    def _html(self, state, variant="b", pointer=""):
        inner = H.render_wind_instrument(state, title="Wind now")
        page = "<html><head></head><body>%s</body></html>" % inner
        return inner, C.apply(page.encode(), variant, pointer).decode()

    def _sha(self, data):
        import hashlib
        return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()

    def test_pointer_rotation_for_cardinal_and_wrap_bearings(self):
        cases = (0, 45, 90, 180, 270, 359)
        for frm in cases:
            expect = (frm + 180.0) % 360.0
            self.assertEqual(C.blowing_toward(frm), expect, frm)
            self.assertEqual(C.pointer_rotation(frm, ""), frm % 360.0, frm)
            self.assertEqual(C.pointer_rotation(frm, "diamond"), frm % 360.0, frm)
            for pointer in C.POINTERS:
                self.assertEqual(C.pointer_rotation(frm, pointer), expect, (pointer, frm))
                svg = C.arrow_svg(frm, pointer)
                self.assertIn('data-from-deg="%s"' % C._fmt(frm), svg)
                self.assertIn('data-arrow-deg="%s"' % C._fmt(expect), svg)
                self.assertIn('data-pointer="%s"' % pointer, svg)
                self.assertIn('transform="rotate(%s)"' % C._fmt(expect), svg)
                # Head is native at north (y = -ARROW_TIP); after rotate(expect) it points TO.
                tip = C.rotate((0.0, -C.ARROW_TIP), expect)
                self.assertAlmostEqual(C.bearing_of(tip), expect, places=4, msg=(pointer, frm))

    def test_default_needle_stays_byte_identical_without_pointer(self):
        self.assertEqual(self._sha(C.CSS), self.GOLD_CSS)
        self.assertEqual(self._sha(C.needle_svg(20, "a")), self.GOLD_NEEDLE_A)
        self.assertEqual(self._sha(C.needle_svg(20, "b")), self.GOLD_NEEDLE_B)
        inner, _ = self._html(OBS, "a", "")
        page = "<html><head></head><body>%s</body></html>" % inner
        self.assertEqual(self._sha(C.apply(page.encode(), "a")), self.GOLD_APPLY_A)
        self.assertEqual(self._sha(C.apply(page.encode(), "b")), self.GOLD_APPLY_B)
        self.assertEqual(C.apply(page.encode(), "b", ""), C.apply(page.encode(), "b"))
        self.assertEqual(C.apply(page.encode(), "b", "nope"), C.apply(page.encode(), "b"))
        # Invalid or absent pointer leaves the accepted diamond markup.
        _, diamond = self._html(OBS, "b", "")
        self.assertNotIn("data-pointer=", diamond)
        self.assertNotIn("cr-compass-arrow", diamond)
        self.assertIn("Red needle tip marks where wind comes from.", diamond)
        self.assertNotIn("Arrow shows where the wind is blowing", diamond)

    def test_arrow_convention_label_and_aria(self):
        for pointer, frm in (("arrow1", 180), ("arrow2", 45)):
            _, page = self._html({**OBS, "from_deg": frm}, "b", pointer)
            self.assertIn(C.ARROW_KEY_TEXT, page)
            self.assertIn('class="cr-key cr-key-ar"', page)
            self.assertIn("cr-sw-ar", page)
            self.assertNotIn("Red needle tip marks where wind comes from.", page)
            self.assertIn(
                "Wind from %s %s degrees, blowing toward %s. Arrow points where the wind is blowing." % (
                    H.wi_point(frm), frm, H.wi_point((frm + 180) % 360)),
                page,
            )
            self.assertIn('id="cr-compass-arrow"', page)
            self.assertIn('data-pointer="%s"' % pointer, page)
            self.assertIn("cr-p-%s" % pointer, page)
            # The site phrase stays in the readings column; the legend is the single full-width line.
            self.assertIn("From the %s" % H.wi_name16(frm), page)
            self.assertIn("Blowing %s" % H.wi_name16((frm + 180) % 360), page)

    def test_arrows_follow_diamond_rules_for_calm_variable_unavailable(self):
        states = {
            "calm": {**OBS, "calm": True, "speed_kt": 0, "from_deg": 0},
            "variable": {**OBS, "variable": True, "from_deg": None, "speed_kt": 4},
            "unavailable": {"kind": "unavailable", "station_name": "Fixture"},
        }
        for pointer in C.POINTERS:
            _, observed = self._html(OBS, "b", pointer)
            self.assertIn('<g class="cr-needle', observed)
            for name, st in states.items():
                _, page = self._html(st, "b", pointer)
                self.assertNotIn('<g class="cr-needle', page, (pointer, name))
                self.assertNotIn("Arrow shows where the wind is blowing", page, (pointer, name))
                if name == "calm":
                    self.assertIn("CALM", page)
                if name == "variable":
                    self.assertIn("4", page)  # speed kept
                if name == "unavailable":
                    self.assertIn("cr-k-unavailable", page)

    def test_pointer_opt_is_preview_only_and_ignored_when_blank(self):
        from urllib.parse import parse_qs
        self.assertEqual(C.pointer_opt(parse_qs("compass=b")), "")
        self.assertEqual(C.pointer_opt(parse_qs("pointer=arrowA")), "arrow1")
        self.assertEqual(C.pointer_opt(parse_qs("pointer=arrow1")), "arrow1")
        self.assertEqual(C.pointer_opt(parse_qs("pointer=arrow-b")), "arrow2")
        self.assertEqual(C.pointer_opt(parse_qs("pointer=ARROW2")), "arrow2")
        self.assertEqual(C.pointer_opt(parse_qs("pointer=needle")), "")
        self.assertEqual(C.pointer_opt(parse_qs("pointer=zzz")), "")
        self.assertEqual(C.opt(parse_qs("compass=b&pointer=arrowA")), "b")
        self.assertEqual(C.resolve(parse_qs("pointer=arrow1")), ("b", "arrow1"))
        self.assertEqual(C.resolve(parse_qs("compass=a&pointer=arrow2")), ("a", ""))
        self.assertEqual(C.resolve(parse_qs("compass=b")), ("b", ""))

    def test_arrow_colours_meet_3_to_1_on_byl_face_colours(self):
        """Re-verified against the BYL / Helm face colours, not Summer's earlier table alone."""
        def lin(c):
            c = c / 255.0
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        def lum(hx):
            hx = hx.lstrip("#")
            r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
            return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

        def ratio(a, b):
            x, y = lum(a), lum(b)
            hi, lo = max(x, y), min(x, y)
            return (hi + 0.05) / (lo + 0.05)

        faces = {
            "light1": "#FFFDF8", "light2": "#E6EEF2",
            "dark1": "#123651", "dark2": "#081F2E",
        }
        # Each fill/outline is checked against both face colours in its theme.
        cases = [
            ("light V1 fill / V2 lit", "#A3202B", ("light1", "light2")),
            ("light V2 shade", "#7E1820", ("light1", "light2")),
            ("light outline ink", "#0B2A3D", ("light1", "light2")),
            ("dark V1 fill", "#E5524A", ("dark1", "dark2")),
            ("dark V2 lit", "#F0645B", ("dark1", "dark2")),
            ("dark V2 shade", "#D84F46", ("dark1", "dark2")),
            ("dark outline ivory", "#F6F1E7", ("dark1", "dark2")),
        ]
        for name, color, keys in cases:
            for k in keys:
                r = ratio(color, faces[k])
                self.assertGreaterEqual(r, 3.0, "%s on %s (%s) is %.2f" % (name, k, faces[k], r))


class ArrowPointerIsolation(unittest.TestCase):
    """HTTP isolation for the pointer selector. Public routes stay unchanged."""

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
            headers = {"Cookie": cookie} if cookie else {}
            conn.request("GET", path, headers=headers)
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

    def test_public_routes_ignore_pointer_and_compass_queries(self):
        ck = self._cookie()
        for path in (
            "/?region=crystal-coast&compass=b&pointer=arrowA",
            "/wind?pointer=arrowA",
            "/wind?compass=b&pointer=arrowB",
        ):
            st, body = self._get(path)
            self.assertEqual(st, 200, path)
            self.assertNotIn(b"data-pointer=", body, path)
            self.assertNotIn(b"cr-compass-arrow", body, path)
            self.assertNotIn(b"Arrow shows where the wind is blowing", body, path)
            self.assertNotIn(b'class="cr-needle"', body, path)
            # Cookie must not unlock public routes into the preview rewrite.
            st2, body2 = self._get(path, ck)
            self.assertEqual(st2, 200, path)
            self.assertNotIn(b"data-pointer=", body2, path)
            self.assertNotIn(b"cr-compass-arrow", body2, path)

    def test_preview_pointer_requires_cookie_and_leaves_default_diamond(self):
        path_b = "/preview/helm-phase1?region=crystal-coast&compass=b"
        path_a = path_b + "&pointer=arrowA"
        self.assertEqual(self._get(path_a)[0], 404)
        st, diamond = self._get(path_b, self._cookie())
        self.assertEqual(st, 200)
        self.assertIn(b'class="cr-needle"', diamond)
        self.assertNotIn(b"data-pointer=", diamond)
        self.assertNotIn(b"cr-compass-arrow", diamond)
        st, arrow = self._get(path_a, self._cookie())
        self.assertEqual(st, 200)
        self.assertIn(b'data-pointer="arrow1"', arrow)
        self.assertIn(b"cr-compass-arrow", arrow)
        self.assertIn(b"Arrow shows where the wind is blowing", arrow)
        self.assertIn(b"Arrow points where the wind is blowing", arrow)
        st, arrow_b = self._get(path_b + "&pointer=arrowB", self._cookie())
        self.assertEqual(st, 200)
        self.assertIn(b'data-pointer="arrow2"', arrow_b)
        st, arrow1 = self._get(path_b + "&pointer=arrow1", self._cookie())
        self.assertEqual(st, 200)
        self.assertIn(b'data-pointer="arrow1"', arrow1)



# ---------------------------------------------------------------------------------------------------------------
# Ed t690u (3 Dec 2026): V1 Classic as the standard wind instrument across five private-preview surfaces.
# New tests only. Public routes stay byte-identical; the diamond stays reachable as ?pointer=needle.

def _lum(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contrast(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class V1InstrumentSelector(unittest.TestCase):
    def test_instrument_v1_resolves_to_compass_b_arrow1(self):
        self.assertEqual(C.resolve({"instrument": ["v1"]}), ("b", "arrow1"))
        self.assertEqual(C.resolve({"instrument": ["V1"]}), ("b", "arrow1"))
        self.assertTrue(C.wants({"instrument": ["v1"]}))

    def test_needle_fallback_keeps_the_diamond(self):
        self.assertEqual(C.resolve({"instrument": ["v1"], "pointer": ["needle"]}), ("b", ""))

    def test_existing_selectors_unchanged(self):
        self.assertEqual(C.resolve({}), ("", ""))
        self.assertEqual(C.resolve({"compass": ["b"]}), ("b", ""))
        self.assertEqual(C.resolve({"instrument": ["v2"]}), C.resolve({}))
        self.assertFalse(C.wants({}))

    def test_v1_hero_and_harbor_use_the_adopted_arrow(self):
        _, page = _page(OBS, harbor=HARBOR, variant="b")
        self.assertNotIn("data-pointer=", page)  # no pointer -> diamond, as in production
        html = "<html><head></head><body>%s</body></html>" % H.render_wind_instrument(OBS, harbor=HARBOR, title="Wind now")
        v1 = C.apply(html.encode(), *C.resolve({"instrument": ["v1"]})).decode()
        self.assertIn('data-pointer="arrow1"', v1)
        self.assertIn("Arrow shows where the wind is blowing", v1)
        self.assertIn("Arrow points where the wind is blowing", v1)


class V1ClientOverlay(unittest.TestCase):
    PAGE = b"<html><head></head><body><main>x</main></body></html>"

    def test_injection_is_idempotent_and_kind_checked(self):
        once = C.client_v1(self.PAGE, "dash")
        self.assertIn(b'id="cr-v1-css"', once)
        self.assertIn(b'id="cr-v1-js"', once)
        self.assertEqual(C.client_v1(once, "dash"), once)
        self.assertEqual(C.client_v1(self.PAGE, "other"), self.PAGE)
        self.assertEqual(C.client_v1(b"<p>no body</p>", "wind"), b"<p>no body</p>")

    def test_dashboard_flips_needle_and_states_downwind(self):
        js = C._client_js("dash")
        self.assertIn("rotate(180", js)  # outer FROM rotation + 180 = arrowhead downwind
        self.assertIn("blowing toward", js)
        self.assertIn("Arrow points where the wind is blowing", js)
        self.assertIn("Arrow shows where the wind is blowing", js)
        self.assertIn(".mini-compass > g", js)  # direct child only; nested match looped the observer

    def test_wind_viewer_does_not_double_flip(self):
        js = C._client_js("wind")
        self.assertIn("arrow(PC,%.4f,32,false," % C.WV_SCALE, js)  # no flip: wind-viewer.js already rotates by (dirDeg + 180)
        self.assertNotRegex(js, r"arrow\([^)]*,\s*true,")
        self.assertIn("FORECAST", js)
        self.assertIn("v1-fc", js)

    def test_overlay_never_unhides_calm_or_unavailable(self):
        for kind in ("dash", "wind"):
            js = C._client_js(kind)
            self.assertNotIn("is-hidden", js, kind)
            self.assertNotIn(".hidden=", js.replace(" ", ""), kind)
            self.assertNotIn("removeAttribute(\"hidden\")", js, kind)
            self.assertNotIn("calm", js.lower(), kind)

    def test_forecast_outline_is_solid(self):
        # Ed t716u: the forecast arrow is drawn exactly like the observed arrow (solid, opaque, continuous).
        css = C._V1_CLIENT_CSS
        self.assertNotIn("stroke-dasharray", css)
        self.assertNotRegex(css, r"\.v1-fc[^{]*\{")
        self.assertNotIn("fill-opacity", css)
        self.assertRegex(css, r"\.v1-out\{fill:none;stroke:#0B2A3D;")

    def test_v1_colours_and_contrast_both_themes(self):
        self.assertEqual(C.V1_COLOURS["light"], {"fill": "#A3202B", "edge": "#0B2A3D"})
        self.assertEqual(C.V1_COLOURS["dark"], {"fill": "#E5524A", "edge": "#F6F1E7"})
        self.assertEqual(C.V1_COLOURS["hub"], "#C4A36A")
        for face in ("#FFFFFF", "#F1EADC"):
            self.assertGreaterEqual(_contrast(C.V1_COLOURS["light"]["edge"], face), 4.5, face)
        for face in ("#143A52", "#0A2232", "#255A84", "#1A4466"):
            self.assertGreaterEqual(_contrast(C.V1_COLOURS["dark"]["edge"], face), 4.5, face)
        self.assertIn("#DCE6EC", C._V1_CLIENT_CSS)  # dark legend text
        self.assertGreaterEqual(_contrast("#DCE6EC", "#143A52"), 4.5)

    def test_dashboard_arrow_clears_the_numeral_ring(self):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", C.V1_PATH)]
        pts = list(zip(nums[0::2], nums[1::2]))
        r = max(math.hypot(x, y) for x, y in pts) * C.DASH_SCALE
        self.assertLess(r, 100.0)  # dashboard numerals at r106, cardinals at r104 (viewBox 300)


class V1PreviewIsolation(ArrowPointerIsolation):
    DASH = "/preview/helm-phase1/dashboard?region=crystal-coast&instrument=v1"
    WIND = "/preview/helm-phase1/wind?instrument=v1"

    def test_new_preview_paths_404_without_cookie(self):
        for path in (self.DASH, self.WIND, "/preview/helm-phase1/dashboard", "/preview/helm-phase1/wind",
                     "/preview/helm-phase1?region=crystal-coast&instrument=v1"):
            self.assertEqual(self._get(path)[0], 404, path)

    def test_preview_dashboard_and_wind_carry_overlay_with_cookie(self):
        ck = self._cookie()
        for path in (self.DASH, self.WIND):
            st, body = self._get(path, ck)
            self.assertEqual(st, 200, path)
            self.assertIn(b'id="cr-v1-js"', body, path)
            self.assertNotIn(b'content="index, follow"', body, path)

    def test_preview_needle_fallback_and_plain_copy_have_no_overlay(self):
        ck = self._cookie()
        for path in (self.DASH + "&pointer=needle", self.WIND + "&pointer=needle", "/preview/helm-phase1/wind"):
            st, body = self._get(path, ck)
            self.assertEqual(st, 200, path)
            self.assertNotIn(b"cr-v1-", body, path)

    def test_unknown_region_is_404(self):
        self.assertEqual(self._get("/preview/helm-phase1/dashboard?region=nowhere-xyz&instrument=v1", self._cookie())[0], 404)

    def test_public_dashboard_and_wind_ignore_instrument(self):
        ck = self._cookie()
        for path in ("/dashboard?instrument=v1", "/wind?instrument=v1", "/?region=crystal-coast&instrument=v1",
                     "/dashboard.js", "/wind/viewer.js"):
            for cookie in (None, ck):
                st, body = self._get(path, cookie)
                self.assertIn(st, (200, 302, 301, 404), path)
                self.assertNotIn(b"cr-v1-", body, path)
                self.assertNotIn(b'data-pointer="arrow1"', body, path)

    def test_public_wind_bytes_identical_with_and_without_instrument(self):
        ck = self._cookie()
        self.assertEqual(self._get("/wind?instrument=v1")[1], self._get("/wind")[1])
        self.assertEqual(self._get("/wind?instrument=v1", ck)[1], self._get("/wind", ck)[1])


class WindViewerArrowClearanceT694u(unittest.TestCase):
    """Ed t694u: the compact Wind Viewer arrow must not paint over the N/E/S/W letters at any bearing.

    Letter geometry is from wind.html (viewBox 64, 7px bold caps, baselines/anchors below); ink boxes
    use a 0.72 em cap height and a conservative 3.6-unit half width (the widest letter, W).
    """
    LETTERS = {"N": (32.0, 12.0), "S": (32.0, 58.0), "W": (8.0, 35.0), "E": (56.0, 35.0)}
    CAP, HALF_W = 0.72 * 7.0, 3.6
    STROKE = 2.5  # compact outline width in arrow units (see the client script)

    def _min_clearance(self, scale: float) -> float:
        pts = [tuple(float(v) for v in m) for m in re.findall(r"(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)", C.arrow_paths("arrow1", compact=True)["out"])]
        poly = []
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) * scale / 0.25) + 1)
            poly += [((a[0] + (b[0] - a[0]) * k / n) * scale, (a[1] + (b[1] - a[1]) * k / n) * scale) for k in range(n)]
        half = self.STROKE * scale / 2
        best = 1e9
        for deg in range(360):
            r = math.radians(deg)
            cs, sn = math.cos(r), math.sin(r)
            for px, py in poly:
                x, y = 32 + px * cs - py * sn, 32 + px * sn + py * cs
                for lx, ly in self.LETTERS.values():
                    dx = max(lx - self.HALF_W - x, 0, x - (lx + self.HALF_W))
                    dy = max(ly - self.CAP - y, 0, y - ly)
                    best = min(best, math.hypot(dx, dy) - half)
        return best

    def test_current_scale_clears_every_letter_at_every_bearing(self):
        self.assertGreaterEqual(self._min_clearance(C.WV_SCALE), 0.5)

    def test_previous_r24_scale_did_collide(self):
        # Guards the test itself: the old tip radius is a real collision under the same geometry.
        self.assertLess(self._min_clearance(24.0 / C.ARROW_TIP), 0.0)

    def test_tip_radius_is_pinned_and_scale_is_a_pure_size_change(self):
        self.assertAlmostEqual(C.WV_SCALE * C.ARROW_TIP, 18.8, places=6)
        js = C.client_v1(b"<html><body></body></html>", "wind").decode()
        self.assertIn("arrow(PC,%.4f,32,false," % C.WV_SCALE, js)  # still no flip: viewer rotates by (from + 180)


class DashboardArrowClearanceT694u(unittest.TestCase):
    """Ed t694u: the Regional Dashboard V1 arrow stays clear of the numeral ring through a full turn.

    Geometry from dashboard.js windDialSvg(): centre 150, cardinals at r104 (baseline y+6, 19px max),
    numerals at r106 (baseline y+3.5, 12px max, three digits). Boxes are deliberately generous
    (cap height 0.72 em; half widths 10 for the cardinals and 11 for the numerals).
    """
    def _boxes(self):
        def pol(r, deg):
            a = math.radians(deg - 90)
            return 150 + r * math.cos(a), 150 + r * math.sin(a)
        out = []
        for deg in (0, 90, 180, 270):
            x, y = pol(104, deg)
            out.append((x - 10, y + 6 - 0.72 * 19, x + 10, y + 6))
        for deg in (30, 60, 120, 150, 210, 240, 300, 330):
            x, y = pol(106, deg)
            out.append((x - 11, y + 3.5 - 0.72 * 12, x + 11, y + 3.5))
        return out

    def test_clearance_every_degree(self):
        scale = C.DASH_SCALE
        pts = [tuple(float(v) for v in m) for m in re.findall(r"(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)", C.V1_PATH)]
        poly = []
        for i, a in enumerate(pts):
            b = pts[(i + 1) % len(pts)]
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) * scale / 0.25) + 1)
            poly += [((a[0] + (b[0] - a[0]) * k / n) * scale, (a[1] + (b[1] - a[1]) * k / n) * scale) for k in range(n)]
        half, best, boxes = 1.5 * scale / 2, 1e9, self._boxes()
        for deg in range(360):
            r = math.radians(deg)
            cs, sn = math.cos(r), math.sin(r)
            for px, py in poly:
                x, y = 150 + px * cs - py * sn, 150 + px * sn + py * cs
                for x0, y0, x1, y1 in boxes:
                    best = min(best, math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) - half)
        self.assertGreaterEqual(best, 1.0)


class FreshSwapV1T703u(ArrowPointerIsolation):
    """Freshwater homes fill in after load: FRESH_JS re-fetches the page and swaps #helm. With the preview
    query the re-fetch must carry the resolved compass/pointer, or the swapped card is the old instrument."""

    LAKES = ("falls-lake", "jordan-lake", "neuse-river", "cape-fear-river")
    SWAP = b'fetch(location.pathname+"?region="+encodeURIComponent(rid),'
    def setUp(self):
        # Pin the freshwater first paint to the loading shell (the only state that carries FRESH_JS), so
        # these checks do not depend on whether a warm cache happens to exist when they run.
        from unittest import mock
        patcher = mock.patch("signature_helm._fresh_state", lambda rid, *a, **k: (None, True))
        patcher.start()
        self.addCleanup(patcher.stop)

    PAGE = ('<html><head></head><body><script>' + SWAP.decode() + '{credentials:"same-origin"})</script></body></html>').encode()

    def test_apply_patches_the_swap_url_with_fixed_params(self):
        for q, want in (({"instrument": ["v1"]}, b'+"&compass=b&pointer=arrow1",{credentials'),
                        ({"instrument": ["v1"], "pointer": ["needle"]}, b'+"&compass=b",{credentials'),
                        ({"compass": ["a"]}, b'+"&compass=a",{credentials'),
                        ({"compass": ["b"], "pointer": ["arrowB"]}, b'+"&compass=b&pointer=arrow2",{credentials')):
            out = C.apply(self.PAGE, *C.resolve(q))
            self.assertIn(b'encodeURIComponent(rid)' + want, out, q)
            self.assertEqual(out.count(b"&compass="), 1, q)

    def test_apply_leaves_the_swap_alone_without_a_query_or_a_swap(self):
        self.assertEqual(C.apply(self.PAGE, *C.resolve({})), self.PAGE)
        plain = b"<html><head></head><body><main>x</main></body></html>"
        self.assertNotIn(b"&compass=", C.apply(plain, "b", "arrow1"))

    def test_preview_swap_url_carries_v1_for_every_lake(self):
        ck = self._cookie()
        for rid in self.LAKES:
            st, body = self._get("/preview/helm-phase1?region=%s&instrument=v1" % rid, ck)
            self.assertEqual(st, 200, rid)
            self.assertIn(b'encodeURIComponent(rid)+"&compass=b&pointer=arrow1",{credentials', body, rid)

    def test_preview_swap_url_is_unchanged_without_instrument(self):
        ck = self._cookie()
        for rid in self.LAKES:
            st, body = self._get("/preview/helm-phase1?region=%s" % rid, ck)
            self.assertEqual(st, 200, rid)
            self.assertIn(self.SWAP, body, rid)
            self.assertNotIn(b"&compass=", body.split(b"function swap", 1)[1][:200], rid)

    def test_swap_refetch_url_renders_v1_not_the_old_instrument(self):
        ck = self._cookie()
        for rid in ("falls-lake", "jordan-lake"):
            st, body = self._get("/preview/helm-phase1?region=%s&instrument=v1" % rid, ck)
            self.assertEqual(st, 200, rid)
            sfx = re.search(rb'encodeURIComponent\(rid\)\+"(&compass=[a-z]&pointer=[a-z0-9]+)",\{credentials', body).group(1).decode()
            st, again = self._get("/preview/helm-phase1?region=%s%s" % (rid, sfx), ck)
            self.assertEqual(st, 200, rid)
            zone = re.search(rb'<article class="hp3-zone hp3-wind.*?</article>', again, re.S)
            if zone:  # the wind zone is data-dependent; when present it must be V1 and not the old arrow
                self.assertIn(b"cr-p-arrow1", zone.group(0), rid)
                self.assertNotIn(b'class="wi-arrow"', zone.group(0), rid)
                self.assertNotIn(b"Blowing to", zone.group(0), rid)

    def test_public_home_has_no_swap_patch_and_ignores_the_query(self):
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            for q in ("", "&instrument=v1", "&compass=b&pointer=arrow1"):
                for cookie in (None, self._cookie()):
                    st, body = self._get("/?region=%s%s" % (rid, q), cookie)
                    self.assertEqual(st, 200, (rid, q))
                    self.assertIn(self.SWAP, body, (rid, q))
                    self.assertNotIn(b"&compass=", body.split(b"function swap", 1)[1][:200], (rid, q))
                    self.assertNotIn(b"cr-p-arrow1", body, (rid, q))
                    self.assertNotIn(b'id="cr-compass"', body, (rid, q))


def _freeze_clock_and_replay_upstream(testcase):
    """CBS-107 (Ed t703u): the same deterministic approach as the 9115413 byte-identity test, as a helper
    for the new tests only. One fixed clock for every application module that reads datetime.now(), and every
    upstream HTTP fetch recorded on first use and replayed afterwards (errors included), so two renders of the
    same page get identical inputs. The comparison itself stays byte-for-byte with no normalisation."""
    import contextlib
    import email.message
    import io
    import threading as _th
    import urllib.error
    import urllib.request
    from unittest import mock
    from tests._clock import _frozen

    stack = contextlib.ExitStack()
    testcase.addCleanup(stack.close)
    fixed_now = datetime.now().astimezone()   # read once, before any patch, then held fixed
    for mod_name in ("alert_status", "brief", "brief_format", "brief_preview", "byl_data",
                     "conditions", "feedback", "freshwater", "helm_phase1", "homepage_boot",
                     "photo_rotation", "photos", "preview_copy", "river_alerts", "river_gate",
                     "server", "signature_helm", "sprint_home", "whats_biting", "wind_stations"):
        stack.enter_context(mock.patch(mod_name + ".datetime", _frozen(fixed_now)))

    real_urlopen = urllib.request.urlopen
    recorded, lock = {}, _th.Lock()

    class _Replay(io.BytesIO):
        def __init__(self, url, status, headers, body):
            super().__init__(body)
            self.url, self.status, self.code, self.headers = url, status, status, headers

        def getcode(self):
            return self.status

        def geturl(self):
            return self.url

        def info(self):
            return self.headers

    def replaying_urlopen(req, data=None, timeout=None, *a, **kw):
        key = (getattr(req, "full_url", req), getattr(req, "data", None) or data,
               req.get_method() if hasattr(req, "get_method") else "GET")
        with lock:
            hit = recorded.get(key)
        if hit is None:
            try:
                with real_urlopen(req, data, timeout, *a, **kw) as r:
                    hdrs = email.message.Message()
                    for k, v in r.headers.items():
                        hdrs[k] = v
                    hit = ("ok", getattr(r, "status", 200), hdrs, r.read())
            except urllib.error.HTTPError as e:
                hit = ("http", e.code, e.reason, e.headers, e.read() or b"")
            except BaseException as e:   # timeouts, DNS, resets: replay the same failure
                hit = ("err", e)
            with lock:
                hit = recorded.setdefault(key, hit)
        if hit[0] == "ok":
            return _Replay(key[0], hit[1], hit[2], hit[3])
        if hit[0] == "http":
            raise urllib.error.HTTPError(key[0], hit[1], hit[2], hit[3], io.BytesIO(hit[4]))
        raise hit[1]

    for target in ("urllib.request.urlopen", "server.urlopen", "wind_stations.urlopen",
                   "photos.urlopen", "catch_wall_public.urlopen", "windgrid.urlopen"):
        stack.enter_context(mock.patch(target, replaying_urlopen))
    # The featured Catch Wall photo URL flips from the Supabase URL to a same-origin /catch-wall-media/ URL as soon
    # as a background thread has cached the file on disk. That is a third input (disk cache state), so it is
    # frozen too: no cached derivative for either render.
    stack.enter_context(mock.patch("catch_wall_public.media_bytes", lambda *a, **k: None))
    return stack


def _isolate_time_caches(testcase):
    """CBS-107 (Ed t710u): a scoped addition for the OFF-value parity test. _freeze_clock_and_replay_upstream fixes the
    clock and replays upstream HTTP, but several application caches expire on the REAL clock (time.time()) and may
    hold payloads stamped by an earlier test or thread: the conditions payload (its generatedAt becomes the dashboard's
    'Updated' badge via homepage_boot.et_time), the disk fetch cache behind conditions and the server, the
    freshwater payload and the BYL page caches, and the per-client rate limiter (its 429 body carries a real-time
    retry_after). If one of them expires or is rewritten between two renders, the second render is built from this
    test's frozen clock and replayed data while the first came from the older entry, so the same page differs by a
    minute (1:05 vs 1:06 PM ET). Inside the test those stores accept no writes and return nothing, the disk fetch
    cache is bypassed and the limiter is fresh, so every render is built from the frozen clock and the replayed
    upstream only. Everything is restored afterwards; the comparison itself is unchanged."""
    import contextlib
    import byl_page
    import byl_public
    import conditions
    import freshwater
    import wind_stations
    from unittest import mock

    class _NoStore(dict):
        def __setitem__(self, key, value):
            pass

    stack = contextlib.ExitStack()
    testcase.addCleanup(stack.close)
    stack.enter_context(mock.patch.object(conditions, "_ASSEMBLED", _NoStore()))
    stack.enter_context(mock.patch.object(freshwater, "_ASSEMBLED", _NoStore()))
    stack.enter_context(mock.patch.object(wind_stations, "_ASSEMBLED", None))
    stack.enter_context(mock.patch.object(byl_page, "_CACHE", {}))   # a fresh dict: byl_page reads back what it stores
    stack.enter_context(mock.patch.object(byl_public.CACHE, "get", lambda *a, **k: None))
    stack.enter_context(mock.patch.object(byl_public.CACHE, "put", lambda *a, **k: None))
    stack.enter_context(mock.patch.object(server, "API_LIMITS", server.SlidingWindowLimiter()))
    off = {"cache_get": lambda url: None, "cache_get_any": lambda url: None, "cache_put_ttl": lambda *a, **k: None}
    stack.enter_context(mock.patch.dict(conditions._hooks, off))
    for name, fn in (("cache_get", off["cache_get"]), ("cache_get_any", off["cache_get_any"]),
                     ("cache_put_ttl", off["cache_put_ttl"]), ("cache_put", lambda *a, **k: None)):
        stack.enter_context(mock.patch.object(server, name, fn))
    return stack



class FreshAsyncRefreshKeepsInstrumentT703u(ArrowPointerIsolation):
    """Regression guard (Ed t702u): the instrument selection must survive every async refresh and every
    in-page navigation in the private preview, and public pages must ignore the selection entirely."""

    LAKES = ("falls-lake", "jordan-lake", "neuse-river", "cape-fear-river")
    SFX = b'+"&compass=b&pointer=arrow1"'
    NAV = re.compile(rb'\?region="\+encodeURIComponent\((?:rid|s\.value)\)')

    def setUp(self):
        # Pin the freshwater first paint to the loading shell (the only state that carries FRESH_JS), so
        # these checks do not depend on whether a warm cache happens to exist when they run.
        from unittest import mock
        patcher = mock.patch("signature_helm._fresh_state", lambda rid, *a, **k: (None, True))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _v1(self, rid, extra=""):
        return self._get("/preview/helm-phase1?region=%s&instrument=v1%s" % (rid, extra), self._cookie())

    def test_every_region_navigation_and_refetch_carries_the_selection(self):
        # any ?region= URL built in the page script (swap re-fetch, picker change handlers) must keep it
        for rid in self.LAKES + ("crystal-coast",):
            st, body = self._v1(rid)
            self.assertEqual(st, 200, rid)
            hits = [m for m in self.NAV.finditer(body) if b"api/fresh-home" not in body[max(0, m.start() - 24):m.start()]]
            self.assertGreaterEqual(len(hits), 1, rid)
            for m in hits:
                self.assertTrue(body[m.end():].startswith(self.SFX), (rid, body[m.start():m.end() + 60]))

    def test_picker_form_keeps_the_selection_without_script(self):
        for rid in self.LAKES + ("crystal-coast",):
            _, body = self._v1(rid)
            form = re.search(rb'<form class="picker".*?</form>', body, re.S).group(0)
            self.assertIn(b'<input type="hidden" name="compass" value="b">', form, rid)
            self.assertIn(b'<input type="hidden" name="pointer" value="arrow1">', form, rid)
        _, plain = self._get("/preview/helm-phase1?region=falls-lake", self._cookie())
        self.assertNotIn(b'name="compass"', re.search(rb'<form class="picker".*?</form>', plain, re.S).group(0))

    def test_selection_survives_repeated_refresh_cycles(self):
        # simulate the poll: each cycle re-fetches the URL the previous page's script builds, and the
        # page it gets back must again carry the patched script and V1 (never the old instrument)
        ck = self._cookie()
        for rid in ("falls-lake", "neuse-river"):
            path = "/preview/helm-phase1?region=%s&instrument=v1" % rid
            for cycle in range(3):
                st, body = self._get(path, ck)
                self.assertEqual(st, 200, (rid, cycle))
                m = re.search(rb'encodeURIComponent\(rid\)\+"(&compass=[a-z]&pointer=[a-z0-9]+)",\{credentials', body)
                self.assertIsNotNone(m, (rid, cycle))
                zone = re.search(rb'<article class="hp3-zone hp3-wind.*?</article>', body, re.S)
                if zone:
                    self.assertIn(b"cr-p-arrow1", zone.group(0), (rid, cycle))
                    self.assertNotIn(b'class="wi-arrow"', zone.group(0), (rid, cycle))
                path = "/preview/helm-phase1?region=%s%s" % (rid, m.group(1).decode())

    def test_preview_stays_gated_and_public_ignores_the_selection(self):
        for rid in self.LAKES:
            for q in ("&instrument=v1", "&compass=b&pointer=arrow1"):
                self.assertEqual(self._get("/preview/helm-phase1?region=%s%s" % (rid, q))[0], 404, rid)
        _freeze_clock_and_replay_upstream(self)   # fixed clock + replayed inputs: full byte comparison, no retry
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            st0, plain = self._get("/?region=" + rid)
            self.assertEqual(st0, 200, rid)
            for q in ("&instrument=v1", "&compass=b&pointer=arrow1", "&pointer=arrowA"):
                st, again = self._get("/?region=%s%s" % (rid, q))
                self.assertEqual(st, 200, (rid, q))
                self.assertEqual(again, plain, (rid, q))
            self.assertNotIn(b'name="compass"', plain, rid)
            self.assertNotIn(b"&compass=", plain.split(b"function swap", 1)[1][:200], rid)



class PublicV1ReleaseCandidateT704u(ArrowPointerIsolation):
    """CBS-107 (Ed t704u / t705u): V1 on the public surfaces behind ONE setting, PUBLIC_V1_INSTRUMENT.
    OFF (absent, empty, 0, false, garbage) is byte-identical to the previous release; ON renders what the
    private preview renders with ?instrument=v1. New tests only; every existing test and guard is untouched."""

    FLAG = "PUBLIC_V1_INSTRUMENT"
    SWAP = b'fetch(location.pathname+"?region="+encodeURIComponent(rid),'
    HOMES = ("crystal-coast", "emerald-isle", "falls-lake", "jordan-lake", "neuse-river")
    OFF_VALUES = ("", "0", "false", "off", "no", "garbage", "2", "y", "enabled", "v1")
    ON_VALUES = ("1", "true", "on", "yes", "On", "TRUE", "Yes", " on ")

    def setUp(self):
        import byl_public
        from unittest import mock
        self._mock = mock
        byl_public.CACHE.clear()
        self.addCleanup(byl_public.CACHE.clear)
        env = mock.patch.dict(os.environ, {"PUBLIC_BYL": "1"})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(self.FLAG, None)
        patcher = mock.patch("signature_helm._fresh_state", lambda rid, *a, **k: (None, True))
        patcher.start()   # freshwater first paint = loading shell (the only state that carries FRESH_JS)
        self.addCleanup(patcher.stop)

    def _flag(self, value):
        if value is None:
            os.environ.pop(self.FLAG, None)
        else:
            os.environ[self.FLAG] = value

    def _surfaces(self):
        slug = "baa-beaufort"
        return (["/?region=" + h for h in self.HOMES] + ["/", "/dashboard?region=crystal-coast", "/wind",
                "/before-you-launch/" + slug, "/before-you-launch/%s.json" % slug, "/before-you-launch"])

    @staticmethod
    def _zone(body):
        m = re.search(rb'<article class="hp3-zone hp3-wind.*?</article>', body, re.S)
        return m.group(0) if m else b""

    def test_flag_parsing_absent_empty_zero_false_garbage_and_mixed_case(self):
        self._flag(None)
        self.assertFalse(C.v1_public_on())
        for v in self.OFF_VALUES:
            self._flag(v)
            self.assertFalse(C.v1_public_on(), repr(v))
        for v in self.ON_VALUES:
            self._flag(v)
            self.assertTrue(C.v1_public_on(), repr(v))
        self._flag(None)
        self.assertFalse(C.v1_public_on())

    def test_off_values_are_byte_identical_to_unset_on_every_public_surface(self):
        _freeze_clock_and_replay_upstream(self)
        _isolate_time_caches(self)   # Ed t710u: no render may come from a cache entry stamped on the real clock
        base = {p: self._get(p) for p in self._surfaces()}
        self.assertEqual({p: r[0] for p, r in base.items()}, {p: 200 for p in base})   # every surface really rendered
        for v in self.OFF_VALUES:
            self._flag(v)
            for p, (st, body) in base.items():
                st2, body2 = self._get(p)
                self.assertEqual((st2, body2), (st, body), (v, p))
        self._flag(None)

    def test_on_renders_v1_on_every_public_surface(self):
        _freeze_clock_and_replay_upstream(self)
        for v in self.ON_VALUES:
            self._flag(v)
            st, body = self._get("/?region=crystal-coast")
            self.assertIn(b"cr-p-arrow1", self._zone(body), v)
        self._flag("1")
        for rid in self.HOMES:
            st, body = self._get("/?region=" + rid)
            self.assertEqual(st, 200, rid)
            z = self._zone(body)
            self.assertIn(b"cr-p-arrow1", z, rid)
            self.assertIn(b"Arrow shows where the wind is blowing", z, rid)
            self.assertNotIn(b'class="wi-arrow"', z, rid)
            self.assertNotIn(b"Blowing to", z, rid)
            self.assertNotIn(b"&compass=", body.split(b"function swap", 1)[-1][:300], rid)   # public URLs carry no preview params
        for path in ("/dashboard?region=crystal-coast", "/wind"):
            st, body = self._get(path)
            self.assertEqual(st, 200, path)
            self.assertIn(b'id="cr-v1-js"', body, path)
        st, shell = self._get("/before-you-launch/baa-beaufort")
        self.assertIn(b'id="cr-byl-wi"', shell)
        self.assertIn(b'id="cr-compass"', shell)
        self.assertIn(b".wi-dial", shell)
        st, raw = self._get("/before-you-launch/baa-beaufort.json")
        self.assertEqual(st, 200)
        frag = json.loads(raw)["fragments"].get("wind_obs", "")
        if "wi-dial" in frag:   # live card present: it must be V1, never the old instrument
            self.assertIn("cr-p-arrow1", frag) if 'data-from-deg=' in frag else self.assertIn("cr-dial", frag)
            self.assertNotIn('class="wi-arrow"', frag)
        st, idx = self._get("/before-you-launch")
        self.assertNotIn(b'id="cr-byl-wi"', idx)

    def test_public_byl_json_equals_the_preview_card_and_keeps_every_convention(self):
        from tests._clock import freeze_modules as _fm
        _fm(self, _BYL_FIXTURE_NOW, "helm_phase1")
        cards = {
            "observed": _byl_card(kind="obs"),
            "related": _byl_card(),
            "calm": _byl_card(kt=0, mph=0, gust_kt=None, gust_mph=None, deg=None, dir="", calm=True),
            "variable": _byl_card(deg=None, dir="VRB"),
            "stale": _byl_card(time="2026-11-30T06:48:00-05:00", when="Nov 30"),
            "regional": _byl_card(role="regional_wind_reference", station_name="Beaufort, Duke Marine Lab",
                                  source="NOAA CO-OPS 8656483", note="Local wind is unavailable."),
        }
        for name, card in cards.items():
            raw = json.dumps({"id": "x", "cards": {"wind_obs": card}, "fragments": {"wind_obs": "<section>old</section>"}}).encode()
            pub = json.loads(C.public_byl("/before-you-launch/x.json", "application/json", raw))
            pre = json.loads(H.upgrade_byl_json(raw, rewrite_wind=lambda h: C.rewrite(h, "b", "arrow1")))
            self.assertEqual(pub["fragments"]["wind_obs"], pre["fragments"]["wind_obs"], name)   # exactly the preview card
            self.assertEqual(pub["cards"], {"wind_obs": card}, name)                            # data untouched
            frag = pub["fragments"]["wind_obs"]
            self.assertNotIn('class="wi-arrow"', frag, name)
            self.assertIn("cr-dial", frag, name)                                                  # a ring or an arrow, always V1 markup
            if card.get("source"):
                self.assertIn(str(card["source"]).split()[0], frag, name)                         # source attribution kept
            if "data-from-deg=" in frag:                                                          # arrow downwind, number is FROM
                frm = float(re.search(r'data-from-deg="([-\d.]+)"', frag).group(1))
                arr = float(re.search(r'data-arrow-deg="([-\d.]+)"', frag).group(1))
                self.assertEqual(arr, (frm + 180) % 360, name)
        regional = json.loads(C.public_byl("/before-you-launch/x.json", "application/json", json.dumps(
            {"id": "x", "cards": {"wind_obs": cards["regional"]}, "fragments": {"wind_obs": "x"}}).encode()))["fragments"]["wind_obs"]
        self.assertIn("Regional Wind Reference", regional)
        self.assertIn("wi-card-ref", regional)
        # untouched when there is no wind card, and on any non-ramp path or content type
        nowind = json.dumps({"id": "x", "cards": {}, "fragments": {"wind_obs": "<section>old</section>"}}).encode()
        self.assertEqual(C.public_byl("/before-you-launch/x.json", "application/json", nowind), nowind)
        self.assertEqual(C.public_byl("/before-you-launch/byl.css", "text/css", b"a{}"), b"a{}")
        self.assertEqual(C.public_byl("/before-you-launch", "text/html", b"<html><head></head></html>"), b"<html><head></head></html>")
        self.assertEqual(C.public_byl("/before-you-launch/x.json", "application/json", b"not json"), b"not json")

    def test_cape_fear_stays_preview_only_with_the_flag_on_or_off(self):
        for v in (None, "1"):
            self._flag(v)
            for path in ("/?region=cape-fear-river", "/lake?region=cape-fear-river", "/dashboard?region=cape-fear-river",
                         "/?region=cape-fear-river&instrument=v1"):
                self.assertEqual(self._get(path)[0], 404, (v, path))
            for path in ("/preview/helm-phase1?region=cape-fear-river&instrument=v1", "/lake?region=cape-fear-river&instrument=v1&x=1"):
                self.assertIn(self._get(path)[0], (404,), (v, path))   # no cookie: not found
            st, body = self._get("/preview/helm-phase1?region=cape-fear-river&instrument=v1", self._cookie())
            self.assertEqual(st, 200, v)
            self.assertIn(b"cr-p-arrow1", self._zone(body), v)

    def test_preview_auth_and_preview_default_are_unchanged_by_the_flag(self):
        self._flag("1")
        for path in ("/preview/helm-phase1?region=falls-lake&instrument=v1", "/preview/helm-phase1/dashboard?region=crystal-coast&instrument=v1",
                     "/preview/helm-phase1/wind?instrument=v1", "/preview/helm-phase1/before-you-launch/baa-beaufort?instrument=v1"):
            self.assertEqual(self._get(path)[0], 404, path)
        ck = self._cookie()
        st, plain = self._get("/preview/helm-phase1?region=crystal-coast", ck)
        self.assertEqual(st, 200)
        # Ed t732u: with the flag on, the default preview inherits public V1 (no instrument param needed).
        self.assertIn(b"cr-p-arrow1", self._zone(plain))
        self.assertNotIn(b'class="wi-arrow"', self._zone(plain))
        st, v1 = self._get("/preview/helm-phase1?region=crystal-coast&instrument=v1", ck)
        self.assertIn(b"cr-p-arrow1", self._zone(v1))

    def test_ads_and_safety_safeguards_are_not_touched_by_the_flag(self):
        ads = ROOT / "data" / "ads.json"
        before = ads.read_bytes() if ads.exists() else b""
        src = (ROOT / "compass_rose.py").read_text()
        for word in ("ads_force_off", "ADS_FORCE_OFF", "get_ads", "ads.json", "alert_status", "river_alerts"):
            self.assertNotIn(word, src, word)
        _freeze_clock_and_replay_upstream(self)
        tag = re.compile(rb'<[^>]*(?:data-ad|class="[^"]*\bad(?:-|\b)|id="[^"]*\bad(?:-|\b))[^>]*>')
        for path in ("/", "/?region=falls-lake", "/dashboard?region=crystal-coast"):
            self._flag(None)
            off = self._get(path)[1]
            self._flag("1")
            on = self._get(path)[1]
            self.assertEqual(tag.findall(off), tag.findall(on), path)
        with self._mock.patch.dict(os.environ, {"ADS_FORCE_OFF": "1"}):
            self._flag(None)
            off = server.ads_force_off()
            self._flag("1")
            self.assertEqual(server.ads_force_off(), off)
            self.assertTrue(off)
        self.assertEqual(ads.read_bytes() if ads.exists() else b"", before)

    def test_freshwater_swap_keeps_v1_under_the_flag_through_repeated_refreshes(self):
        ck = self._cookie()
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            self._flag("1")
            st, body = self._get("/?region=" + rid)
            self.assertEqual(st, 200, rid)
            self.assertIn(self.SWAP, body, rid)   # the public swap URL is the plain one: the flag, not the query, decides
            for cycle in range(3):
                st, again = self._get("/?region=" + rid)   # what FRESH_JS re-fetches
                z = self._zone(again)
                self.assertEqual(st, 200, (rid, cycle))
                self.assertIn(b"cr-p-arrow1", z, (rid, cycle))
                self.assertNotIn(b'class="wi-arrow"', z, (rid, cycle))
            self._flag(None)
            st, off = self._get("/?region=" + rid)
            self.assertIn(b'class="wi-arrow"', self._zone(off), rid)   # flag off: the previous instrument again

    def test_rollback_restores_the_previous_bytes_without_a_cache_flush(self):
        _freeze_clock_and_replay_upstream(self)
        paths = ["/?region=crystal-coast", "/wind", "/before-you-launch/baa-beaufort", "/before-you-launch/baa-beaufort.json"]
        self._flag(None)
        base = {p: self._get(p) for p in paths}
        self._flag("1")
        on = {p: self._get(p) for p in paths}
        for p in ("/?region=crystal-coast", "/wind", "/before-you-launch/baa-beaufort"):
            self.assertNotEqual(on[p][1], base[p][1], p)
        self._flag("0")
        for p in paths:
            self.assertEqual(self._get(p), base[p], p)   # flipped off: identical to before, same process, no restart


class PreviewInheritsPublicV1T732u(unittest.TestCase):
    """Ed t732u: every gated helm-phase1 surface inherits public V1 when the flag is on and no
    compass/pointer/instrument query is given. Explicit comparison params keep today's behaviour.
    New tests only. Helpers are copied from the T704u harness so this class does not re-run
    those tests or override their region lists."""

    FLAG = "PUBLIC_V1_INSTRUMENT"
    setUpClass = ArrowPointerIsolation.__dict__["setUpClass"]
    tearDownClass = ArrowPointerIsolation.__dict__["tearDownClass"]
    _get = ArrowPointerIsolation._get
    _cookie = ArrowPointerIsolation._cookie
    setUp = PublicV1ReleaseCandidateT704u.setUp
    _flag = PublicV1ReleaseCandidateT704u._flag
    _zone = PublicV1ReleaseCandidateT704u.__dict__["_zone"]

    HOMES = (
        "crystal-coast", "hatteras", "wilmington", "nags-head", "emerald-isle", "topsail",
        "falls-lake", "jordan-lake", "neuse-river", "cape-fear-river",
    )
    VIEWS = (
        "/preview/helm-phase1/dashboard?region=crystal-coast",
        "/preview/helm-phase1/wind",
        "/preview/helm-phase1/before-you-launch/baa-beaufort",
    )

    def test_default_preview_homes_inherit_v1_when_the_flag_is_on_and_are_legacy_when_off(self):
        ck = self._cookie()
        self._flag("1")
        for rid in self.HOMES:
            path = "/preview/helm-phase1?region=" + rid
            self.assertEqual(self._get(path)[0], 404, rid)   # still gated without the cookie
            st, body = self._get(path, ck)
            self.assertEqual(st, 200, rid)
            z = self._zone(body)
            self.assertIn(b"cr-p-arrow1", z, rid)
            self.assertNotIn(b'class="wi-arrow"', z, rid)
            self.assertIn(b"Arrow shows where the wind is blowing", z, rid)
        self._flag(None)
        for rid in self.HOMES:
            st, body = self._get("/preview/helm-phase1?region=" + rid, ck)
            self.assertEqual(st, 200, rid)
            z = self._zone(body)
            self.assertIn(b'class="wi-arrow"', z, rid)
            self.assertNotIn(b"cr-p-arrow1", z, rid)

    def test_default_preview_dashboard_wind_and_byl_inherit_v1_when_the_flag_is_on(self):
        ck = self._cookie()
        self._flag("1")
        for path in self.VIEWS:
            self.assertEqual(self._get(path)[0], 404, path)
            st, body = self._get(path, ck)
            self.assertEqual(st, 200, path)
            if path.endswith("/wind") or "/dashboard" in path:
                self.assertIn(b'id="cr-v1-js"', body, path)
            else:
                self.assertIn(b'id="cr-compass"', body, path)
                self.assertIn(b'id="cr-byl-wi"', body, path)
        st, raw = self._get("/preview/helm-phase1/before-you-launch/baa-beaufort.json", ck)
        self.assertEqual(st, 200)
        frag = json.loads(raw).get("fragments", {}).get("wind_obs", "")
        if "wi-dial" in frag:
            self.assertIn("cr-p-arrow1", frag) if "data-from-deg=" in frag else self.assertIn("cr-dial", frag)
            self.assertNotIn('class="wi-arrow"', frag)
        self._flag(None)
        for path in self.VIEWS:
            st, body = self._get(path, ck)
            self.assertEqual(st, 200, path)
            self.assertNotIn(b'id="cr-v1-js"', body, path)
            self.assertNotIn(b'id="cr-compass"', body, path)

    def test_explicit_comparison_params_are_unchanged_with_the_flag_on_or_off(self):
        ck = self._cookie()
        for flag in (None, "1"):
            self._flag(flag)
            st, a = self._get("/preview/helm-phase1?region=crystal-coast&compass=a", ck)
            self.assertEqual(st, 200, flag)
            z = self._zone(a)
            self.assertNotIn(b"cr-p-arrow1", z, flag)          # Concept A, not V1
            self.assertIn(b"cr-needle", a, flag)
            st, v1 = self._get("/preview/helm-phase1?region=crystal-coast&instrument=v1", ck)
            self.assertIn(b"cr-p-arrow1", self._zone(v1), flag)
            self.assertNotIn(b'class="wi-arrow"', self._zone(v1), flag)
            st, dash = self._get("/preview/helm-phase1/dashboard?region=crystal-coast&instrument=v1", ck)
            self.assertEqual(st, 200, flag)
            self.assertIn(b'id="cr-v1-js"', dash, flag)
            st, plain_dash = self._get("/preview/helm-phase1/dashboard?region=crystal-coast&pointer=needle", ck)
            self.assertEqual(st, 200, flag)
            self.assertNotIn(b'id="cr-v1-js"', plain_dash, flag)  # pointer=needle is an explicit opt-out of the arrow
        self._flag(None)


if __name__ == "__main__":
    unittest.main()


# ============================================================================================
# CBS-107 / Ed t707u + t708u: V1 failure handling and the full region coverage. New tests only.
# ============================================================================================
class _V1Base(unittest.TestCase):
    """Shared harness for the t707u classes: the same server thread, request helper and flag setUp as
    PublicV1ReleaseCandidateT704u, without re-running that class's tests."""
    FLAG = "PUBLIC_V1_INSTRUMENT"
    SWAP = PublicV1ReleaseCandidateT704u.SWAP
    OFF_VALUES = ("", "0", "false", "garbage")
    SALT = ("crystal-coast", "hatteras", "wilmington", "nags-head", "emerald-isle", "topsail")
    FRESH = ("falls-lake", "jordan-lake", "neuse-river")
    setUpClass = ArrowPointerIsolation.__dict__["setUpClass"]
    tearDownClass = ArrowPointerIsolation.__dict__["tearDownClass"]
    _get = ArrowPointerIsolation._get
    _cookie = ArrowPointerIsolation._cookie
    setUp = PublicV1ReleaseCandidateT704u.setUp
    _flag = PublicV1ReleaseCandidateT704u._flag
    _zone = PublicV1ReleaseCandidateT704u.__dict__["_zone"]

    def _capture(self, path, cookie=None):
        """One request with stderr captured. Returns (status_body_or_None, exception_or_None, V1_FALLBACK lines, all stderr)."""
        import contextlib
        import io
        buf = io.StringIO()
        res = exc = None
        with contextlib.redirect_stderr(buf):
            try:
                res = self._get(path, cookie)
            except Exception as e:   # a dropped connection is how an unhandled server exception shows
                exc = e
        text = buf.getvalue()
        return res, exc, [l for l in text.splitlines() if l.startswith("V1_FALLBACK")], text


class V1FallbackLogLimitsT707u(unittest.TestCase):
    """The logger itself, with an injectable clock (no sleeps): first failure always logged, repeats suppressed
    inside FALLBACK_LOG_WINDOW_S, a persistent failure logged again after the window with the suppressed count."""

    def setUp(self):
        from unittest import mock
        self.t = [1000.0]
        for patch in (mock.patch.object(C, "_fb_clock", lambda: self.t[0]), mock.patch.dict(C._FB_STATE, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def _log(self, surface, exc=None):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            wrote = C.log_fallback(surface, exc or RuntimeError("boom"))
        return wrote, buf.getvalue()

    def test_window_is_documented_and_five_minutes(self):
        self.assertEqual(C.FALLBACK_LOG_WINDOW_S, 300.0)
        self.assertIn("FALLBACK_LOG_WINDOW_S", (ROOT / "docs" / "COMPASS_ROSE_1202.md").read_text())

    def test_first_failure_is_always_logged_in_the_fixed_format(self):
        wrote, out = self._log("home")
        self.assertTrue(wrote)
        self.assertEqual(out, "V1_FALLBACK surface=home err=RuntimeError\n")

    def test_repeats_inside_the_window_are_suppressed_and_counted(self):
        self.assertTrue(self._log("home")[0])
        for dt in (0.0, 1.0, 120.0, 299.9):
            self.t[0] = 1000.0 + dt
            wrote, out = self._log("home")
            self.assertEqual((wrote, out), (False, ""), dt)
        self.assertEqual(C._FB_STATE["home"][1], 4)

    def test_persistent_failure_is_logged_again_after_the_window_with_the_suppressed_count(self):
        self._log("wind")
        for _ in range(7):
            self._log("wind")
        self.t[0] = 1000.0 + 300.0
        wrote, out = self._log("wind")
        self.assertTrue(wrote)
        self.assertEqual(out, "V1_FALLBACK surface=wind err=RuntimeError suppressed=7\n")
        wrote, out = self._log("wind")      # a new window has started
        self.assertEqual((wrote, out), (False, ""))
        self.t[0] += 300.0
        self.assertEqual(self._log("wind")[1], "V1_FALLBACK surface=wind err=RuntimeError suppressed=1\n")
        self.t[0] += 300.0
        self.assertEqual(self._log("wind")[1], "V1_FALLBACK surface=wind err=RuntimeError\n")   # nothing was held back

    def test_surfaces_are_limited_independently(self):
        for s in ("home", "freshwater", "dashboard", "wind", "byl"):
            self.assertTrue(self._log(s)[0], s)
            self.assertFalse(self._log(s)[0], s)

    def test_line_names_the_surface_and_class_only_never_the_message_or_a_traceback(self):
        secret = "PREVIEW_KEY=localtest-000000000000000000 /?key=abc Cookie: cb_x=1"
        wrote, out = self._log("byl", ValueError(secret))
        self.assertEqual(out, "V1_FALLBACK surface=byl err=ValueError\n")
        for bad in ("localtest", "abc", "Cookie", "Traceback", "File "):
            self.assertNotIn(bad, out)
        self.assertEqual(self._log("home", type("Bad name!<x>", (Exception,), {})("m"))[1],
                         "V1_FALLBACK surface=home err=Badnamex\n")

    def test_concurrent_failures_write_exactly_one_line(self):
        import contextlib
        import io
        buf = io.StringIO()
        results = []
        with contextlib.redirect_stderr(buf):
            ts = [threading.Thread(target=lambda: results.append(C.log_fallback("home", RuntimeError("x")))) for _ in range(40)]
            [t.start() for t in ts]
            [t.join() for t in ts]
        self.assertEqual(results.count(True), 1)
        self.assertEqual(buf.getvalue().count("V1_FALLBACK"), 1)
        self.t[0] += 300.0
        self.assertEqual(self._log("home")[1], "V1_FALLBACK surface=home err=RuntimeError suppressed=39\n")

    def test_the_logger_never_raises(self):
        from unittest import mock
        class Broken:
            def write(self, _):
                raise OSError("stderr closed")
        with mock.patch.object(sys, "stderr", Broken()):
            self.assertFalse(C.log_fallback("home", RuntimeError("x")))


class V1FallbackSurfacesT707u(_V1Base):
    """A V1-only failure on each public surface: the established (flag-off) bytes are served, status 200, no
    technical text for the visitor, exactly one concise log line, repeats suppressed, one more line after the
    window, and V1 is back on the next request once the fault is gone (no restart, no cache flush). A failure
    in the base render is not V1's: it propagates exactly as it does with the flag off."""

    FAIL_SURFACES = (
        ("home", "/?region=crystal-coast", "apply", b"cr-p-arrow1"),
        ("freshwater", "/?region=falls-lake", "apply", b"cr-p-arrow1"),
        ("dashboard", "/dashboard?region=crystal-coast", "client_v1", b'id="cr-v1-js"'),
        ("wind", "/wind", "client_v1", b'id="cr-v1-js"'),
        ("byl", "/before-you-launch/baa-beaufort", "apply", b'id="cr-byl-wi"'),
        ("byl", "/before-you-launch/baa-beaufort.json", "json", None),
    )

    def setUp(self):
        super().setUp()
        self.t = [5000.0]
        for patch in (self._mock.patch.object(C, "_fb_clock", lambda: self.t[0]), self._mock.patch.dict(C._FB_STATE, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def _induce(self, how):
        import types
        def boom(*a, **k):
            raise RuntimeError("induced V1 failure SECRET-TOKEN-123")
        if how == "json":   # compass_rose's own json reference only; the server and the base render keep the real module
            return self._mock.patch.object(C, "json", types.SimpleNamespace(loads=boom, dumps=json.dumps))
        return self._mock.patch.object(C, how, boom)

    def test_each_surface_serves_the_established_instrument_logs_once_and_recovers(self):
        _freeze_clock_and_replay_upstream(self)
        for surface, path, how, marker in self.FAIL_SURFACES:
            with self.subTest(surface=surface, path=path):
                C._FB_STATE.clear()
                self._flag(None)
                st, established = self._get(path)
                self._flag("1")
                st_on, v1_page = self._get(path)
                self.assertEqual(st_on, 200)
                if marker:
                    self.assertIn(marker, self._zone(v1_page) if marker == b"cr-p-arrow1" else v1_page)
                    self.assertNotEqual(v1_page, established)
                # 1. the V1 transform fails: established bytes, 200, one line
                with self._induce(how):
                    (res, exc, lines, text) = self._capture(path)
                    self.assertIsNone(exc)
                    self.assertEqual(res[0], 200)
                    self.assertEqual(res[1], established)                      # rest of the page and its functions untouched
                    self.assertGreater(len(res[1]), 1000)
                    for bad in (b"Traceback", b"RuntimeError", b"SECRET-TOKEN", b"induced", b"V1_FALLBACK"):
                        self.assertNotIn(bad, res[1])                          # nothing technical for the visitor
                    self.assertEqual(lines, ["V1_FALLBACK surface=%s err=RuntimeError" % surface])
                    own = "\n".join(l for l in text.splitlines() if not l.startswith("127.0.0.1 - "))   # the server's own access line is not ours
                    for bad in ("SECRET-TOKEN", "induced", "localtest", "Traceback", path):
                        self.assertNotIn(bad, own)                             # no message, request data or traceback in the logs
                    # 2. the same fault again: still served, no new line
                    for _ in range(3):
                        (res, exc, lines, text) = self._capture(path)
                        self.assertEqual((res, lines), ((200, established), []))
                    self.assertEqual(C._FB_STATE[surface][1], 3)
                    # 3. after the window the persistent fault is logged again with the suppressed count
                    self.t[0] += C.FALLBACK_LOG_WINDOW_S
                    (res, exc, lines, text) = self._capture(path)
                    self.assertEqual(res, (200, established))
                    self.assertEqual(lines, ["V1_FALLBACK surface=%s err=RuntimeError suppressed=3" % surface])
                # 4. recovery: the fault is gone, V1 renders again on the very next request, nothing logged
                (res, exc, lines, text) = self._capture(path)
                self.assertEqual(res, (200, v1_page))
                self.assertEqual(lines, [])
        self._flag(None)

    def test_a_failure_on_one_surface_does_not_affect_the_others(self):
        _freeze_clock_and_replay_upstream(self)
        self._flag("1")
        _, v1_dash = self._get("/dashboard?region=crystal-coast")
        with self._induce("apply"):
            st, home = self._get("/?region=crystal-coast")
            st_d, dash = self._get("/dashboard?region=crystal-coast")   # dashboard uses client_v1, not apply
        self.assertIn(b'class="wi-arrow"', self._zone(home))
        self.assertEqual(dash, v1_dash)
        self._flag(None)

    def test_flag_off_never_runs_the_v1_code_so_a_v1_fault_cannot_touch_it(self):
        _freeze_clock_and_replay_upstream(self)
        self._flag(None)
        base = {p: self._get(p) for _, p, _, _ in self.FAIL_SURFACES}
        for how in ("apply", "client_v1", "json"):
            with self._induce(how):
                for _, p, _, _ in self.FAIL_SURFACES:
                    res, exc, lines, _ = self._capture(p)
                    self.assertEqual((res, lines), (base[p], []), p)

    def _run_outcome(self, path, flag):
        self._flag(flag)
        res, exc, lines, text = self._capture(path)
        return (None if res is None else res[0]), (None if exc is None else type(exc).__name__), lines, text

    def test_a_base_render_failure_is_not_swallowed_and_behaves_the_same_with_the_flag_on(self):
        _freeze_clock_and_replay_upstream(self)
        def boom(*a, **k):
            raise ValueError("base render failure")
        cases = (
            # dashboard: the shared page builder fails -> unhandled, connection dropped, as today
            ("/dashboard?region=crystal-coast", self._mock.patch.object(server, "_public_home_html", boom), None),
            # wind: the shared sender fails -> unhandled, as today
            ("/wind", self._mock.patch.object(server.Handler, "_send_public_view", boom), None),
            # public BYL: the base resolver fails -> the existing 503 and its own log line
            ("/before-you-launch/baa-beaufort", self._mock.patch.object(__import__("byl_page"), "resolve_request", boom), "byl public error"),
            # home: the Helm render fails -> the existing fallback chain and its own log line
            ("/?region=crystal-coast", self._mock.patch.object(H, "home_page", boom), "helm public home failed"),
        )
        for path, patch, own_line in cases:
            with self.subTest(path=path):
                import byl_public
                byl_public.CACHE.clear()
                with patch:
                    off = self._run_outcome(path, None)
                    byl_public.CACHE.clear()
                    on = self._run_outcome(path, "1")
                self.assertEqual(off[:2], on[:2])                     # same status / same dropped connection
                self.assertEqual(on[2], [])                           # not logged as a V1 fallback
                self.assertEqual(off[2], [])
                if own_line:
                    self.assertIn(own_line, on[3])                    # the established log line still appears
                else:
                    self.assertIn("ValueError", on[3])                # the traceback of the base failure still reaches the log
        self._flag(None)


class PublicV1RegionCoverageT707u(_V1Base):
    """Permanent flag-off and flag-on coverage for every public region (Ed t707u item 4): the six saltwater
    homes, the three freshwater homes with the swap, and Cape Fear (public 404, preview only). Frozen clock and
    replayed upstream data; the comparisons stay byte-for-byte."""

    def test_six_saltwater_regions_flag_off_identical_and_flag_on_v1(self):
        _freeze_clock_and_replay_upstream(self)
        _isolate_time_caches(self)   # Ed t728u: same as the OFF-parity test; no render may come from a real-clock cache entry
        for rid in self.SALT:
            with self.subTest(region=rid):
                self._flag(None)
                st, base = self._get("/?region=" + rid)
                self.assertEqual(st, 200)
                self.assertIn(b'class="wi-arrow"', self._zone(base))
                self.assertNotIn(b"cr-dial", base)
                for v in self.OFF_VALUES:
                    self._flag(v)
                    self.assertEqual(self._get("/?region=" + rid), (200, base), (rid, v))
                self._flag("1")
                st, v1 = self._get("/?region=" + rid)
                z = self._zone(v1)
                self.assertEqual(st, 200)
                self.assertIn(b"cr-p-arrow1", z)
                self.assertIn(b"Arrow shows where the wind is blowing", z)
                self.assertNotIn(b'class="wi-arrow"', z)
                self.assertIn(b"cr-dial", z)
                self.assertNotIn(b"&compass=", v1.split(b"function swap", 1)[-1][:300])
                self._flag(None)
                self.assertEqual(self._get("/?region=" + rid), (200, base), rid)   # rollback: identical again

    def test_three_freshwater_regions_flag_off_identical_flag_on_v1_and_the_swap_keeps_it(self):
        _freeze_clock_and_replay_upstream(self)
        for rid in self.FRESH:
            with self.subTest(region=rid):
                self._flag(None)
                st, base = self._get("/?region=" + rid)
                self.assertEqual(st, 200)
                self.assertIn(self.SWAP, base)
                for v in self.OFF_VALUES:
                    self._flag(v)
                    self.assertEqual(self._get("/?region=" + rid), (200, base), (rid, v))
                self._flag("1")
                st, first = self._get("/?region=" + rid)
                self.assertEqual(st, 200)
                self.assertIn(self.SWAP, first)               # the public swap URL is the plain one
                for cycle in range(2):
                    st, again = self._get("/?region=" + rid)  # what FRESH_JS re-fetches
                    self.assertEqual(st, 200)
                    self.assertIn(b"cr-p-arrow1", self._zone(again), (rid, cycle))
                    self.assertNotIn(b'class="wi-arrow"', self._zone(again), (rid, cycle))
                self._flag(None)
                self.assertEqual(self._get("/?region=" + rid), (200, base), rid)

    def test_cape_fear_is_404_publicly_flag_on_and_off_and_still_preview_only(self):
        _freeze_clock_and_replay_upstream(self)
        ck = self._cookie()
        for flag in (None, "", "0", "1", "true"):
            self._flag(flag)
            for path in ("/?region=cape-fear-river", "/lake?region=cape-fear-river", "/brief?region=cape-fear-river",
                         "/dashboard?region=cape-fear-river", "/?region=cape-fear-river&instrument=v1",
                         "/preview/helm-phase1?region=cape-fear-river"):
                st, _ = self._get(path)
                self.assertEqual(st, 404, (flag, path))
            st, page = self._get("/preview/helm-phase1?region=cape-fear-river", ck)   # the cookie still opens the preview
            self.assertEqual(st, 200, flag)
            # Ed t733u: with the flag on, the authenticated Cape Fear preview inherits public V1;
            # with it off, the legacy instrument remains.
            if flag in ("1", "true"):
                self.assertIn(b"cr-p-arrow1", page, flag)
            else:
                self.assertNotIn(b"cr-p-arrow1", page, flag)
        self._flag(None)

    def test_disabled_regions_stay_404_with_the_flag_on(self):
        self._flag("1")
        for rid in ("carolina-kure", "corolla-duck", "atlantic-beach", "cape-lookout", "new-bern"):
            self.assertEqual(self._get("/?region=" + rid)[0], 404, rid)
        self._flag(None)


class NeedleNorthBoundaryT709u(unittest.TestCase):
    """Ed t709u: the needle at the north boundary (wind-from 359, 0, 1 and 360) is checked against the expected
    angle with the circular comparison, at the same one-decimal tolerance; and genuinely wrong orientations
    still fail that comparison. No production code is involved."""

    NORTH = (359, 0, 1, 360)

    def _tips(self, deg, variant):
        _, page = _page(dict(OBS, from_deg=deg), variant=variant)
        return _needle_tips(page)

    def test_north_boundary_359_0_1_360_both_variants(self):
        for v in C.VARIANTS:
            for deg in self.NORTH:
                with self.subTest(variant=v, wind_from=deg):
                    frm, arrow, red, white = self._tips(deg, v)
                    self.assertEqual(frm, deg % 360)                     # data-from-deg: 360 is 0
                    self.assertEqual(arrow, (deg + 180) % 360)           # arrow points downwind
                    _assert_bearing(self, C.bearing_of(red), deg)        # red tip at the FROM bearing
                    _assert_bearing(self, C.bearing_of(white), deg + 180)

    def test_circular_difference_treats_0_and_360_as_the_same_bearing(self):
        for a, b in ((0.0, 360.0), (360.0, 0.0), (359.9999999, 0.0), (0.0, 359.9999999), (1.0, 361.0), (359.0, -1.0)):
            self.assertAlmostEqual(_circ_diff(a, b), 0.0, places=1, msg=(a, b))
        self.assertAlmostEqual(_circ_diff(1.0, 359.0), 2.0, places=6)
        self.assertAlmostEqual(_circ_diff(359.0, 1.0), -2.0, places=6)
        self.assertAlmostEqual(abs(_circ_diff(0.0, 180.0)), 180.0, places=6)

    def test_wrong_orientations_still_fail_at_every_north_boundary_bearing(self):
        tol = 0.05   # assertAlmostEqual(places=1) passes only under 0.05 degrees
        for v in C.VARIANTS:
            for deg in self.NORTH:
                frm, arrow, red, white = self._tips(deg, v)
                for wrong in (180, 90, -90, 2 * tol, -2 * tol, 2):   # opposite, quarter turns, 2x the tolerance, 2 degrees
                    with self.subTest(variant=v, wind_from=deg, off_by=wrong):
                        with self.assertRaises(AssertionError):
                            _assert_bearing(self, C.bearing_of(red), deg + wrong)
                        with self.assertRaises(AssertionError):
                            _assert_bearing(self, C.bearing_of(white), deg + 180 + wrong)
                # a needle drawn for the wrong wind (reversed, quarter turn) fails the check for the right wind
                for wrong_from in (deg + 180, deg + 90, deg - 90):
                    with self.subTest(variant=v, wind_from=deg, drawn_for=wrong_from % 360):
                        _, _, wred, wwhite = self._tips(wrong_from % 360, v)
                        with self.assertRaises(AssertionError):
                            _assert_bearing(self, C.bearing_of(wred), deg)
                        with self.assertRaises(AssertionError):
                            _assert_bearing(self, C.bearing_of(wwhite), deg + 180)


class ForecastArrowSolidT716u(unittest.TestCase):
    """Ed t716u: forecast arrows are solid, opaque and continuous, like observed. Direction, shape, data and
    the Forecast badge are untouched."""

    @staticmethod
    def _rules(css):
        return re.findall(r"([^{}]+)\{([^}]*)\}", css)

    def test_arrow_css_has_no_forecast_rules_and_no_dash_or_fill_opacity(self):
        for sel, body in self._rules(C.ARROW_CSS):
            if "cr-ar-" in sel or "cr-hub-ar" in sel:
                self.assertNotIn("cr-k-forecast", sel, sel)
                self.assertNotIn("stroke-dasharray", body, sel)
                self.assertNotIn("opacity", body, sel)
        self.assertNotIn("cr-k-forecast", C.ARROW_CSS)
        self.assertNotIn("stroke-dasharray", C.ARROW_CSS)
        self.assertNotIn("opacity", C.ARROW_CSS)

    def test_arrow_outline_is_continuous_and_fill_is_solid(self):
        css = C.ARROW_CSS
        self.assertRegex(css, r"\.cr-ar-out\{fill:none;stroke:var\(--cr-ar-edge\);stroke-width:1\.5;stroke-linejoin:round;stroke-linecap:round\}")
        self.assertRegex(css, r"\.cr-ar-fill\{fill:var\(--cr-ar-lit,var\(--wi-red\)\)\}")

    def test_forecast_arrow_markup_is_the_observed_markup_with_the_forecast_kind(self):
        state = {"speed_kt": 6, "from_deg": 224, "station_name": "NOAA NCEP GFS 0.25 deg 10 m wind (model)"}
        for ptr in ("arrow1", "arrow2"):
            _, obs = _page(dict(state, kind="observed"), None, "b")
            html = "<html><head></head><body>%s</body></html>" % H.render_wind_instrument(dict(state, kind="forecast"), title="Wind now")
            fc = C.apply(html.encode(), "b", ptr).decode()
            self.assertIn("cr-k-forecast", fc)
            self.assertIn("wi-t-forecast", fc)
            self.assertIn('data-arrow-deg="44"', fc)
            self.assertIn('<path class="cr-ar-fill" d="M0 -69.5', fc)
            for m in re.finditer(r'<g class="cr-needle cr-arrow[^"]*"[^>]*>(.*?)</g>', fc, re.S):
                self.assertNotIn("dasharray", m.group(1))
                self.assertNotIn("opacity", m.group(1))
            self.assertNotIn("stroke-dasharray", re.search(r'<style id="cr-compass-arrow">(.*?)</style>', fc, re.S).group(1))

    def test_stale_arrow_rule_is_unchanged_and_forecast_is_never_translucent(self):
        self.assertIn(".cr-k-stale .cr-needle{opacity:.5}", C.CSS)
        self.assertNotRegex(C.ARROW_CSS, r"cr-k-stale")

    def test_wind_and_dashboard_overlays_have_no_forecast_dash_or_translucency(self):
        for kind in ("dash", "wind"):
            js = C._client_js(kind)
            self.assertNotIn("dasharray", js, kind)
            self.assertNotIn("fill-opacity", js, kind)
        self.assertIn("v1-fc", C._client_js("wind"))   # marker class is still toggled; it carries no style

