"""Tests for public Falls Lake, Jordan Lake and Neuse River freshwater views.

Run:  python -m unittest tests.test_freshwater
"""
from __future__ import annotations

import os
import sys
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import freshwater  # noqa: E402
from freshwater import REJECT_H, STALE_H, latest  # noqa: E402

NOW = datetime(2026, 11, 13, 19, 30, tzinfo=timezone.utc)  # 2:30 PM EST


def _pt(age_h, value):
    return (NOW - timedelta(hours=age_h), value)


def _reading(age_min, value):
    t = NOW - timedelta(minutes=age_min)
    return {"value": value, "time": t.isoformat(), "ageH": round(age_min / 60, 2), "stale": age_min / 60 > STALE_H}


class LatestRejection(unittest.TestCase):
    def test_fresh_point_is_returned(self):
        out = latest([_pt(0.5, 4.45)], NOW)
        self.assertIsNotNone(out)
        self.assertEqual(out["value"], 4.45)
        self.assertFalse(out["stale"])

    def test_stale_but_recent_is_flagged_not_dropped(self):
        # 5 h is past STALE_H (3) but under REJECT_H (24) — same rule Falls uses.
        out = latest([_pt(5, 4.45)], NOW)
        self.assertIsNotNone(out)
        self.assertEqual(out["value"], 4.45)
        self.assertTrue(out["stale"])

    def test_1991_discharge_is_rejected(self):
        old = datetime(1991, 9, 30, 16, tzinfo=timezone.utc)
        self.assertIsNone(latest([(old, 298.0)], NOW))

    def test_point_older_than_reject_window_is_dropped(self):
        self.assertIsNone(latest([_pt(REJECT_H + 1, 12.0)], NOW))

    def test_newest_old_point_does_not_hide_an_earlier_fresh_one(self):
        # Defensive: if a series somehow ends on an ancient value, skip it.
        series = [_pt(1, 4.4), (datetime(1991, 9, 30, tzinfo=timezone.utc), 298.0)]
        out = latest(series, NOW)
        self.assertEqual(out["value"], 4.4)


class ConfigShape(unittest.TestCase):
    def setUp(self):
        self.regs = freshwater.regions()

    def test_jordan_and_neuse_are_public_and_preview_ready(self):
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            r = self.regs[rid]
            self.assertTrue(r.get("previewReady"), rid)
            self.assertTrue(r.get("enabled"), rid)
            self.assertFalse(r.get("draft"), rid)
            self.assertEqual(r.get("waterType"), "freshwater")

    def test_freshwater_metadata_is_not_marked_coming_soon(self):
        # leftover public-launch cleanup: these keys must not linger now that
        # the three freshwater views are built and public.
        import json
        from pathlib import Path
        cfg = json.loads(Path(__file__).resolve().parents[1].joinpath("data/regions.json").read_text())
        self.assertNotIn("comingSoon", cfg["waterTypes"]["freshwater"])
        for key in ("freshwater-lake", "freshwater-river"):
            self.assertNotIn("status", cfg["instrumentSets"][key], key)
            self.assertNotEqual((cfg["instrumentSets"][key].get("status") or "").lower(), "planned, not built")

    def test_jordan_gauges_and_guide_curve(self):
        j = self.regs["jordan-lake"]
        self.assertEqual(j["instrumentSet"], "freshwater-lake")
        self.assertEqual(j["lake"]["usgs"], "02098197")
        self.assertEqual(j["lake"]["elevNgvd29"], "62614")
        self.assertEqual(j["lake"]["elevNavd88"], "62615")
        self.assertEqual(j["lake"]["guideCurveFt"], 216.0)
        self.assertNotIn("waterTemp", j["lake"])
        self.assertEqual(j["release"]["usgs"], "02098206")
        self.assertIn("release plus local runoff", j["release"]["label"])
        self.assertEqual(j["inflows"][0]["usgs"], "02096960")
        self.assertIn("inflow above the lake", j["inflows"][0]["label"])
        used = {j["lake"]["usgs"], j["release"]["usgs"], j["inflows"][0]["usgs"]}
        self.assertNotIn("02098198", used)

    def test_neuse_gauges_smithfield_stage_only_no_kinston(self):
        n = self.regs["neuse-river"]
        self.assertEqual(n["instrumentSet"], "freshwater-river")
        ids = [s["usgs"] for s in n["river"]]
        self.assertEqual(ids, ["02087183", "02087500", "02087570", "02089000"])
        self.assertNotIn("02089500", ids)
        smf = next(s for s in n["river"] if s["usgs"] == "02087570")
        self.assertIs(smf["flow"], False)
        self.assertIn("stage only", smf["flowNote"].lower())
        self.assertEqual(n["waterTemp"]["status"], "none")
        self.assertEqual(smf["floodStages"]["minor"], 15)


