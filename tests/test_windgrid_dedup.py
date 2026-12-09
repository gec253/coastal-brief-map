"""Single-flight deduplication for windgrid.latest_grid (mocked upstream only; no network)."""
from __future__ import annotations

import sys
import threading
import time
import tracemalloc
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
import datetime as dt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import windgrid as W  # noqa: E402

NOW = dt.datetime(2026, 12, 8, 14, 0, tzinfo=dt.timezone.utc).timestamp()
GRID = {"nx": 2, "ny": 2, "la1": 36.0, "lo1": 283.0, "dx": 0.25, "dy": 0.25, "scan": 0}
REF = dt.datetime(2026, 12, 8, 12, 0, tzinfo=dt.timezone.utc)


def msgs(_b):
    return [{"cat": 2, "num": 2, "grid": GRID, "ref": REF, "fhour": 2, "values": [1.0, 2.0, 3.0, 4.0]},
            {"cat": 2, "num": 3, "grid": GRID, "ref": REF, "fhour": 2, "values": [0.5, 0.5, 0.5, 0.5]}]


class Upstream:
    def __init__(self, delay=0.2, fail=False, gate=None):
        self.calls = 0; self.delay = delay; self.fail = fail; self.gate = gate; self.lk = threading.Lock()

    def __call__(self, url):
        with self.lk:
            self.calls += 1
        if self.gate is not None:
            self.gate.wait(5)
        time.sleep(self.delay)
        if self.fail:
            raise URLError("mock upstream down")
        return b"grib"


class Dedup(unittest.TestCase):
    def setUp(self):
        W._cache.clear(); W._inflight.clear()
        p = patch.object(W, "decode", msgs); p.start(); self.addCleanup(p.stop)
        self.addCleanup(W._cache.clear); self.addCleanup(W._inflight.clear)

    def burst(self, n=12, now=NOW):
        out = [None] * n; start = threading.Barrier(n)
        def go(i):
            start.wait(); out[i] = W.latest_grid(now=now)
        ts = [threading.Thread(target=go, args=(i,)) for i in range(n)]
        [t.start() for t in ts]; [t.join(10) for t in ts]
        return out

    def test_cold_12_concurrent_one_upstream_then_warm_zero(self):
        up = Upstream()
        with patch.object(W, "_fetch", up):
            res = self.burst()
            self.assertEqual(up.calls, 1)
            self.assertTrue(all(r is res[0] for r in res))
            self.assertEqual(set(res[0]), {"ok", "kind", "source", "run", "valid", "forecastHour", "units", "nx", "ny",
                                           "la1", "lo1", "dx", "dy", "scan", "ahead", "u", "v"})
            self.assertEqual(res[0]["lo1"], -77.0)
            self.burst()
            self.assertEqual(up.calls, 1)   # warm: 0 upstream
        self.assertEqual(W._inflight, {})

    def test_stale_cache_refetches_once(self):
        up = Upstream(delay=0.05)
        with patch.object(W, "_fetch", up):
            self.burst(4)
            self.burst(12, now=NOW + 1801)
            self.assertEqual(up.calls, 2)
            W.latest_grid(now=NOW + 1801 + 1799)
            self.assertEqual(up.calls, 2)

    def test_failure_reaches_all_waiters_not_cached_then_recovers(self):
        up = Upstream(delay=0.05, fail=True)
        with patch.object(W, "_fetch", up):
            res = self.burst()
            self.assertEqual(up.calls, 4)      # one leader, 4 run attempts (unchanged), no follower fetches
            for r in res:
                self.assertEqual((r["ok"], r["error"]), (False, "Model wind is unavailable right now."))
            self.assertEqual(W._cache, {}); self.assertEqual(W._inflight, {})
            up.fail = False
            r = W.latest_grid(now=NOW)
            self.assertTrue(r["ok"]); self.assertEqual(up.calls, 5)

    def test_missing_uv_still_rejected_and_not_cached(self):
        with patch.object(W, "_fetch", Upstream(delay=0)), patch.object(W, "decode", lambda b: []):
            r = W.latest_grid(now=NOW)
        self.assertEqual((r["ok"], r["detail"]), (False, "U/V missing")); self.assertEqual(W._cache, {})

    def test_hung_leader_does_not_block_followers_forever(self):
        gate = threading.Event(); up = Upstream(delay=0, gate=gate)
        with patch.object(W, "_fetch", up), patch.object(W, "FLIGHT_WAIT", 0.3):
            lead = threading.Thread(target=W.latest_grid, kwargs={"now": NOW}); lead.start()
            while not W._inflight:
                time.sleep(0.01)
            t0 = time.monotonic(); r = W.latest_grid(now=NOW); waited = time.monotonic() - t0
            self.assertFalse(r["ok"]); self.assertLess(waited, 1.5); self.assertEqual(up.calls, 1)
            gate.set(); lead.join(5)
        self.assertEqual(W._inflight, {}); self.assertIn("v", W._cache)

    def test_memory_no_lingering_flight_entries(self):
        up = Upstream(delay=0)
        with patch.object(W, "_fetch", up):
            self.burst(4); W._cache.clear()
            tracemalloc.start(); before = tracemalloc.take_snapshot()
            for i in range(30):
                self.burst(6); W._cache.clear()
            after = tracemalloc.take_snapshot(); tracemalloc.stop()
        growth = sum(s.size_diff for s in after.compare_to(before, "filename") if "windgrid" in str(s.traceback))
        self.assertEqual(W._inflight, {}); self.assertEqual(up.calls, 31)
        self.assertLess(growth, 64 * 1024, growth)


if __name__ == "__main__":
    unittest.main()
