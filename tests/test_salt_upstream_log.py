"""Deterministic tests for the saltwater upstream diagnostic-logging proposal (Ed t776u).

Proves: required fields are logged; secrets are redacted; hooks do not change
returned bodies, rendered page bytes, or NWS alert get_json / alerts_block
results (including the stale-cache fallback path). No network. conditions.py
is not mutated; this file does not amend protected tests.
"""
from __future__ import annotations

import io
import json
import sys
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import conditions  # noqa: E402
import salt_upstream_log as sul  # noqa: E402


COOPS_WIND = (
    "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=wind"
    "&application=CoastalBrief&station=8654467&time_zone=gmt&units=english&format=json&date=latest"
)
NDBC_TXT = "https://www.ndbc.noaa.gov/data/realtime2/41025.txt"
NWS_ALERTS = "https://api.weather.gov/alerts/active?status=actual&zone=AMZ154,AMZ152,AMZ135,NCZ205"
WEATHERAPI_SECRET = "https://api.weatherapi.com/v1/radar.json?key=SUPERSECRETKEY123&q=34.7,-76.7"
SECRET_TOKEN = "https://example.test/data?token=abcDEF&station=8654467&product=wind"


_SAVED_HOOKS = {}


def setUpModule():
    # Importing server installs the production hooks. Keep them, and put them back when this module finishes, so
    # nothing here leaves stubbed conditions hooks behind for tests that run later in the same process
    # (e.g. the behavior-based tests.test_alert_safety_1206 install check).
    import server  # noqa: F401
    _SAVED_HOOKS.update(conditions._hooks)


def tearDownModule():
    conditions._hooks.update(_SAVED_HOOKS)


def _fields(line: str) -> dict:
    out = {}
    parts = line.split()
    if len(parts) < 4 or parts[0] != "salt" or parts[1] != "upstream":
        raise AssertionError("bad line: %r" % line)
    out["source"] = parts[2]
    out["duration"] = parts[3]
    for p in parts[4:]:
        if "=" in p:
            k, v = p.split("=", 1)
            out[k] = v
    return out


class Redaction(unittest.TestCase):
    def test_weatherapi_key_never_appears(self):
        line = sul.format_line(
            "weatherapi", 1.2, "miss", 200, result="ok",
            timeout=45, tries=3, attempts=1,
            detail=sul.detail_from_url(WEATHERAPI_SECRET),
        )
        self.assertNotIn("SUPERSECRETKEY123", line)
        self.assertNotIn("key=SUPER", line)
        self.assertNotIn("q=34.7", line)
        self.assertIn("redacted=key", line)
        self.assertIn("path=/v1/radar.json", line)
        self.assertIn("source=weatherapi" if False else "weatherapi", line)

    def test_token_and_userinfo_redacted(self):
        d = sul.detail_from_url(SECRET_TOKEN)
        self.assertNotIn("abcDEF", d)
        self.assertIn("redacted=key", d)
        self.assertIn("station=8654467", d)
        self.assertIn("product=wind", d)
        cred = sul.detail_from_url("https://user:hunter2@api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=wind&station=1")
        self.assertNotIn("hunter2", cred)
        self.assertNotIn("user:hunter2", cred)
        self.assertIn("redacted=key", cred)

    def test_preview_and_github_tokens_redacted(self):
        for url in (
            "https://example.test/?preview_key=local-secret-value",
            "https://example.test/?GITHUB_TOKEN=ghp_notareal",
            "https://example.test/?api_key=xyz&product=wind",
        ):
            d = sul.detail_from_url(url)
            self.assertNotIn("local-secret-value", d)
            self.assertNotIn("ghp_notareal", d)
            self.assertNotIn("xyz", d)
            self.assertIn("redacted=key", d)

    def test_log_event_strips_unsafe_detail(self):
        lines = []
        sul.set_sink(lines)
        try:
            sul.log_event(
                source="weatherapi", duration=0.1, cache="miss", status=200,
                detail="key=SUPERSECRETKEY123 path=/v1/radar.json",
            )
        finally:
            sul.set_sink(None)
        self.assertEqual(len(lines), 1)
        self.assertNotIn("SUPERSECRETKEY123", lines[0])
        self.assertIn("redacted=key", lines[0])

    def test_classify(self):
        self.assertEqual(sul.classify(COOPS_WIND), "coops")
        self.assertEqual(sul.classify(NDBC_TXT), "ndbc")
        self.assertEqual(sul.classify(NWS_ALERTS), "nws")
        self.assertEqual(sul.classify(WEATHERAPI_SECRET), "weatherapi")
        self.assertEqual(sul.classify("https://waterservices.usgs.gov/nwis/iv?sites=1"), "usgs")