def _empty_nwps(lid):
    return {"lid": lid, "status": "ok", "name": lid, "floodStages": {}, "url": "https://water.noaa.gov/gauges/%s" % lid.lower()}


def _forecast_ok():
    return {"status": "ok", "updated": NOW.isoformat(), "periods": [
        {"name": "This Afternoon", "tempF": 68, "short": "Sunny", "windDir": "SW", "windMph": "5 mph"}
    ] * 4, "sourceUrl": "https://forecast.weather.gov/"}


class AssembleJordanNeuse(unittest.TestCase):
    # reset_caches() also clears the failure backoff, partial/complete markers and
    # in-flight bookkeeping that other freshwater tests (and their still-running
    # worker threads) can leave behind; clearing only _ASSEMBLED let that state leak
    # into test_falls_lake_still_assembles_with_guide_251_5 under load.
    def setUp(self):
        freshwater.reset_caches()

    def tearDown(self):
        freshwater.reset_caches()

    def _assemble(self, rid, iv7=None, ivq=None, names=None):
        iv7 = iv7 or {}
        ivq = ivq or {}
        names = names or {}

        def fake_iv(sites, params, period="P1D"):
            if period == "P7D":
                return iv7, names
            return ivq, names

        class Frozen(datetime):
            @classmethod
            def now(cls, tz=None):
                return NOW if tz else NOW.replace(tzinfo=None)
        with patch("freshwater.datetime", Frozen), \
                patch("freshwater.usgs_iv", side_effect=fake_iv), \
                patch("freshwater.usgs_daily_stats", return_value=None), \
                patch("freshwater.nwps", side_effect=_empty_nwps), \
                patch("freshwater.qpf_block", return_value={"status": "unavailable", "kind": "forecast"}), \
                patch("freshwater.alerts_point", return_value={"status": "ok", "items": []}), \
                patch("freshwater.usace_guide_check", return_value={"status": "ok", "matches": True, "values": [216.0, 251.5]}), \
                patch("conditions.forecast_block", return_value=_forecast_ok()):
            return freshwater.assemble(rid)

    def test_unknown_region_is_404(self):
        status, body = freshwater.assemble("no-such-lake")
        self.assertEqual(status, 404)
        self.assertFalse(body["ok"])

    def test_not_preview_ready_is_404(self):
        fake = {"draft-lake": {"id": "draft-lake", "previewReady": False,
                               "instrumentSet": "freshwater-lake", "lake": {"usgs": "x"}}}
        with patch.object(freshwater, "regions", return_value=fake):
            status, body = freshwater.assemble("draft-lake")
        self.assertEqual(status, 404)

    def test_jordan_guide_curve_delta(self):
        t = _pt(0.4, 212.23)
        iv7 = {
            ("02098197", "62614"): [t],
            ("02098197", "62615"): [_pt(0.4, 211.46)],
            ("02098197", "00045"): [_pt(0.4, 0.0)],
        }
        ivq = {
            ("02098206", "00060"): [_pt(0.5, 245.0)],
            ("02098206", "00065"): [_pt(0.5, 2.02)],
            ("02096960", "00060"): [_pt(0.3, 77.4)],
            ("02096960", "00065"): [_pt(0.3, 2.62)],
        }
        names = {"02098197": "B. EVERETT JORDAN LAKE AT DAM NR MONCURE, NC"}
        status, body = self._assemble("jordan-lake", iv7=iv7, ivq=ivq, names=names)
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertNotIn("private", body)
        self.assertEqual(body["region"]["id"], "jordan-lake")
        self.assertEqual(body["lake"]["datum"], "NGVD29")
        self.assertEqual(body["lake"]["guideCurveFt"], 216.0)
        self.assertEqual(body["lake"]["elevation"]["value"], 212.23)
        self.assertEqual(body["lake"]["vsGuideFt"], round(212.23 - 216.0, 2))
        self.assertEqual(body["lake"]["vsGuideFt"], -3.77)
        self.assertEqual(body["lake"]["datumOffsetFt"], round(212.23 - 211.46, 2))
        self.assertEqual(body["waterTemp"]["status"], "unavailable")
        self.assertIsNone(body["waterTemp"].get("c"))
        self.assertEqual(body["release"]["usgs"], "02098206")
        self.assertIn("release plus local runoff", body["release"]["label"])
        self.assertEqual(body["release"]["flowCfs"]["value"], 245.0)
        self.assertEqual(body["inflows"][0]["usgs"], "02096960")
        self.assertIn("inflow above the lake", body["inflows"][0]["label"])

    def test_neuse_smithfield_never_shows_discharge(self):
        old = datetime(1991, 9, 30, 16, tzinfo=timezone.utc)
        ivq = {
            ("02087183", "00060"): [_pt(0.4, 60.0)],
            ("02087183", "00065"): [_pt(0.4, 0.94)],
            ("02087500", "00060"): [_pt(0.5, 217.0)],
            ("02087500", "00065"): [_pt(0.5, 1.22)],
            ("02087570", "00060"): [(old, 298.0)],
            ("02087570", "00065"): [_pt(0.5, 4.45)],
            ("02089000", "00060"): [_pt(0.5, 319.0)],
            ("02089000", "00065"): [_pt(0.5, 2.69)],
        }
        status, body = self._assemble("neuse-river", ivq=ivq)
        self.assertEqual(status, 200)
        self.assertNotIn("private", body)
        self.assertIsNone(body["lake"])
        self.assertEqual(body["waterTemp"]["status"], "unavailable")
        self.assertIn("No active USGS water-temperature sensor", body["waterTemp"]["note"])
        ids = [s["usgs"] for s in body["river"]]
        self.assertEqual(ids, ["02087183", "02087500", "02087570", "02089000"])
        smf = next(s for s in body["river"] if s["usgs"] == "02087570")
        self.assertTrue(smf["stageOnly"])
        self.assertIsNone(smf["flowCfs"])
        self.assertNotIn(298.0, [smf.get("flowCfs") and smf["flowCfs"].get("value")])
        self.assertEqual(smf["stageFt"]["value"], 4.45)
        self.assertIn("stage only", smf["flowNote"].lower())
        # Documented NWS flood stages are present even if live NWPS categories are empty.
        self.assertEqual(smf["floodStages"]["minor"], 15)

    def test_missing_feed_is_unavailable(self):
        # Jordan pool series missing entirely.
        iv7 = {("02098197", "62615"): [_pt(0.4, 211.46)]}  # NAVD only; no 62614
        status, body = self._assemble("jordan-lake", iv7=iv7, ivq={})
        self.assertEqual(status, 200)
        self.assertIsNone(body["lake"]["elevation"])
        self.assertNotIn("vsGuideFt", body["lake"])
        self.assertIsNone(body["release"]["flowCfs"])
        self.assertIsNone(body["release"]["stageFt"])

    def test_stale_pool_is_rejected_not_used_for_guide_delta(self):
        iv7 = {("02098197", "62614"): [_pt(REJECT_H + 2, 212.23)]}
        status, body = self._assemble("jordan-lake", iv7=iv7, ivq={})
        self.assertEqual(status, 200)
        self.assertIsNone(body["lake"]["elevation"])
        self.assertNotIn("vsGuideFt", body["lake"])

    def test_falls_lake_still_assembles_with_guide_251_5(self):
        t = _pt(0.3, 245.07)
        iv7 = {
            ("02087182", "62614"): [t],
            ("02087182", "62615"): [_pt(0.3, 244.17)],
            ("02087182", "00010"): [_pt(0.3, 16.7)],
            ("02087182", "00045"): [_pt(0.3, 0.0)],
        }
        ivq = {
            ("02087183", "00060"): [_pt(0.4, 60.0)],
            ("02087183", "00065"): [_pt(0.4, 0.94)],
            ("02087500", "00060"): [_pt(0.5, 217.0)],
            ("02087500", "00065"): [_pt(0.5, 1.22)],
            ("02087570", "00065"): [_pt(0.5, 4.45)],
            ("02089000", "00060"): [_pt(0.5, 319.0)],
            ("02089000", "00065"): [_pt(0.5, 2.69)],
            ("02085070", "00060"): [_pt(0.4, 5.88)],
            ("02085070", "00065"): [_pt(0.4, 1.2)],
            ("02085500", "00060"): [_pt(0.4, 2.88)],
            ("02085500", "00065"): [_pt(0.4, 0.8)],
        }
        status, body = self._assemble("falls-lake", iv7=iv7, ivq=ivq)
        self.assertEqual(status, 200)
        self.assertNotIn("private", body)
        self.assertEqual(body["region"]["id"], "falls-lake")
        self.assertEqual(body["lake"]["guideCurveFt"], 251.5)
        self.assertEqual(body["lake"]["vsGuideFt"], round(245.07 - 251.5, 2))
        self.assertEqual(body["waterTemp"]["status"], "ok")
        self.assertEqual(body["waterTemp"]["c"], 16.7)
        self.assertEqual(body["release"]["usgs"], "02087183")
        self.assertEqual(len(body["river"]), 3)
        self.assertEqual(len(body["inflows"]), 2)
        smf = next(s for s in body["river"] if s["usgs"] == "02087570")
        self.assertTrue(smf["stageOnly"])
        self.assertIsNone(smf["flowCfs"])


