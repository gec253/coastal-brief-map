"""Ed t678u: lift the 3-line clamp only on Clear alert boxes so the coverage disclaimer is fully visible.

The shared .dash-alert .al-meta clamp stays byte-identical. Active and Unavailable
presentation is unchanged. styles.css only; dashboard.js and lake.js are not edited.
"""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "322e5b6"
SHARED_CLAMP = (
    ".dash-alert .al-meta { display: -webkit-box; -webkit-box-orient: vertical; "
    "-webkit-line-clamp: 3; line-clamp: 3; overflow: hidden; }"
)
CLEAR_OVERRIDE = (
    ".dash-alert.is-clear .al-meta { display: block; -webkit-line-clamp: none; "
    "line-clamp: none; overflow: visible; }"
)


def _rule_body(css: str, selector: str) -> str | None:
    pat = re.compile(re.escape(selector) + r"\s*\{([^}]*)\}")
    m = pat.search(css)
    return m.group(1) if m else None


class ClearClampCss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = (ROOT / "styles.css").read_text()
        cls.base = subprocess.run(
            ["git", "show", BASE + ":styles.css"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout

    def test_shared_clamp_rule_is_byte_unchanged(self):
        self.assertEqual(self.css.count(SHARED_CLAMP), 1)
        self.assertEqual(self.base.count(SHARED_CLAMP), 1)
        self.assertEqual(_rule_body(self.css, ".dash-alert .al-meta"), _rule_body(self.base, ".dash-alert .al-meta"))

    def test_clear_state_lifts_the_clamp(self):
        self.assertEqual(self.css.count(CLEAR_OVERRIDE), 1)
        self.assertNotIn(CLEAR_OVERRIDE, self.base)
        body = _rule_body(self.css, ".dash-alert.is-clear .al-meta")
        self.assertIsNotNone(body)
        self.assertIn("display: block", body)
        self.assertRegex(body, r"-webkit-line-clamp:\s*none")
        self.assertRegex(body, r"(?<!webkit-)line-clamp:\s*none")
        self.assertIn("overflow: visible", body)

    def test_styles_css_diff_is_only_the_clear_override(self):
        expect = self.base.replace(SHARED_CLAMP + "\n", SHARED_CLAMP + "\n" + CLEAR_OVERRIDE + "\n", 1)
        self.assertEqual(self.css, expect)

    def test_active_and_unavailable_rules_are_byte_unchanged(self):
        # Color rules may target .al-meta; they must not touch the clamp, and must
        # match 322e5b6 exactly (no presentation change for active or unavailable).
        pat = re.compile(r"\.dash-alert\.is-(?:active|unknown)[^{]*\{[^}]*\}")
        self.assertEqual(pat.findall(self.css), pat.findall(self.base))
        for body in re.findall(r"\.dash-alert\.is-(?:active|unknown)[^{]*\{([^}]*)\}", self.css):
            self.assertNotIn("line-clamp", body)
            self.assertNotIn("text-overflow", body)
            self.assertNotIn("-webkit-box", body)
            self.assertNotIn("overflow:", body)


class UnchangedSources(unittest.TestCase):
    def test_dashboard_and_lake_js_match_322e5b6(self):
        for rel in ("dashboard.js", "lake.js"):
            # Ed t776u P1 / t782u: both files are re-pinned to the reviewed stale-alert correction commit e0fe48e.
            # Ed t790u: lake.js only is re-pinned to the reviewed freshwater alert refresh commit baa3b8c.
            # Ed Dec 10 8:06 PM P4A/P4B: dashboard.js only is re-pinned to the reviewed actual-station label commit f686acc.
            pinned = subprocess.run(
                # Ed t791u: lake.js only is re-pinned to the reviewed targeted-review commit 8b8a538.
                ["git", "show", "%s:%s" % ("8b8a538" if rel == "lake.js" else "f686acc", rel)], cwd=ROOT, capture_output=True, text=True, check=True
            ).stdout
            self.assertEqual((ROOT / rel).read_text(), pinned, rel)


if __name__ == "__main__":
    unittest.main()