class LoggedFields(unittest.TestCase):
    def setUp(self):
        self.lines = []
        sul.set_sink(self.lines)
        sul.set_enabled(True)
        self._mem = {}

    def tearDown(self):
        sul.set_sink(None)
        conditions.install(lambda u: None, lambda u: None, lambda *a, **k: None, lambda u: (502, "t", b""))

    def _install(self, fetch, cache=None, stale=None):
        cache = cache or {}
        def cache_get(url):
            hit = cache.get(url)
            return (200, "application/json", hit) if hit is not None else None
        def cache_any(url):
            hit = (stale or {}).get(url)
            return (200, "application/json", hit) if hit is not None else None
        def cache_put(url, ttl, body, ctype="application/octet-stream"):
            cache[url] = body
        hooks = sul.wrap_hooks(cache_get, cache_any, cache_put, fetch, timeout=45, tries=2)
        conditions.install(*hooks)
        return cache

    def test_hit_miss_stale_and_required_fields(self):
        def fetch(url):
            if "alerts" in url:
                return 502, "text/plain", b"upstream error"
            return 200, "application/json", b'{"ok":true}'

        cache = {NDBC_TXT: b"station-file"}
        stale = {NWS_ALERTS: b'{"features":[]}'}
        self._install(fetch, cache=cache, stale=stale)

        self.assertEqual(conditions.get_json(NDBC_TXT, 60), b"station-file")
        self.assertEqual(conditions.get_json(COOPS_WIND, 60), b'{"ok":true}')
        self.assertEqual(conditions.get_json(NWS_ALERTS, 60), b'{"features":[]}')

        kinds = [_fields(l) for l in self.lines]
        by = {f["source"] + ":" + f["cache"]: f for f in kinds}
        self.assertIn("ndbc:hit", by)
        self.assertIn("coops:miss", by)
        self.assertIn("nws:stale", by)

        hit = by["ndbc:hit"]
        self.assertEqual(hit["status"], "200")
        self.assertEqual(hit["result"], "ok")
        self.assertEqual(hit["timeout"], "-")
        self.assertEqual(hit["tries"], "-")
        self.assertEqual(hit["attempts"], "-")
        self.assertEqual(hit["station"], "41025")
        self.assertRegex(hit["duration"], r"^\d+\.\d{3}s$")

        miss = by["coops:miss"]
        self.assertEqual(miss["status"], "200")
        self.assertEqual(miss["timeout"], "45s")
        self.assertEqual(miss["tries"], "2")
        self.assertEqual(miss["product"], "wind")
        self.assertEqual(miss["station"], "8654467")

        stale_f = by["nws:stale"]
        self.assertEqual(stale_f["status"], "502")
        self.assertEqual(stale_f["kind"], "alerts")
        self.assertEqual(stale_f["timeout"], "45s")
        self.assertEqual(stale_f["tries"], "2")
        self.assertIn("zone", stale_f)

        # Failed fetch + no stale copy logs cache=miss (not a silent ok).
        self.lines.clear()
        self._install(lambda u: (504, "t", b""), cache={}, stale={})
        self.assertIsNone(conditions.get_json(COOPS_WIND, 60))
        f = _fields(self.lines[0])
        self.assertEqual(f["cache"], "miss")
        self.assertEqual(f["status"], "504")

    def test_retry_attempts_recorded_through_fetch_url(self):
        import server

        calls = {"n": 0}

        def fake_open(req, timeout=None):
            calls["n"] += 1
            self.assertEqual(timeout, 45)
            if calls["n"] == 1:
                raise HTTPError(req.full_url, 503, "unavailable", hdrs=None, fp=io.BytesIO(b"no"))
            class Resp:
                status = 200
                headers = {"Content-Type": "application/json"}
                def read(self):
                    return b'{"ok":true}'
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    return False
            return Resp()

        self.lines.clear()
        def fetch(url):
            return server.fetch_url(url, tries=2, timeout=45, backoff=0)
        self._install(fetch, cache={})
        with mock.patch("server.urlopen", fake_open):
            body = conditions.get_json(COOPS_WIND, 60)
        self.assertEqual(body, b'{"ok":true}')
        self.assertEqual(calls["n"], 2)
        f = _fields(self.lines[0])
        self.assertEqual(f["attempts"], "2")
        self.assertEqual(f["tries"], "2")
        self.assertEqual(f["timeout"], "45s")
        self.assertEqual(f["cache"], "miss")
        self.assertEqual(f["status"], "200")
        self.assertEqual(f["source"], "coops")

    def test_timeout_result_label(self):
        import server
        def fake_open(req, timeout=None):
            raise TimeoutError("timed out")
        def fetch(url):
            return server.fetch_url(url, tries=2, timeout=45, backoff=0)
        self._install(fetch, cache={})
        with mock.patch("server.urlopen", fake_open):
            status, _ct, _body = server.fetch_url(NDBC_TXT, tries=2, timeout=45, backoff=0)
        # The hook wrapper logs on conditions.get_json; call that too.
        self.lines.clear()
        with mock.patch("server.urlopen", fake_open):
            self.assertIsNone(conditions.get_json(NDBC_TXT, 60))
        f = _fields(self.lines[0])
        self.assertEqual(f["result"], "timeout")
        self.assertEqual(f["status"], "502")
        self.assertEqual(f["attempts"], "2")
        self.assertEqual(f["source"], "ndbc")
        self.assertEqual(status, 502)


