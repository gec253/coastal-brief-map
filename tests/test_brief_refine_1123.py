"""Morning Brief refinement (t440u): hazards, take, daytime high, tides, astro."""
from __future__ import annotations

import copy
import json
import re
import sys
import unittest
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent))
from _clock import freeze_modules  # noqa: E402
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brief
import brief_astro
import brief_format

ET = ZoneInfo("America/New_York")
NOW = datetime(2026, 11, 23, 10, 15, tzinfo=timezone.utc)  # 5:15 AM ET
LATER = datetime(2026, 11, 23, 16, 0, tzinfo=timezone.utc)  # 11:00 AM ET, after 6:09 AM tide
EVENING = datetime(2026, 11, 23, 23, 30, tzinfo=timezone.utc)  # 6:30 PM ET


def _ok(sid, name, values, time="2026-11-23T09:50:00+00:00"):
    return {"status": "ok", "time": time, "ageMin": 10, "staleAfterMin": 90,
            "station": {"id": sid, "name": name}, "values": values}


def _salt_payload(alerts=None, marine_periods=None, forecast_periods=None, tides=True):
    R = {
        "wind": _ok("CLKN7", "Cape Lookout", {"speedKt": 5.0, "gustKt": 8.0, "dirCompass": "N"}),
        "seas": _ok("41159", "Onslow Bay Outer (CDIP 217)",
                    {"heightFt": 5.6, "dominantPeriodS": 10.0, "meanDirCompass": "ESE"}),
        "swell": _ok("41159", "Onslow Bay Outer (CDIP 217)",
                     {"heightFt": 1.6, "periodS": 11.0, "dirCompass": "ESE"}),
        "pressure": _ok("8656483", "Beaufort", {"inHg": 29.91, "hPa": 1012.0, "trend": "steady"}),
        "waterTemp": _ok("8656483", "Beaufort, Duke Marine Lab", {"f": 62.0}),
        "waterTempOffshore": _ok("41159", "Onslow Bay Outer (CDIP 217)", {"f": 74.0}),
    }
    evs = [
        {"type": "H", "t": int(datetime(2026, 11, 23, 11, 9, tzinfo=timezone.utc).timestamp() * 1000), "v": 4.1},
        {"type": "L", "t": int(datetime(2026, 11, 23, 17, 37, tzinfo=timezone.utc).timestamp() * 1000), "v": 0.1},
        {"type": "H", "t": int(datetime(2026, 11, 23, 23, 25, tzinfo=timezone.utc).timestamp() * 1000), "v": 3.1},
    ]
    return {
        "ok": True,
        "region": {"id": "crystal-coast", "name": "Morehead City · Beaufort",
                   "area": "Crystal Coast, North Carolina",
                   "anchor": {"label": "Beaufort Inlet", "lat": 34.695, "lon": -76.668}},
        "readings": R,
        "alerts": {"status": "ok", "items": alerts or []},
        "marine": {"status": "ok", "zone": "AMZ158", "updated": "2026-11-23T09:14:00+00:00",
                   "periods": marine_periods or [
                       {"name": "Today", "text": "N winds 5 to 10 kt, diminishing to around 5 kt late. Seas 3 to 5 ft."},
                       {"name": "Tonight", "text": "NW winds around 5 kt, becoming N 15 to 20 kt after midnight."},
                       {"name": "Tuesday", "text": "N winds 20 to 25 kt, becoming NE 25 to 30 kt in the afternoon. Seas 5 to 7 ft, building to 6 to 9 ft."},
                   ]},
        "forecast": {"status": "ok", "updated": "2026-11-23T10:00:00+00:00",
                     "periods": forecast_periods or [
                         {"name": "Overnight", "isDaytime": False, "tempF": 54, "short": "Patchy Fog", "pop": 6,
                          "windDir": "NW", "windMph": "1 mph"},
                         {"name": "Today", "isDaytime": True, "tempF": 71, "short": "Mostly Cloudy", "pop": 6,
                          "windDir": "N", "windMph": "3 mph"},
                         {"name": "Tonight", "isDaytime": False, "tempF": 51, "short": "Mostly Cloudy", "pop": 9},
                     ]},
        "tides": {"status": "ok", "station": {"id": "8656483", "name": "Beaufort, Duke Marine Lab"},
                  "events": evs} if tides else {"status": "unavailable"},
    }


