"""Ed t724u: identity lanes on top of rf_refine_html (preview only). New tests; no existing test changed."""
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

import helm_phase1 as H  # noqa: E402
import refine_edit_1204 as RE_  # noqa: E402


class IdentityLanes(unittest.TestCase):
    DOC = ('<html><head></head><body><main><p class="hp2-lane hp2-lane-water"><b>Know the Water</b><span>Conditions, marine tools and viewers</span></p>'
           '<p class="hp2-next"><a href="#ow-h"><b>I. On the Water</b></a></p>'
           '<section class="chapter water" aria-labelledby="ow-h"><h2 id="ow-h" class="chap"><span>I.</span> On the Water</h2>'
           '<p class="hp2-next"><a href="#cl-h"><b>II. The Coast</b></a></p></section>'
           '<p class="hp2-lane hp2-lane-coast"><b>Live the Coast</b><span>Catch Wall, photography and Coastal Life</span></p>'
           '<section class="chapter coast" aria-labelledby="cl-h"><p class="phrase">More than the forecast.</p>'
           '<h2 class="chap" id="cl-h"><span>II.</span> The Coast</h2></section></main></body></html>')

    def test_each_identity_and_heading_once_without_numerals(self):
        out = RE_.apply(H.rf_refine_html(self.DOC).encode(), {}, True).decode()
        self.assertEqual(out.count(">Know the Water<"), 1)
        self.assertEqual(out.count(">Live the Coast<"), 1)
        self.assertEqual(out.count(">On the Water</h2>"), 1)
        self.assertEqual(out.count(">The Coast</h2>"), 1)
        for gone in ("<span>I.</span>", "<span>II.</span>", "hp2-next", "Conditions, marine tools and viewers",
                     "Catch Wall, photography and Coastal Life"):
            self.assertNotIn(gone, out)
        self.assertLess(out.index(">Live the Coast<"), out.index('class="chapter coast"'))

    def test_off_switches(self):
        d = H.rf_refine_html(self.DOC).encode()
        self.assertIs(RE_.apply(d, {"edit": ["0"]}, True), d)
        self.assertIs(RE_.apply(d, {}, False), d)




# ---- Ed t744u (Dec 5, 2026): Tide instrument heading, cookie-gated preview only ----

import re as _re
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _clock import freeze_modules  # noqa: E402

import server  # noqa: E402
import signature_helm  # noqa: E402
import sprint_home  # noqa: E402

KEY = "localtest-000000000000000000"
NOW = datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc)  # 11:00 AM ET
MS = lambda dt: dt.timestamp() * 1000  # noqa: E731
ROOT = Path(__file__).resolve().parents[1]


def _rd(values, sid="8656483", name="Beaufort, Duke Marine Lab", status="ok"):
    return {"status": status, "values": values, "station": {"id": sid, "name": name},
            "time": NOW.isoformat()}


def _payload(events, status="ok"):
    curve = [[MS(NOW + timedelta(minutes=6 * i - 240)), 1.5] for i in range(240)]
    return {
        "ok": True, "generatedAt": NOW.isoformat(),
        "region": {"id": "crystal-coast", "name": "Morehead City · Beaufort",
                   "anchor": {"label": "Beaufort Inlet", "lat": 34.695, "lon": -76.668}},
        "readings": {
            "wind": _rd({"speedKt": 10, "gustKt": 14, "dirDeg": 220, "dirCompass": "SW"}),
            "seas": _rd({"heightFt": 2.0, "dominantPeriodS": 8, "meanDirCompass": "S"}, "41159", "Onslow Bay Outer"),
            "swell": _rd({"heightFt": 1.0, "periodS": 10, "dirCompass": "S"}, "41159", "Onslow Bay Outer"),
            "waterTemp": _rd({"f": 60}),
            "airTemp": _rd({"f": 51}),
            "pressure": _rd({"inHg": 30.10, "trend": "steady", "change3hInHg": 0.0}),
        },
        "tides": {"status": status, "kind": "predicted",
                  "station": {"id": "8656483", "name": "Beaufort, Duke Marine Lab"},
                  "datum": "MLLW", "events": events, "curve": curve},
        "marine": {"status": "ok", "office": "NWS Newport/Morehead City (MHX)", "zone": "AMZ158",
                   "updated": NOW.isoformat(), "periods": [{"name": "Today", "text": "SW winds 10 kt."}]},
        "alerts": {"status": "ok", "zones": [], "items": []},
    }