class BehaviourUnchanged(unittest.TestCase):
    def setUp(self):
        self.lines = []
        sul.set_sink(self.lines)
        sul.set_enabled(True)
        self._saved = dict(conditions._hooks)

    def tearDown(self):
        sul.set_sink(None)
        conditions._hooks.update(self._saved)
        conditions._ASSEMBLED.clear()

    def _bodies(self):
        now = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
        stamp = now.strftime("%Y %m %d %H %M")
        ndbc = (
            "#YY  MM DD hh mm WDIR WSPD GST  WVHT  DPD   APD  MWD  PRES  ATMP  WTMP  DEWP  VIS  PTDY  TIDE\n"
            "#yr  mo dy hr mn degT m/s  m/s     m   sec   sec degT   hPa  degC  degC  degC   mi    hPa    ft\n"
            "%s  270  5.0  6.0    1.0    8   6.0  270 1015.0  15.0  16.0    MM   MM    MM    MM\n"
        ) % stamp
        spec = (
            "#YY  MM DD hh mm WVHT SwH SwP SwD WWH WWP WWD STEEPNESS APD MWD\n"
            "#yr  mo dy hr mn    m   m sec  -    m sec  -         - sec degT\n"
            "%s  1.0 0.6  8  W  0.4  4  W      N/A 6.0 270\n"
        ) % stamp
        coops = json.dumps({"data": [{"t": "2026-12-06 18:00", "v": "62.0", "s": "8.0", "g": "10.0", "d": "45"}]}).encode()
        preds = json.dumps({"predictions": [
            {"t": "2026-12-06 11:35", "v": "0.30", "type": "L"},
            {"t": "2026-12-06 17:50", "v": "3.10", "type": "H"},
        ]}).encode()
        wl = json.dumps({"data": [{"t": "2026-12-06 18:00", "v": "1.80"}]}).encode()
        fc = json.dumps({"properties": {"updateTime": "2026-12-06T18:00:00+00:00", "periods": [
            {"name": "This Afternoon", "startTime": "2026-12-06T13:00:00-05:00", "isDaytime": True,
             "temperature": 58, "temperatureUnit": "F", "windSpeed": "10 mph", "windDirection": "W",
             "shortForecast": "Sunny", "probabilityOfPrecipitation": {"value": 0},
             "detailedForecast": "Sunny."}
        ]}}).encode()
        marine = json.dumps({"properties": {"updated": "2026-12-06T18:00:00+00:00", "periods": [
            {"name": "Tonight", "detailedForecast": "South winds 10 kt."}
        ]}}).encode()
        alerts = json.dumps({"features": []}).encode()
        obs = json.dumps({"properties": {
            "timestamp": "2026-12-06T18:00:00+00:00",
            "temperature": {"value": 15.0, "unitCode": "wmoUnit:degC"},
        }}).encode()

        def fetch(url):
            if "ndbc.noaa.gov" in url and url.endswith(".spec"):
                return 200, "text/plain", spec.encode()
            if "ndbc.noaa.gov" in url:
                return 200, "text/plain", ndbc.encode()
            if "product=predictions" in url:
                return 200, "application/json", preds
            if "product=water_level" in url:
                return 200, "application/json", wl
            if "api.weather.gov/alerts" in url:
                return 200, "application/json", alerts
            if "/forecast" in url and "gridpoints" in url:
                return 200, "application/json", fc
            if "/zones/coastal/" in url:
                return 200, "application/json", marine
            if "/observations/latest" in url:
                return 200, "application/json", obs
            if "tidesandcurrents.noaa.gov" in url:
                return 200, "application/json", coops
            return 200, "application/json", b"{}"
        return fetch

    def _run(self, wrap: bool):
        fetch = self._bodies()
        store = {}
        def cache_get(url):
            body = store.get(url)
            return (200, "application/octet-stream", body) if body is not None else None
        def cache_any(url):
            return cache_get(url)
        def cache_put(url, ttl, body, ctype="application/octet-stream"):
            store[url] = body
        if wrap:
            hooks = sul.wrap_hooks(cache_get, cache_any, cache_put, fetch, timeout=45, tries=2)
        else:
            hooks = (cache_get, cache_any, cache_put, fetch)
        conditions.install(*hooks)
        conditions._ASSEMBLED.clear()
        frozen = datetime(2026, 12, 6, 18, 5, tzinfo=timezone.utc)
        class _DT(datetime):
            @classmethod
            def now(cls, tz=None):
                return frozen if tz is None else frozen.astimezone(tz)
        with mock.patch("conditions.datetime", _DT):
            status, payload = conditions.assemble("hatteras")
        self.assertEqual(status, 200)
        # Stable comparison: drop only the assemble clock, which we froze anyway.
        blob = json.dumps(payload, sort_keys=True, default=str).encode()
        import signature_helm
        import helm_phase1
        import launch_flags
        # Render from the same payload. Featured / Catch Wall rotation is
        # patched off so the comparison is about logging, not photo clocks.
        with mock.patch.object(signature_helm, "_salt", lambda rid: payload), \
             mock.patch.object(helm_phase1, "wi_home_states", lambda rid: ({"salt_payload": payload}, None)), \
             mock.patch.object(signature_helm, "featured_block", lambda rid: ("", "")), \
             mock.patch.object(signature_helm, "showcase_block", lambda *a, **k: ""), \
             mock.patch.object(launch_flags, "whats_biting_public", lambda: False):
            page = helm_phase1.home_page("hatteras", public=True)
        return blob, page, list(self.lines)

    def test_assemble_and_page_bytes_identical_with_logging_on(self):
        self.lines.clear()
        sul.set_enabled(False)
        blob_off, page_off, lines_off = self._run(wrap=False)
        self.assertEqual(lines_off, [])
        sul.set_enabled(True)
        self.lines.clear()
        blob_on, page_on, lines_on = self._run(wrap=True)
        self.assertGreater(len(lines_on), 5)
        self.assertTrue(all(l.startswith("salt upstream ") for l in lines_on))
        self.assertEqual(blob_off, blob_on)
        self.assertEqual(page_off, page_on)
        self.assertTrue(page_on.startswith(b"<!doctype html>") or page_on.startswith(b"<!") or b"<html" in page_on.lower())
        # Logging stays on stderr/sink only.
        self.assertNotIn(b"salt upstream", page_on)

    def test_hook_return_values_identical(self):
        body = b'{"ok":true}'
        calls = []
        def fetch(url):
            calls.append(url)
            return 200, "application/json", body
        store = {}
        def raw_get(url):
            return (200, "application/json", store[url]) if url in store else None
        def raw_any(url):
            return raw_get(url)
        def raw_put(url, ttl, body, ctype="application/octet-stream"):
            store[url] = body
        wget, wany, wput, wfetch = sul.wrap_hooks(raw_get, raw_any, raw_put, fetch, timeout=45, tries=2)
        self.assertEqual(wfetch(COOPS_WIND), fetch(COOPS_WIND) if False else (200, "application/json", body))
        self.assertEqual(wget(COOPS_WIND), None)
        # After put, both raw and wrapped hit.
        wput(COOPS_WIND, 60, body)
        self.assertEqual(wget(COOPS_WIND), raw_get(COOPS_WIND))
        self.assertEqual(wany(COOPS_WIND), raw_any(COOPS_WIND))




