"""Private Cape Fear River preview: cookie gate, brief, river_gate, and unchanged public lakes."""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brief  # noqa: E402
import brief_preview  # noqa: E402
import brief_strings  # noqa: E402
import freshwater  # noqa: E402
import preview_alerts  # noqa: E402
import preview_copy  # noqa: E402
import preview_zones  # noqa: E402
import river_gate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEY = "preview-test-key-24-chars-ok"
NOW = datetime(2026, 11, 15, 15, 0, tzinfo=timezone.utc)
T = "2026-11-15T14:20:00+00:00"
RID = "cape-fear-river"
HUSKE_NOTE = (
    "Please subtract 32.09 ft from the AHPS levels to match the reports "
    "from the USGS location number 02105500."
)
ALERT_NAMES = preview_zones.format_alert_areas(preview_alerts.zone_ids(rid="cape-fear-river"))

def _county_names(phrase: str) -> list[str]:
    s = phrase or ""
    if "·" in s:
        s = s.split("·", 1)[1]
    s = re.sub(r"\bcounties\b|\bcounty\b", "", s, flags=re.I)
    s = s.replace("&", " and ")
    return [p.strip().lower() for p in re.split(r",| and ", s) if p.strip()]


HEADER_BY_RID = {
    "jordan-lake": "Cape Fear basin · Chatham & Durham counties",
    "neuse-river": "Wake, Johnston & Wayne counties",
    "cape-fear-river": "Harnett, Cumberland & Bladen counties",
}
ZONE_RE = re.compile(r"\b(?:NCZ|NCC)\d+\b")
FORECAST_FLOWS = {"02102500": 8888, "02104000": 7777, "02105500": 6666, "02105769": 5555}


def _obs(value, hours_ago=0.7, stale=False, time=None):
    if time is None:
        time = (NOW - timedelta(hours=hours_ago)).isoformat()
    return {"value": value, "time": time, "ageH": hours_ago, "stale": stale or hours_ago > river_gate.USGS_FRESH_H}


def _fc(hours_ago=3.0, crest=9.4, lid_time_hours=-3, flow=615):
    return {
        "issued": (NOW - timedelta(hours=hours_ago)).isoformat(),
        "crestStage": crest,
        "crestTime": (NOW - timedelta(hours=lid_time_hours)).isoformat(),
        "category": "no_flooding",
        "crestFlowCfs": flow,
    }


def _block(usgs, lid, label, stage, flow, hours=0.7, forecast=None, **extra):
    nw = {"lid": lid, "status": "ok"}
    if forecast:
        nw["forecast"] = forecast
    out = {"usgs": usgs, "label": label, "kind": "observed", "regulated": True,
           "stageFt": _obs(stage, hours) if stage is not None else None,
           "flowCfs": _obs(flow, hours) if flow is not None else None,
           "url": "https://waterdata.usgs.gov/monitoring-location/%s/" % usgs,
           "nwps": nw}
    out.update(extra)
    return out


def _cape(hours=0.7, forecast_h=3.0, alerts="ok", water_temp=None):
    fay_fc = _fc(forecast_h, 9.4) if forecast_h is not None else None
    payload = {
        "ok": True,
        "generatedAt": NOW.isoformat(),
        "region": {
            "id": RID,
            "name": "Cape Fear River (Lillington to Lock 1)",
            "area": "Harnett, Cumberland & Bladen counties",
            "anchor": freshwater.regions()[RID]["anchor"],
            "waterType": "freshwater",
            "instrumentSet": "freshwater-river",
        },
        "lake": None,
        "waterTemp": water_temp or {
            "kind": "observed", "status": "unavailable", "c": None, "f": None,
            "time": None, "stale": None,
            "note": "No current USGS water-temperature observation on the Cape Fear main stem.",
        },
        "rain": None,
        "release": None,
        "inflows": [],
        "river": [
            _block("02102500", "LLLN7", "Cape Fear River at Lillington", 1.50, 295.0, hours),
            _block("02104000", "FAYN7", "Cape Fear River at Fayetteville", 9.44, 416.0, hours, forecast=fay_fc),
            _block("02105500", "STPN7", "Cape Fear River at W.O. Huske Lock near Tarheel", 0.98, 541.0, hours,
                   forecast=_fc(forecast_h, 33.1) if forecast_h is not None else None,
                   note=HUSKE_NOTE, nwpsMinusUsgsFt=32.09),
            _block("02105769", "CPFN7", "Cape Fear River at Lock 1 near Kelly", 14.60, 528.0, hours),
        ],
        "forecast": {"status": "ok", "updated": (NOW - timedelta(hours=1)).isoformat(),
                     "periods": [{"name": "Today", "tempF": 62, "short": "Sunny",
                                  "windDir": "NW", "windMph": "5 mph"}]},
        "alerts": preview_alerts.ok_coverage(RID) if alerts == "ok" else {"status": alerts, "items": [], "coverage": []},
    }
    return payload