def _events(kind, hours=3, height=None, include_type=True):
    h = 3.4 if kind == "H" else 0.2 if kind == "L" else (height if height is not None else 2.0)
    nxt = {"t": MS(NOW + timedelta(hours=hours)), "v": h}
    if include_type:
        nxt["type"] = kind
    then_kind = "L" if kind == "H" else "H"
    then = {"t": MS(NOW + timedelta(hours=hours + 6)), "v": 0.2 if then_kind == "L" else 3.4, "type": then_kind}
    return [nxt, then]


def _tide_zone(html: str) -> str:
    m = _re.search(r'<article class="hp3-zone hp3-tide".*?</article>', html, _re.S)
    return m.group(0) if m else ""


def _without_heading_and_css(html: str) -> str:
    z = _tide_zone(html)
    z = _re.sub(r'(aria-label=")[^"]*(, predicted")', r"\1\2", z, count=1)
    z = _re.sub(r'(<p class="kicker">)[^<]+', r"\1", z, count=1)
    page = _re.sub(r'<style id="refine-tide-heading">.*?</style>\n?', "", html)
    page = _re.sub(r'<article class="hp3-zone hp3-tide".*?</article>', z, page, count=1, flags=_re.S)
    return page



def _hook_sites(src, name):
    """Call sites of `name(` in server.py as [(enclosing method, offset)]."""
    return [(re.findall(r"\n    def (\w+)\(", src[:m.start()])[-1], m.start()) for m in re.finditer(re.escape(name) + r"\(", src)]


def _assert_two_sites_preview_gated_and_public_fenced(tc, src, name):
    """Release 2 (Ed t762u): exactly two call sites. The preview route keeps its _preview_ok gate;
    the public "/" site sits inside _send_public_home's refinement try block, after refine_moon_1204.apply and
    before its `except Exception` fallback, so a failure can never take the homepage down."""
    sites = _hook_sites(src, name)
    tc.assertEqual([e for e, _ in sites], ["_send_public_home", "_helm_phase1_route"])
    (_, pub_i), (_, prev_i) = sites
    route = src.rfind("def _helm_phase1_route", 0, prev_i)
    tc.assertIn("if not self._preview_ok():", src[route:prev_i])
    fn = src.rfind("def _send_public_home", 0, pub_i)
    tc.assertGreater(src.rfind("refine_moon_1204.apply(", 0, pub_i), fn)
    tc.assertGreater(src.rfind("try:", 0, pub_i), src.rfind("from compass_rose import", 0, pub_i))
    tc.assertLess(pub_i, src.index("except Exception", pub_i))
    tc.assertLess(src.index("except Exception", pub_i), src.index("def _brief_consistency_route"))