class AlertResultsUnchanged(unittest.TestCase):
    """Logging must not change which alert body is returned or how alerts_block
    reports status. This pins 12ac481 behaviour, including the current stale
    fallback (expired cache served as a successful body)."""

    ALERT_URL = NWS_ALERTS
    FRESH = json.dumps({"features": [{
        "properties": {
            "event": "Small Craft Advisory", "headline": "SCA", "severity": "Moderate",
            "areaDesc": "Hatteras Coastal Waters", "onset": "2026-12-06T12:00:00-05:00",
            "ends": "2026-12-06T19:00:00-05:00", "senderName": "NWS Newport/Morehead City",
            "status": "Actual", "messageType": "Alert",
            "geocode": {"UGC": ["AMZ154"]},
        }
    }]}).encode()
    STALE = json.dumps({"features": [{
        "properties": {
            "event": "Coastal Flood Watch", "headline": "CFW (cached)", "severity": "Severe",
            "areaDesc": "Hatteras Coastal Waters", "onset": "2026-12-05T06:00:00-05:00",
            "ends": "2026-12-05T18:00:00-05:00", "senderName": "NWS Newport/Morehead City",
            "status": "Actual", "messageType": "Alert",
            "geocode": {"UGC": ["AMZ154"]},
        }
    }]}).encode()
    ZONES = ["AMZ154", "AMZ152", "AMZ135", "NCZ205"]

    def setUp(self):
        self._saved = dict(conditions._hooks)
        sul.set_enabled(True)

    def tearDown(self):
        sul.set_sink(None)
        conditions._hooks.update(self._saved)

    def _run(self, wrap, fetch, fresh=None, stale=None):
        lines = []
        sul.set_sink(lines)
        fresh = dict(fresh or {})
        stale = dict(stale or {})
        def cache_get(url):
            b = fresh.get(url)
            return (200, "application/json", b) if b is not None else None
        def cache_any(url):
            b = stale.get(url)
            return (200, "application/json", b) if b is not None else None
        def cache_put(url, ttl, body, ctype="application/octet-stream"):
            fresh[url] = body
        hooks = (cache_get, cache_any, cache_put, fetch)
        if wrap:
            hooks = sul.wrap_hooks(*hooks, timeout=45, tries=2)
        conditions.install(*hooks)
        raw = conditions.get_json(self.ALERT_URL, conditions.TTL_ALERTS)
        block = conditions.alerts_block(list(self.ZONES))
        return raw, block, list(lines)

    def test_alert_get_json_and_block_identical_with_logging_on_or_off(self):
        cases = {
            "fresh_hit": dict(
                fetch=lambda u: (_ for _ in ()).throw(AssertionError("fetch must not run on a fresh hit")),
                fresh={self.ALERT_URL: self.FRESH}, stale={},
            ),
            "miss_ok": dict(
                fetch=lambda u: (200, "application/json", self.FRESH),
                fresh={}, stale={},
            ),
            "stale_fallback": dict(
                fetch=lambda u: (502, "text/plain", b"upstream error"),
                fresh={}, stale={self.ALERT_URL: self.STALE},
            ),
            "fail_no_cache": dict(
                fetch=lambda u: (504, "text/plain", b""),
                fresh={}, stale={},
            ),
        }
        for name, kw in cases.items():
            off_raw, off_block, off_lines = self._run(False, **kw)
            on_raw, on_block, on_lines = self._run(True, **kw)
            self.assertEqual(off_lines, [])
            self.assertEqual(off_raw, on_raw, name)
            self.assertEqual(off_block, on_block, name)
            self.assertGreaterEqual(len(on_lines), 1, name)

        # Spell out the stale-fallback contract on 12ac481: the expired copy is
        # returned, and alerts_block still reports status "ok" with those items.
        raw, block, lines = self._run(
            True,
            fetch=lambda u: (502, "text/plain", b"upstream error"),
            fresh={}, stale={self.ALERT_URL: self.STALE},
        )
        self.assertEqual(raw, self.STALE)
        self.assertEqual(block["status"], "ok")
        self.assertEqual(block["items"][0]["event"], "Coastal Flood Watch")
        f = _fields(lines[0])
        self.assertEqual(f["source"], "nws")
        self.assertEqual(f["cache"], "stale")
        self.assertEqual(f["status"], "502")
        self.assertEqual(f["kind"], "alerts")

        raw_miss, block_miss, lines_miss = self._run(
            True,
            fetch=lambda u: (504, "text/plain", b""),
            fresh={}, stale={},
        )
        self.assertIsNone(raw_miss)
        self.assertEqual(block_miss, {"status": "unavailable", "items": []})
        self.assertEqual(_fields(lines_miss[0])["cache"], "miss")