class FlagOn(unittest.TestCase):
    def setUp(self):
        self._prev = os.environ.get("FRESHWATER_ENABLED")
        os.environ.pop("FRESHWATER_ENABLED", None)

    def tearDown(self):
        if self._prev is None:
            os.environ.pop("FRESHWATER_ENABLED", None)
        else:
            os.environ["FRESHWATER_ENABLED"] = self._prev

    def test_default_on_with_no_env(self):
        os.environ.pop("FRESHWATER_ENABLED", None)
        self.assertTrue(freshwater.flag_on())

    def test_kill_switch(self):
        for v in ("0", "false", "off", "FALSE", "Off", " 0 "):
            os.environ["FRESHWATER_ENABLED"] = v
            self.assertFalse(freshwater.flag_on(), msg=repr(v))

    def test_explicit_on_still_works(self):
        for v in ("1", "true", "on", "yes", ""):
            os.environ["FRESHWATER_ENABLED"] = v
            self.assertTrue(freshwater.flag_on(), msg=repr(v))


class GatingHttp(unittest.TestCase):
    """Public by default (200, no private-preview text). Kill switch → 404. Homepage stays 200."""

    @classmethod
    def setUpClass(cls):
        # Import late so freshwater patches in other tests are not affected.
        import server
        cls.server_mod = server
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.host, cls.port = cls.httpd.server_address

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _req(self, path, env=None):
        saved = {k: os.environ.get(k) for k in ("FRESHWATER_ENABLED", "PREVIEW_KEY")}
        try:
            os.environ.pop("FRESHWATER_ENABLED", None)
            os.environ.pop("PREVIEW_KEY", None)
            if env:
                os.environ.update(env)
            conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.request("GET", path)
            resp = conn.getresponse()
            body = resp.read()
            headers = {k.lower(): v for k, v in resp.getheaders()}
            conn.close()
            return resp.status, body, headers
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_pages_and_api_200_with_no_env(self):
        stub = (200, {"ok": True, "region": {"id": "jordan-lake", "name": "Jordan Lake"},
                      "lake": {"guideCurveFt": 216.0, "vsGuideFt": -3.77, "elevation": {"value": 212.23}}})
        paths = ("/lake", "/lake?region=falls-lake", "/lake?region=jordan-lake", "/lake?region=neuse-river")
        with patch.object(freshwater, "assemble", return_value=stub):
            for path in paths:
                status, body, headers = self._req(path)
                self.assertEqual(status, 200, path)
                low = body.lower()
                self.assertNotIn(b"private preview", low, path)
                self.assertIn(b'name="robots" content="index, follow"', body, path)
                robots = (headers.get("x-robots-tag") or "").lower()
                self.assertIn("index", robots, path)
                self.assertIn("follow", robots, path)
                self.assertNotIn("noindex", robots, path)
                self.assertIn(b'href="/lake?region=falls-lake"', body)
                self.assertIn(b'href="/lake?region=jordan-lake"', body)
                self.assertIn(b'href="/lake?region=neuse-river"', body)
                self.assertIn(b'href="/"', body)
            status, body, _ = self._req("/api/freshwater?region=jordan-lake")
            self.assertEqual(status, 200)
            self.assertIn(b"jordan-lake", body)
            import json as _json
            payload = _json.loads(body)
            self.assertNotIn("private", payload)
            status, _, _ = self._req("/api/freshwater?region=falls-lake")
            self.assertEqual(status, 200)
            status, _, _ = self._req("/api/freshwater?region=neuse-river")
            self.assertEqual(status, 200)

    def test_kill_switch_gives_404(self):
        for path in ("/lake", "/lake?region=jordan-lake", "/lake?region=neuse-river",
                     "/api/freshwater?region=jordan-lake", "/api/freshwater?region=neuse-river",
                     "/api/freshwater?region=falls-lake"):
            status, _, _ = self._req(path, env={"FRESHWATER_ENABLED": "0"})
            self.assertEqual(status, 404, path)

    def test_home_is_200_with_or_without_kill_switch(self):
        status, body, _ = self._req("/")
        self.assertEqual(status, 200)
        self.assertIn(b"The Coastal Brief", body)
        self.assertNotIn(b"private preview", body.lower())
        self.assertNotIn(b"Freshwater coming soon", body)
        status, body, _ = self._req("/", env={"FRESHWATER_ENABLED": "0"})
        self.assertEqual(status, 200)
        self.assertIn(b"The Coastal Brief", body)

    def test_home_freshwater_query_renders_hybrid_dashboard_redirects(self):
        # "/" renders the Signature Helm homepage in freshwater mode; /dashboard still sends lakes to /lake.
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            status, body, _ = self._req("/?region=" + rid)
            self.assertEqual(status, 200, rid)
            self.assertIn(b'<html lang="en" data-helm data-water="fresh"', body, rid)
            status, _, headers = self._req("/dashboard?region=" + rid)
            self.assertEqual(status, 303, rid)
            self.assertEqual(headers.get("location"), "/lake?region=" + rid)
        # Launch audit item 7: with the kill switch on, a freshwater region query is
        # a not-found page, never another region's saltwater data under that URL.
        status, body, _ = self._req("/?region=falls-lake", env={"FRESHWATER_ENABLED": "0"})
        self.assertEqual(status, 404)
        self.assertIn(b"Region not found", body)
        self.assertNotIn(b'data-water="fresh"', body)

    def test_api_regions_stays_saltwater(self):
        status, body, _ = self._req("/api/regions")
        self.assertEqual(status, 200)
        self.assertNotIn(b"falls-lake", body)
        self.assertNotIn(b"jordan-lake", body)
        self.assertNotIn(b"neuse-river", body)

    def test_dashboard_js_lists_freshwater_links(self):
        js = Path(__file__).resolve().parents[1].joinpath("dashboard.js").read_text()
        self.assertNotIn("Coming soon", js)
        self.assertIn("/lake?region=", js)
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            self.assertIn(rid, js)