class TideNextHeadingT744u(unittest.TestCase):
    """Preview-only NEXT HIGH TIDE / NEXT LOW TIDE / NEXT TIDE heading from verified NOAA type."""

    def setUp(self):
        freeze_modules(self, NOW, "signature_helm", "sprint_home", "homepage_boot", "conditions", "alert_status")
        self._now = mock.patch.object(sprint_home, "_now_ms", lambda: MS(NOW))
        self._now.start()
        self._alerts = mock.patch.object(sprint_home, "_raw_alert_records", lambda a: {})
        self._alerts.start()

    def tearDown(self):
        self._now.stop()
        self._alerts.stop()

    def _preview_html(self, events, status="ok"):
        html = signature_helm.build(
            "crystal-coast", now=NOW, salt_payload=_payload(events, status=status), fetch=False,
        )
        return H.apply_home(html.encode(), "crystal-coast", None, public=False)

    def test_h_becomes_next_high_tide(self):
        self.assertEqual(RE_.tide_heading_for_type("H"), "NEXT HIGH TIDE")
        before = self._preview_html(_events("H"))
        after = RE_.tide_heading_rewrite(before, "H").decode()
        z = _tide_zone(after)
        self.assertIn('aria-label="NEXT HIGH TIDE, predicted"', z)
        self.assertIn('<p class="kicker">NEXT HIGH TIDE</p>', z)
        self.assertIn("2:00", z)
        self.assertIn("PM ET", z)
        self.assertIn("3.4 ft MLLW", z)
        self.assertIn("Then low", z)
        self.assertIn('class="hp3-tag t-pred">Predicted</span>', z)
        self.assertEqual(_without_heading_and_css(before.decode()), _without_heading_and_css(after))

    def test_l_becomes_next_low_tide(self):
        self.assertEqual(RE_.tide_heading_for_type("L"), "NEXT LOW TIDE")
        before = self._preview_html(_events("L"))
        after = RE_.tide_heading_rewrite(before, "L").decode()
        z = _tide_zone(after)
        self.assertIn('<p class="kicker">NEXT LOW TIDE</p>', z)
        self.assertIn('aria-label="NEXT LOW TIDE, predicted"', z)
        self.assertIn("0.2 ft MLLW", z)
        self.assertIn("Then high", z)
        self.assertEqual(_without_heading_and_css(before.decode()), _without_heading_and_css(after))

    def test_unknown_or_missing_type_stays_neutral(self):
        for raw, evs in (
            ("X", _events("X", height=3.5)),          # looks like a high; must not guess
            (None, _events(None, height=0.1, include_type=False)),
            ("", _events("", height=3.5)),
            ("h", _events("h", height=3.5)),          # only exact NOAA "H" or "L"
            ("High", _events("High", height=3.5)),
        ):
            self.assertEqual(RE_.tide_heading_for_type(raw), "NEXT TIDE", raw)
            after = RE_.tide_heading_rewrite(self._preview_html(evs), raw).decode()
            self.assertIn('<p class="kicker">NEXT TIDE</p>', after, raw)
            self.assertNotIn("NEXT HIGH TIDE", after)
            self.assertNotIn("NEXT LOW TIDE", after)

    def test_rewrite_does_not_override_kicker_letter_spacing_or_line_height(self):
        """The Tide kicker keeps existing typography; only the heading text changes."""
        before = self._preview_html(_events("H")).decode()
        after = RE_.tide_heading_rewrite(self._preview_html(_events("H")), "H").decode()
        self.assertIn('<p class="kicker">NEXT HIGH TIDE</p>', after)
        self.assertNotIn("refine-tide-heading", after)
        self.assertFalse(hasattr(RE_, "TIDE_HEADING_CSS"))
        # No injected rule may override .kicker letter-spacing or line-height.
        self.assertIsNone(_re.search(r"\.kicker\s*\{[^}]*letter-spacing", after))
        self.assertIsNone(_re.search(r"\.kicker\s*\{[^}]*line-height", after))
        before_styles = _re.findall(r"<style[^>]*>.*?</style>", before, _re.S)
        after_styles = _re.findall(r"<style[^>]*>.*?</style>", after, _re.S)
        self.assertEqual(before_styles, after_styles)

    def test_no_next_event_leaves_the_tide_heading(self):
        ev = RE_.tide_next_event({"status": "ok", "events": []}, MS(NOW))
        self.assertIsNone(ev)
        ev = RE_.tide_next_event({"status": "unavailable", "events": _events("H")}, MS(NOW))
        self.assertIsNone(ev)
        before = self._preview_html([], status="unavailable")
        with mock.patch.object(signature_helm, "_salt", return_value={"tides": {"status": "unavailable"}}):
            after = RE_.tide_heading_apply(before, "crystal-coast")
        self.assertEqual(after, before)
        self.assertIn('<p class="kicker">Tide</p>', after.decode())

    def test_apply_uses_verified_type_from_the_payload(self):
        data = self._preview_html(_events("H"))
        with mock.patch.object(signature_helm, "_salt", return_value=_payload(_events("H"))):
            out = RE_.tide_heading_apply(data, "crystal-coast", now_ms=MS(NOW)).decode()
        self.assertIn('<p class="kicker">NEXT HIGH TIDE</p>', out)
        data = self._preview_html(_events("L"))
        with mock.patch.object(signature_helm, "_salt", return_value=_payload(_events("L"))):
            out = RE_.tide_heading_apply(data, "crystal-coast", now_ms=MS(NOW)).decode()
        self.assertIn('<p class="kicker">NEXT LOW TIDE</p>', out)

    def test_freshwater_page_without_tide_zone_is_unchanged(self):
        data = b"<html><head></head><body>no tide zone</body></html>"
        self.assertIs(RE_.tide_heading_apply(data, "falls-lake"), data)

    def test_server_hooks_the_heading_only_on_the_gated_preview_route(self):
        # Ed t762u: Release 2 adds the one fenced public site; no third site, preview gate unchanged.
        src = (ROOT / "server.py").read_text()
        _assert_two_sites_preview_gated_and_public_fenced(self, src, "tide_heading_apply")


