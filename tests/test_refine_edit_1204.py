"""Ed t724u: identity lanes on top of rf_refine_html (preview only). New tests; no existing test changed."""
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
import refine_edit_1204 as RE_  # noqa: E402


class IdentityLanes(unittest.TestCase):
    DOC = ('<html><head></head><body><main><p class="hp2-lane hp2-lane-water"><b>Know the Water</b><span>Conditions, marine tools and viewers</span></p>'
           '<p class="hp2-next"><a href="#ow-h"><b>I. On the Water</b></a></p>'
           '<section class="chapter water" aria-labelledby="ow-h"><h2 id="ow-h" class="chap"><span>I.</span> On the Water</h2>'
           '<p class="hp2-next"><a href="#cl-h"><b>II. The Coast</b></a></p></section>'
           '<p class="hp2-lane hp2-lane-coast"><b>Live the Coast</b><span>Catch Wall, photography and Coastal Life</span></p>'
           '<section class="chapter coast" aria-labelledby="cl-h"><p class="phrase">More than the forecast.</p>'
           '<h2 class="chap" id="cl-h"><span>II.</span> The Coast</h2></section></main></body></html>')

    def test_each_identity_and_heading_once_without_numerals(self):
        out = RE_.apply(H.rf_refine_html(self.DOC).encode(), {}, True).decode()
        self.assertEqual(out.count(">Know the Water<"), 1)
        self.assertEqual(out.count(">Live the Coast<"), 1)
        self.assertEqual(out.count(">On the Water</h2>"), 1)
        self.assertEqual(out.count(">The Coast</h2>"), 1)
        for gone in ("<span>I.</span>", "<span>II.</span>", "hp2-next", "Conditions, marine tools and viewers",
                     "Catch Wall, photography and Coastal Life"):
            self.assertNotIn(gone, out)
        self.assertLess(out.index(">Live the Coast<"), out.index('class="chapter coast"'))

    def test_off_switches(self):
        d = H.rf_refine_html(self.DOC).encode()
        self.assertIs(RE_.apply(d, {"edit": ["0"]}, True), d)
        self.assertIs(RE_.apply(d, {}, False), d)


if __name__ == "__main__":
    unittest.main()