class FreshwaterPhotoSeparation(unittest.TestCase):
    """Ed t644u: each region's dedicated photo stays with its own region on every day of the rotation,
    not just today. Statewide editorial photography stays in rotation with its credit. Walks every date
    (no frozen passing date)."""
    REGIONS = ("falls-lake", "jordan-lake", "neuse-river")
    OWN = {"falls-lake": "falls-lake-pier", "jordan-lake": "jordan-lake-ebenezer", "neuse-river": "neuse-river-cliffs"}
    STATEWIDE = {"fontana-lake-dock", "linville-falls", "cape-fear-southport", "mattamuskeet-sunset"}
    START = __import__("datetime").date(2026, 1, 1)

    def setUp(self):
        import photo_rotation
        if not photo_rotation.active():
            self.skipTest("photo rotation manifest not present")

    def others(self, rid):
        return {pid for r, pid in self.OWN.items() if r != rid}

    def test_character_photo_every_day_for_two_years(self):
        import photo_rotation
        import sprint_home
        seen = {rid: set() for rid in self.REGIONS}
        for i in range(731):
            day = self.START + timedelta(days=i)
            with patch.object(photo_rotation, "et_date", return_value=day):
                for rid in self.REGIONS:
                    shot = sprint_home._character_photo({"water": "fresh", "region": {"id": rid}}, {})
                    self.assertIsNotNone(shot, (rid, day))
                    pid = shot.get("id")
                    self.assertNotIn(pid, self.others(rid), (rid, day))
                    if rid == "falls-lake":
                        self.assertNotEqual(pid, "falls-lake-pier", day)   # already the page hero
                    self.assertTrue((shot.get("credit") or "").strip(), (rid, day, pid))
                    seen[rid].add(pid)
        for rid in self.REGIONS:
            self.assertLessEqual(self.STATEWIDE, seen[rid], rid)   # statewide editorial photography preserved

    def test_rendered_pages_every_day_for_a_year(self):
        import re
        import photo_rotation
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import test_sprint_home_preview as sh
        own_ids = "|".join(self.OWN.values())
        for i in range(366):
            day = self.START + timedelta(days=i)
            with patch.object(photo_rotation, "et_date", return_value=day):
                for rid in self.REGIONS:
                    pl = sh.fresh_jordan()
                    pl["region"] = {"id": rid, "name": rid.replace("-", " ").title()}
                    h = sh.render("hybrid", pl, photos=sh.ALL_PHOTOS, fresh=True)
                    aside = re.search(r'<aside[^>]*cb-life.*?</aside>', h, re.S)
                    aside = aside.group(0) if aside else ""
                    if aside:
                        self.assertIn('class="cb-life-cr"', aside, (rid, day))   # attribution kept
                    for pid in self.others(rid):
                        if rid == "neuse-river" and pid == "falls-lake-pier":
                            # Approved Nov 15 river layout: the Falls Lake frame (Neuse headwaters) in the mosaic
                            # wide cell, captioned as Falls Lake. Never in the rotation aside or hero.
                            self.assertNotIn(pid, aside, day)
                            self.assertNotIn(pid, h[h.index('<section class="hz'):h.index('<section class="mzs"')], day)
                            continue
                        self.assertNotIn(pid, h, (rid, day))
                    if rid == "falls-lake":
                        self.assertEqual(h.count("Fishing pier, Falls Lake, North Carolina"), 1, day)   # hero only
                        self.assertNotIn("falls-lake-pier", aside, day)
                    self.assertEqual(set(re.findall(own_ids, aside)) - {self.OWN[rid]}, set(), (rid, day))


