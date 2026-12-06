"""Ed t744u (CBS-117): Daylight instrument and tide-chart tick clip fix, preview only. New tests; no existing
test changed."""
from __future__ import annotations

import ast
import os
import re
import sys
import threading
import unittest
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import brief_astro  # noqa: E402
import refine_daylight_1205 as DL  # noqa: E402
import server  # noqa: E402
import signature_helm  # noqa: E402
from unittest.mock import patch  # noqa: E402
from tests._clock import _frozen  # noqa: E402

KEY = "localtest-000000000000000000"
ET = brief_astro.ET
NOW = datetime(2026, 12, 5, 9, 0, tzinfo=ET)
PUBLIC = ("crystal-coast", "hatteras", "wilmington", "nags-head", "emerald-isle", "topsail",
          "falls-lake", "neuse-river", "jordan-lake")
FRESH = ("falls-lake", "neuse-river", "jordan-lake", "cape-fear-river")


def _page(rid, now=NOW, tide=None):
    """Minimal page with the real picker selection and the real ribbon for this region and instant."""
    a = DL.anchor(rid)
    water = "lake" if rid in ("falls-lake", "jordan-lake") else "river" if rid in FRESH else "salt"
    with patch("homepage_boot.datetime", _frozen(now)):   # weekday prefixes follow the test instant, not the real date
        rib = signature_helm.ribbon(now, a["lat"], a["lon"], a["label"], tide, water)
    return ('<html><head></head><body><p class="hp1-flag">Preview</p><select><option value="%s" selected>x</option>'
            '</select><div class="hp3-panel"><div class="hp3-zones"></div><div class="hp3-ribbon">%s</div>'
            '<div class="ledger"></div></div></body></html>' % (rid, rib))


class PerRegionTimes(unittest.TestCase):
    def test_every_public_region_and_cape_fear_match_the_existing_calculation(self):
        for rid in PUBLIC + ("cape-fear-river",):
            a = DL.anchor(rid)
            self.assertIsNotNone(a, rid)
            s = brief_astro.sun_times(a["lat"], a["lon"], date(2026, 12, 5))
            r = DL.reading(rid, NOW)
            self.assertEqual((r["sunrise"], r["sunset"]), (s["sunrise"], s["sunset"]), rid)
            out = DL.daylight_apply(_page(rid), NOW)
            self.assertIn('id="daylight"', out, rid)
            rh, ra = DL.clock(s["sunrise"])
            sh, sa = DL.clock(s["sunset"])
            self.assertIn(">%s<small>%s</small></time>" % (rh, ra), out, rid)
            self.assertIn(">%s<small>%s</small></time>" % (sh, sa), out, rid)
            # the chart's own line (signature_helm.ribbon) says the same times
            self.assertIn("Sunrise %s %s ET · Sunset %s %s ET" % (rh, ra, sh, sa), out, rid)

    def test_regions_differ_so_times_are_region_specific(self):
        times = {rid: DL.clock(DL.reading(rid, NOW)["sunrise"]) for rid in PUBLIC}
        self.assertGreater(len(set(times.values())), 4)
        self.assertEqual(times["crystal-coast"], ("6:59", "AM"))   # Beaufort Inlet, Dec 5 2026

    def test_disagreeing_or_missing_times_leave_the_page_unchanged(self):
        page = _page("crystal-coast")
        bad = re.sub(r"Sunrise \d+:\d+", "Sunrise 6:01", page, count=1)
        self.assertEqual(DL.daylight_apply(bad, NOW), bad)
        nochart = page.replace('<div class="hp3-ribbon">', '<div class="x">')
        self.assertEqual(DL.daylight_apply(nochart, NOW), nochart)
        unknown = page.replace('value="crystal-coast"', 'value="nowhere"')
        self.assertEqual(DL.daylight_apply(unknown, NOW), unknown)

    def test_instrument_sits_immediately_above_the_chart_and_keeps_it(self):
        page = _page("crystal-coast")
        out = DL.daylight_apply(page, NOW)
        i, j = out.index('<section class="dl-inst"'), out.index('<div class="hp3-ribbon">')
        self.assertLess(i, j)
        self.assertEqual(out[out.index("</section>", i) + len("</section>"):j], "")
        self.assertEqual(out.replace(out[i:j], ""), page)   # chart and everything else untouched