class VolumeAndSafety(unittest.TestCase):
    def test_logging_errors_do_not_break_fetch(self):
        def bad_sink(line):
            raise RuntimeError("sink failed")
        sul.set_sink(bad_sink)
        try:
            sul.log_event(url=COOPS_WIND, duration=1, cache="miss", status=200)
        finally:
            sul.set_sink(None)
        # If we got here, log_event swallowed the sink error.

    def test_one_line_per_get_json(self):
        lines = []
        sul.set_sink(lines)
        try:
            store = {}
            def fetch(url):
                return 200, "application/json", b"{}"
            def cache_get(url):
                return (200, "application/json", store[url]) if url in store else None
            def cache_any(url):
                return None
            def cache_put(url, ttl, body, ctype="application/octet-stream"):
                store[url] = body
            conditions.install(*sul.wrap_hooks(cache_get, cache_any, cache_put, fetch, timeout=45, tries=2))
            conditions.get_json(COOPS_WIND, 60)
            conditions.get_json(COOPS_WIND, 60)
        finally:
            sul.set_sink(None)
        self.assertEqual(len(lines), 2)
        self.assertEqual(_fields(lines[0])["cache"], "miss")
        self.assertEqual(_fields(lines[1])["cache"], "hit")


if __name__ == "__main__":
    unittest.main()


class BaselineHookComposition(unittest.TestCase):
    """Port to 6ccdd49: the production install passes server.cache_get_any_except_alerts
    (stale NWS alert answers are never returned). Logging must pass that through
    unchanged and label the outcome cache=miss, never cache=stale."""

    def setUp(self):
        import server
        self.server = server
        self._saved = dict(conditions._hooks)
        self.lines = []
        sul.set_sink(self.lines)

    def tearDown(self):
        sul.set_sink(None)
        conditions._hooks.update(self._saved)

    def _hooks(self, wrap, expired):
        def cache_get(url):
            return None
        def cache_any(url):
            b = expired.get(url)
            return (200, "application/json", b) if b is not None else None
        def cache_put(url, ttl, body, ctype="application/octet-stream"):
            pass
        any_hook = lambda url: None if self.server._is_nws_alerts_url(url) else cache_any(url)
        fetch = lambda url: (502, "text/plain", b"upstream error")
        hooks = (cache_get, any_hook, cache_put, fetch)
        return sul.wrap_hooks(*hooks, timeout=45, tries=2) if wrap else hooks

    def test_production_install_uses_except_alerts_inside_wrap(self):
        src = (ROOT / "server.py").read_text()
        i = src.index("conditions.install(*salt_upstream_log.wrap_hooks(")
        block = src[i:src.index("))", i)]
        self.assertIn("cache_get_any_except_alerts", block)

    def test_stale_alert_excluded_and_logged_as_miss_logging_on_or_off(self):
        alert = NWS_ALERTS
        obs = COOPS_WIND
        expired = {alert: b'{"features":[{"properties":{"event":"Small Craft Advisory"}}]}', obs: b'{"data":[]}'}
        out = {}
        for wrap in (False, True):
            self.lines.clear()
            conditions.install(*self._hooks(wrap, expired))
            a = conditions.get_json(alert, conditions.TTL_ALERTS)
            a_lines = list(self.lines)
            self.lines.clear()
            o = conditions.get_json(obs, 60)
            o_lines = list(self.lines)
            out[wrap] = (a, o, a_lines, o_lines)
        self.assertIsNone(out[False][0])
        self.assertEqual(out[False][0], out[True][0])          # alert: excluded either way
        self.assertEqual(out[False][1], out[True][1])          # non-alert: stale copy either way
        self.assertEqual(out[True][1], b'{"data":[]}')
        self.assertEqual(_fields(out[True][2][0])["cache"], "miss")
        self.assertEqual(_fields(out[True][3][0])["cache"], "stale")


USGS_IV = "https://waterservices.usgs.gov/nwis/iv/?sites=02089000&parameterCd=00060&format=json"


