"""t750u item 4: one bounded usgs_iv retry on a fast 502/503; never on timeouts or slow failures."""
import unittest
from unittest import mock

import freshwater

IV = "https://waterservices.usgs.gov/nwis/iv/?sites=02087183&t=1205"


_NO_CACHE = {"cache_get": None, "cache_get_any": None, "cache_put_ttl": None}


def _run(fetcher, url=IV, clock=None):
    # The server's disk-cache hooks are installed once the whole suite has imported server.py; take them out so
    # these tests only exercise the fetch loop (a cached 200 from one test must not hide another test's fetches).
    freshwater.reset_caches()
    prev = freshwater._FETCH
    freshwater.install_fetch(fetcher)
    sleeps = []
    try:
        with mock.patch.dict(freshwater.conditions._hooks, _NO_CACHE), \
                mock.patch.object(freshwater.time, "sleep", side_effect=sleeps.append):
            body = freshwater._get_body(url, 60)
    finally:
        freshwater.install_fetch(prev)
    return body, sleeps


class IvRetry(unittest.TestCase):
    def test_fast_502_retries_once_with_backoff_and_succeeds(self):
        calls = []

        def fetcher(url, timeout=None, tries=None):
            calls.append(timeout)
            return (502, "text/plain", b"Bad Gateway") if len(calls) == 1 else (200, "application/json", b"{}")

        body, sleeps = _run(fetcher)
        self.assertEqual(body, b"{}")
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [freshwater.IV_RETRY_BACKOFF])
        self.assertLessEqual(calls[1], freshwater.IV_TOTAL_BUDGET)
        self.assertGreaterEqual(calls[1], freshwater.IV_RETRY_MIN_TIMEOUT)

    def test_persistent_502_makes_exactly_two_attempts(self):
        calls = []

        def fetcher(url, timeout=None, tries=None):
            calls.append(url)
            return 502, "text/plain", b"Bad Gateway"

        body, _ = _run(fetcher)
        self.assertIsNone(body)
        self.assertEqual(len(calls), 1 + freshwater.IV_EXTRA_TRIES)

    def test_timeout_is_not_retried(self):
        calls = []

        def fetcher(url, timeout=None, tries=None):
            calls.append(url)
            return 504, "text/plain", b"timed out"

        body, _ = _run(fetcher)
        self.assertIsNone(body)
        self.assertEqual(len(calls), 1)

    def test_non_retryable_status_is_not_retried(self):
        calls = []

        def fetcher(url, timeout=None, tries=None):
            calls.append(url)
            return 404, "text/plain", b"nope"

        _run(fetcher)
        self.assertEqual(len(calls), 1)

    def test_slow_502_is_not_retried(self):
        calls = []
        clock = {"t": 1000.0}

        def fetcher(url, timeout=None, tries=None):
            calls.append(url)
            clock["t"] += freshwater.IV_RETRY_FAST_S + 5  # the failure took too long to be a "fast" 502
            return 502, "text/plain", b"Bad Gateway"

        with mock.patch.object(freshwater.time, "time", side_effect=lambda: clock["t"]):
            body, _ = _run(fetcher)
        self.assertIsNone(body)
        self.assertEqual(len(calls), 1)

    def test_retry_skipped_when_budget_is_spent(self):
        calls = []
        clock = {"t": 1000.0}

        def fetcher(url, timeout=None, tries=None):
            calls.append(timeout)
            clock["t"] += freshwater.IV_RETRY_FAST_S - 0.5  # fast enough to qualify, but the budget is nearly spent
            return 502, "text/plain", b"Bad Gateway"

        with mock.patch.object(freshwater, "IV_TOTAL_BUDGET", 20), \
                mock.patch.object(freshwater.time, "time", side_effect=lambda: clock["t"]):
            body, _ = _run(fetcher)
        self.assertIsNone(body)
        self.assertEqual(len(calls), 1, "a retry that cannot get a useful timeout must not run")

    def test_total_worst_case_stays_inside_result_timeout(self):
        worst = freshwater.IV_RETRY_FAST_S + freshwater.IV_RETRY_BACKOFF + (
            freshwater.IV_TOTAL_BUDGET - freshwater.IV_RETRY_FAST_S - freshwater.IV_RETRY_BACKOFF)
        self.assertLessEqual(worst, freshwater.RESULT_TIMEOUT)

    def test_stat_retry_unchanged_and_other_urls_never_retry(self):
        calls = []

        def fetcher(url, timeout=None, tries=None):
            calls.append(url)
            return 502, "text/plain", b"Bad Gateway"

        _run(fetcher, url="https://waterservices.usgs.gov/nwis/stat/?sites=02087183&t=1205")
        self.assertEqual(len(calls), 1 + freshwater.STAT_EXTRA_TRIES)
        calls.clear()
        _run(fetcher, url="https://api.water.noaa.gov/nwps/v1/gauges/x?t=1205")
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
