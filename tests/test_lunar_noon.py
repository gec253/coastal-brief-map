"""One lunar illumination at local noon America/New_York on every surface (Ed t629u D4, t630u). No network."""
from __future__ import annotations

import copy
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import brief  # noqa: E402
import brief_astro  # noqa: E402
import byl_data  # noqa: E402
import signature_helm  # noqa: E402


class Shared(unittest.TestCase):
    def test_noon_et_and_label(self):
        m = brief_astro.moon_at_local_noon(date(2026, 11, 30))
        self.assertEqual(m["calculatedAt"], "2026-11-30T12:00:00-05:00")
        self.assertEqual(m["label"], "calculated for local noon (12:00 PM ET)")
        self.assertEqual((m["name"], m["illuminationPct"]), ("Waning Gibbous", 55))

    def test_midnight_rollover_uses_the_et_date(self):
        # 04:59Z on Dec 1 is still 11:59 PM Nov 30 in New York; 05:01Z is Dec 1.
        self.assertEqual(brief_astro.local_date_et(datetime(2026, 12, 1, 4, 59, tzinfo=timezone.utc)), date(2026, 11, 30))
        self.assertEqual(brief_astro.local_date_et(datetime(2026, 12, 1, 5, 1, tzinfo=timezone.utc)), date(2026, 12, 1))
        a = signature_helm.moon(datetime(2026, 12, 1, 4, 59, tzinfo=timezone.utc), "X")[1]
        b = signature_helm.moon(datetime(2026, 11, 30, 5, 1, tzinfo=timezone.utc), "X")[1]
        self.assertEqual(a, b)   # the whole ET day shows one value

    def test_dst_transitions(self):
        for d, off in ((date(2026, 3, 7), "-05:00"), (date(2026, 3, 8), "-04:00"), (date(2026, 3, 9), "-04:00"),
                       (date(2026, 10, 31), "-04:00"), (date(2026, 11, 1), "-05:00"), (date(2026, 11, 2), "-05:00")):
            n = brief_astro.local_noon_et(d)
            self.assertEqual(n.isoformat(), "%sT12:00:00%s" % (d.isoformat(), off))
            self.assertEqual(brief_astro.moon_at_local_noon(d)["calculatedAt"], n.isoformat())
        # On both change days the ET date at 23:30 local is still that date.
        self.assertEqual(brief_astro.local_date_et(datetime(2026, 3, 9, 3, 30, tzinfo=timezone.utc)), date(2026, 3, 8))
        self.assertEqual(brief_astro.local_date_et(datetime(2026, 11, 2, 4, 30, tzinfo=timezone.utc)), date(2026, 11, 1))


class Surfaces(unittest.TestCase):
    NOW = datetime(2026, 11, 30, 12, 34, tzinfo=timezone.utc)   # 7:34 AM ET, when 58% vs 55% was seen

    def test_homepage_brief_and_byl_agree(self):
        html, info = signature_helm.moon(self.NOW, "Beaufort Inlet")
        brief_m = brief_astro.for_region("crystal-coast", date(2026, 11, 30), brief_astro.ET)["moon"]
        byl = byl_data.sun_moon({"la": 34.72, "lo": -76.67}, date(2026, 11, 30))
        self.assertEqual(info["pct"], 55)
        self.assertEqual(brief_m["illuminationPct"], 55)
        self.assertEqual(byl["moon_pct"], 55)
        self.assertEqual({info["name"], brief_m["name"], byl["moon_phase"]}, {"Waning Gibbous"})
        self.assertIn("calculated for local noon (12:00 PM ET)", html)
        self.assertEqual(brief_m["calculatedFor"], "local noon ET")
        self.assertEqual(byl["moon_calc"], brief_astro.NOON_LABEL)

    def test_homepage_no_longer_uses_now(self):
        src = (ROOT / "signature_helm.py").read_text()
        self.assertNotIn("brief_astro.moon_illumination(now)", src)


class HistoricalBriefs(unittest.TestCase):
    STORED = {"regionId": "crystal-coast", "astro": {"status": "ok", "sunriseEt": "6:54 AM", "sunsetEt": "4:55 PM",
                        "moon": {"name": "Waning Gibbous", "illuminationPct": 61, "fraction": 0.6123, "waxing": False}}}

    def test_stored_record_renders_as_stored_and_is_not_rewritten(self):
        b = copy.deepcopy(self.STORED)
        out = brief._astro_html(b, brief.html.escape if hasattr(brief, "html") else (lambda s: s))
        self.assertEqual(b, self.STORED)                 # never modified
        self.assertIn("61% illuminated", out)            # stored value, not recomputed
        self.assertNotIn("calculated for local noon", out)   # no label added to records that did not carry it

    def test_new_records_carry_the_label(self):
        b = {"regionId": "crystal-coast", "astro": brief_astro.for_region("crystal-coast", date(2026, 11, 30), brief_astro.ET)}
        out = brief._astro_html(b, brief.html.escape)
        self.assertIn("55% illuminated", out)
        self.assertIn("calculated for local noon (12:00 PM ET)", out)


class SwellPrecision(unittest.TestCase):
    def test_dashboard_keeps_source_decimal(self):
        # The dashboards already show a source's 10.5 s (one decimal). The homepage tile (sprint_home.py) and the
        # brief swell line are held by other guards (test_signature_helm_preview.Frozen, test_launch_audit_1119.SwellRow).
        self.assertIn('fmt(v.periodS, 1) + " s"', (ROOT / "dashboard.js").read_text())

if __name__ == "__main__":
    unittest.main()