GALE = {
    "event": "Gale Watch",
    "onset": "2026-11-24T11:00:00+00:00",  # Tue 6:00 AM ET
    "ends": "2026-11-25T09:00:00+00:00",   # Wed 4:00 AM ET
    "areas": "S of Cape Lookout NC to Surf City NC out to 20 NM",
    "headline": "Gale Watch issued November 23",
}
SCA_NOW = {
    "event": "Small Craft Advisory",
    "onset": "2026-11-23T05:56:00+00:00",  # 12:56 AM ET
    "ends": "2026-11-23T17:00:00+00:00",   # 12:00 PM ET
    "areas": "S of Cape Hatteras NC to Ocracoke Inlet NC out to 20 NM",
}
SCA_SOUND = {
    "event": "Small Craft Advisory",
    "onset": "2026-11-24T06:00:00+00:00",  # Tue 1:00 AM ET
    "ends": "2026-11-25T23:00:00+00:00",   # Wed 6:00 PM ET
    "areas": "Pamlico Sound",
}


def _build(payload, now=NOW):
    with patch("conditions.assemble", return_value=(200, copy.deepcopy(payload))), \
         patch.object(brief, "_trend", return_value=None):
        return brief.build_salt("crystal-coast", now)


class FutureHazards(unittest.TestCase):
    def test_upcoming_gale_has_onset_and_is_not_current(self):
        b = _build(_salt_payload(alerts=[GALE, SCA_NOW, SCA_SOUND]))
        line = dict(b["items"])["Advisories"]
        self.assertIn("UPCOMING:", line)
        self.assertIn("CURRENT:", line)
        self.assertIn("Gale Watch begins Tue 6:00 AM ET until Wed 4:00 AM ET", line)
        self.assertIn("Cape Lookout", line)
        self.assertIn("Pamlico Sound", line)
        self.assertIn("begins Tue 1:00 AM ET until Wed 6:00 PM ET", line)
        self.assertIn("Small Craft Advisory now in effect until Mon 12:00 PM ET", line)
        self.assertNotIn("Gale Watch now in effect", line)
        self.assertNotIn("Gale Watch until Wed", line)
        hz = b["hazards"]
        events_up = [r["event"] for r in hz["upcoming"]]
        events_now = [r["event"] for r in hz["current"]]
        self.assertIn("Gale Watch", events_up)
        self.assertIn("Small Craft Advisory", events_up)
        self.assertIn("Small Craft Advisory", events_now)

    def test_take_does_not_say_easing_when_deterioration_is_forecast(self):
        b = _build(_salt_payload(alerts=[GALE]))
        take = " ".join(b["take"])
        self.assertNotIn("easing later today", take.lower())
        self.assertNotIn("is in effect until", take.lower())
        self.assertIn("Gale Watch begins Tue 6:00 AM ET", take)

    def test_outlook_includes_tonight_and_tuesday(self):
        b = _build(_salt_payload(alerts=[GALE]))
        outlook = dict(b["items"])["Outlook"]
        self.assertIn("Tonight:", outlook)
        self.assertIn("Tuesday:", outlook)
        self.assertIn("AMZ158", outlook)
        self.assertNotIn("easing later today", " ".join(b["take"]).lower())
        html = brief.page({**b, "regionId": "crystal-coast", "issuedAt": NOW.isoformat(),
                           "issuedEt": "Mon Nov 23, 5:15 AM ET"}, view_now=NOW)
        # Outlook is outside the collapsed Full readings section.
        before, after = html.split('id="mb-details"', 1)
        self.assertIn("Outlook", before)
        self.assertIn('class="mb-outlook-p"', before)
        self.assertIn("Tonight", before)
        self.assertIn("Tuesday", before)
        self.assertIn('class="mb-outlook-src"', before)
        self.assertIn("AMZ158", before)


class DaytimeHigh(unittest.TestCase):
    def test_picks_today_not_overnight_period(self):
        b = _build(_salt_payload())
        rain = dict(b["items"])["Rain"]
        self.assertIn("high 71°F", rain)
        self.assertNotIn("high 54°F", rain)
        self.assertIn("mostly cloudy", rain.lower())

    def test_after_six_pm_uses_next_daytime_period(self):
        periods = [
            {"name": "Tonight", "isDaytime": False, "tempF": 51, "short": "Mostly Cloudy", "pop": 10},
            {"name": "Tuesday", "isDaytime": True, "tempF": 61, "short": "Partly Sunny", "pop": 8},
        ]
        picked = brief_format.daytime_period(periods, EVENING)
        self.assertIsNotNone(picked)
        self.assertEqual(picked["tempF"], 61)
        self.assertEqual(picked["name"], "Tuesday")
        payload = _salt_payload(forecast_periods=periods)
        b = _build(payload, now=EVENING)
        self.assertIn("high 61°F", dict(b["items"])["Rain"])


