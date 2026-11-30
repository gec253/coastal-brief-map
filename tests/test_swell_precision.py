"""Ed t633u D3 / t634u: source-supported swell precision. 10.5 s shows as 10.5 s (not 11 s); whole values stay whole
(no invented decimal); stored briefs are never recomputed. Local fixtures only."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import brief  # noqa: E402
import sprint_home  # noqa: E402

CASES = {10.5: "10.5", 11.0: "11", 11: "11", 11.1: "11.1", 9.96: "10", 7.25: "7.2"}


class SwellPrecision(unittest.TestCase):
    def test_rule(self):
        for v, want in CASES.items():
            self.assertEqual(sprint_home.period_s(v), want, v)
            self.assertEqual(brief.period_s(v), want, v)          # homepage and briefs agree

    def test_homepage_swell_tile(self):
        t = sprint_home._swell_tile({"kind": "observed", "status": "ok", "time": "2026-11-30T13:56:00Z",
                                     "station": {"id": "41159", "name": "Onslow Bay Outer"},
                                     "values": {"heightFt": 1.3, "periodS": 10.5, "dirCompass": "SSE"}})
        self.assertIn("10.5 s", repr(t))
        self.assertNotIn("11 s", repr(t))

    def test_dashboard_formatter(self):
        js = (ROOT / "dashboard.js").read_text()
        self.assertIn('periodTxt(v.periodS) + " s"', js)
        self.assertIn("Math.abs(p - Math.round(p)) < 0.05 ? String(Math.round(p)) : p.toFixed(1)", js)
        self.assertNotIn('fmt(v.periodS, 1) + " s"', js)

    def test_new_brief_line_only(self):
        src = (ROOT / "brief.py").read_text()
        self.assertIn('"%.1f ft at %s s from the %s (split from the buoy spectrum" % (sw["heightFt"], period_s(sw["periodS"])', src)
        # Formatting happens only when a brief is built; stored records are rendered from their stored text.
        self.assertEqual(len(re.findall(r"period_s\(", src)), 2)   # the definition and the build_salt line


if __name__ == "__main__":
    unittest.main()
