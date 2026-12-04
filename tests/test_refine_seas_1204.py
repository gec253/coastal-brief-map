"""Ed t724u: Seas & Swell Concept B, twin tubes (preview only). New tests; no existing test changed."""
from __future__ import annotations

import os
import re
import sys
import threading
import unittest
from datetime import date, datetime
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import helm_phase1 as H  # noqa: E402
import refine_seas_1204 as RS  # noqa: E402


def _art(seas=None, swell=None, kind="Observed"):
    return H.seas_lanes_html(
        seas_ft=seas, seas_detail=("Seas %s ft · 5 s dominant · from ENE" % seas) if seas is not None else "",
        swell_ft=swell, swell_detail=("SWELL %s ft · 10.5 s · from ESE Split from the wave spectrum · 4:56 AM ET" % swell) if swell is not None else "",
        src="Onslow Bay Outer (CDIP 217) · 41159 · 37 mi SSW · 4:56 AM ET", kind=kind, note="Combined wave height")


class SeasConceptB(unittest.TestCase):
    def _b(self, *a, **k):
        return RS.seas_b(H.rf_parse_seas(_art(*a, **k)))

    def test_keeps_readings_periods_directions_time_and_source(self):
        h = self._b(4.3, 1.2)
        for s in ("4.3<small>ft</small>", "1.2<small>ft</small>", "5 s dominant · from ENE", "10.5 s · from ESE",
                  "Swell split from the wave spectrum · 4:56 AM ET", "Onslow Bay Outer (CDIP 217)", "combined wave height"):
            self.assertIn(s, h)
        self.assertEqual(h.count('id="swell-in-seas"'), 1)
        self.assertIn("Do not add them.", h)
        self.assertNotRegex(h, r"(?i)total|combined seas and swell|\bsum\b")

    def test_same_scale_as_concept_a_on_both_tubes(self):
        h = self._b(4.3, 1.2)
        self.assertEqual(len(re.findall(r'class="sb-svg"', h)), 2)
        for v in range(0, 11, 2):
            self.assertEqual(h.count('class="sb-tl" text-anchor="end">%d</text>' % v), 2)
        big = self._b(13.1, 1.0)
        self.assertEqual(H.rf_scale_top([13.1, 1.0]), 14)
        self.assertIn("extended to 0–14 ft", big)

    def test_missing_reading_is_not_reporting_never_a_zero_fill(self):
        h = self._b(4.3, None)
        swell = h[h.index('id="swell-in-seas"'):]
        self.assertIn("Not reporting", swell)
        self.assertNotIn('class="sb-f', swell)
        self.assertIn('class="sb-f sb-seas-i"', h)

    def test_forecast_and_stale_are_marked(self):
        self.assertIn("sb-fc", self._b(4.3, 1.2, kind="Forecast"))
        p = H.rf_parse_seas(_art(4.3, 1.2))
        p["swell_read"] = p["swell_read"] + " STALE"
        h = RS.seas_b(p)
        self.assertIn('sb-stale', h)
        self.assertIn('<i class="k stale">STALE</i>', h)

    def test_only_on_request(self):
        page = ("<html><head></head><body>%s</body></html>" % _art(4.3, 1.2)).encode()
        self.assertIs(RS.apply(page, {}), page)
        self.assertIs(RS.apply(page, {"seas": ["a"]}), page)
        self.assertIn(b"sb-pair", RS.apply(page, {"seas": ["tubes"]}))


if __name__ == "__main__":
    unittest.main()