class ExpiredTides(unittest.TestCase):
    def setUp(self):
        # brief builds its glance/tide cells and weekday prefixes from datetime.now(); anchor it at the fixture's issue time.
        freeze_modules(self, NOW, "brief", "homepage_boot", "conditions")

    def _brief_with_tides(self):
        b = _build(_salt_payload())
        b["regionId"] = "crystal-coast"
        b["issuedAt"] = NOW.isoformat()
        b["issuedEt"] = "Mon Nov 23, 5:15 AM ET"
        b["issueDate"] = "2026-11-23"
        return b

    def test_snapshot_tides_line_is_unchanged_after_view(self):
        b = self._brief_with_tides()
        stored = dict(b["items"])["Tides"]
        html = brief.page(copy.deepcopy(b), view_now=LATER)
        self.assertEqual(dict(b["items"])["Tides"], stored)
        # Issued predictions remain in Full readings.
        self.assertIn("high 6:09 AM ET (4.1 ft)", html)
        self.assertIn(stored, html)

    def test_issued_next_is_not_labeled_next_after_it_passes(self):
        b = self._brief_with_tides()
        # At issue time the glance helper (snapshot) still says next is 6:09 AM.
        cells = {c["key"]: c for c in brief._glance(b)}
        self.assertIn("Tide next", cells)
        self.assertEqual(cells["Tide next"]["value"], "6:09")
        html = brief.page(b, view_now=LATER)
        # The displayed cell must not call 6:09 the next tide.
        import re
        tide = re.search(r'id="mb-tide".*?</div>', html, re.S).group(0)
        self.assertIn("Tide next", tide)
        self.assertIn("12:37", tide)
        self.assertIn("Updated at view time from NOAA predictions", tide)
        self.assertNotIn(">6:09</b>", tide.replace(" ", ""))
        # 6:09 may still appear in the stored full list, just not as "next".
        self.assertIn("data-tides=", html)


class Astro(unittest.TestCase):
    # Frozen USNO aa.usno.navy.mil /api/rstt/oneday values for 2026-11-23, tz=-5.
    USNO = {
        "crystal-coast": {"rise": "06:48", "set": "16:58", "phase": "Waxing Gibbous", "illum": 99},
        "hatteras": {"rise": "06:45", "set": "16:52", "phase": "Waxing Gibbous", "illum": 99},
        "falls-lake": {"rise": "06:59", "set": "17:03", "phase": "Waxing Gibbous", "illum": 99},
    }

    def _mins(self, hhmm_or_ampm):
        if "M" in hhmm_or_ampm:
            t = datetime.strptime(hhmm_or_ampm, "%I:%M %p")
            return t.hour * 60 + t.minute
        h, m = hhmm_or_ampm.split(":")
        return int(h) * 60 + int(m)

    def test_matches_usno_within_two_minutes(self):
        for rid, ref in self.USNO.items():
            ours = brief_astro.for_region(rid, date(2026, 11, 23))
            self.assertEqual(ours["status"], "ok", rid)
            self.assertLessEqual(abs(self._mins(ours["sunriseEt"]) - self._mins(ref["rise"])), 2, rid)
            self.assertLessEqual(abs(self._mins(ours["sunsetEt"]) - self._mins(ref["set"])), 2, rid)
            self.assertEqual(ours["moon"]["name"], ref["phase"], rid)
            self.assertLessEqual(abs(ours["moon"]["illuminationPct"] - ref["illum"]), 2, rid)

    def test_unavailable_on_unknown_region(self):
        out = brief_astro.for_brief("jordan-lake", date(2026, 11, 23))
        self.assertEqual(out["status"], "unavailable")
        self.assertNotIn("sunriseEt", out)

    def test_page_shows_unavailable_honestly(self):
        b = _build(_salt_payload())
        b["regionId"] = "crystal-coast"
        b["issuedAt"] = NOW.isoformat()
        b["astro"] = {"status": "unavailable", "regionId": "crystal-coast"}
        html = brief.page(b, view_now=NOW)
        self.assertIn("Sunrise, sunset, and moon phase not available.", html)
        self.assertNotIn("99%", html)


class SeasLabel(unittest.TestCase):
    def test_glance_names_offshore_buoy_and_page_rejects_surf_wording(self):
        b = _build(_salt_payload())
        b["regionId"] = "crystal-coast"
        b["issuedAt"] = NOW.isoformat()
        cells = {c["key"]: c for c in brief._glance(b)}
        self.assertIn("offshore", cells["Seas"]["sub"].lower())
        self.assertIn("Onslow Bay", cells["Seas"]["sub"])
        html = brief.page(b, view_now=NOW)
        self.assertIn("not a beach surf height", html.lower())
        # Never labeled as surf conditions.
        self.assertNotIn("beach surf conditions", html.lower())
        self.assertNotIn(">Surf<", html)