class ConfigAndUnchanged(unittest.TestCase):
    def test_cape_fear_is_private_preview_ready(self):
        r = freshwater.regions()[RID]
        self.assertTrue(r["previewReady"])
        self.assertFalse(r["enabled"])
        self.assertFalse(r["draft"])
        self.assertEqual(r["instrumentSet"], "freshwater-river")
        self.assertTrue(freshwater.is_preview_region(RID))
        self.assertFalse(freshwater.is_preview_region("falls-lake"))
        self.assertFalse(freshwater.is_preview_region("jordan-lake"))
        self.assertFalse(freshwater.is_preview_region("neuse-river"))

    def test_huske_note_and_gauges(self):
        r = freshwater.regions()[RID]
        ids = [s["usgs"] for s in r["river"]]
        self.assertEqual(ids, ["02102500", "02104000", "02105500", "02105769"])
        self.assertNotIn("02103770", ids)  # Cross Creek tributary
        huske = next(s for s in r["river"] if s["usgs"] == "02105500")
        self.assertEqual(huske["note"], HUSKE_NOTE)
        self.assertEqual(huske["nwpsMinusUsgsFt"], 32.09)
        self.assertEqual(huske["nwps"], "STPN7")
        self.assertEqual(r["alertZones"], ["NCZ077", "NCZ088", "NCZ096"])

    def test_falls_jordan_neuse_still_public(self):
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            r = freshwater.regions()[rid]
            self.assertTrue(r["enabled"], rid)
            self.assertTrue(r["previewReady"], rid)
            self.assertFalse(r.get("draft"), rid)
        self.assertEqual(brief.enabled_regions(True), ["crystal-coast", "hatteras", "falls-lake"])
        self.assertNotIn(RID, brief.enabled_regions(True))
        self.assertNotIn(RID, brief.enabled_regions(False))


    def test_header_counties_match_alert_checked_counties(self):
        """The /lake and brief header names the same counties the alert check covers."""
        for rid, header in HEADER_BY_RID.items():
            area = freshwater.regions()[rid]["area"]
            alert_phrase = preview_zones.format_alert_areas(preview_alerts.zone_ids(rid=rid))
            self.assertEqual(area, header, rid)
            self.assertEqual(_county_names(area), _county_names(alert_phrase), rid)
        self.assertEqual(_county_names(HEADER_BY_RID["cape-fear-river"]),
                         ["harnett", "cumberland", "bladen"])
        self.assertNotIn("columbus", " ".join(_county_names(HEADER_BY_RID["cape-fear-river"])))
        self.assertEqual(_county_names(HEADER_BY_RID["jordan-lake"]), ["chatham", "durham"])
        self.assertNotIn("wake", _county_names(HEADER_BY_RID["jordan-lake"]))
        self.assertEqual(_county_names(HEADER_BY_RID["neuse-river"]),
                         ["wake", "johnston", "wayne"])

    def test_public_pickers_omit_cape_fear(self):
        for rel in ("lake.html", "region-nav.js", "dashboard.js"):
            text = (ROOT / rel).read_text()
            self.assertNotIn("cape-fear-river", text, rel)
            self.assertIn("neuse-river", text, rel)


