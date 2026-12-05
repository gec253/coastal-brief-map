"""Signature Wind Instrument Phase 1: shared wind STATE logic (wind_instrument.py). Offline, fake readings."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import conditions  # noqa: E402
import wind_instrument as W  # noqa: E402

NOW = datetime(2026, 11, 30, 10, 30, tzinfo=timezone.utc)  # 5:30 AM ET


def _iso(m):
    return (NOW - timedelta(minutes=m)).isoformat()


def _r(status, sid, name, m, speed=12.0, gust=None, d=180.0, stale=75):
    return {"status": status, "kind": "observed", "time": _iso(m), "ageMin": m, "staleAfterMin": stale,
            "station": {"id": sid, "name": name}, "dataUrl": "https://example.invalid/%s" % sid,
            "values": {"speedKt": speed, "gustKt": gust, "dirDeg": d, "dirCompass": conditions.compass(d)}}


def obs(**kw):
    base = dict(basis="observed", speed_kt=10, from_deg=180, time=_iso(10), now=NOW, stale_after_min=75,
                station_id="41025", station_name="Diamond Shoals", source="NDBC")
    base.update(kw)
    return W.wind_state(**base)


class Directions(unittest.TestCase):
    CASES = {0: ("North", "South"), 45: ("Northeast", "Southwest"), 90: ("East", "West"),
             135: ("Southeast", "Northwest"), 180: ("South", "North"), 225: ("Southwest", "Northeast"),
             270: ("West", "East"), 315: ("Northwest", "Southeast"),
             22: ("North-Northeast", "South-Southwest"), 170: ("South", "North"),
             190: ("South", "North"), 240: ("West-Southwest", "East-Northeast"),
             337: ("North-Northwest", "South-Southeast")}

    def test_principal_and_intermediate_bearings(self):
        for deg, (frm, to) in self.CASES.items():
            with self.subTest(deg=deg):
                s = obs(from_deg=deg)
                self.assertEqual(s["kind"], "observed")
                self.assertEqual(s["label"], "OBSERVED")
                self.assertEqual(s["from_deg"], deg)
                self.assertEqual((s["from_name"], s["blowing_name"]), (frm, to))
                self.assertEqual(s["arrow_deg"], (deg + 180) % 360)
                self.assertEqual(s["phrase"], "From the %s · Blowing %s" % (frm, to))

    def test_short_names_keep_16_point(self):
        self.assertEqual(obs(from_deg=22)["from_short"], "NNE")
        self.assertEqual(obs(from_deg=337)["from_short"], "NNW")
        self.assertEqual(obs(from_deg=190)["from_short"], "S")
        self.assertEqual(obs(from_deg=240)["from_short"], "WSW")

    def test_phrase_matches_16_point_abbreviation(self):
        # Never "WSW 240°" beside "From the Southwest" or "From the West".
        s = obs(from_deg=240)
        self.assertEqual(s["from_short"], "WSW")
        self.assertEqual(s["from_name"], "West-Southwest")
        self.assertEqual(s["blowing_name"], "East-Northeast")
        self.assertEqual(s["phrase"], "From the West-Southwest · Blowing East-Northeast")
        self.assertNotIn("From the Southwest", s["phrase"])
        self.assertNotIn("From the West ·", s["phrase"])
        self.assertEqual(obs(from_deg=180)["phrase"], "From the South · Blowing North")

    def test_contract_example_and_units(self):
        s = obs(speed_kt=10, gust_kt=10, from_deg=180)
        self.assertEqual(s["phrase"], "From the South · Blowing North")
        self.assertEqual((s["speed_kt"], s["speed_mph"]), (10, 12))
        self.assertTrue(s["gust_same"])
        self.assertEqual(s["time"], "2026-11-30T05:20:00-05:00")
        self.assertEqual(s["age_min"], 10)
        for k in ("kind", "speed_kt", "speed_mph", "gust_kt", "gust_same", "from_deg", "from_name", "blowing_name",
                  "arrow_deg", "phrase", "label", "station_id", "station_name", "time", "age_min", "source"):
            self.assertIn(k, s)

    def test_gust_never_invented(self):
        s = obs(gust_kt=None)
        self.assertIsNone(s["gust_kt"])
        self.assertFalse(s["gust_same"])
        self.assertEqual(obs(gust_kt=18)["gust_kt"], 18)


class SpecialStates(unittest.TestCase):
    def test_calm_zero_and_api_calm(self):
        for s in (obs(speed_kt=0, from_deg=0), obs(speed_kt=0.3, from_deg=None), obs(speed_kt=0, calm=True)):
            self.assertEqual(s["kind"], "calm")
            self.assertEqual(s["label"], "CALM")
            self.assertEqual(s["phrase"], "Calm")
            self.assertEqual(s["speed_kt"], 0)
            self.assertIsNone(s["from_deg"])
            self.assertIsNone(s["arrow_deg"])
            self.assertNotEqual(s["kind"], "unavailable")

    def test_variable_keeps_speed(self):
        for s in (obs(speed_kt=6, from_deg=None), obs(speed_kt=6, from_deg=200, variable=True)):
            self.assertEqual(s["kind"], "variable")
            self.assertEqual(s["label"], "VARIABLE")
            self.assertEqual(s["phrase"], "Variable direction")
            self.assertEqual(s["speed_kt"], 6)
            self.assertIsNone(s["arrow_deg"])

    def test_missing_is_unavailable_not_calm(self):
        for s in (obs(speed_kt=None), obs(speed_kt="", from_deg=None), W.from_reading(None), W.from_byl_card(None)):
            self.assertEqual(s["kind"], "unavailable")
            self.assertEqual(s["label"], "UNAVAILABLE")
            self.assertIsNone(s["speed_kt"])
            self.assertFalse(s["calm"])
            self.assertIn("not a sign of safe", s["note"])

    def test_stale_uses_existing_threshold(self):
        self.assertEqual(obs(time=_iso(75))["kind"], "observed")
        s = obs(time=_iso(76))
        self.assertEqual((s["kind"], s["label"], s["speed_kt"]), ("stale", "STALE", 10))
        self.assertEqual(obs(time=_iso(conditions.MAX_AGE_H * 60 + 1))["kind"], "unavailable")
        # Reading from conditions keeps its own staleAfterMin and status.
        r = W.from_reading(_r("ok", "41025", "Diamond Shoals", 80, stale=conditions.STALE_MIN["wind"]), now=NOW)
        self.assertEqual(r["kind"], "stale")
        r = W.from_reading(_r("stale", "41025", "Diamond Shoals", 90), now=NOW)
        self.assertEqual(r["kind"], "stale")
        self.assertEqual(r["stale_after_min"], 75)

    def test_forecast_never_observed(self):
        s = W.wind_state(basis="forecast", speed_kt=9, from_deg=200, valid_time="2026-11-30T12:00:00+00:00",
                         run_time="2026-11-30T06:00:00+00:00", source="GFS")
        self.assertEqual(s["kind"], "forecast")
        self.assertTrue(s["label"].startswith("FORECAST (valid "))
        self.assertIn("7:00 AM ET", s["label"])
        self.assertNotIn("OBSERVED", s["label"])
        self.assertEqual(s["run_time"], "2026-11-30T01:00:00-05:00")
        calm = W.wind_state(basis="forecast", speed_kt=0, valid_time="2026-11-30T12:00:00+00:00")
        self.assertEqual(calm["kind"], "forecast")
        self.assertEqual(calm["phrase"], "Calm")

    def test_falls_lake_gfs_tile_is_forecast_with_times(self):
        g = {"ok": True, "run": "2026-11-30T06:00:00+00:00", "valid": "2026-11-30T12:00:00+00:00", "forecastHour": 6}
        with patch("windgrid.sample", return_value=(0.0, 5.0)):  # v>0: wind from the South
            s = W.from_gfs(g, 36.0, -78.7)
        self.assertEqual(s["kind"], "forecast")
        self.assertEqual(s["basis"], "forecast")
        self.assertTrue(s["label"].startswith("FORECAST (valid"))
        self.assertEqual(s["from_name"], "South")
        self.assertEqual(s["valid_time"], "2026-11-30T07:00:00-05:00")
        self.assertEqual(s["run_time"], "2026-11-30T01:00:00-05:00")
        self.assertEqual(W.from_gfs({"ok": False}, 36.0, -78.7)["kind"], "unavailable")


class Sources(unittest.TestCase):
    def test_related_station_from_backup(self):
        rd = {"wind": _r("stale", "41025", "Diamond Shoals", 200),
              "harborWind": _r("ok", "8654467", "USCG Station Hatteras", 10, speed=11, d=45, stale=45)}
        s = W.region_wind("hatteras", rd, now=NOW)
        self.assertEqual((s["kind"], s["label"], s["role"]), ("related", "COASTAL BACKUP STATION", "backup"))
        self.assertEqual(s["station_id"], "8654467")
        # Non-backup related readings keep RELATED STATION (Ed t753u).
        card = {"key": "wind_obs", "kind": "rel", "kt": 8, "deg": 225, "calm": False,
                "source": "NWS KNJM · Bogue Field MCALF, 2.1 mi", "when": "5:15 AM", "role": "primary"}
        rel = W.from_byl_card(card, now=NOW)
        self.assertEqual((rel["kind"], rel["label"]), ("related", "RELATED STATION"))

    def test_byl_card_is_related_station(self):
        card = {"key": "wind_obs", "kind": "rel", "kt": 8, "gust_kt": None, "deg": 225, "calm": False,
                "source": "NWS KNJM · Bogue Field MCALF, 2.1 mi", "when": "5:15 AM", "role": "primary"}
        s = W.from_byl_card(card, now=NOW)
        self.assertEqual((s["kind"], s["station_id"], s["from_name"]), ("related", "KNJM", "Southwest"))
        self.assertEqual(W.from_byl_card(dict(card, kind="stale"))["kind"], "stale")
        self.assertEqual(W.from_byl_card({"kind": "unav", "note": "x"})["kind"], "unavailable")

    def test_harbor_is_separate_never_blended(self):
        rd = {"wind": _r("ok", "CLKN7", "Cape Lookout", 10, speed=20, d=0),
              "harborWind": _r("ok", "8656483", "Beaufort, Duke Marine Lab", 6, speed=8, d=90, stale=45)}
        out = W.region_states("crystal-coast", rd, now=NOW)
        self.assertEqual((out["wind"]["speed_kt"], out["wind"]["station_id"]), (20, "CLKN7"))
        self.assertEqual((out["harbor"]["speed_kt"], out["harbor"]["station_id"]), (8, "8656483"))
        self.assertEqual(out["harbor"]["role"], "harbor")
        self.assertIsNone(W.region_states("x", {"wind": rd["wind"]}, now=NOW)["harbor"])
        rd["harborWind"] = _r("ok", "8656483", "Beaufort, Duke Marine Lab", 50, stale=45)
        self.assertEqual(W.harbor_wind(rd, now=NOW)["kind"], "stale")
        self.assertEqual(W.region_wind("crystal-coast", rd, now=NOW)["kind"], "observed")


class Hourly(unittest.TestCase):
    def test_nws_hourly_strip(self):
        per = [{"startTime": "2026-11-30T06:00:00-05:00", "windSpeed": "5 to 10 mph", "windDirection": "SW"},
               {"startTime": "2026-11-30T07:00:00-05:00", "windSpeed": "0 mph", "windDirection": ""},
               {"startTime": "2026-11-30T08:00:00-05:00", "windSpeed": "", "windDirection": "N"}]
        out = W.hourly_strip(per, now=NOW)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0], {"time": "2026-11-30T06:00:00-05:00", "speed_kt": 9, "from_deg": 225.0, "from_short": "SW"})
        self.assertIsNone(out[1]["from_deg"])
        byl = W.hourly_strip([{"t": "2026-11-30T06:00:00-05:00", "mph": 12, "dir": "NNE"}], now=NOW)
        self.assertEqual(byl[0]["from_short"], "NNE")

    def test_unsupported_is_empty(self):
        self.assertEqual(W.hourly_strip(None), [])
        self.assertEqual(W.hourly_strip([], now=NOW), [])
        self.assertEqual(W.hourly_strip([{"startTime": "2026-11-30T06:00:00-05:00", "windSpeed": "5 mph"}], source="gfs"), [])


if __name__ == "__main__":
    unittest.main()