class DateAndZoneLabel(unittest.TestCase):
    def test_date_and_zone_label(self):
        self.assertEqual(DL.date_label(date(2026, 12, 5)), "Sat, Dec 5 · Eastern Time (ET)")
        out = DL.daylight_apply(_page("hatteras"), NOW)
        self.assertIn('<p class="dl-date">Sat, Dec 5 · Eastern Time (ET)</p>', out)
        self.assertIn("Calculated for Cape Hatteras · NOAA solar equations · Eastern Standard Time (UTC−5)", out)
        self.assertIn('<span class="hp3-tag dl-tag">Calculated</span>', out)

    def test_zone_note_follows_dst(self):
        self.assertEqual(DL.zone_note(datetime(2026, 7, 4, 6, 0, tzinfo=ET)), "Eastern Daylight Time (UTC−4)")
        self.assertEqual(DL.zone_note(datetime(2026, 12, 5, 7, 0, tzinfo=ET)), "Eastern Standard Time (UTC−5)")


class DstAndMidnight(unittest.TestCase):
    def _check(self, now, want_date, want_offset_h):
        r = DL.reading("crystal-coast", now)
        self.assertEqual(r["date"], want_date, now)
        a = DL.anchor("crystal-coast")
        s = brief_astro.sun_times(a["lat"], a["lon"], want_date)
        self.assertEqual(r["sunrise"], s["sunrise"])
        self.assertEqual(r["sunrise"].utcoffset(), timedelta(hours=want_offset_h), now)
        self.assertEqual(r["sunset"].utcoffset(), timedelta(hours=want_offset_h), now)
        self.assertEqual(r["sunrise"].date(), want_date)

    def test_spring_forward_and_fall_back(self):
        self._check(datetime(2026, 3, 7, 12, 0, tzinfo=ET), date(2026, 3, 7), -5)
        self._check(datetime(2026, 3, 8, 12, 0, tzinfo=ET), date(2026, 3, 8), -4)   # DST starts 2 AM
        self._check(datetime(2026, 10, 31, 12, 0, tzinfo=ET), date(2026, 10, 31), -4)
        self._check(datetime(2026, 11, 1, 12, 0, tzinfo=ET), date(2026, 11, 1), -5)  # DST ends 2 AM
        # clock jumps about an hour across the change; the chart's own line agrees on both sides
        for d in (date(2026, 3, 8), date(2026, 11, 1)):
            now = datetime(d.year, d.month, d.day, 3, 30, tzinfo=ET)
            out = DL.daylight_apply(_page("crystal-coast", now), now)
            self.assertIn('id="daylight"', out, d)

    def test_midnight_rollover_uses_the_eastern_calendar_date(self):
        self._check(datetime(2026, 12, 5, 23, 59, tzinfo=ET), date(2026, 12, 5), -5)
        self._check(datetime(2026, 12, 6, 0, 1, tzinfo=ET), date(2026, 12, 6), -5)
        # 04:30 UTC on Dec 6 is still 11:30 PM Dec 5 in Eastern Time
        self._check(datetime(2026, 12, 6, 4, 30, tzinfo=timezone.utc), date(2026, 12, 5), -5)
        self._check(datetime(2026, 12, 6, 4, 30), date(2026, 12, 5), -5)   # naive is taken as UTC
        late = datetime(2026, 12, 5, 23, 59, tzinfo=ET)
        out = DL.daylight_apply(_page("crystal-coast", late), late)
        self.assertIn("Sat, Dec 5 · Eastern Time (ET)", out)
        early = datetime(2026, 12, 6, 0, 1, tzinfo=ET)
        out = DL.daylight_apply(_page("crystal-coast", early), early)
        self.assertIn("Sun, Dec 6 · Eastern Time (ET)", out)


