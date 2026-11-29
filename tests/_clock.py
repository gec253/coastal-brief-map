"""Test-only clock control. freshwater.assemble() decides whether a USGS reading
is stale from datetime.now(); fixtures use a fixed instant, so without a frozen
clock they age out as real time passes (maintenance Nov 29, 2026). This freezes
only freshwater's wall-clock date/time; time.time() (cache TTL, timeouts) stays
real so the behavior under test is unchanged."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import patch


def freeze_freshwater(testcase, now):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return now if tz else now.replace(tzinfo=None)
    p = patch("freshwater.datetime", Frozen)
    p.start()
    testcase.addCleanup(p.stop)