class OutlookParse(unittest.TestCase):
    def test_parses_tonight_and_tuesday_from_stored_string(self):
        text = ("Tonight: NW winds around 5 kt. "
                "Tuesday: N winds 20 to 25 kt. Seas 4 to 6 ft. "
                "(NWS AMZ158, issued Mon 4:14 AM ET).")
        parsed = brief_format.parse_outlook_text(text)
        self.assertIsNotNone(parsed)
        names = [p["name"] for p in parsed["periods"]]
        self.assertEqual(names, ["Tonight", "Tuesday"])
        self.assertIn("NW winds around 5 kt", parsed["periods"][0]["text"])
        self.assertIn("20 to 25 kt", parsed["periods"][1]["text"])
        self.assertIn("AMZ158", parsed["source"])
        self.assertIn("4:14 AM ET", parsed["source"])

    def test_outlook_periods_skips_today(self):
        marine = {
            "status": "ok", "zone": "AMZ154", "updated": "2026-11-23T09:14:00+00:00",
            "periods": [
                {"name": "Today", "text": "N winds 5 to 10 kt."},
                {"name": "Tonight", "text": "N winds around 5 kt, increasing after midnight."},
                {"name": "Tuesday", "text": "N winds around 25 kt. Seas 5 to 7 ft, building."},
            ],
        }
        parsed = brief_format.outlook_periods(marine)
        self.assertEqual([p["name"] for p in parsed["periods"]], ["Tonight", "Tuesday"])
        self.assertTrue(parsed["periods"][0]["text"].startswith("N winds around 5 kt"))
        self.assertIn("AMZ154", parsed["source"])


class StationLabelWrap(unittest.TestCase):
    def test_css_does_not_ellipsize_station_labels(self):
        css = (Path(__file__).resolve().parents[1] / "brief.css").read_text()
        import re
        bodies = re.findall(r"\.mb-gs\b[^{]*\{([^}]+)\}", css)
        self.assertTrue(bodies, "expected .mb-gs rules in brief.css")
        for body in bodies:
            self.assertNotIn("text-overflow: ellipsis", body)
            for m in re.finditer(r"-webkit-line-clamp:\s*([^;]+)", body):
                self.assertEqual(m.group(1).strip(), "unset", body)
        self.assertIn("overflow-wrap: anywhere", css)

    def test_page_keeps_full_station_name_in_markup(self):
        b = _build(_salt_payload())
        b["regionId"] = "crystal-coast"
        b["issuedAt"] = NOW.isoformat()
        html = brief.page(b, view_now=NOW)
        self.assertIn("Onslow Bay Outer (CDIP 217)", html)
        self.assertNotIn("bu…", html)
        self.assertNotIn('class="ellipsis"', html)
        self.assertIn('class="mb-gs"', html)


class MobileTimestamps(unittest.TestCase):
    def test_reading_times_are_in_the_markup(self):
        import brief_preview
        b = _build(_salt_payload())
        b["regionId"] = "crystal-coast"
        b["issuedAt"] = NOW.isoformat()
        html = brief.page(b, view_now=NOW)
        self.assertIn("Reading times", html)
        self.assertIn("<time>", html)
        # Public polish folds the list into a reachable details panel; it is not removed.
        wrapped = brief_preview._wrap_reading_times(html)
        self.assertIn('id="mb-sources"', wrapped)
        self.assertIn("<summary>Reading times</summary>", wrapped)
        self.assertIn("<time>", wrapped)

    def test_mobile_css_does_not_hide_reading_times(self):
        css = (Path(__file__).resolve().parents[1] / "brief.css").read_text()
        mobile = css.split("@media (max-width: 600px)")[-1]
        self.assertIn(".mb-sources", mobile)
        self.assertNotIn(".mb-issue .mb-sources { display: none; }", css)
        self.assertNotIn(".mb-sources { display: none", mobile)
        self.assertNotIn(".mb-fresh { display: none", mobile)