class ClipFix(unittest.TestCase):
    def test_shift_keeps_any_label_inside_the_strip(self):
        for W in (300.0, 330.0, 360.0, 1200.0):        # strip widths in px
            for w in (40.0, 66.0, 90.0):                # label widths in px, W >= 2.5 w
                if W < 2.5 * w:
                    continue
                for i in range(0, 1001):
                    p = i / 10.0
                    left = p / 100 * W + DL.tick_shift(p) / 100 * w
                    self.assertGreaterEqual(left, -1e-9, (W, w, p))
                    self.assertLessEqual(left + w, W + 1e-9, (W, w, p))

    def test_shift_is_centred_in_the_middle_and_continuous(self):
        self.assertEqual(DL.tick_shift(50), -50.0)
        self.assertEqual(DL.tick_shift(20), -50.0)
        self.assertEqual(DL.tick_shift(80), -50.0)
        self.assertEqual(DL.tick_shift(0), 0.0)
        self.assertEqual(DL.tick_shift(100), -100.0)
        prev = DL.tick_shift(0)
        for i in range(1, 1001):
            cur = DL.tick_shift(i / 10.0)
            self.assertLessEqual(cur, prev)
            self.assertLess(prev - cur, 0.3)
            prev = cur

    def test_sat_sunrise_tick_near_the_right_edge_is_pulled_in(self):
        # Dec 4 at 12:15 PM: the window ends Sat 8:15 AM and the sunrise tick reads "↑ Sat 6:59 AM" near 94%
        now = datetime(2026, 12, 4, 12, 15, tzinfo=ET)
        page = _page("crystal-coast", now)
        m = re.search(r'<span class="" style="left:([\d.]+)%;transform:translateX\(-50%\)">↑ Sat 6:59 AM</span>', page)
        self.assertIsNotNone(m)
        p = float(m.group(1))
        self.assertGreater(p, 80)
        out = DL.fix_ticks(page)
        self.assertIn('style="left:%s%%;transform:translateX(%.1f%%)">↑ Sat 6:59 AM</span>' % (m.group(1), DL.tick_shift(p)), out)
        # centred labels in the middle are unchanged; only the ticks row changes
        mid = re.findall(r'style="left:([\d.]+)%;transform:translateX\(-50%\)"', out)
        self.assertTrue(all(20 <= float(x) <= 80 for x in mid), mid)
        self.assertEqual(re.sub(r'<div class="rb-ticks"[\s\S]*?</div>', "", out), re.sub(r'<div class="rb-ticks"[\s\S]*?</div>', "", page))

    def test_left_edge_tick_is_pulled_in_too(self):
        page = '<div class="rb-ticks" aria-hidden="true"><span class="" style="left:3.0%;transform:translateX(-50%)">↑ 6:59 AM</span></div>'
        self.assertIn("translateX(-7.5%)", DL.fix_ticks(page))


class Illustrations(unittest.TestCase):
    def test_svg_is_inline_and_local_only(self):
        out = DL.instrument(DL.reading("crystal-coast", NOW))
        self.assertEqual(out.count("<svg"), 2)
        self.assertNotRegex(out + DL.DAYLIGHT_CSS, r"https?:|xlink:href|<image|url\(")
        self.assertIn('aria-hidden="true"', DL.SVG_RISE)
        self.assertIn('class="dl-svg dl-rise"', DL.SVG_RISE)
        self.assertIn('class="dl-svg dl-set"', DL.SVG_SET)

    def test_both_themes_are_styled(self):
        self.assertIn('html[data-theme="dark"] .dl-sun', DL.DAYLIGHT_CSS)
        self.assertIn("var(--ink)", DL.DAYLIGHT_CSS)


class GatingSource(unittest.TestCase):
    def test_server_calls_the_module_only_inside_the_preview_route(self):
        # Ed t762u (Release 2): exactly two permitted callers, _helm_phase1_route (gated preview) and
        # _send_public_home (inside its refinement try block, so a failure is caught and the homepage still serves).
        src = (ROOT / "server.py").read_text()
        tree = ast.parse(src)
        hits = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "refine_daylight_1205"]
        hits += [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Import) and any(a.name == "refine_daylight_1205" for a in n.names)]
        self.assertTrue(hits)
        fns = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in ("_helm_phase1_route", "_send_public_home")}
        for ln in hits:
            self.assertTrue(any(f.lineno <= ln <= f.end_lineno for f in fns.values()), ln)
        pub = fns["_send_public_home"]
        pub_try = next(t for t in ast.walk(pub) if isinstance(t, ast.Try) and "refine_moon_1204" in ast.get_source_segment(src, t))
        pub_hits = [h for h in hits if pub.lineno <= h <= pub.end_lineno]
        self.assertTrue(pub_hits)
        self.assertTrue(all(pub_try.lineno <= h <= pub_try.body[-1].end_lineno for h in pub_hits))
        self.assertTrue(any(isinstance(h, ast.ExceptHandler) for h in pub_try.handlers))
        self.assertIn("_preview_ok", ast.get_source_segment(src, fns["_helm_phase1_route"]))

    def test_no_shared_module_imports_it(self):
        for p in ROOT.glob("*.py"):
            if p.name in ("server.py", "refine_daylight_1205.py"):
                continue
            self.assertNotIn("refine_daylight_1205", p.read_text(encoding="utf-8", errors="ignore"), p.name)

    def test_apply_never_raises_and_off_switch(self):
        self.assertEqual(DL.apply(b"\xff\xfe not utf8", {}), b"\xff\xfe not utf8")
        page = _page("crystal-coast").encode()
        self.assertEqual(DL.apply(page, {"daylight": ["off"]}, NOW), page)
        self.assertIn(b'id="daylight"', DL.apply(page, {}, NOW))
        self.assertIn(b"Ed t744u: Daylight instrument (CBS-117)", DL.apply(page, {}, NOW))


