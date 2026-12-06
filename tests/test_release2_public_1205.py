"""Release 2 (Ed t762u, new file authorized; Dec 6, 2026): bare "/" region resolution for the tide instruments, per-refinement fault isolation,
and freshwater / Cape Fear exclusion from the tide-specific instruments."""
from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PREVIEW_KEY", "localtest-000000000000000000")

import refine_daylight_1205  # noqa: E402
import refine_edit_1204 as RE_  # noqa: E402
import server  # noqa: E402
import signature_helm  # noqa: E402

KEY = "localtest-000000000000000000"


def _page(rid, tide=True):
    zone = '<div class="hp3-zone hp3-tide"><p class="kicker">Tide</p><span class="tnum">1</span></div>' if tide else ""
    return ('<html><head></head><body><select><option value="%s" selected>X</option></select>%s</body></html>'
            % (rid, zone)).encode()


class EffectiveRegion(unittest.TestCase):
    def test_explicit_id_wins_and_the_page_names_the_region_when_none_is_given(self):
        self.assertEqual(RE_._effective_rid(_page("hatteras"), "crystal-coast"), "crystal-coast")
        self.assertEqual(RE_._effective_rid(_page("hatteras"), ""), "hatteras")
        self.assertEqual(RE_._effective_rid(b"<html>no selector</html>", ""), "")

    def test_heading_looks_up_the_displayed_region_for_bare_pages(self):
        seen = []
        ev = {"hilo": [{"type": "H", "t": 1}]}

        def fake_salt(rid):
            seen.append(rid)
            return {"tides": ev}

        with mock.patch.object(signature_helm, "_salt", fake_salt), \
             mock.patch.object(RE_, "tide_next_event", lambda tides, now_ms=None: {"type": "H"}), \
             mock.patch.object(RE_, "tide_heading_rewrite", lambda data, typ: b"REWRITTEN:" + typ.encode()):
            bare = RE_.tide_heading_apply(_page("crystal-coast"), "")
            explicit = RE_.tide_heading_apply(_page("crystal-coast"), "crystal-coast")
        self.assertEqual(seen, ["crystal-coast", "crystal-coast"])
        self.assertEqual(bare, explicit)
        self.assertEqual(bare, b"REWRITTEN:H")

    def test_freshwater_pages_are_untouched_and_never_look_up_tides(self):
        for rid in ("falls-lake", "jordan-lake", "neuse-river", "cape-fear-river"):
            page = _page(rid, tide=False)
            with mock.patch.object(signature_helm, "_salt", side_effect=AssertionError("salt lookup")):
                self.assertIs(RE_.tide_heading_apply(page, ""), page, rid)
                self.assertIs(RE_.tide_ribbon_hilo_apply(page, ""), page, rid)
                self.assertIs(RE_.tide_heading_apply(page, rid), page, rid)
                self.assertIs(RE_.tide_ribbon_hilo_apply(page, rid), page, rid)


class RefineStep(unittest.TestCase):
    def test_failure_is_logged_and_returns_the_page_unchanged(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            out = server._refine_step("daylight", lambda d: (_ for _ in ()).throw(RuntimeError("boom")), b"page")
        self.assertEqual(out, b"page")
        self.assertIn("daylight failed, skipped: boom", err.getvalue())

    def test_empty_or_wrong_type_result_keeps_the_page(self):
        self.assertEqual(server._refine_step("x", lambda d: b"", b"page"), b"page")
        self.assertEqual(server._refine_step("x", lambda d: None, b"page"), b"page")
        self.assertEqual(server._refine_step("x", lambda d: d + b"!", b"page"), b"page!")


class PublicFaultIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path):
        saved = os.environ.get("PREVIEW_KEY")
        os.environ["PREVIEW_KEY"] = KEY
        try:
            conn = HTTPConnection("127.0.0.1", self.port, timeout=90)
            conn.request("GET", path)
            r = conn.getresponse()
            body = r.read()
            conn.close()
            return r.status, body.decode("utf-8", "replace")
        finally:
            if saved is None:
                os.environ.pop("PREVIEW_KEY", None)
            else:
                os.environ["PREVIEW_KEY"] = saved

    def test_each_new_refinement_failing_alone_keeps_the_others_and_the_alerts(self):
        styles = lambda t: set(re.findall(r'<style id="([^"]+)"', t))  # noqa: E731
        alerts = lambda t: re.findall(r"Advisory|Warning|Watch|Alert", t)  # noqa: E731
        boom = mock.Mock(side_effect=RuntimeError("boom-secret"))
        for path in ("/?region=crystal-coast", "/"):
            st, base = self._get(path)
            self.assertEqual(st, 200)
            for mod, attr, style in ((RE_, "tide_heading_apply", None), (RE_, "tide_ribbon_hilo_apply", None),
                                     (refine_daylight_1205, "apply", "refine-daylight")):
                err = io.StringIO()
                with mock.patch.object(mod, attr, boom), contextlib.redirect_stderr(err):
                    st, out = self._get(path)
                self.assertEqual(st, 200, (path, attr))
                self.assertEqual(styles(base) - styles(out), {style} if style else set(), (path, attr))
                self.assertEqual(alerts(out), alerts(base), (path, attr))
                self.assertIn("failed, skipped: boom-secret", err.getvalue(), (path, attr))
                for leak in ("boom-secret", "Traceback", "RuntimeError"):
                    self.assertNotIn(leak, out, (path, attr))

    def test_tide_specific_instruments_never_reach_freshwater_homes(self):
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            st, body = self._get("/?region=%s" % rid)
            self.assertEqual(st, 200, rid)
            for bad in ("NEXT HIGH TIDE", "NEXT LOW TIDE", "NEXT TIDE", "High and low predictions only.", "rb-ev-tick"):
                self.assertNotIn(bad, body, (rid, bad))
            self.assertEqual(body.count('id="daylight"'), 1, rid)

    def test_bare_home_and_crystal_coast_render_the_same_instruments(self):
        _, bare = self._get("/")
        _, cc = self._get("/?region=crystal-coast")
        for marker in ('class="hp3-zone hp3-tide"', 'id="daylight"', 'class="hp3-ribbon"', 'id="moon"'):
            self.assertIn(marker, bare, marker)
        heads = lambda t: re.findall(r'<p class="kicker">([^<]*)</p>', t)  # noqa: E731
        times = lambda t: re.findall(r"<time[^>]*>([^<]*)</time>", t)  # noqa: E731
        self.assertEqual(heads(bare), heads(cc))
        self.assertEqual(times(bare), times(cc))
        self.assertEqual(re.findall(r'<span class="rb-sun">[^<]*</span>', bare), re.findall(r'<span class="rb-sun">[^<]*</span>', cc))


if __name__ == "__main__":
    unittest.main()