class CaptainsTakeMissingInformation(unittest.TestCase):
    """Ed t640u A1: rendered Captain's take never reads missing information as favourable. Local fixtures only."""
    T = datetime(2026, 12, 1, 10, 15, tzinfo=timezone.utc)   # 5:15 AM ET

    def setUp(self):
        import conditions
        import freshwater
        import html as _h
        self.c, self.f, self.h = conditions, freshwater, _h
        self.saved = (conditions.assemble, conditions.get_json, brief._trend, freshwater.assemble, freshwater._get_json)
        conditions.get_json = freshwater._get_json = lambda *a, **k: None   # no network

    def tearDown(self):
        self.c.assemble, self.c.get_json, brief._trend, self.f.assemble, self.f._get_json = self.saved

    def alerts(self, mode):
        if mode == "unknown":
            return {"status": "unavailable"}
        items = [] if mode == "clear" else [{"event": "Gale Warning", "onset": "2026-12-01T09:00:00+00:00",
                                              "ends": "2026-12-01T20:00:00+00:00", "areas": "S of Cape Lookout NC to Surf City NC out to 20 NM"}]
        return {"status": "ok", "items": items}

    def salt(self, adv, trends, built=False):
        c, iso = self.c, self.c.iso
        p = {"ok": True, "region": {"id": "crystal-coast"}, "alerts": self.alerts(adv), "readings": {
            "wind": {"kind": "observed", "status": "ok", "time": iso(self.T), "station": {"id": "CLKN7", "name": "Cape Lookout"},
                     "values": {"speedKt": 12, "gustKt": 16, "dirDeg": 225, "dirCompass": "SW"}},
            "seas": {"kind": "observed", "status": "ok", "time": iso(self.T), "station": {"id": "41159", "name": "Onslow Bay Outer"},
                     "values": {"heightFt": 2.0, "dominantPeriodS": 9, "meanDirCompass": "S"}}}}
        c.assemble = lambda rid, *a, **k: (200, copy.deepcopy(p))
        tr = {"now": 16 if built else 12, "then": 6 if built else 11, "hours": 10}
        brief._trend = (lambda *a, **k: dict(tr)) if trends else (lambda *a, **k: None)
        return self.page(brief.build_salt("crystal-coast", self.T))

    def fresh(self, adv, read):
        d = {"lake": {"elevation": {"value": 251.2, "time": self.c.iso(self.T)} if read else None, "vsGuideFt": -0.3 if read else None,
                      "guideCurveFt": 251.5, "change24hFt": 0.01, "usgs": "02087182"},
             "release": {"flowCfs": {"value": 100}, "band": {"key": "normal", "label": "Normal"}} if read else {},
             "alerts": self.alerts(adv), "region": {"id": "falls-lake"}}
        self.f.assemble = lambda rid, *a, **k: (200, copy.deepcopy(d))
        return self.page(brief.build_fresh("falls-lake", self.T))

    def page(self, b):
        b.update(issuedAt=self.c.iso(self.T), reason="scheduled", issueDate="2026-12-01")
        out = self.h.unescape(brief.page(b, view_now=self.T))
        take = out.split('<div class="mb-take-body">', 1)[1].split("</div>", 1)[0]
        return b, [t for t in re.findall(r"<p>(.*?)</p>", take)], out

    def test_feed_active_leads_with_the_hazard(self):
        b, take, out = self.salt("active", True)
        self.assertTrue(take[0].startswith("Gale Warning"), take)
        self.assertNotIn("No advisories", " ".join(take))

    def test_feed_clear_with_trends_keeps_the_existing_sentence(self):
        b, take, out = self.salt("clear", True)
        self.assertEqual(take, ["No NWS marine advisories and no big overnight changes in the readings."])   # Ed t674u

    def test_feed_clear_without_trends_says_trends_missing(self):
        b, take, out = self.salt("clear", False)
        self.assertEqual(take, [brief.TAKE_CLEAR_NO_TRENDS])
        self.assertNotIn("no big overnight changes", " ".join(take).lower())

    def test_feed_unavailable_with_trends(self):
        b, take, out = self.salt("unknown", True)
        self.assertEqual(take, [brief.TAKE_ADV_UNKNOWN, brief.TAKE_STEADY])
        self.assertIn("NWS advisories were not available at issue time.", out)
        self.assertNotIn("No advisories", out)

    def test_feed_unavailable_without_trends_claims_nothing(self):
        b, take, out = self.salt("unknown", False)
        self.assertEqual(take, [brief.TAKE_ADV_UNKNOWN, brief.TAKE_NO_TRENDS])
        for bad in ("No advisories", "no big overnight changes", "No NWS marine advisories"):
            self.assertNotIn(bad, out)

    def test_feed_unavailable_with_a_rule_still_leads_with_the_gap(self):
        b, take, out = self.salt("unknown", True, built=True)
        self.assertEqual(take[0], brief.TAKE_ADV_UNKNOWN)
        self.assertIn("Wind has built 10 kt over the past 10 h.", take)

    def test_exact_wording(self):
        self.assertEqual(brief.TAKE_ADV_UNKNOWN, "NWS advisories could not be read at issue time, so this brief cannot say "
                         "whether any are in effect. Check NWS before heading out.")
        self.assertEqual(brief.TAKE_NO_TRENDS, "Overnight wind and seas trends were not available, so changes since last "
                         "night cannot be judged.")

    def test_fresh_clear_and_read_is_close_to_normal(self):
        b, take, out = self.fresh("clear", True)
        self.assertEqual(take, ["Lake and river readings are close to normal for the date."])

    def test_fresh_readings_missing_is_not_normal(self):
        b, take, out = self.fresh("clear", False)
        self.assertEqual(take, [brief.TAKE_FRESH_NOT_READ])
        self.assertNotIn("close to normal", out)

    def test_fresh_alerts_unavailable(self):
        b, take, out = self.fresh("unknown", True)
        self.assertEqual(take[0], brief.TAKE_FRESH_ALERTS_UNKNOWN)
        self.assertIn("NWS alerts were not available at issue time.", out)
        self.assertNotIn("No NWS alerts at the dam", out)


