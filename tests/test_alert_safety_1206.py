"""Ed t776u PRIORITY 1 (Dec 6, 2026): stale NWS alert fallback. New tests; no existing test is changed.

Deterministic: frozen clock (NOW, time.time patched), a temporary cache folder, NWS bodies are fixtures shaped like
api.weather.gov /alerts/active, and every upstream read is a stub (no network). The hooks are the exact ones
server.py installs into conditions (the install line is checked separately)."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import conditions  # noqa: E402
import freshwater  # noqa: E402
import homepage_boot  # noqa: E402
import river_alerts  # noqa: E402
import server  # noqa: E402

NOW = datetime(2026, 12, 6, 19, 0, tzinfo=timezone.utc)          # 2:00 PM ET
ZONES = ["AMZ158", "AMZ156", "NCZ195", "NCZ196"]                    # crystal-coast alertZones
ZONE_URL = "https://api.weather.gov/alerts/active?status=actual&zone=" + ",".join(ZONES)
COUNTY_URL = "https://api.weather.gov/alerts/active?status=actual&zone=NCC031"
POINT_URL = "https://api.weather.gov/alerts/active?status=actual&point=%.4f,%.4f" % (36.0, -78.7)


def feat(event, ends, ugc=("AMZ158",), onset="2026-12-06T09:00:00-05:00", area="S of Cape Lookout", aid="x1",
         sender="NWS Newport/Morehead City NC"):
    return {"id": aid, "properties": {"id": aid, "event": event, "status": "Actual", "messageType": "Alert",
                                      "onset": onset, "effective": onset, "sent": onset, "ends": ends, "expires": ends,
                                      "severity": "Moderate", "areaDesc": area, "headline": event, "senderName": sender,
                                      "geocode": {"UGC": list(ugc)}, "description": "", "parameters": {}, "references": []}}


def body(*features):
    return json.dumps({"type": "FeatureCollection", "features": list(features)}).encode()


GALE = feat("Gale Warning", "2026-12-06T23:00:00-05:00")              # ends 11 PM ET tonight
EXPIRED_SCA = feat("Small Craft Advisory", "2026-12-06T13:00:00-05:00", aid="x2")   # ended 1 PM ET
FLOOD = feat("Flood Warning", "2026-12-07T08:00:00-05:00", ugc=("NCC031",), area="Carteret, NC", aid="x3")


class _Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = dict(conditions._hooks)
        self.patches = [patch.object(server, "CACHE_DIR", Path(self.tmp.name)),
                        patch("time.time", return_value=NOW.timestamp())]
        for p in self.patches:
            p.start()
        self.upstream = {}   # url -> (status, body); missing url = network failure (502)
        self.calls = []

        def fetch(url, *a, **k):
            self.calls.append(url)
            st, b = self.upstream.get(url, (502, b"upstream error"))
            return st, "application/geo+json", b
        self.fetch_patch = patch.object(server, "fetch_url", side_effect=fetch)
        self.fetch_patch.start()
        # Exactly what server.py installs (see InstallLine below).
        any_hook = getattr(server, "cache_get_any_except_alerts", server.cache_get_any)
        conditions.install(server.cache_get, any_hook, server.cache_put_ttl, lambda url: server.fetch_url(url, tries=2))

    def tearDown(self):
        self.fetch_patch.stop()
        for p in reversed(self.patches):
            p.stop()
        conditions._hooks.clear()
        conditions._hooks.update(self.saved)
        self.tmp.cleanup()

    def cache(self, url, raw, stored_min_ago, ttl=300):
        """A cache entry written stored_min_ago minutes before NOW (expired once older than ttl)."""
        bp, mp = server.cache_paths(url)
        bp.parent.mkdir(parents=True, exist_ok=True)
        bp.write_bytes(raw)
        stored = NOW.timestamp() - stored_min_ago * 60
        mp.write_text(json.dumps({"url": url, "status": 200, "ctype": "application/geo+json",
                                  "stored": stored, "expires": stored + ttl, "bytes": len(raw)}))


class CompleteOutage(_Base):
    def test_no_cache_is_unavailable_never_clear(self):
        b = conditions.alerts_block(ZONES)
        self.assertEqual(b["status"], "unavailable")
        self.assertEqual(b["items"], [])

    def test_stale_cached_warning_is_not_reported_as_current(self):
        self.cache(ZONE_URL, body(GALE), stored_min_ago=40)          # expired 35 min ago
        b = conditions.alerts_block(ZONES)
        self.assertEqual(b["status"], "unavailable", "an expired alert list must never come back as status ok")
        self.assertEqual(b["items"], [])

    def test_stale_cached_empty_list_is_not_an_all_clear(self):
        self.cache(ZONE_URL, body(), stored_min_ago=600)
        b = conditions.alerts_block(ZONES)
        self.assertEqual(b["status"], "unavailable")
        html, cls = homepage_boot.render_alerts_html(b)
        self.assertEqual(cls, "is-unknown")
        self.assertNotIn(homepage_boot.ALLCLEAR_COASTAL_EV, html)

    def test_freshwater_point_alerts_same_rule(self):
        self.cache(POINT_URL, body(), stored_min_ago=90)
        with patch.object(freshwater, "_keyed_single_flight", side_effect=lambda key, fn: fn()):
            b = freshwater.alerts_point(36.0, -78.7)
        self.assertEqual(b["status"], "unavailable")

    def test_other_sources_keep_their_outage_fallback(self):
        url = "https://www.ndbc.noaa.gov/data/realtime2/41159.txt"
        self.cache(url, b"#YY MM\n#yr mo\n", stored_min_ago=60)
        self.assertEqual(conditions.get_json(url, 300), b"#YY MM\n#yr mo\n")


class PartialOutage(_Base):
    def test_marine_warning_kept_when_county_feed_fails_and_stale_county_copy_ignored(self):
        sc = river_alerts.scope_for_region("crystal-coast")
        self.assertEqual((sc["base_url"], sc["county_url"]), (ZONE_URL, COUNTY_URL))
        self.upstream[ZONE_URL] = (200, body(GALE))
        self.cache(COUNTY_URL, body(FLOOD), stored_min_ago=180)     # stale county copy, feed now down
        res = river_alerts.check_region("crystal-coast", now=NOW)
        self.assertEqual(res["state"], "active", "a verified active warning is never suppressed by another feed")
        events = [i["event"] for i in res["items"]]
        self.assertIn("Gale Warning", events)
        self.assertNotIn("Flood Warning", events, "a stale county product must not be shown as current")
        self.assertEqual(len(res["failed"]), 1, "incomplete coverage is named")
        self.assertIn("land and river-flood", res["failed"][0])


class ExpiredWarnings(_Base):
    def test_last_known_drops_products_that_have_ended(self):
        self.cache(ZONE_URL, body(GALE, EXPIRED_SCA), stored_min_ago=40)
        lk = server.alerts_last_known(ZONES, NOW)
        self.assertEqual([i["event"] for i in lk["items"]], ["Gale Warning"])

    def test_last_known_with_only_ended_products_is_none(self):
        self.cache(ZONE_URL, body(EXPIRED_SCA), stored_min_ago=40)
        self.assertIsNone(server.alerts_last_known(ZONES, NOW))


class StaleWithLastKnown(_Base):
    def _payload(self):
        return {"ok": True, "alerts": conditions.alerts_block(ZONES)}

    def test_unavailable_with_last_known_labelled_and_timestamped(self):
        self.cache(ZONE_URL, body(GALE), stored_min_ago=40)          # retrieved 1:20 PM ET
        out = server.with_alert_coverage(self._payload(), "crystal-coast", NOW)
        al = out["alerts"]
        self.assertEqual(al["status"], "unavailable")
        self.assertEqual(al["items"], [], "last-known products never sit in the current items list")
        self.assertEqual(al["coverage"], "unverified")
        self.assertEqual(al["officialUrl"], "https://www.weather.gov/alerts")
        self.assertEqual(al["lastKnown"]["retrievedAtET"], "1:20 PM ET")
        self.assertEqual(al["lastKnown"]["retrievedAt"], "2026-12-06T18:20:00+00:00")
        self.assertEqual([i["event"] for i in al["lastKnown"]["items"]], ["Gale Warning"])

    def test_unavailable_without_last_known_when_older_than_12h(self):
        self.cache(ZONE_URL, body(GALE), stored_min_ago=13 * 60)
        al = server.with_alert_coverage(self._payload(), "crystal-coast", NOW)["alerts"]
        self.assertEqual((al["status"], al["coverage"]), ("unavailable", "unverified"))
        self.assertNotIn("lastKnown", al)

    def test_last_known_empty_list_is_never_shown(self):
        self.cache(ZONE_URL, body(), stored_min_ago=40)
        al = server.with_alert_coverage(self._payload(), "crystal-coast", NOW)["alerts"]
        self.assertNotIn("lastKnown", al)

    def test_ok_payload_untouched_and_cached_payload_not_mutated(self):
        p = {"ok": True, "alerts": {"status": "ok", "items": [], "zones": ZONES}}
        self.assertIs(server.with_alert_coverage(p, "crystal-coast", NOW), p)
        u = {"ok": True, "alerts": {"status": "unavailable", "items": []}}
        out = server.with_alert_coverage(u, "crystal-coast", NOW)
        self.assertEqual(u["alerts"], {"status": "unavailable", "items": []})
        self.assertIsNot(out, u)


class SuccessfulEmpty(_Base):
    def test_fresh_empty_response_is_true_clear(self):
        self.upstream[ZONE_URL] = (200, body())
        b = conditions.alerts_block(ZONES)
        self.assertEqual((b["status"], b["items"]), ("ok", []))
        self.assertEqual(homepage_boot.render_alerts_html(b)[1], "is-clear")
        self.assertIs(server.with_alert_coverage({"alerts": b}, "crystal-coast", NOW)["alerts"], b)

    def test_fresh_cache_within_ttl_still_used(self):
        self.cache(ZONE_URL, body(GALE), stored_min_ago=2)
        b = conditions.alerts_block(ZONES)
        self.assertEqual(b["status"], "ok")
        self.assertEqual(self.calls, [])


class Recovery(_Base):
    def test_unavailable_then_recovers_to_active_then_clear(self):
        self.cache(ZONE_URL, body(GALE), stored_min_ago=40)
        self.assertEqual(conditions.alerts_block(ZONES)["status"], "unavailable")
        self.upstream[ZONE_URL] = (200, body(GALE))
        b = conditions.alerts_block(ZONES)
        self.assertEqual(b["status"], "ok")
        self.assertEqual([i["event"] for i in b["items"]], ["Gale Warning"])
        self.assertIsNone(server.with_alert_coverage({"alerts": b}, "crystal-coast", NOW)["alerts"].get("coverage"))
        with patch("time.time", return_value=NOW.timestamp() + 600):   # fresh copy expires; feed now empty
            self.upstream[ZONE_URL] = (200, body())
            self.assertEqual(conditions.alerts_block(ZONES), {"status": "ok", "items": [], "zones": ZONES,
                                                              "sourceUrl": "https://www.weather.gov/alerts"})

    def test_unavailable_then_recovers_directly_to_clear(self):
        self.cache(ZONE_URL, body(), stored_min_ago=40)
        self.assertEqual(conditions.alerts_block(ZONES)["status"], "unavailable")
        self.upstream[ZONE_URL] = (200, body())
        b = conditions.alerts_block(ZONES)
        self.assertEqual((b["status"], b["items"]), ("ok", []))
        self.assertEqual(homepage_boot.render_alerts_html(b)[1], "is-clear")


class AdsStayFailSafe(_Base):
    def test_feed_outage_keeps_ads_off_even_with_cached_alerts(self):
        for url in server.ads_required_feed_urls():
            self.cache(url, body(), stored_min_ago=40)
        r = server.evaluate_ads(None, NOW)
        self.assertFalse(r.get("adsOn", r.get("ads_on")))
        self.assertNotEqual(r.get("mode"), "on")


class InstallLineAndDashboard(unittest.TestCase):
    def test_server_installs_alert_safe_fallback(self):
        src = (ROOT / "server.py").read_text()
        # Ed t820u Priority 2 (Dec 9): accept the direct install or the same install wrapped by the saltwater
        # diagnostic logging, but only when the stale-fallback hook is cache_get_any_except_alerts.
        direct = "conditions.install(cache_get, cache_get_any_except_alerts, cache_put_ttl,"
        wrapped = ("conditions.install(*salt_upstream_log.wrap_hooks(\n"
                   "    cache_get, cache_get_any_except_alerts, cache_put_ttl,")
        self.assertTrue(direct in src or wrapped in src, "install must pass cache_get_any_except_alerts")
        self.assertNotIn("conditions.install(cache_get, cache_get_any, cache_put_ttl,", src)
        self.assertIsNone(re.search(
            r"conditions\.install\(\*salt_upstream_log\.wrap_hooks\(\s*cache_get,\s*cache_get_any\s*,", src))
        # Behaviour, through whatever hook is installed (wrapper included): an expired NWS alert copy is
        # never returned; an expired non-alert copy still is.
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(server, "CACHE_DIR", Path(tmp)), \
                patch.dict(conditions._hooks, {"fetch": lambda u: (502, "text/plain", b"upstream error")}):
            alert_url = "https://api.weather.gov/alerts/active?status=actual&zone=AMZ158"
            obs_url = ("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=wind"
                       "&station=8654467&date=latest")
            server.cache_put_ttl(alert_url, -1, b'{"features": []}')
            server.cache_put_ttl(obs_url, -1, b'{"data": []}')
            self.assertIsNotNone(server.cache_get_any(alert_url))      # the expired copy exists
            self.assertIsNone(conditions._hooks["cache_get_any"](alert_url))
            self.assertIsNone(conditions.get_json(alert_url, 300))
            self.assertEqual(conditions.get_json(obs_url, 60), b'{"data": []}')
        for u in ("https://api.weather.gov/alerts/active?status=actual&zone=AMZ158",
                  "https://api.weather.gov/alerts?zone=AMZ158&start=x", "https://api.weather.gov/alerts"):
            self.assertTrue(server._is_nws_alerts_url(u), u)
        for u in ("https://api.weather.gov/gridpoints/MHX/1,2/forecast", "https://api.weather.gov/alertsx",
                  "https://www.ndbc.noaa.gov/data/realtime2/41159.txt"):
            self.assertFalse(server._is_nws_alerts_url(u), u)

    def test_dashboard_last_known_stays_unknown_styled(self):
        js = (ROOT / "dashboard.js").read_text()
        i = js.index("if (!items.length && lk) {")
        block = js[i:js.index("return;", i)]
        self.assertIn('box.className = "dash-alert is-unknown";', block)
        self.assertNotIn("is-active", block)
        self.assertNotIn("is-clear", block)
        self.assertIn("Current NWS coverage unverified", block)
        self.assertIn("LAST KNOWN · ", block)
        self.assertIn("Retrieved ", block)
        self.assertIn('a.status !== "ok"', js[js.index("const lk ="):i])


class BootPayload(_Base):
    """The first-paint boot JSON (homepage_boot.inject) carries the same coverage label as /api/conditions."""
    def _page(self, alerts):
        payload = {"ok": True, "generatedAt": "2026-12-06T19:00:00+00:00", "region": {"id": "crystal-coast"}, "alerts": alerts}
        return b"<main>x</main>\n" + homepage_boot._json_script(payload, "cb-boot-conditions") + b"<p>y</p>"

    def _boot(self, page):
        m = server._BOOT_COND_RE.search(page)
        return json.loads(m.group(1).decode("utf-8"))

    def test_unavailable_boot_gets_last_known(self):
        self.cache(ZONE_URL, body(GALE), stored_min_ago=40)
        with patch.object(server, "now_utc", return_value=NOW):
            out = server._boot_alert_coverage(self._page({"status": "unavailable", "items": []}), "crystal-coast")
        al = self._boot(out)["alerts"]
        self.assertEqual((al["status"], al["coverage"], al["items"]), ("unavailable", "unverified", []))
        self.assertEqual([i["event"] for i in al["lastKnown"]["items"]], ["Gale Warning"])
        self.assertTrue(out.startswith(b"<main>x</main>\n") and out.endswith(b"<p>y</p>"))

    def test_ok_boot_is_byte_identical(self):
        page = self._page({"status": "ok", "items": [], "zones": ZONES})
        self.assertIs(server._boot_alert_coverage(page, "crystal-coast"), page)

    def test_dashboard_repaints_alerts_when_boot_has_last_known(self):
        js = (ROOT / "dashboard.js").read_text()
        self.assertIn("    } else if (alertPhaseStale(d.alerts)) {\n      renderAlerts(d.alerts, d.marine);\n"
                      "    } else if (d.alerts && d.alerts.lastKnown) {", js)
        src = (ROOT / "server.py").read_text()
        self.assertIn("    data = homepage_boot.inject(data, region_id, preview=assemble_preview)\n"
                      "    data = _boot_alert_coverage(data, region_id)", src)


class FreshwaterStaleAnswer(unittest.TestCase):
    """Ed t782u Q1: the 20-minute freshwater payload never presents an old alert answer as current."""
    def setUp(self):
        self.p = patch.object(freshwater, "datetime", wraps=datetime)
        self.dt = self.p.start()
        self.dt.now.side_effect = lambda tz=None: NOW if tz else NOW.replace(tzinfo=None)

    def tearDown(self):
        self.p.stop()

    def _ok(self, minutes_ago, items=()):
        return {"status": "ok", "items": list(items), "checkedAt": (NOW - timedelta(minutes=minutes_ago)).isoformat()}

    def test_failed_recheck_never_keeps_old_clear_as_ok(self):
        merged = freshwater.merge_verified({"alerts": self._ok(3)}, {"alerts": {"status": "unavailable", "items": []}})
        self.assertEqual(merged["alerts"]["status"], "unavailable")
        self.assertEqual(merged["alerts"]["coverage"], "unverified")
        self.assertNotIn("lastKnown", merged["alerts"], "an empty last-known list is never a Clear")

    def test_failed_recheck_keeps_old_warning_only_as_last_known(self):
        flood = {"event": "Flood Warning", "ends": "2026-12-07T08:00:00-05:00", "areas": "Wake"}
        merged = freshwater.merge_verified({"alerts": self._ok(40, [flood])}, {"alerts": {"status": "unavailable", "items": []}})
        al = merged["alerts"]
        self.assertEqual((al["status"], al["items"]), ("unavailable", []))
        self.assertEqual([i["event"] for i in al["lastKnown"]["items"]], ["Flood Warning"])
        self.assertEqual(al["lastKnown"]["retrievedAtET"], "1:20 PM ET")

    def test_successful_recheck_replaces(self):
        new = self._ok(0)
        self.assertIs(freshwater.merge_verified({"alerts": self._ok(3, [{"event": "X"}])}, {"alerts": new})["alerts"], new)

    def test_view_marks_old_answer_unverified_and_keeps_recent_one(self):
        with patch.object(freshwater, "_is_complete", return_value=True), patch.object(freshwater, "_in_flight", return_value=False), \
                patch.object(freshwater, "backoff_remaining", return_value=0):
            old = freshwater._view("falls-lake", {"alerts": self._ok(6)})["alerts"]
            recent = freshwater._view("falls-lake", {"alerts": self._ok(4)})["alerts"]
            untimed = freshwater._view("falls-lake", {"alerts": {"status": "ok", "items": []}})["alerts"]
        self.assertEqual((old["status"], old["coverage"]), ("unavailable", "unverified"))
        self.assertEqual(recent["status"], "ok")
        self.assertEqual(untimed["status"], "unavailable")

    def test_view_drops_product_that_ended_while_cached(self):
        ended = {"event": "Flood Advisory", "ends": "2026-12-06T13:58:00-05:00"}
        with patch.object(freshwater, "_is_complete", return_value=True), patch.object(freshwater, "_in_flight", return_value=False), \
                patch.object(freshwater, "backoff_remaining", return_value=0):
            al = freshwater._view("falls-lake", {"alerts": self._ok(2, [ended])})["alerts"]
        self.assertEqual((al["status"], al["items"]), ("ok", []))


class EndedWhileCached(unittest.TestCase):
    """Ed t782u Q2: a product that ends during the 5-minute fetch cache / 90 s assembled cache is not shown active."""
    def test_assembled_cache_hit_drops_ended_product(self):
        ended = {"event": "Small Craft Advisory", "ends": "2026-12-06T13:59:00-05:00"}
        live = {"event": "Gale Warning", "ends": "2026-12-06T23:00:00-05:00"}
        payload = {"ok": True, "alerts": {"status": "ok", "items": [ended, live], "zones": ZONES}}
        with patch.object(conditions, "_ASSEMBLED", {"crystal-coast": (NOW.timestamp(), payload)}), \
                patch("time.time", return_value=NOW.timestamp() + 30), \
                patch.object(conditions, "datetime", wraps=datetime) as dt:
            dt.now.side_effect = lambda tz=None: NOW
            st, out = conditions.assemble("crystal-coast")
        self.assertEqual(st, 200)
        self.assertEqual([i["event"] for i in out["alerts"]["items"]], ["Gale Warning"])
        self.assertEqual(len(payload["alerts"]["items"]), 2, "the cached payload is not mutated")
        html, cls = homepage_boot.render_alerts_html(out["alerts"])
        self.assertNotIn("Small Craft Advisory", html)


class OfficialLinks(unittest.TestCase):
    """Ed t782u Q4: alerts.weather.gov was decommissioned Dec 2, 2025 (NWS SCN 25-73); MHX is wrong for ILM/RAH regions."""
    def test_unavailable_links_point_to_weather_gov(self):
        self.assertEqual(homepage_boot.NWS_DETAILS, "https://www.weather.gov/alerts")
        self.assertEqual(server.ALERT_OFFICIAL_URL, "https://www.weather.gov/alerts")
        for rel in ("lake.js", "dashboard.js", "brief.py", "river_alerts.py", "conditions.py", "freshwater.py",
                    "server.py", "homepage_boot.py"):
            src = (ROOT / rel).read_text()
            self.assertNotIn("https://alerts.weather.gov", src, rel)   # decommissioned Dec 2, 2025 (NWS SCN 25-73)
            self.assertNotIn('"https://www.weather.gov/"', src, rel)   # the Active Alerts page, not the generic home
        dash = (ROOT / "dashboard.js").read_text()
        self.assertNotIn('class="al-link" href="https://www.weather.gov/mhx/"', dash)


if __name__ == "__main__":
    unittest.main()