class HomepagePhotoSeparation(unittest.TestCase):
    """Ed t650u: the public homepage (signature_helm.page, public=True) and the Signature Helm homepage
    (helm_phase1.home_page) keep each freshwater region's dedicated photograph on its own page, on every date.

    Walks 731 consecutive dates. The only date input to the photo slots is today's rotation pick
    (photo_rotation.et_date), so each date is checked through its pick, and each distinct (region, pick)
    page is rendered and checked in full for both implementations."""
    OWN = FreshwaterPhotoSeparation.OWN
    REGIONS = FreshwaterPhotoSeparation.REGIONS
    START = FreshwaterPhotoSeparation.START

    def setUp(self):
        import photo_rotation
        if not photo_rotation.active():
            self.skipTest("photo rotation manifest not present")

    def _render(self, rid):
        import conditions
        import helm_phase1
        import signature_helm
        with patch.object(conditions, "get_json", return_value=None), patch.object(freshwater, "_get_json", return_value=None):
            return {"public": signature_helm.page(rid, public=True).decode("utf-8"), "helm": helm_phase1.home_page(rid).decode("utf-8")}

    def _check(self, rid, name, h, day):
        import re
        import signature_helm
        for r, pid in self.OWN.items():
            if r != rid:
                self.assertNotIn(pid, h, (name, rid, day))
        figs = re.findall(r'<figure class="[^"]*"><picture>.*?</figure>', h, re.S)
        ids = [m for f in figs for m in re.findall(r'featured-photos/([a-z0-9-]+)/\1-640\.webp"', f)[:1]]
        self.assertEqual(len(ids), len(set(ids)), (name, rid, day, ids))          # never the same photograph twice
        for f in figs:
            m = re.search(r'featured-photos/([a-z0-9-]+)/\1-640\.webp"', f)
            if not m or m.group(1) not in signature_helm.STATEWIDE_FRESH:
                continue
            place = signature_helm._place(m.group(1))
            self.assertTrue(place, m.group(1))
            self.assertIn(self._esc(place), f, (name, rid, day))                  # verified place name shown
            self.assertIn('<span class="cr">Photo:', f, (name, rid, day))          # photographer credit shown

    @staticmethod
    def _esc(t):
        import html
        return html.escape(t, quote=True)

    def test_every_date_for_two_years_public_and_helm(self):
        import photo_rotation
        import signature_helm
        seen = {}
        for i in range(731):
            day = self.START + timedelta(days=i)
            with patch.object(photo_rotation, "et_date", return_value=day):
                for rid in self.REGIONS:
                    excl = signature_helm._other_region_photos(rid) | {self.OWN[rid]}
                    pick = (signature_helm._today_rotation(True, None, exclude=excl) or {}).get("id")
                    self.assertNotIn(pick, excl, (rid, day))
                    if (rid, pick) not in seen:
                        seen[(rid, pick)] = self._render(rid)
                        for name, h in seen[(rid, pick)].items():
                            self._check(rid, name, h, day)
                            self.assertIn(self.OWN[rid], h, (name, rid, day))      # own photograph stays on its page
        pool = [e for e in photo_rotation.active()["photos"] if e.get("approved")]
        self.assertLessEqual(len(photo_rotation.rotation_order(pool)), 731)         # the full cycle fits in the walk

    def test_old_selection_would_fail(self):
        # Guard against regressions: the Neuse photograph is never the Falls/Jordan strip.
        for rid in ("falls-lake", "jordan-lake"):
            for name, h in self._render(rid).items():
                self.assertNotIn("neuse-river-cliffs", h, (name, rid))