class FreshwaterNotMislabeled(unittest.TestCase):
    """Ed t820u Priority 2: freshwater shares conditions._hooks with saltwater but has its own
    "freshwater upstream" log line. Its cache lookups must never be written as "salt upstream" events,
    while saltwater lookups of the very same URL are still logged."""

    def setUp(self):
        import freshwater
        self.fw = freshwater
        self._saved = dict(conditions._hooks)
        self._saved_fetch = freshwater._FETCH
        self.lines = []
        sul.set_sink(self.lines)
        self.store = {USGS_IV: b'{"value":{"timeSeries":[]}}'}
        self.stale = {}
        self.fetch_calls = []

    def tearDown(self):
        sul.set_sink(None)
        conditions._hooks.update(self._saved)
        self.fw._FETCH = self._saved_fetch

    def _install(self, fetch_status=200):
        def cache_get(url):
            b = self.store.get(url)
            return (200, "application/json", b) if b is not None else None

        def cache_any(url):
            b = self.stale.get(url)
            return (200, "application/json", b) if b is not None else None

        def cache_put(url, ttl, body, ctype="application/octet-stream"):
            self.store[url] = body

        def fetch(url, timeout=None, tries=None):
            self.fetch_calls.append(url)
            return fetch_status, "application/json", (b'{"fresh":1}' if fetch_status == 200 else b"upstream error")

        conditions.install(*sul.wrap_hooks(cache_get, cache_any, cache_put, lambda u: fetch(u), timeout=45, tries=2))
        return fetch

    def _salt_lines(self):
        return [l for l in self.lines if l.startswith("salt upstream")]

    def test_freshwater_cache_hit_with_bounded_fetch_not_logged(self):
        self.fw.install_fetch(self._install())
        body = self.fw._get_body(USGS_IV, 300)
        self.assertEqual(body, b'{"value":{"timeSeries":[]}}')
        self.assertEqual(self._salt_lines(), [])
        self.assertEqual(self.fetch_calls, [])           # a hit makes no upstream request

    def test_freshwater_cache_hit_through_conditions_path_not_logged(self):
        self._install()
        self.fw._FETCH = None                            # freshwater falls back to conditions.get_json
        body = self.fw._get_body(USGS_IV, 300)
        self.assertEqual(body, b'{"value":{"timeSeries":[]}}')
        self.assertEqual(self._salt_lines(), [])

    def test_same_url_requested_by_saltwater_is_still_logged(self):
        self._install()
        self.assertEqual(conditions.get_json(USGS_IV, 300), b'{"value":{"timeSeries":[]}}')
        lines = self._salt_lines()
        self.assertEqual(len(lines), 1)
        f = _fields(lines[0])
        self.assertEqual((f["source"], f["cache"], f["status"]), ("usgs", "hit", "200"))

    def test_freshwater_miss_and_stale_fallback_not_logged_and_bodies_unchanged(self):
        fetch = self._install(fetch_status=502)
        self.fw.install_fetch(fetch)
        self.store.clear()
        self.stale[USGS_IV] = b'{"stale":1}'
        self.assertEqual(self.fw._get_body(USGS_IV, 300), b'{"stale":1}')   # stale copy still served
        self.assertEqual(self._salt_lines(), [])
        self.assertTrue(self.fetch_calls and set(self.fetch_calls) == {USGS_IV})   # freshwater's own retry policy

    def test_freshwater_success_body_identical_logging_on_or_off(self):
        out = []
        for enabled in (True, False):
            sul.set_enabled(enabled)
            try:
                self.store.clear()
                self.fw.install_fetch(self._install())
                out.append(self.fw._get_body(USGS_IV, 300))
            finally:
                sul.set_enabled(True)
        self.assertEqual(out[0], out[1])
        self.assertEqual(out[0], b'{"fresh":1}')
        self.assertEqual(self._salt_lines(), [])

    def test_frame_inspection_failure_logs_as_before(self):
        self._install()
        orig = sul.sys._getframe

        def boom(*a, **k):
            raise ValueError("no frames")
        sul.sys._getframe = boom
        try:
            self.assertFalse(sul._called_from_freshwater())
        finally:
            sul.sys._getframe = orig
        self.assertFalse(sul._called_from_freshwater(max_depth=0))

    def test_nonfreshwater_thread_is_logged(self):
        self._install()
        t = threading.Thread(target=lambda: conditions.get_json(USGS_IV, 300))
        t.start()
        t.join()
        self.assertEqual(len(self._salt_lines()), 1)



# ---- Ed t823u Priority 3-C (Dec 10, 2026): narrowly scoped corrections ----
FW_FORECAST_CFG = {"label": "Falls Lake Dam", "lat": 35.9411, "lon": -78.5833, "gridId": "RAH", "gridX": 76,
                   "gridY": 65, "office": "NWS Raleigh (RAH)"}
FW_FORECAST_URL = "https://api.weather.gov/gridpoints/RAH/76,65/forecast"
FW_FORECAST_BODY = json.dumps({"properties": {"updateTime": "2026-12-10T12:00:00+00:00", "periods": [
    {"name": "Tonight", "startTime": "2026-12-10T18:00:00-05:00", "isDaytime": False, "temperature": 38,
     "temperatureUnit": "F", "windSpeed": "5 mph", "windDirection": "NW", "shortForecast": "Rain",
     "probabilityOfPrecipitation": {"value": 60}, "detailedForecast": "Rain likely."}]}}).encode()


class _HookFixture(unittest.TestCase):
    def setUp(self):
        import freshwater
        self.fw = freshwater
        self._saved = dict(conditions._hooks)
        self._saved_fetch = freshwater._FETCH
        self.lines = []
        sul.set_sink(self.lines)
        self.store, self.stale, self.fetch_calls = {}, {}, []
        self.fetch_status, self.fetch_body, self.fetch_raises = 200, FW_FORECAST_BODY, None

    def tearDown(self):
        sul.set_sink(None)
        sul.set_enabled(True)
        conditions._hooks.update(self._saved)
        self.fw._FETCH = self._saved_fetch

    def _install(self):
        def cache_get(url):
            b = self.store.get(url)
            return (200, "application/json", b) if b is not None else None

        def cache_any(url):
            b = self.stale.get(url)
            return (200, "application/json", b) if b is not None else None

        def cache_put(url, ttl, body, ctype="application/octet-stream"):
            self.store[url] = body

        def fetch(url):
            self.fetch_calls.append(url)
            if self.fetch_raises:
                raise self.fetch_raises
            return self.fetch_status, "application/json", (self.fetch_body if self.fetch_status == 200 else b"upstream error")

        conditions.install(*sul.wrap_hooks(cache_get, cache_any, cache_put, fetch, timeout=45, tries=2))

    def _prefixed(self, prefix):
        return [l for l in self.lines if l.startswith(prefix + " upstream ")]