class GateFixtures(unittest.TestCase):
    def test_fresh_four_gauges_passes(self):
        g = river_gate.evaluate(RID, _cape(), NOW)
        self.assertTrue(g["ok"], g["errors"])
        self.assertIn(ALERT_NAMES, " ".join(c["reason"] for c in g["checks"]))

    def test_two_of_four_passes(self):
        p = _cape()
        p["river"][2]["stageFt"] = p["river"][2]["flowCfs"] = None
        p["river"][3]["stageFt"] = p["river"][3]["flowCfs"] = None
        g = river_gate.evaluate(RID, p, NOW)
        self.assertTrue(g["ok"], g["errors"])

    def test_only_one_gauge_fails(self):
        p = _cape()
        for b in p["river"][1:]:
            b["stageFt"] = b["flowCfs"] = None
        g = river_gate.evaluate(RID, p, NOW)
        self.assertFalse(g["ok"])

    def test_full_alert_coverage_passes(self):
        p = _cape()
        p["alerts"] = preview_alerts.ok_coverage(RID)
        g = river_gate.evaluate(RID, p, NOW)
        self.assertTrue(g["ok"], g["errors"])
        c = next(x for x in g["checks"] if x["id"] == "alerts")
        self.assertEqual(c["status"], "pass")
        self.assertIn(ALERT_NAMES, c["reason"])

    def test_partial_alert_coverage_fails(self):
        p = _cape()
        p["alerts"] = preview_alerts.failed_coverage(RID, ["NCC017"])
        g = river_gate.evaluate(RID, p, NOW)
        self.assertFalse(g["ok"])
        c = next(x for x in g["checks"] if x["id"] == "alerts")
        self.assertEqual(c["status"], "failed-fetch")
        self.assertIn("Bladen County (NCC017)", c["reason"])
        self.assertIn(ALERT_NAMES, c["reason"])
        self.assertIn("NCZ077", c["reason"])
        self.assertTrue(any("Bladen County (NCC017)" in e for e in g["errors"]))

    def test_missing_coverage_fails(self):
        p = _cape()
        p["alerts"] = {"status": "ok", "items": [], "coverage": []}
        g = river_gate.evaluate(RID, p, NOW)
        self.assertFalse(g["ok"])
        self.assertIn("Harnett County (NCZ077)", next(x for x in g["checks"] if x["id"] == "alerts")["reason"])

    def test_water_temp_na_is_not_a_failure(self):
        g = river_gate.evaluate(RID, _cape(), NOW)
        c = next(x for x in g["checks"] if x["id"] == "water-temp")
        self.assertEqual(c["status"], "n/a")
        self.assertTrue(g["ok"], g["errors"])

    def test_neuse_and_jordan_gates_still_pass(self):
        import tests.test_river_gate as tg
        ng = river_gate.evaluate("neuse-river", tg._neuse(), tg.NOW)
        jg = river_gate.evaluate("jordan-lake", tg._jordan(), tg.NOW)
        self.assertTrue(ng["ok"], ng["errors"])
        self.assertTrue(jg["ok"], jg["errors"])