class TideNextHeadingPreviewAuthT744u(unittest.TestCase):
    """Preview cookie required; public homes stay on the production heading."""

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

    def test_preview_without_cookie_is_404(self):
        st, _ = self._get("/preview/helm-phase1?region=crystal-coast")
        self.assertEqual(st, 404)

    def test_preview_with_cookie_uses_the_typed_heading(self):
        ck = "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))
        st, body = self._get("/preview/helm-phase1?region=crystal-coast", ck)
        self.assertEqual(st, 200)
        z = _tide_zone(body.decode("utf-8", "replace"))
        if z and "tnum" in z:
            self.assertTrue(
                any(h in z for h in ("NEXT HIGH TIDE", "NEXT LOW TIDE", "NEXT TIDE")),
                z[:400],
            )
            self.assertNotIn('<p class="kicker">Tide</p>', z)
        else:
            # predictions off: heading stays Tide
            if z:
                self.assertIn('<p class="kicker">Tide</p>', z)

    def test_public_home_stays_on_the_production_heading(self):
        # Ed t762u (Release 2): public salt homes, bare "/" included, use the typed heading when
        # predictions exist (same rule as the gated preview); with predictions off the heading stays Tide.
        for path in ("/?region=crystal-coast", "/"):
            st, body = self._get(path)
            self.assertEqual(st, 200, path)
            self.assertNotIn(b"refine-tide-heading", body, path)
            z = _tide_zone(body.decode("utf-8", "replace"))
            if z and "tnum" in z:
                self.assertTrue(any(h in z for h in ("NEXT HIGH TIDE", "NEXT LOW TIDE", "NEXT TIDE")), (path, z[:400]))
                self.assertNotIn('<p class="kicker">Tide</p>', z, path)
            else:
                self.assertNotIn(b"NEXT HIGH TIDE", body, path)
                self.assertNotIn(b"NEXT LOW TIDE", body, path)
                if z:
                    self.assertIn('<p class="kicker">Tide</p>', z, path)

    def test_public_home_keeps_tide_off_on_hilo_only_regions(self):
        # Ed t762u (Release 2): hi/lo-only regions get the predictions-only legend and time-axis
        # markers when events exist; otherwise the production unavailable wording is kept. No curve, fill or line.
        for rid in ("emerald-isle", "topsail"):
            st, body = self._get("/?region=%s" % rid)
            self.assertEqual(st, 200, rid)
            html = body.decode("utf-8", "replace")
            z = _tide_zone(html)
            self.assertNotIn('class="tfill"', html, rid)
            self.assertNotIn('class="tline"', html, rid)
            if z and "tnum" in z:
                self.assertIn("High and low predictions only.", html, rid)
                self.assertNotIn("Tide predictions are unavailable right now.", html, rid)
            else:
                self.assertNotIn("High and low predictions only.", html, rid)
                self.assertNotIn("rb-ev-tick", html, rid)

    def test_preview_hilo_only_regions_get_the_new_legend_when_events_exist(self):
        ck = "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))
        for rid in ("emerald-isle", "topsail"):
            st, body = self._get("/preview/helm-phase1?region=%s" % rid, ck)
            self.assertEqual(st, 200, rid)
            html = body.decode("utf-8", "replace")
            z = _tide_zone(html)
            if z and "tnum" in z:
                self.assertIn("High and low predictions only.", html, rid)
                self.assertNotIn("Tide predictions are unavailable right now.", html, rid)
                self.assertIn("rb-ev-tick", html, rid)
                self.assertNotIn("class=\"tfill\"", html, rid)
                self.assertNotIn("class=\"tline\"", html, rid)
            else:
                self.assertIn("Tide predictions are unavailable right now.", html, rid)
                self.assertNotIn("High and low predictions only.", html, rid)

    def test_preview_curved_region_does_not_get_the_hilo_only_legend(self):
        ck = "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))
        st, body = self._get("/preview/helm-phase1?region=crystal-coast", ck)
        self.assertEqual(st, 200)
        self.assertNotIn(b"High and low predictions only.", body)



