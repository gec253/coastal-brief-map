"""Helm hazard time/meta line wraps on narrow phones (Ed t748u).

The .t span in preview/helm/helm.css (inlined on public and preview Helm homes)
used white-space:nowrap, so a long official issued/expires line ran past a 390px
viewport. This file pins the wrap-only correction. No wording is truncated.
"""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROD = "9b06c2e"
CSS_PATH = "preview/helm/helm.css"

WRAP = "white-space:normal;overflow-wrap:anywhere;min-width:0"
OLD_T = ".t{white-space:nowrap}"
NEW_T = ".t{" + WRAP + "}"
OLD_ROWS = ".haz-rows .t,.haz-rows .ie{white-space:nowrap}"
NEW_ROWS = ".haz-rows .t{" + WRAP + "}.haz-rows .ie{white-space:nowrap}"


def _rule_body(css: str, selector: str) -> str | None:
    m = re.search(re.escape(selector) + r"\{([^}]*)\}", css)
    return m.group(1) if m else None


def _desktop_photo_block() -> str:
    """Exactly the text the reviewed desktop photo correction d5cb6e4 appended to helm.css (Ed t856u/t857u, Dec 12 2026)."""
    show = lambda rev: subprocess.run(["git", "show", "%s:%s" % (rev, CSS_PATH)], cwd=ROOT,
                                      capture_output=True, text=True, check=True).stdout
    before, after = show("d5cb6e4^"), show("d5cb6e4")
    assert after.startswith(before)
    return after[len(before):]


class HelmHazardWrapCss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = (ROOT / CSS_PATH).read_text()
        cls.prod = subprocess.run(
            ["git", "show", "%s:%s" % (PROD, CSS_PATH)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout

    def test_meta_line_wraps_and_is_not_truncated(self):
        for sel in (".t", ".haz-rows .t"):
            body = _rule_body(self.css, sel)
            self.assertIsNotNone(body, sel)
            self.assertIn("white-space:normal", body, sel)
            self.assertIn("overflow-wrap:anywhere", body, sel)
            self.assertIn("min-width:0", body, sel)
            self.assertNotIn("nowrap", body, sel)
            self.assertNotIn("ellipsis", body, sel)
            self.assertNotIn("line-clamp", body, sel)
            self.assertNotIn("hidden", body, sel)

    def test_badge_labels_stay_on_one_line(self):
        body = _rule_body(self.css, ".haz-rows .ie")
        self.assertIsNotNone(body)
        self.assertIn("white-space:nowrap", body)

    def test_production_had_the_nowrap_rules(self):
        self.assertEqual(self.prod.count(OLD_T), 1)
        self.assertEqual(self.prod.count(OLD_ROWS), 1)
        self.assertNotIn(NEW_T, self.prod)
        self.assertNotIn(NEW_ROWS, self.prod)

    def test_helm_css_diff_is_only_the_two_wrap_rules(self):
        expect = self.prod.replace(OLD_T, NEW_T, 1).replace(OLD_ROWS, NEW_ROWS, 1)
        # Ed t856u/t857u (Dec 12 2026): plus exactly the reviewed desktop photo block appended by d5cb6e4, read byte for byte from that commit.
        expect += _desktop_photo_block()
        self.assertEqual(self.css, expect)


class WordingPreserved(unittest.TestCase):
    def test_item_meta_still_emits_full_issued_and_expires(self):
        import river_alerts as ra
        text = ra.item_meta({
            "phase": "in_effect",
            "issued": "Sat Dec 5, 5:27 AM ET",
            "expires": "Sat Dec 5, 11:00 AM ET",
        })
        self.assertEqual(
            text,
            "In effect · Issued Sat Dec 5, 5:27 AM ET · Expires Sat Dec 5, 11:00 AM ET",
        )
        self.assertNotIn("…", text)
        self.assertNotIn("...", text)

    def test_hazards_html_keeps_the_full_meta_line(self):
        import signature_helm
        html = signature_helm.hazards_html({
            "state": "active",
            "items": [{
                "event": "Dense Fog Advisory",
                "tag": "In effect",
                "meta": "In effect · Issued Sat Dec 5, 5:27 AM ET · Expires Sat Dec 5, 11:00 AM ET",
            }],
        }, None, fresh=True)
        self.assertIn("Dense Fog Advisory", html)
        self.assertIn("In effect · Issued Sat Dec 5, 5:27 AM ET · Expires Sat Dec 5, 11:00 AM ET", html)
        self.assertIn('class="t"', html)
        self.assertNotIn("ellipsis", html)
        self.assertNotIn("&hellip;", html)


if __name__ == "__main__":
    unittest.main()