class AdvisoryStructuredStates(unittest.TestCase):
    """Ed t643u: advisory state is data (active / clear / unknown), not sentence matching. Unavailable has its own
    presentation on the page and in the share description; never the active style, never an all-clear. Clock pinned
    to the fixture instant T; local fixtures only."""
    T = CaptainsTakeMissingInformation.T
    setUp = CaptainsTakeMissingInformation.setUp
    tearDown = CaptainsTakeMissingInformation.tearDown
    alerts = CaptainsTakeMissingInformation.alerts
    salt = CaptainsTakeMissingInformation.salt
    fresh = CaptainsTakeMissingInformation.fresh
    page = CaptainsTakeMissingInformation.page

    def parts(self, out):
        sec = re.search(r'<section class="(mb-adv[^"]*)"[^>]*>(.*?)</section>', out, re.S)
        desc = re.search(r'<meta name="description" content="([^"]*)"', out).group(1)
        og = re.search(r'<meta property="og:description" content="([^"]*)"', out)
        return sec.group(1), sec.group(2), desc, (og.group(1) if og else desc)

    def check(self, kind, state):
        b, take, out = self.salt(state, True) if kind == "salt" else self.fresh(state, True)
        cls, body, desc, og = self.parts(out)
        self.assertEqual(b["hazards"]["status"], state)
        self.assertEqual(brief._adv_state(b), state)
        self.assertEqual(desc, og)
        return b, take, out, cls, body, desc

    def test_salt_active(self):
        b, take, out, cls, body, desc = self.check("salt", "active")
        self.assertEqual(cls, "mb-adv is-active mb-hz")
        self.assertTrue(take[0].startswith("Gale Warning"), take)
        self.assertIn("CURRENT: Gale Warning", desc)
        self.assertNotIn("not available", desc)

    def test_salt_clear(self):
        b, take, out, cls, body, desc = self.check("salt", "clear")
        self.assertEqual(cls, "mb-adv is-clear")
        self.assertIn("No NWS marine advisories for this area.", body)
        self.assertEqual(take, ["No NWS marine advisories and no big overnight changes in the readings."])   # Ed t674u: names what was checked
        self.assertNotIn("not available", desc)
        self.assertNotIn("Warning", desc)

    def test_salt_unavailable(self):
        b, take, out, cls, body, desc = self.check("salt", "unknown")
        self.assertEqual(cls, "mb-adv is-unknown")
        self.assertNotIn("is-active", out)
        self.assertNotIn("mb-adv is-clear", out)
        self.assertIn("NWS advisories were not available at issue time.", body)
        self.assertIn('<span class="mb-adv-na">Not available</span>', body)
        self.assertIn("This brief cannot say whether any are in effect. Check NWS before heading out.", body)
        self.assertEqual(take[0], brief.TAKE_ADV_UNKNOWN)
        self.assertIn("NWS advisories: not available at issue time; check NWS.", desc)
        for bad in ("No NWS", "No advisories", "CURRENT:"):
            self.assertNotIn(bad, desc)

    def test_fresh_active(self):
        b, take, out, cls, body, desc = self.check("fresh", "active")
        self.assertEqual(cls, "mb-adv is-active mb-hz")
        self.assertIn("Gale Warning", " ".join(take))
        self.assertIn("CURRENT: Gale Warning", desc)
        self.assertNotIn("not available", desc)

    def test_fresh_clear(self):
        b, take, out, cls, body, desc = self.check("fresh", "clear")
        self.assertEqual(cls, "mb-adv is-clear")
        self.assertIn("No NWS alerts at the dam point. River gauges and counties elsewhere are not checked.", body)   # Ed t674u
        self.assertEqual(take, ["Lake and river readings are close to normal for the date."])
        self.assertNotIn("not available", desc)

    def test_fresh_unavailable(self):
        b, take, out, cls, body, desc = self.check("fresh", "unknown")
        self.assertEqual(cls, "mb-adv is-unknown")
        self.assertNotIn("is-active", out)
        self.assertNotIn("mb-adv is-clear", out)
        self.assertIn("NWS alerts were not available at issue time.", body)
        self.assertIn('<span class="mb-adv-na">Not available</span>', body)
        self.assertEqual(take[0], brief.TAKE_FRESH_ALERTS_UNKNOWN)
        self.assertNotIn("No NWS alerts", " ".join(take))   # readings may be normal; alerts stay unknown, stated first
        self.assertIn("NWS alerts: not available at issue time; check NWS.", desc)
        self.assertNotIn("No NWS", desc)

    def test_structured_status_wins_over_sentence_text(self):
        b, take, out = self.salt("unknown", True)
        legacy_like = dict(b, hazards=dict(b["hazards"], line="Something that reads like an advisory."))
        self.assertEqual(brief._adv_state(legacy_like), "unknown")
        b2, _, _ = self.salt("active", True)
        self.assertEqual(brief._adv_state(dict(b2, hazards=dict(b2["hazards"], line="No NWS marine advisories."))), "active")

    def test_legacy_record_without_hazards_object(self):
        for state, line in (("unknown", "NWS advisories were not available at issue time."),
                            ("clear", "No NWS marine advisories for this area.")):
            b, take, out = self.salt(state, True)
            b.pop("hazards")
            self.assertEqual(brief._advisory(b)["text"], line)
            self.assertEqual(brief._advisory(b)["kind"], state)
            cls, body, desc, og = self.parts(self.h.unescape(brief.page(b, view_now=self.T)))
            self.assertEqual(cls, "mb-adv is-%s" % state)
            self.assertEqual("not available at issue time; check NWS." in desc, state == "unknown")

    def test_unavailable_has_its_own_css_rule(self):
        css = (Path(__file__).resolve().parents[1] / "brief.css").read_text()
        self.assertNotRegex(css, r"\.mb-adv\.is-clear\s*,\s*\.mb-adv\.is-unknown")
        rule = re.search(r"\.mb-adv\.is-unknown\s*\{([^}]*)\}", css).group(1)
        self.assertNotIn("--clear-bg", rule)
        self.assertNotIn("--warn-bg", rule)


