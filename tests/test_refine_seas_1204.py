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
        big = self._b(13.1, 1.0)   # Ed t725u: one fixed 0-10 ft gauge on both tubes, even for a big reading
        for v in range(0, 11, 2):
            self.assertEqual(big.count('class="sb-tl" text-anchor="end">%d</text>' % v), 2)
        self.assertNotIn('text-anchor="end">12</text>', big)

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

    def _lane(self, h, swell):
        i = h.rfind('<div class="sb-inst', 0, h.index('id="swell-in-seas"'))
        return h[i:] if swell else h[:i]

    def test_zero_is_a_real_reading_at_the_zero_mark(self):
        h = self._b(0.0, 1.2)
        seas = self._lane(h, False)
        self.assertIn("0.0<small>ft</small>", seas)
        self.assertIn('class="sb-f sb-seas-i"', seas)   # drawn as a reading, not as missing
        self.assertNotIn("Not reporting", seas)
        self.assertIn('class="sb-ptr"', seas)

    def test_fractional_shows_exactly_and_sits_below_one_foot(self):
        h = self._b(2.3, 0.3)
        swell = self._lane(h, True)
        self.assertIn("0.3<small>ft</small>", swell)
        y = float(re.search(r'<path d="M46 ([0-9.]+) q', swell).group(1))
        y1 = RS._BOT_Y - (1 / 10) * (RS._BOT_Y - RS._TOP_Y)
        self.assertGreater(y, y1)
        self.assertLess(y, RS._BOT_Y)

    def test_missing_seas_is_never_zero_either(self):
        h = self._b(None, 1.2)
        seas = self._lane(h, False)
        self.assertIn("Not reporting", seas)
        self.assertNotIn('class="sb-f', seas)
        self.assertNotIn("0.0<small>ft</small>", seas)

    def test_stale_keeps_the_number_and_marks_the_tube(self):
        p = H.rf_parse_seas(_art(2.6, 1.1))
        p["swell_read"] = p["swell_read"] + " STALE"
        swell = self._lane(RS.seas_b(p), True)
        self.assertIn("1.1<small>ft</small>", swell)
        self.assertIn("sb-stale", swell)

    def test_extreme_reading_is_exact_and_marked_off_scale_never_capped(self):
        h = self._b(14.2, 4.0)
        seas, swell = self._lane(h, False), self._lane(h, True)
        self.assertIn("14.2<small>ft</small>", seas)
        self.assertNotIn("10.0<small>ft</small>", h)
        self.assertIn("OFF SCALE", seas)
        self.assertIn("sb-is-over", seas)
        self.assertIn('class="sb-over"', seas)
        self.assertIn("Seas 14.2 ft is above the 0–10 ft gauge", h)
        self.assertNotIn("OFF SCALE", swell)
        self.assertIn("4.0<small>ft</small>", swell)
        self.assertIn("seas 14.2 feet", h.lower())

    def test_edge_sheet_is_sample_labelled_and_needs_its_flag(self):
        page = ("<html><head></head><body><main>x</main>%s</body></html>" % _art(4.3, 1.2)).encode()
        out = RS.apply(page, {"seas": ["tubes"], "seas_sheet": ["1"]}).decode()
        self.assertEqual(out.count("SAMPLE · "), len(RS.SHEET_CASES))
        self.assertIn("Today (real reading)", out)
        self.assertIn("OFF SCALE", out)

    def test_concept_b_is_the_preview_default_and_a_stays_selectable(self):
        # Ed t728u: B is the default on the gated preview; A is one switch away (?seas=a or ?seas=gauge).
        page = ("<html><head></head><body>%s</body></html>" % _art(4.3, 1.2)).encode()
        for q in ({}, {"seas": [""]}, {"seas": ["tubes"]}, {"seas": ["TUBES"]}):
            self.assertIn(b"sb-pair", RS.apply(page, q), q)
        for q in ({"seas": ["a"]}, {"seas": ["gauge"]}, {"seas": ["b"]}, {"seas": ["c"]}, {"seas": ["off"]}, {"seas": ["0"]}):
            self.assertIs(RS.apply(page, q), page, q)
            self.assertFalse(RS.wants(q), q)

    def test_no_seas_card_means_nothing_to_replace(self):
        page = b"<html><head></head><body><p>lake</p></body></html>"
        self.assertIs(RS.apply(page, {}), page)


if __name__ == "__main__":
    unittest.main()
