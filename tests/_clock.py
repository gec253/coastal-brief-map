"""Test-only clock control. freshwater.assemble() decides whether a USGS reading
is stale from datetime.now(); fixtures use a fixed instant, so without a frozen
clock they age out as real time passes (maintenance Nov 29, 2026). This freezes
only freshwater's wall-clock date/time; time.time() (cache TTL, timeouts) stays
real so the behavior under test is unchanged."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import patch


class _Meta(type):
    # Modules do isinstance(x, datetime); real datetimes must still count.
    def __instancecheck__(cls, inst):
        return isinstance(inst, datetime)


def _frozen(now):
    class Frozen(datetime, metaclass=_Meta):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)
    return Frozen


def freeze_freshwater(testcase, now):
    p = patch("freshwater.datetime", _frozen(now))
    p.start()
    testcase.addCleanup(p.stop)


def freeze_modules(testcase, now, *module_names):
    """Freeze `datetime.now()` inside the named application modules (each does
    `from datetime import datetime`), so 'today vs another day' decisions such as
    the weekday prefix in homepage_boot.et_time and alert/tide staleness match the
    fixture's own instant instead of the real date. Test-only; no app change."""
    for name in module_names:
        p = patch(name + ".datetime", _frozen(now))
        p.start()
        testcase.addCleanup(p.stop)