class TideRibbonHiloT748u(unittest.TestCase):
    """Preview-only Tide & Light wording and time-axis markers when the curve is missing."""

    def setUp(self):
        freeze_modules(self, NOW, "signature_helm", "sprint_home", "homepage_boot", "conditions", "alert_status")
        self._now = mock.patch.object(sprint_home, "_now_ms", lambda: MS(NOW))
        self._now.start()
        self._alerts = mock.patch.object(sprint_home, "_raw_alert_records", lambda a: {})
        self._alerts.start()

    def tearDown(self):
        self._now.stop()
        self._alerts.stop()

    def _page(self, events, curve=None, status="ok"):
        payload = _payload(events, status=status)
        if curve is not None:
            payload["tides"]["curve"] = list(curve)
        html = signature_helm.build(
            "emerald-isle", now=NOW, salt_payload=payload, fetch=False,
        )
        return H.apply_home(html.encode(), "emerald-isle", None, public=False), payload

    def test_hilo_without_curve_replaces_tide_off_exactly(self):
        before, payload = self._page(_events("L"), curve=[])
        self.assertIn("Tide predictions are unavailable right now.", before.decode())
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
        self.assertIn(">High and low predictions only.</span>", after)
        self.assertEqual(after.count("High and low predictions only."), 1)
        self.assertNotIn("Tide predictions are unavailable right now.", after)
        self.assertIn("Sun times computed locally for Beaufort Inlet", after)

    def test_no_events_keeps_tide_off(self):
        before, payload = self._page([], curve=[], status="unavailable")
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW))
        self.assertEqual(after, before)
        self.assertIn(b"Tide predictions are unavailable right now.", after)
        self.assertNotIn(b"High and low predictions only.", after)

    def test_curve_present_is_unchanged(self):
        before, payload = self._page(_events("H"))  # default 240-point curve
        self.assertNotIn("Tide predictions are unavailable right now.", before.decode())
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW))
        self.assertEqual(after, before)
        self.assertNotIn(b"High and low predictions only.", after)

    def test_markers_sit_on_the_time_axis_without_a_curve(self):
        evs = _events("L")
        before, payload = self._page(evs, curve=[])
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
        # +3 h is 7 h into a 24 h window -> x = 7/24*330 = 96.25; tick lives
        # outside the rounded SVG so it is not clipped by the 6 px radius.
        self.assertIn('data-x="96.2"', after)
        self.assertIn('class="rb-ev-tick"', after)
        svg = _re.search(r"<svg\b.*?</svg>", after, _re.S).group(0)
        self.assertNotIn("rb-ev-tick", svg)
        self.assertIn("<b>L</b>2:00 PM · 0.2 ft", after)
        self.assertIn("<b>H</b>8:00 PM · 3.4 ft", after)
        ribbon = _re.search(r'<figure class="ribbon".*?</figure>', after, _re.S).group(0)
        self.assertNotIn("tfill", ribbon)
        self.assertNotIn("tline", ribbon)
        self.assertNotIn("class=\"odot\"", ribbon)
        # no path connecting the events
        self.assertIsNone(_re.search(r'<path[^>]*class="t', ribbon))

    # ---- label collisions (Ed t748u follow-up): rows, not curves ----------
    AXIS_PX = 270.0          # narrowest supported phone (320 px viewport)
    CHAR_PX = 4.3            # rendered label text is about 3.8 px per character
    INSET_PX = 4.0           # labels are clamped this far inside each end

    def _label_boxes(self, html):
        """(row, left_px, right_px, text) for each label, on the narrow-phone axis."""
        out = []
        hilo = _re.search(r'<div class="rb-hilo".*?(?=<div class="rb-ticks")', html, _re.S).group(0)
        for m in _re.finditer(r'<span class="(rb-ev[^"]*)" style="([^"]*)">(.*?)</span>', hilo, _re.S):
            cls, style, inner = m.groups()
            text = _re.sub(r"<[^>]+>", "", inner)
            sub = _re.sub(r"^[HL]", "", text)
            w = len(sub) * self.CHAR_PX
            rm = _re.search(r"rb-r(\d)", cls)
            row = int(rm.group(1)) if rm else 0
            if "rb-ev-edge-l" in cls:
                lo = float(_re.search(r"left:([\d.]+)%", style).group(1)) / 100.0 * self.AXIS_PX
                hi = lo + w
            elif "rb-ev-edge-r" in cls:
                inset = float(_re.search(r"right:([\d.]+)%", style).group(1)) / 100.0 * self.AXIS_PX
                hi, lo = self.AXIS_PX - inset, self.AXIS_PX - inset - w
            else:
                c = float(_re.search(r"left:([\d.]+)%", style).group(1)) / 100.0 * self.AXIS_PX
                lo, hi = c - w / 2, c + w / 2
            out.append((row, lo, hi, text))
        return out

    def _assert_no_label_overlap(self, html):
        boxes = self._label_boxes(html)
        self.assertTrue(boxes)
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                if a[0] == b[0]:
                    self.assertTrue(a[2] <= b[1] or b[2] <= a[1], "overlap: %r vs %r" % (a, b))
        for row, lo, hi, text in boxes:
            self.assertGreaterEqual(lo, self.INSET_PX - 0.01, text)
            self.assertLessEqual(hi, self.AXIS_PX - self.INSET_PX + 0.01, text)

    def _events_at(self, hours):
        return [{"t": MS(NOW + timedelta(hours=h)), "v": 1.0 + i * 0.5, "type": "H" if i % 2 == 0 else "L"}
                for i, h in enumerate(hours)]

    def test_topsail_like_spacing_has_no_overlapping_labels(self):
        # Real Topsail pattern on Dec 5: events roughly 6 h apart across the window.
        for hours in ([-6.4, -0.0, 5.8, 11.6], [0.5, 6.7, 12.9, 19.1], [-3.9, 2.3, 8.5, 14.7, 19.9]):
            before, payload = self._page(self._events_at(hours), curve=[])
            payload["tides"]["events"] = self._events_at(hours)
            after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
            self._assert_no_label_overlap(after)

    def test_closely_spaced_events_drop_to_separate_rows(self):
        hours = [0.5, 1.2, 1.9, 2.6]   # worst case, far tighter than real tide events
        before, payload = self._page(self._events_at(hours), curve=[])
        payload["tides"]["events"] = self._events_at(hours)
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
        self._assert_no_label_overlap(after)
        self.assertGreater(len({b[0] for b in self._label_boxes(after)}), 1)
        # every event keeps its own tick at its true time: x = (h + 4) / 24 * 330
        xs = [float(v) for v in _re.findall(r'<i class="rb-ev-tick[^"]*" data-x="([\d.]+)"', after)]
        self.assertEqual(len(xs), len(hours))
        for h, x in zip(hours, xs):
            self.assertAlmostEqual(x, (h + 4) / 24.0 * 330.0, delta=0.1)

    def test_row_layout_would_fail_on_the_old_single_row_rule(self):
        # Guard: two events 1.2 h apart must not share a row at the same position.
        hours = [3.0, 4.2]
        before, payload = self._page(self._events_at(hours), curve=[])
        payload["tides"]["events"] = self._events_at(hours)
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
        rows = [b[0] for b in self._label_boxes(after)]
        self.assertEqual(sorted(rows), [0, 1])

    def test_rows_add_no_curve_or_height_scaling(self):
        hours = [0.5, 1.2, 1.9, 2.6]
        before, payload = self._page(self._events_at(hours), curve=[])
        payload["tides"]["events"] = self._events_at(hours)
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
        ribbon = _re.search(r'<figure class="ribbon".*?</figure>', after, _re.S).group(0)
        svg = _re.search(r"<svg\b.*?</svg>", ribbon, _re.S).group(0)
        self.assertNotIn("rb-ev-tick", svg)
        self.assertEqual(len(_re.findall(r'<i class="rb-ev-tick', ribbon)), 4)
        self.assertNotIn("<path", ribbon)
        self.assertNotIn("tfill", ribbon)
        self.assertIn("High and low predictions only.", after)


    def test_window_edge_label_is_not_clipped(self):
        """Events at the exact window ends keep their true time and a fully inside label.

        A tick drawn inside the rounded SVG at x=0 / x=330 is clipped by the
        6 px corner radius; this test fails if the mark is put back there, or
        if the label is centered on the edge (half of it would hang outside).
        """
        hours = [-4.0, 20.0]
        before, payload = self._page(self._events_at(hours), curve=[])
        payload["tides"]["events"] = self._events_at(hours)
        after = RE_.tide_ribbon_hilo_rewrite(before, payload["tides"], MS(NOW)).decode()
        ribbon = _re.search(r'<figure class="ribbon".*?</figure>', after, _re.S).group(0)
        svg = _re.search(r"<svg\b.*?</svg>", ribbon, _re.S).group(0)
        self.assertNotIn("rb-ev-tick", svg)
        ticks = _re.findall(
            r'<i class="(rb-ev-tick[^"]*)" data-x="([^"]+)" style="([^"]*)"', after,
        )
        self.assertEqual(len(ticks), 2, after[after.find("rb-hilo"):after.find("rb-ticks")+20])
        self.assertAlmostEqual(float(ticks[0][1]), 0.0, delta=0.1)
        self.assertAlmostEqual(float(ticks[1][1]), 330.0, delta=0.1)
        self.assertIn("rb-ev-tick-l", ticks[0][0])
        self.assertIn("rb-ev-tick-r", ticks[1][0])
        boxes = self._label_boxes(after)
        self.assertEqual(len(boxes), 2)
        self._assert_no_label_overlap(after)
        self.assertIn("rb-ev-edge-l", after)
        self.assertIn("rb-ev-edge-r", after)
        # labels are inset, not flush at 0 / 100 %
        self.assertNotRegex(after, r'class="rb-ev rb-ev-edge-l" style="left:0(?:px|%)?"')
        self.assertNotRegex(after, r'class="rb-ev rb-ev-edge-r"[^>]*style="right:0(?:px|%)?"')


    def test_server_hooks_the_ribbon_fix_only_on_the_gated_preview_route(self):
        # Ed t762u: Release 2 adds the one fenced public site; no third site, preview gate unchanged.
        src = (ROOT / "server.py").read_text()
        _assert_two_sites_preview_gated_and_public_fenced(self, src, "tide_ribbon_hilo_apply")


if __name__ == "__main__":
    unittest.main()