class ShareDescriptionAdvisoryFirst(unittest.TestCase):
    """Ed t650u: the share / og / twitter description states the advisory state (as issued) before the routine
    readings, so the 300-character cut cannot drop it. Official NWS event names, warnings first, each once.
    Clock pinned to the fixture instant; local fixtures only."""
    T = CaptainsTakeMissingInformation.T
    setUp = CaptainsTakeMissingInformation.setUp
    tearDown = CaptainsTakeMissingInformation.tearDown
    salt = CaptainsTakeMissingInformation.salt
    fresh = CaptainsTakeMissingInformation.fresh
    page = CaptainsTakeMissingInformation.page
    ROWS = None

    def alerts(self, mode):
        if mode == "multi":
            return {"status": "ok", "items": self.ROWS}
        return CaptainsTakeMissingInformation.alerts(self, mode)

    def desc(self, out):
        d = re.search(r'<meta name="description" content="([^"]*)"', out).group(1)
        self.assertEqual(re.search(r'<meta property="og:description" content="([^"]*)"', out).group(1), d)
        self.assertEqual(re.search(r'<meta name="twitter:description" content="([^"]*)"', out).group(1), d)
        self.assertLessEqual(len(d), 301)
        return d

    def before_readings(self, d, sentence, first_reading="Wind "):
        self.assertIn(sentence, d)
        self.assertLess(d.index(sentence), d.index(first_reading), d)

    def test_active(self):
        b, take, out = self.salt("active", True)
        d = self.desc(out)
        self.before_readings(d, "NWS at issue, CURRENT: Gale Warning.")
        self.assertNotIn("not available", d)

    def test_clear(self):
        b, take, out = self.salt("clear", True)
        d = self.desc(out)
        self.before_readings(d, "No NWS marine advisories at issue.")
        self.assertNotIn("not available", d)
        self.assertNotIn("CURRENT", d)
        b, take, out = self.fresh("clear", True)
        self.before_readings(self.desc(out), "No NWS alerts at this point at issue. River gauges elsewhere not checked.", "Lake level")   # Ed t674u

    def test_unavailable(self):
        b, take, out = self.salt("unknown", True)
        d = self.desc(out)
        self.before_readings(d, "NWS advisories: not available at issue time; check NWS.")
        self.assertNotIn("No NWS", d)
        b, take, out = self.fresh("unknown", True)
        d = self.desc(out)
        self.before_readings(d, "NWS alerts: not available at issue time; check NWS.", "Lake level")
        self.assertNotIn("No NWS", d)

    def test_multiple_active_warning_first_each_once(self):
        T = self.T
        z = "S of Cape Lookout NC to Surf City NC out to 20 NM"
        self.ROWS = [{"event": "Small Craft Advisory", "onset": "2026-12-01T09:00:00+00:00", "ends": "2026-12-01T20:00:00+00:00", "areas": z},
                     {"event": "Gale Warning", "onset": "2026-12-01T09:00:00+00:00", "ends": "2026-12-01T20:00:00+00:00", "areas": z},
                     {"event": "Gale Warning", "onset": "2026-12-01T09:30:00+00:00", "ends": "2026-12-01T21:00:00+00:00", "areas": "Pamlico Sound"},
                     {"event": "Gale Watch", "onset": "2026-12-02T03:00:00+00:00", "ends": "2026-12-02T15:00:00+00:00", "areas": z}]
        b, take, out = self.salt("multi", True)
        d = self.desc(out)
        self.before_readings(d, "NWS at issue, CURRENT: Gale Warning, Small Craft Advisory; UPCOMING: Gale Watch.")
        self.assertEqual(d.count("Gale Warning"), 1)

    def test_questionable_wind_keeps_its_designation_after_the_advisory(self):
        b, take, out = self.salt("active", True)
        b["items"] = [[k, (v + " Questionable, uncorroborated reading.") if k == "Wind" else v] for k, v in b["items"]]
        d = self.desc(self.h.unescape(brief.page(b, view_now=self.T)))
        self.assertIn("Questionable reading", d)
        self.assertLess(d.index("NWS at issue, CURRENT: Gale Warning."), d.index("Questionable reading"))

    def test_paused_says_so_then_the_advisory_as_issued(self):
        b, take, out = self.salt("active", True)
        b2 = dict(b, current=False, staleNotice="Automatic Morning Brief publication is paused (the authorized period ended Nov 30, 2026). "
                  "This is the last published brief, from Tue Dec 1, 5:15 AM ET.")
        d = self.desc(self.h.unescape(brief.page(b2, view_now=self.T)))
        self.before_readings(d, "Publication paused; this is the last published brief.")
        self.assertLess(d.index("Publication paused"), d.index("NWS at issue, CURRENT: Gale Warning."))

    def test_long_text_truncation_never_drops_the_advisory(self):
        b, take, out = self.salt("active", True)
        b["items"] = [[k, (v + " " + "very long station description " * 20) if k in ("Wind", "Seas") else v] for k, v in b["items"]]
        b["regionName"] = b.get("regionName") or "Morehead City · Beaufort"
        d = self.desc(self.h.unescape(brief.page(b, view_now=self.T)))
        self.assertIn("NWS at issue, CURRENT: Gale Warning.", d)
        self.assertTrue(d.endswith("."))

    def test_legacy_record_active_uses_its_stored_line(self):
        b, take, out = self.salt("active", True)
        b.pop("hazards")
        d = self.desc(self.h.unescape(brief.page(b, view_now=self.T)))
        self.assertIn("NWS at issue: CURRENT: Gale Warning", d)
        self.assertLess(d.index("NWS at issue"), d.index("Wind "))

    def test_no_double_period_when_a_sentence_already_ends_at_the_limit(self):
        # The previous cut took [:300], dropped a partial word, and always added ".",
        # which produced "ET.." when the last kept word already ended with a period.
        text = (
            "Morning Brief for Hatteras Island, issued Tue Dec 1, 7:16 AM ET. "
            "NWS at issue, CURRENT: Small Craft Advisory. "
            "Wind 15 kt (observed), from NNE. "
            "Seas 6.2 ft (observed), every 6 s · buoy 41120 · 6:26 AM ET. "
            + ("more readings follow after the seas sentence " * 12)
        )
        out = brief._clip_share(text, 300)
        self.assertNotIn("..", out)
        self.assertLessEqual(len(out), 300)
        self.assertTrue(out.endswith("."))
        self.assertFalse(out.endswith(".."))
        self.assertIn("NWS at issue, CURRENT: Small Craft Advisory.", out)
        # ends on a complete sentence that was already in the source
        self.assertTrue(text.startswith(out))

    def test_word_boundary_truncation_when_no_sentence_fits_the_tail(self):
        # No period after the opening sentence until well past the limit: cut on a word.
        head = "NWS at issue, CURRENT: Gale Warning. Wind "
        tail = "verylongstationname " * 40
        text = head + tail
        out = brief._clip_share(text, 300)
        self.assertLessEqual(len(out), 300)
        self.assertNotIn("..", out)
        self.assertTrue(out.endswith("."))
        self.assertIn("NWS at issue, CURRENT: Gale Warning.", out)
        body = out[:-1] if out.endswith(".") and not text.startswith(out) else out
        # the last kept token is a whole word from the source, not a mid-word slice
        last = body.split()[-1]
        self.assertIn(last, text.split())
        self.assertFalse(out[-2].isalnum() and out[-1].isalnum() and not out.endswith("."))

    def test_short_share_text_is_not_given_an_extra_period(self):
        s = "Morning Brief for Hatteras Island, issued Tue Dec 1, 7:16 AM ET. NWS at issue, CURRENT: Small Craft Advisory."
        self.assertEqual(brief._clip_share(s), s)
        self.assertNotIn("..", brief._clip_share(s))

    def test_rendered_long_description_has_no_double_period(self):
        b, take, out = self.salt("active", True)
        b["items"] = [[k, (v + " " + "very long station description " * 20) if k in ("Wind", "Seas") else v] for k, v in b["items"]]
        d = self.desc(self.h.unescape(brief.page(b, view_now=self.T)))
        self.assertNotIn("..", d)
        self.assertLessEqual(len(d), 300)
        self.assertIn("NWS at issue, CURRENT: Gale Warning.", d)
        self.assertTrue(d.endswith("."))
        self.before_readings(d, "NWS at issue, CURRENT: Gale Warning.")


if __name__ == "__main__":
    unittest.main()