class FreshwaterPoolNotLabelledSalt(_HookFixture):
    """Lake NWS forecast misses (conditions.forecast_block run on freshwater's own pool threads, where no
    freshwater frame is on the stack) are labelled freshwater-conditions, never salt."""

    def _fc_on(self, executor):
        return executor.submit(conditions.forecast_block, FW_FORECAST_CFG).result(timeout=10)

    def test_lake_forecast_miss_on_freshwater_pool_is_not_salt(self):
        self._install()
        out = self._fc_on(self.fw._pool())
        self.assertEqual(out["status"], "ok")
        self.assertEqual(self._prefixed("salt"), [])
        fresh = self._prefixed("freshwater-conditions")
        self.assertEqual(len(fresh), 1)
        self.assertIn(" nws ", fresh[0])
        self.assertIn("cache=miss", fresh[0])
        self.assertIn("grid=RAH/76,65", fresh[0])

    def test_lake_forecast_stale_fallback_on_freshwater_pool_is_not_salt(self):
        self._install()
        self.fetch_status = 503
        self.stale[FW_FORECAST_URL] = FW_FORECAST_BODY
        out = self._fc_on(self.fw._pool())
        self.assertEqual(out["status"], "ok")            # stale copy still used exactly as before
        self.assertEqual(self._prefixed("salt"), [])
        fresh = self._prefixed("freshwater-conditions")
        self.assertEqual(len(fresh), 1)
        self.assertIn("cache=stale", fresh[0])
        self.assertIn("status=503", fresh[0])

    def test_lake_forecast_hit_on_freshwater_pool_is_not_salt(self):
        self._install()
        self.store[FW_FORECAST_URL] = FW_FORECAST_BODY
        self._fc_on(self.fw._pool())
        self.assertEqual(self._prefixed("salt"), [])
        self.assertEqual(self.fetch_calls, [])

    def test_same_forecast_on_a_saltwater_thread_pool_is_still_salt(self):
        from concurrent.futures import ThreadPoolExecutor
        self._install()
        with ThreadPoolExecutor(max_workers=1) as ex:
            out = self._fc_on(ex)
        self.assertEqual(out["status"], "ok")
        salt = self._prefixed("salt")
        self.assertEqual(len(salt), 1)
        self.assertEqual(self._prefixed("freshwater-conditions"), [])
        self.assertEqual(_fields(salt[0])["source"], "nws")

    def test_freshwater_conditions_path_miss_is_not_salt(self):
        self._install()
        self.fw._FETCH = None                            # freshwater falls back to conditions.get_json
        self.fetch_body = b'{"value":{"timeSeries":[]}}'
        self.assertEqual(self.fw._get_body(USGS_IV, 300), b'{"value":{"timeSeries":[]}}')
        self.assertEqual(self._prefixed("salt"), [])

    def test_forecast_payload_identical_logging_on_or_off(self):
        out = []
        for enabled in (True, False):
            sul.set_enabled(enabled)
            self.store.clear()
            self._install()
            out.append(self._fc_on(self.fw._pool()))
        sul.set_enabled(True)
        self.assertEqual(out[0], out[1])

    def test_pool_detection_failure_logs_as_salt(self):
        self._install()
        with mock.patch.object(sul, "_on_freshwater_pool_thread", side_effect=RuntimeError("x")):
            self.assertEqual(sul._freshwater_scope(), sul.SCOPE_SALT)
        with mock.patch.dict(sys.modules, {"freshwater": None}):
            self.assertFalse(sul._on_freshwater_pool_thread())


SENTINEL_KEY = "WAKEYSENTINEL0xC0FFEE"
SENTINEL_TOKEN = "TOKSENTINEL7781"
SENTINEL_PASS = "hunter2sentinel"
SENTINEL_PATH = "pathsecretSENTINEL55"
SENTINEL_IP = "203.0.113.77"
SENTINEL_UA = "Mozilla/5.0 (SentinelOS)"
SENTINEL_MAIL = "angler.sentinel@example.com"
HOSTILE_URLS = (
    "https://api.weatherapi.com/v1/radar.json?key=%s&q=34.7,-76.7" % SENTINEL_KEY,
    "https://api.weatherapi.com/v1/forecast.json?q=35,-78&key=%s" % SENTINEL_KEY,
    "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=wind&station=8651370&api_key=%s" % SENTINEL_KEY,
    "https://api.weather.gov/alerts/active?zone=AMZ154&access_token=%s" % SENTINEL_TOKEN,
    "https://user:%s@www.ndbc.noaa.gov/data/realtime2/41025.txt" % SENTINEL_PASS,
    "https://unknown.example/%s/feed.json?station=8651370" % SENTINEL_PATH,
    "https://unknown.example/data/realtime2/%s.txt" % SENTINEL_PATH,
    "https://unknown.example/gridpoints/%s/1,2/forecast" % SENTINEL_PATH,
    "http://%s/api/obs?product=wind" % SENTINEL_IP,
    "http://%s:8080/%s" % (SENTINEL_IP, SENTINEL_PATH),
    "https://api.weather.gov/alerts/active?zone=AMZ154&station=%s" % SENTINEL_UA.replace(" ", "%20"),
    "https://api.weather.gov/alerts/active?zone=AMZ154&station=%s" % SENTINEL_MAIL,
    "https://api.weather.gov/alerts/active?zone=AMZ154&station=%s" % SENTINEL_IP,
    "https://api.weather.gov/alerts/active?Authorization=Bearer%%20%s&zone=AMZ154" % SENTINEL_TOKEN,
    "https://api.weather.gov/alerts/active?preview_key=%s&github_token=%s" % (SENTINEL_KEY, SENTINEL_TOKEN),
    "https://waterservices.usgs.gov/nwis/iv/?sites=02089000&client_secret=%s" % SENTINEL_KEY,
)
SENTINELS = (SENTINEL_KEY, SENTINEL_TOKEN, SENTINEL_PASS, SENTINEL_PATH, SENTINEL_IP, "Mozilla", "SentinelOS",
             SENTINEL_MAIL, "angler.sentinel")