class ComposeAndTake(unittest.TestCase):
    def setUp(self):
        brief_preview._cache.clear()

    def tearDown(self):
        brief_preview._cache.clear()

    def test_never_stores_or_archives(self):
        with patch.object(freshwater, "assemble", return_value=(200, _cape())), \
                patch.object(brief, "_save") as save, patch.object(brief, "build") as build, \
                patch.object(brief, "compose") as pub:
            before = dict(brief._mem)
            b = brief_preview.compose(RID, NOW)
            save.assert_not_called()
            build.assert_not_called()
            pub.assert_not_called()
            self.assertEqual(brief._mem, before)
        self.assertTrue(b["preview"])
        self.assertEqual(b["reason"], "preview")
        self.assertTrue(brief_preview.available(RID))

    def test_huske_note_and_no_invented_temp(self):
        with patch.object(freshwater, "assemble", return_value=(200, _cape())):
            b = brief_preview.compose(RID, NOW)
        d = dict(b["items"])
        self.assertIn(HUSKE_NOTE, d["Cape Fear River at W.O. Huske Lock near Tarheel"])
        self.assertIn("AHPS", d["Cape Fear River at W.O. Huske Lock near Tarheel"])
        self.assertNotIn("Water temp", d)
        self.assertIn(("Water temp", brief_strings.not_measured("Water temp")), b["unavailable"])
        blob = " ".join(v for _, v in b["items"]).lower()
        self.assertNotIn("depth", blob.replace("it is not water depth.", ""))

    def test_take_is_three_verified_sentences(self):
        with patch.object(freshwater, "assemble", return_value=(200, _cape())):
            b = brief_preview.compose(RID, NOW)
        model = b["captainsTake"]
        self.assertEqual(model["heading"], "Captain's Take")
        self.assertLessEqual(len(model["sentences"]), 3)
        text = preview_copy.take_text(model)
        self.assertEqual(b["summary"], text)
        self.assertIn("At Fayetteville, the river is at", text)
        self.assertIn("USGS 02104000", text)
        self.assertIn("NWS forecasts a crest of 9.4 ft", text)
        self.assertIn(ALERT_NAMES, text)
        self.assertFalse(ZONE_RE.search(text), text)
        low = text.lower()
        self.assertNotIn("fish", low)
        self.assertNotIn("safe", low)
        self.assertNotIn("launch", low)
        self.assertEqual(preview_copy.informal_hits(text), [])

    def test_page_has_one_take_one_sources_panel_and_stage_note(self):
        with patch.object(freshwater, "assemble", return_value=(200, _cape())):
            html = brief_preview.page(brief_preview.compose(RID, NOW))
        self.assertEqual(html.count('id="mb-sources"'), 1)
        self.assertEqual(html.count('<details class="mb-sources"'), 1)
        self.assertIn('<details class="mb-sources" id="mb-sources">', html)
        self.assertEqual(html.count('<div class="mb-take-body">'), 1)
        self.assertEqual(html.count('class="mb-summary mb-take"'), 1)
        adv = html.find('class="mb-adv')
        glance = html.find('class="mb-glance')
        take = html.find("mb-summary mb-take")
        self.assertTrue(0 < adv < take < glance, (adv, take, glance))
        self.assertIn(brief_strings.STAGE_NOTE, html)
        self.assertIn(HUSKE_NOTE, html)
        self.assertIn("Not measured in this area", html)
        self.assertIn('href="/preview/brief/cape-fear-river"', html)
        self.assertNotIn('href="/brief?region=cape-fear-river"', html)

    def test_alerts_line_uses_official_names_and_calm_class(self):
        with patch.object(freshwater, "assemble", return_value=(200, _cape())):
            b = brief_preview.compose(RID, NOW)
            html = brief_preview.page(b)
        line = preview_alerts.alert_line({"status": "ok", "items": []}, RID)
        self.assertEqual(line, brief_strings.alerts_none(ALERT_NAMES))
        text = preview_copy.take_text(b["captainsTake"])
        self.assertIn(ALERT_NAMES, text)
        self.assertFalse(ZONE_RE.search(text), text)
        m = re.search(r'<section class="mb-adv is-([^"]+)"[^>]*>.*?<p class="mb-adv-t">(.*?)</p>', html, flags=re.S)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), "clear")
        visible = re.sub(r"<[^>]+>", "", m.group(2))
        self.assertEqual(visible, brief_strings.alerts_none(ALERT_NAMES)[len("Alerts: "):])
        self.assertFalse(ZONE_RE.search(visible), visible)
        self.assertIn('class="mb-adv is-clear"', html)
        self.assertNotIn("is-active", html[html.find("mb-adv"):html.find("mb-adv") + 80])
        src = ""
        sm = re.search(r'<details class="mb-sources" id="mb-sources">.*?</details>', html, flags=re.S)
        if sm:
            src += sm.group(0)
        jm = re.search(r'<script type="application/json" id="cb-reading-sources">.*?</script>', html, flags=re.S)
        if jm:
            src += jm.group(0)
        for code in preview_alerts.zone_ids(rid=RID):
            self.assertIn(code, src, code)
            self.assertNotIn(code, visible, code)
            self.assertNotIn(code, text, code)

    def test_nwps_forecast_is_stage_only_observed_cfs_remains(self):
        p = copy.deepcopy(_cape())
        for b in p["river"]:
            nw = dict(b.get("nwps") or {"status": "ok"})
            fc = dict(nw.get("forecast") or _fc(crest=3.0, flow=FORECAST_FLOWS[b["usgs"]]))
            fc["crestFlowCfs"] = FORECAST_FLOWS[b["usgs"]]
            nw["forecast"] = fc
            b["nwps"] = nw
        with patch.object(freshwater, "assemble", return_value=(200, p)):
            b = brief_preview.compose(RID, NOW)
            html = brief_preview.page(b)
        take = preview_copy.take_text(b.get("captainsTake") or {})
        items = " ".join(v for _, v in b["items"])
        items_by = dict(b["items"])
        for blob, name in ((items, "items"), (take, "take"), (html, "page")):
            for val in FORECAST_FLOWS.values():
                self.assertNotIn(str(val), blob, name)
            self.assertNotIn("NWS estimate", blob, name)
            self.assertNotIn("NWS flow estimate", blob, name)
            self.assertNotIn("crestFlowCfs", blob, name)
            for m in re.finditer(r"NWS forecast \(NWPS[^)]*\):[^.]*(?:\.|$)", blob):
                self.assertNotIn("cfs", m.group(0).lower(), (name, m.group(0)))
        # Observed USGS discharge is unchanged.
        self.assertIn("416 cfs", items)
        self.assertIn("416 cfs", take)
        self.assertIn("295 cfs", items)
        self.assertIn("541 cfs", items)
        self.assertIn("528 cfs", items)
        # Stage forecast remains, including the Huske AHPS label; no forecast cfs.
        self.assertIn("NWS forecast (NWPS FAYN7)", items_by["Cape Fear River at Fayetteville"])
        self.assertIn("crest 9.4 ft", items_by["Cape Fear River at Fayetteville"])
        self.assertIn("NWS forecasts a crest of 9.4 ft", take)
        huske = items_by["Cape Fear River at W.O. Huske Lock near Tarheel"]
        self.assertIn(HUSKE_NOTE, huske)
        self.assertIn("AHPS", huske)
        self.assertIn("crest 33.1 ft", huske)
        self.assertNotIn("cfs", [s.get("text", "") for s in (b.get("captainsTake") or {}).get("sentences") or []
                                 if "forecast" in ((s.get("kind") or "") + " ".join(s.get("kinds") or []))][0])
        srcs = " ".join("%s %s" % (r.get("label") or "", r.get("station") or "")
                        for r in (b.get("readingSources") or []))
        self.assertIn("NWPS forecast (FAYN7)", srcs)
        glance_cfs = [c["value"] for c in (b.get("glance") or []) if c.get("unit") == "cfs"]
        self.assertEqual(set(glance_cfs), {"416", "295"})
        for c in b.get("glance") or []:
            if c.get("unit") == "cfs":
                self.assertEqual(c.get("kind"), "observed", c)

    def test_assemble_rejects_discontinued_lillington_temp(self):
        from datetime import datetime as dt
        old = dt(2024, 10, 10, 16, 15, tzinfo=timezone.utc)
        now = NOW

        class Frozen(dt):
            @classmethod
            def now(cls, tz=None):
                return now if tz else now.replace(tzinfo=None)

        ivq = {
            ("02102500", "00065"): [(now - timedelta(hours=0.5), 1.5)],
            ("02102500", "00060"): [(now - timedelta(hours=0.5), 295.0)],
            ("02102500", "00010"): [(old, 9.6)],
            ("02104000", "00065"): [(now - timedelta(hours=0.5), 9.44)],
            ("02104000", "00060"): [(now - timedelta(hours=0.5), 416.0)],
            ("02105500", "00065"): [(now - timedelta(hours=0.5), 0.98)],
            ("02105500", "00060"): [(now - timedelta(hours=0.5), 541.0)],
            ("02105769", "00065"): [(now - timedelta(hours=0.5), 14.6)],
            ("02105769", "00060"): [(now - timedelta(hours=0.5), 528.0)],
        }
        freshwater._ASSEMBLED.clear()
        with patch("freshwater.datetime", Frozen), \
                patch("freshwater.usgs_iv", return_value=(ivq, {})), \
                patch("freshwater.usgs_daily_stats", return_value=None), \
                patch("freshwater.nwps", return_value={"lid": "X", "status": "ok"}), \
                patch("freshwater.alerts_point", return_value={"status": "ok", "items": []}), \
                patch("conditions.forecast_block", return_value={"status": "unavailable"}):
            st, body = freshwater.assemble(RID)
        freshwater._ASSEMBLED.clear()
        self.assertEqual(st, 200)
        self.assertNotEqual(body["waterTemp"].get("status"), "ok")
        self.assertIsNone(body["waterTemp"].get("f"))
        self.assertIsNone(body["waterTemp"].get("c"))


class HttpGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]
        cls.cookie = "cb_preview=" + hmac.new(KEY.encode(), b"coastal-brief-preview-v1", hashlib.sha256).hexdigest()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ("PREVIEW_KEY", "FRESHWATER_ENABLED")}
        os.environ["PREVIEW_KEY"] = KEY
        os.environ.pop("FRESHWATER_ENABLED", None)
        brief_preview._cache.clear()
        p = patch.object(freshwater, "assemble", return_value=(200, _cape()))
        p.start()
        self.addCleanup(p.stop)

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        brief_preview._cache.clear()

    def _get(self, path, cookie=None):
        c = HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers={"Cookie": cookie} if cookie else {})
        r = c.getresponse()
        body = r.read()
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        c.close()
        return r.status, body.decode("utf-8", "replace"), hdrs

    def test_public_404s(self):
        for path in ("/lake?region=" + RID, "/api/freshwater?region=" + RID,
                     "/brief?region=" + RID, "/api/brief?region=" + RID,
                     "/preview/brief/" + RID, "/?region=" + RID):
            self.assertEqual(self._get(path)[0], 404, path)

    def test_cookie_unlocks_lake_api_and_preview_brief(self):
        st, body, h = self._get("/lake?region=" + RID, self.cookie)
        self.assertEqual(st, 200)
        self.assertIn("Private preview", body)
        self.assertIn("noindex", h.get("x-robots-tag", ""))
        self.assertIn("cape-fear-river", body)
        st, body, h = self._get("/api/freshwater?region=" + RID, self.cookie)
        self.assertEqual(st, 200)
        self.assertIn("no-store", h.get("cache-control", ""))
        self.assertEqual(json.loads(body)["region"]["id"], RID)
        st, body, h = self._get("/preview/brief/" + RID, self.cookie)
        self.assertEqual(st, 200)
        self.assertIn("Private preview", body)
        self.assertIn(HUSKE_NOTE, body)
        self.assertEqual(h.get("x-robots-tag"), "noindex, nofollow")

    def test_public_brief_stays_404_even_with_cookie(self):
        for path in ("/brief?region=" + RID, "/api/brief?region=" + RID):
            self.assertEqual(self._get(path, self.cookie)[0], 404, path)

    def test_home_redirects_with_cookie_only(self):
        st, _, h = self._get("/?region=" + RID, self.cookie)
        self.assertEqual(st, 303)
        self.assertEqual(h.get("location"), "/lake?region=" + RID)

    def test_hub_and_sitemap(self):
        st, body, _ = self._get("/preview", self.cookie)
        self.assertEqual(st, 200)
        self.assertIn('href="/preview/brief/cape-fear-river"', body)
        self.assertIn('href="/lake?region=cape-fear-river"', body)
        st, body, _ = self._get("/sitemap.xml")
        self.assertNotIn("cape-fear-river", body)
        self.assertNotIn("/preview/brief", body)

    def test_public_lakes_still_200(self):
        for path in ("/lake?region=falls-lake", "/lake?region=jordan-lake",
                     "/lake?region=neuse-river", "/brief?region=falls-lake"):
            self.assertEqual(self._get(path)[0], 200, path)


    # ---- Ed t667u Decision C: the Cape Fear script and gap-fix style are preview-only ----
    def test_t667u_cape_fear_page_loads_preview_script_and_scoped_style(self):
        st, body, _ = self._get("/lake?region=" + RID, self.cookie)
        self.assertEqual(st, 200)
        self.assertIn('<script src="/lake.js?region=cape-fear-river" defer></script>', body)
        self.assertNotIn('<script src="/lake.js" defer></script>', body)
        css = re.search(r'<style id="cf-lake-preview">([\s\S]*?)</style>', body).group(1)
        for sel in re.findall(r"(?:^|})\s*([^{}@]+?)\s*\{", css):
            for part in sel.split(","):
                self.assertIn('[data-region="cape-fear-river"]', part, part)
        for rule in ("min-height: 0", "margin-top: 32px", "#0B2A3D", "#8CC9EA"):
            self.assertIn(rule, css)

    def test_t667u_cape_fear_script_is_gated_and_public_lake_js_is_production(self):
        st, _, _ = self._get("/lake.js?region=" + RID)
        self.assertEqual(st, 404)
        st, js, h = self._get("/lake.js?region=" + RID, self.cookie)
        self.assertEqual(st, 200)
        self.assertIn("function stageFloodMeta(s)", js)
        self.assertIn("noindex", h.get("x-robots-tag", ""))
        prod = subprocess.run(["git", "show", "426e3e2:lake.js"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        # Ed t674u (public all-clear wording): production lake.js plus exactly this one string change.
        old_clear = ('<span class="al-ev">No NWS alerts right now</span><span class="al-meta">No watches, warnings, or advisories at \' + esc(loc) + ".</span></div>"')
        new_clear = ('<span class="al-ev">No NWS alerts at this point</span><span class="al-meta">None right now at \' + esc(loc) + ". '
                     'River gauges and counties elsewhere, including upstream, are not checked here.</span></div>"')
        self.assertEqual(prod.count(old_clear), 1)
        prod = prod.replace(old_clear, new_clear)
        # Ed t776u P1 / t782u: plus exactly the official-link change (alerts.weather.gov was decommissioned Dec 2, 2025).
        old_link = 'href="https://alerts.weather.gov/" target="_blank" rel="noopener">NWS alerts</a>'
        self.assertEqual(prod.count(old_link), 1)
        prod = prod.replace(old_link, 'href="https://www.weather.gov/alerts" target="_blank" rel="noopener">NWS alerts</a>')
        # Ed t790u: the result is exactly the reviewed e0fe48e lake.js; public lake.js is now the reviewed freshwater
        # alert refresh commit baa3b8c (last-known rendering and open-page aging in renderAlerts only).
        self.assertEqual(prod, subprocess.run(["git", "show", "e0fe48e:lake.js"], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
        # Ed t791u: public lake.js is now the reviewed targeted-review commit 8b8a538 (open-page alert recovery only).
        prod = subprocess.run(["git", "show", "8b8a538:lake.js"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        st, pub, _ = self._get("/lake.js")
        self.assertEqual((st, pub), (200, prod))
        self.assertEqual((ROOT / "lake.js").read_text(), prod)
        css = subprocess.run(["git", "show", "426e3e2:styles.css"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        # Ed t678u (clear-state clamp): production styles.css plus exactly this one added rule.
        old_clamp = (".dash-alert .al-meta { display: -webkit-box; -webkit-box-orient: vertical; "
                     "-webkit-line-clamp: 3; line-clamp: 3; overflow: hidden; }\n")
        new_clamp = (old_clamp +
                     ".dash-alert.is-clear .al-meta { display: block; -webkit-line-clamp: none; "
                     "line-clamp: none; overflow: visible; }\n")
        self.assertEqual(css.count(old_clamp), 1)
        css = css.replace(old_clamp, new_clamp, 1)
        self.assertEqual((ROOT / "styles.css").read_text(), css)

    def test_t667u_public_lakes_have_no_preview_style_or_script(self):
        for rid in ("falls-lake", "jordan-lake", "neuse-river"):
            st, body, _ = self._get("/lake?region=" + rid)
            self.assertEqual(st, 200, rid)
            self.assertNotIn("cf-lake-preview", body, rid)
            self.assertIn('<script src="/lake.js" defer></script>', body, rid)


HARNESS = ROOT / "tests" / "lake_render_harness.js"


def _render_lake_js(payload, rid=RID):
    # Ed t667u: the Huske datum split ships only in the gated Cape Fear script (server._cape_fear_lake_js);
    # public lake.js is the production file.
    import server
    with tempfile.NamedTemporaryFile("wb", suffix=".js", delete=False) as jf:
        jf.write(server._cape_fear_lake_js())
        js_name = jf.name
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(payload, f)
        name = f.name
    try:
        out = subprocess.run(
            ["node", str(HARNESS), js_name, name, rid],
            check=True, capture_output=True, text=True, cwd=ROOT,
        ).stdout
    finally:
        Path(name).unlink()
        Path(js_name).unlink()
    return json.loads(out)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class HuskeLakeDatum(unittest.TestCase):
    """Dedicated /lake.js regression: never mix USGS gage height with AHPS flood stages.

    Old behavior (fails this test): 'Stage 2.24 ft · flood stage 42 ft'.
    Official conversion: AHPS stage minus 32.09 ft = USGS (2.24 + 32.09 = 34.33 AHPS).
    """

    def setUp(self):
        payload = {
            "cape-fear-river": {
                "ok": True,
                "generatedAt": "2026-12-01T17:00:00Z",
                "region": {
                    "id": RID,
                    "name": "Cape Fear River (Lillington to Lock 1)",
                    "area": "Harnett, Cumberland & Bladen counties",
                    "instrumentSet": "freshwater-river",
                    "anchor": {"label": "Cape Fear River at Fayetteville (USGS 02104000)", "usgs": "02104000"},
                },
                "lake": None,
                "waterTemp": {
                    "kind": "observed", "status": "unavailable", "c": None, "f": None,
                    "time": None, "stale": None,
                    "note": "No current USGS water-temperature observation on the Cape Fear main stem.",
                },
                "rain": None, "release": None, "inflows": [],
                "river": [
                    {
                        "usgs": "02104000", "label": "Cape Fear River at Fayetteville",
                        "url": "https://waterdata.usgs.gov/monitoring-location/02104000/",
                        "stageFt": {"value": 11.12, "time": "2026-12-01T17:00:00Z", "stale": False},
                        "flowCfs": {"value": 1610, "time": "2026-12-01T17:00:00Z", "stale": False},
                        "nwps": {"lid": "FAYN7", "status": "ok",
                                 "url": "https://water.noaa.gov/gauges/FAYN7",
                                 "floodStages": {"action": 35, "minor": 40, "moderate": 50, "major": 58}},
                    },
                    {
                        "usgs": "02105500", "label": "Cape Fear River at W.O. Huske Lock near Tarheel",
                        "url": "https://waterdata.usgs.gov/monitoring-location/02105500/",
                        "stageFt": {"value": 2.24, "time": "2026-12-01T17:00:00Z", "stale": False},
                        "flowCfs": {"value": 2300, "time": "2026-12-01T17:00:00Z", "stale": False},
                        "note": HUSKE_NOTE, "nwpsMinusUsgsFt": 32.09,
                        "nwps": {"lid": "STPN7", "status": "ok",
                                 "url": "https://water.noaa.gov/gauges/STPN7",
                                 "floodStages": {"action": 41, "minor": 42, "moderate": 55, "major": 65}},
                    },
                ],
                "forecast": {"status": "ok", "periods": []},
                "alerts": {"status": "ok", "items": [], "coverage": ["ok"]},
                "links": [],
            }
        }
        self.out = _render_lake_js(payload)
        self.html = self.out.get("fw-river", {}).get("html") or ""

    def test_huske_does_not_mix_usgs_stage_with_ahps_flood_stage(self):
        self.assertIn("Cape Fear River at W.O. Huske Lock near Tarheel", self.html)
        # Old mixed-datum line (USGS 2.24 ft next to AHPS flood stage 42 ft).
        self.assertNotIn("Stage 2.24 ft · flood stage 42 ft", self.html)
        self.assertIn("Stage 2.24 ft USGS", self.html)
        self.assertIn("34.33 ft AHPS", self.html)  # 2.24 + official 32.09
        self.assertIn("flood stage 42 ft AHPS", self.html)
        self.assertIn("subtract 32.09 ft from AHPS levels to match USGS 02105500", self.html)
        self.assertIn("Flood comparisons use the AHPS scale", self.html)

    def test_fayetteville_same_datum_line_unchanged(self):
        # No offset at Fayetteville: USGS and NWS flood stages share a datum.
        self.assertIn("Cape Fear River at Fayetteville", self.html)
        self.assertIn("Stage 11.12 ft · flood stage 40 ft", self.html)

    def test_water_temperature_is_not_shown(self):
        # River pages do not render a water-temp value; none is invented.
        temp = (self.out.get("fw-temp") or {}).get("html") or ""
        self.assertNotRegex(temp, r"\d+\s*°F")


class FayettevilleHero(unittest.TestCase):
    def test_fayetteville_is_the_primary_river_stage_instrument(self):
        import signature_helm
        r = freshwater.regions()[RID]
        self.assertIn("02104000", (r.get("anchor") or {}).get("label") or "")
        self.assertEqual(r["river"][1]["usgs"], "02104000")
        self.assertEqual(r["river"][1]["nwps"], "FAYN7")
        self.assertIn('"cape-fear-river": "02104000"', (ROOT / "signature_helm.py").read_text())


class CapeFearRampFilter(unittest.TestCase):
    """Eight in-scope launches only; other regions' lists are unchanged."""

    EIGHT = [
        "baa-lillington", "baa-fayetteville", "baa-william-o-huske-lock-and-dam",
        "baa-tar-heel", "baa-tory-hole", "baa-lock-and-dam-2",
        "baa-elwells-ferry", "baa-lock-and-dam-1",
    ]
    OUT = ("baa-avents-ferry-bridge", "baa-dram-tree-park", "baa-lake-rim",
           "baa-hunts-bluff", "baa-chinquapin")

    def setUp(self):
        import folio_entry
        import ramp_finder
        import ramp_statewide as sw
        self.folio = folio_entry
        self.rf = ramp_finder
        self.sw = sw
        ramp_finder.ensure_cape_fear_ramp_filter()
        self.data = sw.load()
        # Ed t667u: the filter answers only for a preview-cookie request (server.py sets this per request).
        tok = ramp_finder.CAPE_FEAR_PREVIEW.set(True)
        self.addCleanup(ramp_finder.CAPE_FEAR_PREVIEW.reset, tok)

    def test_folio_links_the_cape_fear_filter(self):
        href, label, note = self.folio.ramps_entry(RID)
        self.assertEqual(label, "Find a Ramp")
        self.assertEqual(href, "/ramps?region=cape-fear-river")
        self.assertIn(RID, self.folio.RAMP_REGIONS)

    def test_filter_returns_exactly_the_eight_in_scope_launches(self):
        ids = [r["id"] for r in self.data["records"] if self.sw.region_match(r, RID)]
        self.assertEqual(sorted(ids), sorted(self.EIGHT))
        for oid in self.OUT:
            self.assertNotIn(oid, ids)
        html = self.sw.render_list(self.data, {"region": [RID]}, public=True)
        self.assertNotIn("unknown-region", html)
        self.assertIn("Cape Fear River (Lillington to Lock 1)", html)
        for i in self.EIGHT:
            self.assertIn(i, html)
        for oid in self.OUT:
            self.assertNotIn(oid, html)

    def test_other_region_lists_are_unchanged(self):
        coastal = [r["id"] for r in self.data["records"] if self.sw.region_match(r, "other-coastal")]
        for i in self.EIGHT:
            self.assertIn(i, coastal)
        wilm = [r["id"] for r in self.data["records"] if self.sw.region_match(r, "wilmington")]
        self.assertIn("baa-dram-tree-park", wilm)
        self.assertNotIn("baa-fayetteville", wilm)
        self.assertEqual(len(wilm), 8)
        neuse = [r["id"] for r in self.data["records"] if self.sw.region_match(r, "neuse-river")]
        self.assertEqual(len(neuse), 25)
        choices = [k for k, _ in self.sw.REGION_CHOICES]
        self.assertNotIn(RID, choices)
        all_html = self.sw.render_list(self.data, {}, public=True)
        self.assertNotIn('value="cape-fear-river"', all_html)

    def test_t667u_without_the_preview_cookie_public_ramps_is_the_production_unknown_area_page(self):
        tok = self.rf.CAPE_FEAR_PREVIEW.set(False)
        try:
            html = self.sw.render_list(self.data, {"region": [RID]}, public=True)
            self.assertNotIn(RID, self.sw.REGION_LABELS)
            self.assertFalse([r for r in self.data["records"] if self.sw.region_match(r, RID)])
        finally:
            self.rf.CAPE_FEAR_PREVIEW.reset(tok)
        self.assertIn("unknown-region", html)
        self.assertNotIn("Cape Fear River (Lillington to Lock 1)", html)


if __name__ == "__main__":
    unittest.main()
