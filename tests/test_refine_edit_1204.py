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
        src = (ROOT / "server.py").read_text()
        self.assertEqual(src.count("tide_heading_apply("), 1)
        i = src.index("tide_heading_apply(")
        route = src.rfind("def _helm_phase1_route", 0, i)
        self.assertGreater(route, src.rfind("\n    def ", 0, i) - 1)
        self.assertIn("if not self._preview_ok():", src[route:i])
        pub = src[src.index("def _send_public_home"):src.index("def _brief_consistency_route")]
        self.assertNotIn("tide_heading_apply", pub)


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
        st, body = self._get("/?region=crystal-coast")
        self.assertEqual(st, 200)
        self.assertNotIn(b"NEXT HIGH TIDE", body)
        self.assertNotIn(b"NEXT LOW TIDE", body)
        self.assertNotIn(b"refine-tide-heading", body)
        z = _tide_zone(body.decode("utf-8", "replace"))
        if z:
            self.assertIn('<p class="kicker">Tide</p>', z)


if __name__ == "__main__":
    unittest.main()