class ReleaseDCaptionAndStrip(unittest.TestCase):
    """Ed t652u: photographer names do not wrap mid-name; a single-photo strip uses the
    available width; Linville Falls is no longer titled as still water."""

    def _css(self, h):
        import re
        m = re.search(r'<style id="helm-css">(.*?)</style>', h, re.S)
        self.assertTrue(m, "inlined helm css")
        return m.group(1)

    def _page(self, rid="falls-lake"):
        import conditions
        import freshwater
        import signature_helm
        with patch.object(conditions, "get_json", return_value=None), patch.object(freshwater, "_get_json", return_value=None):
            return signature_helm.page(rid, public=True).decode("utf-8")

    def test_nowrap_credit_keeps_the_full_attribution(self):
        import signature_helm
        html = signature_helm._credit_html({
            "credit": "Photo: Warren LeMay, CC BY-SA 2.0",
            "photographer": "Warren LeMay",
        })
        self.assertIn('<span class="cr-name">Warren LeMay</span>', html)
        self.assertIn("Photo:", html)
        self.assertIn("CC BY-SA 2.0", html)
        h = self._page()
        css = self._css(h)
        self.assertRegex(css, r"\.cr-name\{[^}]*white-space:nowrap")
        # every featured-photo credit with a known photographer wraps the name
        self.assertIn('class="cr-name"', h)
        self.assertNotIn("Still water, early light", h)

    def test_single_photo_strip_is_full_width(self):
        h = self._page()
        css = self._css(h)
        self.assertIn('figure class="strip one"', h)
        self.assertRegex(css, r"\.strip\.one picture\{[^}]*width:100%")
        self.assertRegex(css, r"\.strip\.one img\{[^}]*height:auto")
        self.assertRegex(css, r"\.strip\.one img\{[^}]*object-fit:cover")
        self.assertRegex(css, r"\.strip\.one img\{[^}]*max-height:420px")
        # the half-width rule remains for two-photo strips, then the .one override follows
        self.assertLess(css.find(".strip picture{"), css.find(".strip.one picture{"))

    def test_linville_falls_title_describes_the_waterfall(self):
        import signature_helm
        self.assertEqual(signature_helm.STORY_CAPS["linville-falls"], "Falls plunging into the river")
        self.assertNotIn("Still water, early light", signature_helm.STORY_CAPS.values())
        # when Linville is rendered in a story slot, the new title is used
        html = signature_helm.fphoto("linville-falls", "", 427, signature_helm.STORY_CAPS["linville-falls"],
                                     place=signature_helm._place("linville-falls"))
        self.assertIn("<b>Falls plunging into the river</b>", html)
        self.assertIn("Linville Falls, Linville Gorge, Burke County, North Carolina", html)
        self.assertIn("Ken Thomas", html)
        self.assertNotIn("Still water, early light", html)


if __name__ == "__main__":
    unittest.main()
