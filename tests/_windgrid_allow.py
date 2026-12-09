"""Allowlist for the approved wind-grid single-flight change (Ed named authorization, Dec 9, 2026).

Exactly two files, each allowed only while its sha256 equals the approved version, plus this module itself.
Any other edit to windgrid.py or its test, or any other new/changed file, still fails the isolation tests.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

PINS = {
    "windgrid.py": "cc10a54bdf921ca002be97d3a5de413ac4d59865d832b22e69cca7fa1d960f79",
    "tests/test_windgrid_dedup.py": "b03488931bc9ab6ddd8dc197e46f032abd07e191fff3e6f280756d4b339a3155",
}


def allowed(root: Path) -> frozenset:
    ok = {"tests/_windgrid_allow.py"}
    for rel, digest in PINS.items():
        f = root / rel
        if f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() == digest:
            ok.add(rel)
    return frozenset(ok)
