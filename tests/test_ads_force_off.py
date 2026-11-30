"""Manual emergency ad pause ADS_FORCE_OFF (Ed t629u D5, authorized t630u).

Isolated local config only: a temporary ads.json path, patched evaluators and a patched process
environment. No live Render setting is read or changed, and no test ever turns ads on for real.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import server  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "ads.json"
        self.p_path = mock.patch.object(server, "ADS_PATH", self.path)
        self.p_path.start()
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("ADS_FORCE_OFF", None)

    def tearDown(self):
        self.env.stop()
        self.p_path.stop()
        self.tmp.cleanup()

    def auto(self, **kw):
        now = server.now_utc()
        base = {"adsOn": True, "mode": "full", "hardPause": False, "reducedRegions": [], "reasons": ["No warnings."],
                "evaluatedAt": server.iso(now), "lastGoodEvaluatedAt": server.iso(now), "fetchOk": True,
                "coverageComplete": True, "pauseReason": None, "knownWarnings": [], "holdUntil": None,
                "settledSince": None, "holdStartedAt": None, "outageStartedAt": None, "alerts": [], "resumeAfter": None}
        base.update(kw)
        return base

    def persisted(self):
        return json.loads(self.path.read_text())


class ForceOff(Base):
    def test_values_that_force_off(self):
        for v in ("1", "true", "TRUE", " yes ", "on"):
            os.environ["ADS_FORCE_OFF"] = v
            self.assertTrue(server.ads_force_off(), v)
        for v in ("", "0", "false", "off", "no", "force-on", "2"):
            os.environ["ADS_FORCE_OFF"] = v
            self.assertFalse(server.ads_force_off(), v)

    def test_suppresses_a_fresh_cached_ads_on_decision(self):
        self.path.write_text(json.dumps(self.auto()))
        with mock.patch.object(server, "evaluate_ads", side_effect=AssertionError("cache should be used")):
            self.assertTrue(server.get_ads()["adsOn"])          # control: the cached automatic decision is ads-on
            os.environ["ADS_FORCE_OFF"] = "1"
            r = server.get_ads()                                  # evaluated before the cached decision is returned
        self.assertFalse(r["adsOn"])
        self.assertEqual(r["mode"], "paused")
        self.assertEqual(r["pauseReason"], "manual")
        self.assertTrue(r["manualPause"])
        self.assertEqual(r["reducedRegions"], [])
        self.assertTrue(r["automatic"]["adsOn"])                 # automatic reason kept separately
        self.assertNotIn("manualPause", self.persisted())        # never written to the automatic state

    def test_never_turns_ads_on(self):
        self.path.write_text(json.dumps(self.auto(adsOn=False, mode="paused", hardPause=True, pauseReason="warning",
                                                  knownWarnings=[{"event": "Gale Warning"}])))
        for v in ("1", "0", "force-on", ""):
            os.environ["ADS_FORCE_OFF"] = v
            with mock.patch.object(server, "evaluate_ads", side_effect=AssertionError):
                self.assertFalse(server.get_ads()["adsOn"], v)

    def test_cannot_override_automatic_weather_pause_and_reasons_stay_independent(self):
        os.environ["ADS_FORCE_OFF"] = "1"
        warn = self.auto(adsOn=False, mode="paused", hardPause=True, pauseReason="warning",
                         knownWarnings=[{"event": "Gale Warning", "ends": "2026-11-30T17:00:00Z"}])
        with mock.patch.object(server, "evaluate_ads", return_value=warn):
            r = server.get_ads(force=True)
        self.assertEqual(r["pauseReason"], "manual")
        self.assertEqual(r["automatic"]["pauseReason"], "warning")
        self.assertTrue(r["hardPause"])
        self.assertEqual(r["knownWarnings"], warn["knownWarnings"])

    def test_hazard_tracking_continues_and_hold_is_not_erased(self):
        os.environ["ADS_FORCE_OFF"] = "1"
        start = server.now_utc() - timedelta(hours=2)
        hold = self.auto(adsOn=False, mode="paused", pauseReason="hold", settledSince=server.iso(start),
                         holdStartedAt=server.iso(start), holdUntil=server.iso(start + server.RESUME_AFTER),
                         resumeAfter=server.iso(start + server.RESUME_AFTER))
        calls = []
        with mock.patch.object(server, "evaluate_ads", side_effect=lambda prev, now=None: calls.append(prev) or hold):
            r = server.get_ads(force=True)
        self.assertEqual(len(calls), 1)                          # automatic evaluation still ran
        saved = self.persisted()
        self.assertEqual(saved["pauseReason"], "hold")           # automatic state persisted as-is
        self.assertEqual(saved["holdUntil"], hold["holdUntil"])
        self.assertEqual(r["automatic"]["holdUntil"], hold["holdUntil"])
        # Removal: exactly the automatic decision, hold intact.
        os.environ.pop("ADS_FORCE_OFF")
        with mock.patch.object(server, "evaluate_ads", side_effect=AssertionError("cache")):
            r2 = server.get_ads()
        self.assertEqual(r2["pauseReason"], "hold")
        self.assertFalse(r2["adsOn"])
        self.assertNotIn("manualPause", r2)
        self.assertEqual(r2["holdUntil"], hold["holdUntil"])

    def test_fail_closed_during_feed_outage_with_and_without_manual(self):
        with mock.patch.object(server, "_evaluate_ads", side_effect=RuntimeError("feed down")):
            for v in ("1", None):
                if v:
                    os.environ["ADS_FORCE_OFF"] = v
                else:
                    os.environ.pop("ADS_FORCE_OFF", None)
                r = server.get_ads(force=True)
                self.assertFalse(r["adsOn"])
                self.assertFalse(r["fetchOk"])
        self.assertEqual(r["pauseReason"], "unknown")             # removal leaves the automatic fail-closed reason

    def test_removal_returns_to_automatic_logic_only(self):
        self.path.write_text(json.dumps(self.auto()))
        os.environ["ADS_FORCE_OFF"] = "1"
        with mock.patch.object(server, "evaluate_ads", side_effect=AssertionError):
            self.assertFalse(server.get_ads()["adsOn"])
            os.environ["ADS_FORCE_OFF"] = "0"
            r = server.get_ads()
        self.assertEqual(r, self.auto() | {"evaluatedAt": r["evaluatedAt"], "lastGoodEvaluatedAt": r["lastGoodEvaluatedAt"]})

    def test_stale_unsafe_ads_on_cache_still_refused_underneath(self):
        old = server.now_utc() - timedelta(minutes=30)
        self.path.write_text(json.dumps(self.auto(evaluatedAt=server.iso(old), lastGoodEvaluatedAt=server.iso(old))))
        with mock.patch.object(server, "evaluate_ads", return_value=self.auto(fetchOk=False)):
            r = server.get_ads()
        self.assertFalse(r["adsOn"])                              # existing cache protection unchanged

    def test_api_ads_diagnostics_expose_reason_not_secrets(self):
        os.environ["ADS_FORCE_OFF"] = "1"
        self.path.write_text(json.dumps(self.auto()))
        with mock.patch.object(server, "evaluate_ads", side_effect=AssertionError):
            r = server.get_ads()
        blob = json.dumps(r)
        self.assertIn('"pauseReason": "manual"', blob)
        self.assertNotIn("ADS_FORCE_OFF=", blob)
        self.assertNotIn("PREVIEW_KEY", blob)


if __name__ == "__main__":
    unittest.main()
