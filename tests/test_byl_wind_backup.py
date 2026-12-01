"""Regional Wind Reference for Emerald Isle and Cedar Point (Ed t594u, public Ed t599u).

Public activation is limited to those two ramps. Other public BYL pages keep
the a0b2a3e wind path. Frozen clock: tests/_clock.py.
"""
from __future__ import annotations

import json
import unittest
from datetime import timedelta
from pathlib import Path

import byl_data as B
import byl_page as P
import tests._clock as clock
from tests.test_byl import (
    CEDAR, EMERALD, FALLS, NOW, RECS, SITES, UNION, fake, iso, run,
)

ROOT = Path(__file__).resolve().parents[1]
SHELL = "baa-shell-rock-landing"
WILLIS = "baa-willis-landing"
NEWPORT = "baa-newport"
EXCEPTIONS = frozenset(B.WIND_REFERENCE_EXCEPTION)


def knjm_kmh(kt):
    return kt / 0.539957


def fake_split(knjm_age_min=10, coops_age_min=6, knjm_kt=10.0, knjm_gust=15.0, knjm_deg=250,
               coops_kt=9.0, coops_gust=14.0, coops_deg=255, knjm_down=False, coops_down=False,
               knjm_missing=False, knjm_variable=False, coops_missing=False, alerts=None):
    """Independent ages and values for KNJM (NWS) and 8656483 (CO-OPS)."""
    calls = []

    def opener(url, t):
        calls.append(url)
        if knjm_down and "/stations/KNJM/" in url:
            raise OSError("down")
        if coops_down and "station=8656483" in url and "product=wind" in url:
            raise OSError("down")
        if "/stations/" in url and "/observations" in url:
            t_obs = NOW - timedelta(minutes=knjm_age_min)
            if knjm_missing:
                feats = [{"properties": {"timestamp": iso(t_obs), "windSpeed": {"value": None},
                                         "windGust": {"value": None}, "windDirection": {"value": None}}}]
            else:
                wd = None if knjm_variable else knjm_deg
                wg = None if knjm_gust is None else knjm_kmh(knjm_gust)
                feats = [{"properties": {"timestamp": iso(t_obs),
                                         "windSpeed": {"value": knjm_kmh(knjm_kt)},
                                         "windGust": {"value": wg},
                                         "windDirection": {"value": wd}}}]
            return json.dumps({"features": feats}).encode()
        if "product=wind" in url:
            t_obs = (NOW - timedelta(minutes=coops_age_min)).strftime("%Y-%m-%d %H:%M")
            if coops_missing:
                return json.dumps({"data": []}).encode()
            rec = {"t": t_obs, "s": str(coops_kt), "d": "" if coops_deg is None else str(coops_deg),
                   "g": "" if coops_gust is None else str(coops_gust)}
            return json.dumps({"data": [rec]}).encode()
        # Delegate everything else (forecast, alerts, tides, marine) to the shared fixture.
        f0, _ = fake()
        return f0._open(url, t) if hasattr(f0, "_open") else _fallback_other(url)

    def _fallback_other(url):
        f0, _ = fake()
        # Fetcher.get will call opener; reach the original opener via a direct call pattern
        raise AssertionError("unexpected URL %s" % url)

    # Use the shared fake for non-wind URLs by wrapping
    base, base_calls = fake()
    inner = base._open if False else None

    def opener2(url, t):
        calls.append(url)
        is_knjm = "/stations/KNJM/" in url or "/stations/KMRH/" in url or "/stations/KEWN/" in url or "/stations/KNKT/" in url or "/stations/" in url and "/observations" in url
        is_coops_wind = "product=wind" in url
        if is_knjm:
            if knjm_down and "/stations/KNJM/" in url:
                raise OSError("down")
            t_obs = NOW - timedelta(minutes=knjm_age_min)
            if knjm_missing:
                feats = [{"properties": {"timestamp": iso(t_obs), "windSpeed": {"value": None}}}]
            else:
                wd = None if knjm_variable else knjm_deg
                wg = None if knjm_gust is None else knjm_kmh(knjm_gust)
                feats = [{"properties": {"timestamp": iso(t_obs),
                                         "windSpeed": {"value": knjm_kmh(knjm_kt)},
                                         "windGust": {"value": wg},
                                         "windDirection": {"value": wd}}}]
            return json.dumps({"features": feats}).encode()
        if is_coops_wind:
            if coops_down and "station=8656483" in url:
                raise OSError("down")
            t_obs = (NOW - timedelta(minutes=coops_age_min)).strftime("%Y-%m-%d %H:%M")
            if coops_missing:
                return json.dumps({"data": []}).encode()
            rec = {"t": t_obs, "s": str(coops_kt), "d": "" if coops_deg is None else str(coops_deg),
                   "g": "" if coops_gust is None else str(coops_gust)}
            return json.dumps({"data": [rec]}).encode()
        # other sources: reuse shared fixture opener by constructing a sibling Fetcher call
        f0, _c = fake()
        # Walk the same branches as tests.test_byl.fake
        from tests.test_byl import src_of, MARINE_TXT, usgs_payload
        from datetime import datetime as _dt
        src = src_of(url)
        if src == "nws_forecast":
            per = [{"name": "Today", "startTime": iso(NOW), "temperature": 62, "temperatureUnit": "F",
                    "windDirection": "SW", "windSpeed": "8 mph", "shortForecast": "Sunny"}]
            return json.dumps({"properties": {"updateTime": iso(NOW - timedelta(hours=2)), "periods": per}}).encode()
        if src == "nws_alerts":
            return json.dumps({"features": alerts or []}).encode()
        if src == "nws_marine":
            return MARINE_TXT.encode()
        if src == "usgs":
            return json.dumps(usgs_payload(0.5)).encode()
        if src == "usace":
            return b"Date Elev\n27NOV2026  300.1 302.0 973.9 973.5 216.07 251.90 1029.9\n"
        if "product=predictions" in url or "interval=6" in url:
            return json.dumps({"predictions": [{"t": "2026-11-28 15:00", "type": "H", "v": "2.1"},
                                               {"t": "2026-11-28 21:10", "type": "L", "v": "0.2"}]}).encode()
        if src == "coops_obs":
            t_obs = (NOW - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M")
            return json.dumps({"data": [{"t": t_obs, "v": "2.10"}]}).encode()
        return json.dumps({"predictions": []}).encode()

    f = B.Fetcher(opener=opener2, clock=lambda: 1000.0)
    return f, calls


def runp(sid, preview=True, now=NOW, **kw):
    f, calls = fake_split(**kw)
    return B.assemble(sid, f=f, now=now, sites=SITES, records=RECS, preview=preview), calls


class Clock(unittest.TestCase):
    def setUp(self):
        clock.freeze_modules(self, NOW, "byl_data")


class PerKindThresholds(Clock):
    def test_knjm_wind_is_75_minutes_air_is_150(self):
        self.assertEqual(B.stale_after_s("wind", "KNJM", "NWS ASOS"), 75 * 60)
        self.assertEqual(B.stale_after_s("airTemp", "KNJM"), 150 * 60)
        self.assertEqual(B.stale_after_s("air_temp", "KNJM"), 150 * 60)
        # Wind must not inherit the air-temperature allowance.
        self.assertLess(B.stale_after_s("wind", "KNJM"), B.stale_after_s("airTemp", "KNJM"))

    def test_coops_harbor_wind_is_45_minutes(self):
        self.assertEqual(B.stale_after_s("wind", "8656483", "NOAA CO-OPS"), 45 * 60)


class ExceptionScope(Clock):
    def test_allowlist_is_exactly_two_ramps(self):
        self.assertEqual(EXCEPTIONS, frozenset({EMERALD, CEDAR}))
        self.assertNotIn(SHELL, EXCEPTIONS)
        self.assertNotIn(WILLIS, EXCEPTIONS)
        self.assertNotIn(NEWPORT, EXCEPTIONS)

    def test_shell_rock_willis_newport_do_not_get_the_secondary(self):
        for sid in (SHELL, WILLIS, NEWPORT):
            for preview in (True, False):
                d, calls = runp(sid, preview=preview, knjm_age_min=120, coops_age_min=6)
                wind_urls = [u for u in calls if "product=wind" in u and "8656483" in u]
                self.assertFalse(wind_urls, (sid, preview))
                w = d["cards"].get("wind_obs")
                if w:
                    self.assertNotEqual(w.get("role"), "regional_wind_reference", (sid, preview))
                    self.assertNotEqual(w.get("label"), "Regional Wind Reference", (sid, preview))
                    self.assertNotIn("Regional Wind Reference", json.dumps(w))


class PreviewChain(Clock):
    def test_primary_fresh_uses_knjm_and_does_not_fetch_secondary(self):
        for sid in (EMERALD, CEDAR):
            d, calls = runp(sid, preview=True, knjm_age_min=10, coops_age_min=6)
            w = d["cards"]["wind_obs"]
            self.assertEqual(w["role"], "primary")
            self.assertEqual(w["kind"], "rel")
            self.assertEqual(w["label"], "Wind now (observed)")
            self.assertIn("KNJM", w["source"])
            self.assertNotIn("8656483", w["source"])
            self.assertTrue(any("/stations/KNJM/" in u for u in calls), sid)
            self.assertFalse([u for u in calls if "product=wind" in u and "8656483" in u], sid)

    def test_primary_stale_secondary_fresh_is_regional_reference(self):
        for sid in (EMERALD, CEDAR):
            d, calls = runp(sid, preview=True, knjm_age_min=76, coops_age_min=10)
            w = d["cards"]["wind_obs"]
            self.assertEqual(w["role"], "regional_wind_reference")
            self.assertEqual(w["kind"], "ref")
            self.assertEqual(w["label"], "Regional Wind Reference")
            self.assertIn("Beaufort, Duke Marine Lab", w["note"])
            self.assertIn("8656483", w["source"])
            self.assertIn("KNJM", w["note"])
            self.assertTrue(w.get("source_url", "").startswith("https://tidesandcurrents.noaa.gov/"))
            cfg = B.WIND_REFERENCE_EXCEPTION[sid]
            self.assertEqual(w["distance_mi"], cfg["distance_mi"])
            self.assertEqual(w["direction"], cfg["direction"])
            self.assertIn(cfg["direction"], w["source"])
            html = P.card_html(w)
            self.assertIn("Regional Wind Reference", html)
            self.assertIn("Local wind is unavailable", html)
            self.assertIn("not measured at the ramp", html)
            self.assertIn("Official source: NOAA CO-OPS", html)
            self.assertIn("wind-ref", html)
            self.assertIn("From", html)
            # Arrow is downwind (FROM + 180); numbers stay meteorological.
            self.assertIn("rotate(%s)" % ((w["deg"] + 180) % 360), html)
            self.assertIn("FROM", html.upper() or "From")
            self.assertTrue(any("application=CoastalBrief" in u and "station=8656483" in u for u in calls))

    def test_both_stale_is_unavailable_with_both_times(self):
        d, _ = runp(EMERALD, preview=True, knjm_age_min=120, coops_age_min=60)
        w = d["cards"]["wind_obs"]
        self.assertEqual(w["kind"], "unav")
        self.assertNotIn("kt", w)
        self.assertNotIn("mph", w)
        self.assertIn("KNJM", w["note"])
        self.assertIn("8656483", w["note"])
        self.assertIn("last", w["note"])
        self.assertIn("Local wind is unavailable", w["note"])
        html = P.card_html(w)
        self.assertIn("Unavailable", html)
        self.assertNotIn('class="big"', html)

    def test_no_blend(self):
        d, _ = runp(CEDAR, preview=True, knjm_age_min=76, coops_age_min=10,
                    knjm_kt=20, coops_kt=9)
        w = d["cards"]["wind_obs"]
        self.assertEqual(w["kt"], 9)
        self.assertNotEqual(w["kt"], 20)
        self.assertNotEqual(w["kt"], 14.5)

    def test_no_forecast_fallback(self):
        d, _ = runp(EMERALD, preview=True, knjm_age_min=200, coops_age_min=200)
        w, fc = d["cards"]["wind_obs"], d["cards"]["forecast"]
        self.assertEqual(w["kind"], "unav")
        self.assertNotIn("kt", w)
        self.assertEqual(fc["kind"], "fcst")
        self.assertNotIn("Forecast", w.get("note", ""))
        self.assertFalse("forecast" in (w.get("source") or "").lower())

    def test_calm_has_no_arrow_variable_has_no_arrow(self):
        d, _ = runp(EMERALD, preview=True, knjm_age_min=10, knjm_kt=0.4, knjm_deg=0, knjm_gust=None)
        w = d["cards"]["wind_obs"]
        self.assertTrue(w["calm"])
        self.assertIsNone(w["deg"])
        html = P.card_html(w)
        self.assertIn("Calm", html)
        self.assertNotIn("rotate(", html)
        d, _ = runp(EMERALD, preview=True, knjm_age_min=80, coops_age_min=5,
                    coops_kt=8, coops_deg=None, coops_gust=12)
        w = d["cards"]["wind_obs"]
        self.assertEqual(w["role"], "regional_wind_reference")
        self.assertIsNone(w["deg"])
        html = P.card_html(w)
        self.assertIn("Direction variable or not reported", html)
        self.assertNotIn("rotate(", html)


class PublicUnchanged(Clock):
    def test_public_stale_primary_uses_regional_reference(self):
        # Ed t599u: public /before-you-launch for the two ramps uses the same chain.
        # 2 hours: KNJM is past 75 min; 8656483 at 6 min is the Regional Wind Reference.
        for sid in (EMERALD, CEDAR):
            pub, calls = runp(sid, preview=False, knjm_age_min=120, coops_age_min=6)
            w = pub["cards"]["wind_obs"]
            self.assertEqual(w["role"], "regional_wind_reference", sid)
            self.assertEqual(w["label"], "Regional Wind Reference", sid)
            self.assertIn("8656483", w["source"])
            self.assertTrue([u for u in calls if "8656483" in u and "product=wind" in u], sid)
            html = P.card_html(w)
            self.assertIn("Regional Wind Reference", html)
            self.assertIn("Local wind is unavailable", html)
            self.assertIn("not measured at the ramp", html)

    def test_public_primary_fresh_does_not_name_the_reference(self):
        d, calls = runp(EMERALD, preview=False, knjm_age_min=10)
        w = d["cards"]["wind_obs"]
        self.assertEqual(w.get("role"), "primary")
        self.assertIn("KNJM", w["source"])
        self.assertNotEqual(w["label"], "Regional Wind Reference")
        html = P.card_html(w)
        self.assertNotIn("Regional Wind Reference", html)
        self.assertNotIn("wind-ref", html)
        self.assertFalse([u for u in calls if "8656483" in u and "product=wind" in u])
        blob = json.dumps(P.fragments(d))
        self.assertNotIn("Regional Wind Reference", blob)

    def test_public_activation_is_limited_to_the_two_ramps(self):
        # Default assemble (preview=False) activates only the allowlist.
        src = Path(B.__file__).read_text()
        self.assertIn("if site_id in WIND_REFERENCE_EXCEPTION:", src)
        self.assertNotIn("if preview and site_id in WIND_REFERENCE_EXCEPTION:", src)
        # Morehead City and Atlantic Beach already use 8656483 as their accepted
        # primary (within 8 mi). They may fetch it, but not as a Regional Wind Reference.
        others = (SHELL, WILLIS, NEWPORT, "baa-morehead-city", "baa-west-beaufort",
                  "local-atlantic-beach-moonlight-drive", FALLS)
        for sid in others:
            d, calls = runp(sid, preview=False, knjm_age_min=120, coops_age_min=6)
            w = d["cards"].get("wind_obs")
            if w:
                self.assertNotEqual(w.get("label"), "Regional Wind Reference", sid)
                self.assertNotEqual(w.get("role"), "regional_wind_reference", sid)
                self.assertNotIn("Regional Wind Reference", json.dumps(w))
            if sid in (SHELL, WILLIS, NEWPORT, "baa-west-beaufort", FALLS):
                self.assertFalse([u for u in calls if "8656483" in u and "product=wind" in u], sid)

    def test_warnings_visible_in_every_wind_state(self):
        al = [{"properties": {"event": "Wind Advisory", "headline": "Wind Advisory issued",
                              "severity": "Moderate",
                              "affectedZones": ["https://api.weather.gov/zones/forecast/NCZ095"]}}]
        states = [
            ("primary", dict(knjm_age_min=10, coops_age_min=6)),
            ("regional", dict(knjm_age_min=120, coops_age_min=6)),
            ("unavailable", dict(knjm_age_min=120, coops_age_min=120)),
        ]
        for name, kw in states:
            d, _ = runp(EMERALD, preview=False, alerts=al, **kw)
            self.assertIn("alerts", d["cards"], name)
            ev = [a["event"] for a in d["cards"]["alerts"].get("alerts") or []]
            self.assertEqual(ev, ["Wind Advisory"], name)
            ahtml = P.card_html(d["cards"]["alerts"])
            self.assertIn("Official notice", ahtml, name)
            self.assertIn("Wind Advisory", ahtml, name)
            w = d["cards"]["wind_obs"]
            if name == "primary":
                self.assertEqual(w.get("role"), "primary", name)
            elif name == "regional":
                self.assertEqual(w["label"], "Regional Wind Reference", name)
            else:
                self.assertEqual(w["kind"], "unav", name)
            blob = json.dumps(P.fragments(d))
            self.assertIn("Wind Advisory", blob, name)
            self.assertIn("wind_obs", blob, name)


class ColdStartConcurrency(unittest.TestCase):
    """Ed t640u A3: Dec 1, 2:58 AM ET, /before-you-launch/baa-beaufort returned 503 ("byl public error: KeyError").
    Root cause: byl_page._geo() published its sentinel key "g" before "coords", so a concurrent first render
    after a cold start skipped loading and read _GEO["coords"] before it existed. Local only; no network."""
    SITES = ("baa-beaufort", "baa-newport", "baa-west-beaufort", "baa-snows-cut", "baa-rodanthe", "baa-cedar-island")

    def setUp(self):
        self.saved_warm = B.warm
        B.warm = lambda *a, **k: None          # no network warm-up in tests

    def tearDown(self):
        B.warm = self.saved_warm

    def test_concurrent_first_renders_after_cold_start(self):
        import threading
        errors, statuses = [], []
        for _ in range(25):
            P._GEO.clear(); P._CACHE.clear()
            bar = threading.Barrier(len(self.SITES))

            def go(sid):
                bar.wait()
                try:
                    statuses.append(P.resolve_request("/before-you-launch/" + sid, public=True)[0])
                except Exception as e:  # the 2:58 AM failure surfaced here as KeyError('coords')
                    errors.append(repr(e))
            ts = [threading.Thread(target=go, args=(s,)) for s in self.SITES]
            [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(errors, [])
        self.assertEqual(set(statuses), {200})
        self.assertEqual(len(statuses), 25 * len(self.SITES))

    def test_sentinels_are_published_last(self):
        src = (ROOT / "byl_page.py").read_text()
        self.assertLess(src.index('_GEO["coords"] = json.loads'), src.index('_GEO["g"] = (water, rivers)'))
        self.assertLess(src.index('_GEO["areas"] = d["areas"]'), src.index('_GEO["lab"] = d["labels"]'))
        self.assertLess(src.index('_CACHE["records"] = records'), src.index('_CACHE["sites"] = sites'))

    def test_upstream_failure_gives_unavailable_cards_not_an_error(self):
        class Down(B.Fetcher):
            def _fetch(self, source, url, parse, cfg, now):
                raise B.SourceDown("%s failed: test" % source)
        sites, recs = B.load_sites(), B.load_records()
        d = B.assemble("baa-beaufort", f=Down(), sites=sites, records=recs)
        self.assertTrue(d["cards"])
        kinds = {k: c.get("kind") for k, c in d["cards"].items() if isinstance(c, dict)}
        self.assertEqual(kinds.pop("sun"), "comp")            # computed locally, not fetched
        self.assertTrue(kinds)
        self.assertEqual(set(kinds.values()), {"unav"}, kinds)   # every fetched card says unavailable
        self.assertEqual(kinds.get("alerts"), "unav")            # never an empty all-clear

    def test_failure_is_not_cached_and_the_next_request_recovers(self):
        import os, threading, urllib.request, urllib.error
        import server, byl_public
        real = P.resolve_request
        calls = {"n": 0}

        def flaky(path, public=False):
            calls["n"] += 1
            if calls["n"] == 1:
                raise KeyError("coords")
            return real(path, public=public)
        prev = os.environ.get("PUBLIC_BYL")
        os.environ["PUBLIC_BYL"] = "1"
        P.resolve_request = flaky
        byl_public.CACHE.clear(); server.API_LIMITS.reset()
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d/before-you-launch/baa-beaufort" % httpd.server_address[1]
        try:
            try:
                urllib.request.urlopen(url, timeout=30); first = 200
            except urllib.error.HTTPError as e:
                first = e.code
            with urllib.request.urlopen(url, timeout=30) as r:
                second, body = r.status, r.read()
        finally:
            httpd.shutdown(); P.resolve_request = real; byl_public.CACHE.clear()
            os.environ.pop("PUBLIC_BYL", None)
            if prev is not None:
                os.environ["PUBLIC_BYL"] = prev
        self.assertEqual(first, 503)
        self.assertEqual(second, 200)
        self.assertIn(b"Beaufort", body)
        self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