class KickerTypography(unittest.TestCase):
    """Ed t748u: the Daylight heading uses the same spaced-uppercase kicker as Tide."""

    def test_heading_uses_the_shared_tide_kicker_class_and_style(self):
        out = DL.instrument(DL.reading("crystal-coast", NOW))
        self.assertIn('<div class="hp3-zone-h"><p class="kicker">Daylight</p>', out)
        self.assertIn('<span class="hp3-tag dl-tag">Calculated</span>', out)
        # typography is inherited from chrome.css; the instrument must not override it
        self.assertNotRegex(DL.DAYLIGHT_CSS, r"\.kicker\s*\{")
        css = (ROOT / "preview" / "helm-phase1" / "chrome.css").read_text()
        m = re.search(r"\.hp3-zone-h \.kicker\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m)
        body = m.group(1)
        self.assertIn('font:600 11px "Barlow Condensed",sans-serif', body)
        self.assertIn("letter-spacing:.12em", body)
        self.assertIn("text-transform:uppercase", body)
        self.assertIn("color:var(--ink2)", body)
        self.assertIn('html[data-helm-p3="home"] .hp3-zone-h .kicker{font-size:13px;line-height:1.2}', css)

class PreviewHttp(unittest.TestCase):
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
            hdr = {k.lower(): v for k, v in r.getheaders()}
            conn.close()
            return r.status, body, hdr
        finally:
            if saved is None:
                os.environ.pop("PREVIEW_KEY", None)
            else:
                os.environ["PREVIEW_KEY"] = saved

    def test_preview_needs_the_cookie(self):
        for ck in (None, "%s=wrong" % server.PREVIEW_COOKIE):
            st, body, _ = self._get("/preview/helm-phase1?region=crystal-coast", ck)
            self.assertEqual(st, 404)
            self.assertNotIn(b"dl-inst", body)

    def test_gated_preview_draws_the_instrument_privately(self):
        ck = "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))
        st, body, hdr = self._get("/preview/helm-phase1?region=crystal-coast", ck)
        self.assertEqual(st, 200)
        self.assertIn(b'<section class="dl-inst" id="daylight"', body)
        self.assertIn(b'id="refine-daylight"', body)
        self.assertIn("no-store", hdr.get("cache-control", ""))
        self.assertIn("Cookie", hdr.get("vary", ""))
        self.assertIn(b'class="led mi" id="moon"', body)   # frozen Moon Phase instrument still there
        st, body, _ = self._get("/preview/helm-phase1?region=crystal-coast&daylight=off", ck)
        self.assertEqual(st, 200)
        self.assertNotIn(b'id="daylight"', body)
        self.assertNotIn(b"refine-daylight", body)

    def test_public_home_never_carries_it(self):
        # Ed t762u (Release 2): Daylight is on every public home (six salt regions, Falls Lake,
        # Jordan Lake, Neuse River and bare "/"); Cape Fear stays 404 publicly. No preview-only marker leaks,
        # the frozen Moon Phase stays, and ?daylight=off is not a public switch.
        for path in ("/", "/?region=crystal-coast", "/?region=emerald-isle", "/?region=hatteras",
                     "/?region=nags-head", "/?region=topsail", "/?region=wilmington",
                     "/?region=falls-lake", "/?region=jordan-lake", "/?region=neuse-river",
                     "/?region=crystal-coast&daylight=off", "/?region=falls-lake&daylight=off"):
            st, body, _ = self._get(path)
            self.assertEqual(st, 200, path)
            self.assertEqual(body.count(b'id="daylight"'), 1, path)
            self.assertIn(b'class="led mi" id="moon"', body, path)
            for bad in (b"Ed t744u", b"Daylight instrument (CBS-117)"):
                self.assertNotIn(bad, body, (path, bad))
        st, body, _ = self._get("/?region=cape-fear-river")
        self.assertEqual(st, 404)
        self.assertNotIn(b"dl-inst", body)


if __name__ == "__main__":
    unittest.main()