class DiagnosticRecordsCarryNoSensitiveData(_HookFixture):
    """No credential, token, API key (incl. WeatherAPI key=), sensitive query value, unknown-host path,
    IP address, user agent or e-mail address appears in any emitted record or on stderr, on the hit, miss,
    stale, HTTP-error and exception paths."""

    def _assert_clean(self, text):
        for s in SENTINELS:
            self.assertNotIn(s, text)
        self.assertNotIn("@", text)
        self.assertNotIn("://", text)
        self.assertIsNone(sul._IPV4.search(text), text)

    def test_unknown_host_logs_host_class_only(self):
        for url in HOSTILE_URLS[5:10]:
            d = sul.detail_from_url(url)
            self.assertIn("path=redacted", d, url)
            self.assertIn("host=other", d, url)
            self._assert_clean(d)

    def test_known_host_detail_unchanged(self):
        self.assertEqual(sul.detail_from_url(NDBC_TXT), "station=41025 file=txt")
        self.assertEqual(sul.detail_from_url("https://api.weather.gov/gridpoints/MHX/93,86/forecast"),
                         "kind=forecast grid=MHX/93,86")
        self.assertIn("path=/mdapi/prod/webapi/stations/8651370.json",
                      sul.detail_from_url("https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/8651370.json"))
        self.assertIn("zone=AMZ154,AMZ152,AMZ135,NCZ205", sul.detail_from_url(NWS_ALERTS))

    def test_unsafe_allowlisted_values_are_dropped(self):
        for url in HOSTILE_URLS[10:13]:
            d = sul.detail_from_url(url)
            self.assertIn("zone=AMZ154", d)
            self.assertNotIn("station=", d)
            self._assert_clean(d)

    def test_every_path_through_the_hooks_emits_no_sensitive_data(self):
        err = io.StringIO()
        with mock.patch.dict("os.environ", {"WEATHERAPI_KEY": SENTINEL_KEY, "PREVIEW_KEY": SENTINEL_TOKEN}), \
                mock.patch.object(sys, "stderr", err):
            sul.set_sink(None)                            # real stderr path, captured
            for mode in ("miss", "hit", "stale", "http", "raise"):
                self.store.clear()
                self.stale.clear()
                self.fetch_raises = URLError("boom %s" % SENTINEL_IP) if mode == "raise" else None
                self.fetch_status = 503 if mode in ("stale", "http") else 200
                self._install()
                for url in HOSTILE_URLS:
                    if mode == "hit":
                        self.store[url] = b"{}"
                    if mode == "stale":
                        self.stale[url] = b"{}"
                    try:
                        conditions.get_json(url, 60)
                    except Exception:
                        pass
        text = err.getvalue()
        self.assertGreaterEqual(text.count("salt upstream"), len(HOSTILE_URLS) * 4)
        self._assert_clean(text)
        self.assertNotIn("q=34.7", text)

    def test_log_event_backstop_redacts_injected_detail(self):
        for bad in ("ip=%s" % SENTINEL_IP, "ua=%s" % SENTINEL_UA, "who=%s" % SENTINEL_MAIL,
                    "url=https://x.example/a", "key=%s" % SENTINEL_KEY):
            self.lines.clear()
            sul.log_event(source="other", duration=0.0, cache="miss", status=200, detail=bad)
            self.assertEqual(len(self.lines), 1)
            self.assertIn("redacted=key", self.lines[0])
            self._assert_clean(self.lines[0])



class FreshwaterPoolDetectionPortable(unittest.TestCase):
    """Ed Dec 10 8:06 PM P4D: freshwater pool-thread detection without relying on frame locals (primary path is
    ThreadPoolExecutor._threads membership; the worker-frame path is only a fallback). Both are exercised."""

    def test_primary_membership_path(self):
        import freshwater
        from concurrent.futures import ThreadPoolExecutor
        self.assertTrue(freshwater._pool().submit(sul._on_freshwater_pool_thread).result(timeout=10))
        self.assertTrue(freshwater._AL_POOL.submit(sul._on_freshwater_pool_thread).result(timeout=10))
        with ThreadPoolExecutor(max_workers=1) as other:
            self.assertFalse(other.submit(sul._on_freshwater_pool_thread).result(timeout=10))
        self.assertFalse(sul._on_freshwater_pool_thread())          # main thread
        with mock.patch.object(sul, "_on_freshwater_pool_thread_by_frame", side_effect=AssertionError("no frame walk")):
            self.assertTrue(freshwater._pool().submit(sul._on_freshwater_pool_thread).result(timeout=10))

    def test_frame_fallback_path(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as a, ThreadPoolExecutor(max_workers=1) as b:
            self.assertTrue(a.submit(sul._on_freshwater_pool_thread_by_frame, [a]).result(timeout=10))
            self.assertFalse(b.submit(sul._on_freshwater_pool_thread_by_frame, [a]).result(timeout=10))
        self.assertFalse(sul._on_freshwater_pool_thread_by_frame([a]))

    def test_executor_without_thread_set_uses_fallback(self):
        class NoSet:
            pass
        with mock.patch.object(sul, "_fw_executors", return_value=[NoSet()]), \
                mock.patch.object(sul, "_on_freshwater_pool_thread_by_frame", return_value=True) as fb:
            self.assertTrue(sul._on_freshwater_pool_thread())
            fb.assert_called_once()

    def test_first_task_on_a_brand_new_worker_is_detected_without_frames(self):
        # A new worker runs its first task before ThreadPoolExecutor adds it to _threads; the name prefix covers that.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=8) as fresh, \
                mock.patch.object(sul, "_fw_executors", return_value=[fresh]), \
                mock.patch.object(sul, "_on_freshwater_pool_thread_by_frame", side_effect=AssertionError("no frame walk")):
            futs = [fresh.submit(sul._on_freshwater_pool_thread) for _ in range(32)]
            self.assertTrue(all(f.result(timeout=10) for f in futs))
