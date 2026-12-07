"""Public all-clear wording (Ed t674u item 2). WORDING ONLY.

A public Clear names exactly what was checked (marine and coastal zones, or one point) and says that river and inland
county products are not checked. Unavailable stays distinct from Clear; active alerts are untouched; stored Morning
Brief records are never rewritten, only newly generated text changes.
"""
from __future__ import annotations

import html as _html
import re
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import brief
import brief_format
import homepage_boot
import signature_helm
import sprint_home

COASTAL_EV = "No NWS marine or coastal alerts"
COASTAL_SCOPE = "River and inland county products are not checked here."
POINT_EV = "No NWS alerts at this point"
POINT_SCOPE = "River gauges and counties elsewhere, including upstream, are not checked here."
OLD_PUBLIC = ("No NWS alerts right now", "No watches, warnings, or advisories", "No watches, warnings or advisories",
              "No NWS alerts at the dam.")
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def _src(name):
    return (ROOT / name).read_text(encoding="utf-8")


class Helm(unittest.TestCase):
    def test_coastal_clear_names_scope(self):
        h = signature_helm.hazards_html({"state": "clear", "items": []}, None)
        self.assertIn(COASTAL_EV + " right now", h)
        self.assertIn(COASTAL_SCOPE, h)
        self.assertIn('class="haz clear"', h)
        self.assertNotIn("No NWS alerts right now", h)

    def test_fresh_clear_names_point(self):
        h = signature_helm.hazards_html({"state": "clear", "items": []}, None, True)
        self.assertIn(POINT_EV + " right now", h)
        self.assertIn(POINT_SCOPE, h)

    def test_unknown_is_not_clear(self):
        h = signature_helm.hazards_html({"state": "unknown", "items": [{"event": "Alerts unavailable", "meta": "x"}]}, None)
        self.assertNotIn("haz clear", h)
        self.assertNotIn("No NWS", h)


class HomeStrip(unittest.TestCase):
    def test_clear_lists_zones_and_scope(self):
        inner, cls = homepage_boot.render_alerts_html({"status": "ok", "items": [], "zones": ["NCZ199", "AMZ158"]})
        self.assertEqual(cls, "is-clear")
        self.assertIn(COASTAL_EV, inner)
        self.assertIn("None right now for NCZ199, AMZ158. " + COASTAL_SCOPE, inner)

    def test_unavailable_stays_unknown(self):
        inner, cls = homepage_boot.render_alerts_html({"status": "unavailable", "items": []})
        self.assertEqual(cls, "is-unknown")
        self.assertIn("Alerts unavailable", inner)
        self.assertNotIn("No NWS", inner)

    def test_active_row_unchanged(self):
        a = {"status": "ok", "zones": ["AMZ158"], "items": [{"event": "Small Craft Advisory", "ends": "2026-12-03T12:00:00+00:00"}]}
        inner, cls = homepage_boot.render_alerts_html(a)
        self.assertIn("Small Craft Advisory", inner)
        self.assertNotIn("not checked here", inner)


class SprintHome(unittest.TestCase):
    def test_salt_and_fresh(self):
        c = sprint_home._alerts({"status": "ok", "items": []})
        self.assertEqual(c["state"], "clear")
        self.assertEqual(c["items"][0], {"event": COASTAL_EV, "meta": COASTAL_SCOPE})
        f = sprint_home._alerts({"status": "ok", "items": []}, fresh=True)
        self.assertEqual(f["items"][0], {"event": POINT_EV, "meta": POINT_SCOPE})

    def test_unavailable_stays_unknown(self):
        self.assertEqual(sprint_home._alerts({"status": "unavailable"})["state"], "unknown")
        self.assertEqual(sprint_home._alerts(None, fresh=True)["state"], "unknown")


class Scripts(unittest.TestCase):
    def test_dashboard_js(self):
        s = _src("dashboard.js")
        self.assertIn('<span class="al-ev">No NWS marine or coastal alerts</span>', s)
        self.assertIn("River and inland county products are not checked here.", s)
        self.assertNotIn("No NWS alerts right now", s)
        self.assertNotIn("No watches, warnings, or advisories", s)
        # Ed t776u P1: a third could-not-check state (Unavailable with last-known history); the two existing ones are untouched.
        self.assertEqual(s.count("Alerts unavailable"), 3)

    def test_lake_js(self):
        s = _src("lake.js")
        self.assertIn('<span class="al-ev">No NWS alerts at this point</span>', s)
        self.assertIn("River gauges and counties elsewhere, including upstream, are not checked here.", s)
        self.assertNotIn("No NWS alerts right now", s)
        self.assertNotIn("No watches, warnings, or advisories", s)
        self.assertIn("Alerts unavailable", s)


class BylCard(unittest.TestCase):
    def test_source_strings(self):
        for name in ("byl_data.py", "byl_page.py"):
            s = _src(name)
            self.assertIn("River gauges and counties elsewhere, including upstream, are not checked here.", s, name)
            self.assertIn("An empty list is not an all-clear.", s, name)


class BriefGeneration(unittest.TestCase):
    def test_salt_clear_line_names_marine(self):
        h = brief_format.format_hazards({"status": "ok", "items": []}, NOW)
        self.assertEqual(h["status"], "clear")
        # Already scoped to marine advisories (accurate as is); the Status-now box carries the river/inland caveat.
        self.assertEqual(h["line"], "No NWS marine advisories for this area.")
        self.assertTrue(h["line"].lower().startswith("no nws"))   # brief._adv_state still reads it as clear

    def test_fresh_clear_line_names_point(self):
        h = brief_format.format_fresh_alerts({"status": "ok", "items": []}, NOW)
        self.assertEqual(h["status"], "clear")
        self.assertTrue(h["line"].startswith("No NWS alerts at the dam point."))
        self.assertIn("elsewhere are not checked", h["line"])
        self.assertTrue(h["line"].lower().startswith("no nws"))

    def test_unavailable_line_unchanged(self):
        for fn in (brief_format.format_hazards, brief_format.format_fresh_alerts):
            h = fn({"status": "unavailable"}, NOW)
            self.assertEqual(h["status"], "unknown")
            self.assertEqual(h["line"].lower().startswith("no nws"), False)

    def test_take_clear_steady_is_marine_scoped(self):
        self.assertTrue(brief.TAKE_CLEAR_STEADY.startswith("No NWS marine advisories"))
        self.assertNotIn("No advisories", brief.TAKE_CLEAR_STEADY)

    def test_share_clear_names_scope_and_active_stays_first(self):
        salt = {"hazards": {"status": "clear"}, "items": [("Advisories", "No NWS marine advisories for this area.")]}
        self.assertEqual(brief._share_advisory(salt), "No NWS marine advisories at issue.")
        new = {"hazards": {"status": "clear"}, "items": [("Alerts", "No NWS alerts at the dam point. River gauges and counties elsewhere are not checked.")]}
        self.assertEqual(brief._share_advisory(new), "No NWS alerts at this point at issue. River gauges elsewhere not checked.")
        old = {"hazards": {"status": "clear"}, "items": [("Alerts", "No NWS alerts at the dam.")]}   # stored before this release
        self.assertEqual(brief._share_advisory(old), "No NWS alerts at issue.")
        unk = {"hazards": {"status": "unknown"}, "items": [("Alerts", "NWS alerts were not available at issue time.")]}
        self.assertTrue(brief._share_advisory(unk).startswith("NWS alerts: not available"))


class StatusNowBox(unittest.TestCase):
    def _box(self, water):
        b = {"waterType": water, "issuedEt": "Wed Dec 2, 5:15 AM ET", "items": []}
        sn = {"ok": True, "trusted": True, "current": [], "issued": [], "checkedAt": NOW.isoformat()}
        return brief._status_now_html(b, sn, _html.escape, NOW)

    def test_saltwater(self):
        h = self._box("saltwater")
        self.assertIn("No NWS marine or coastal alerts for this area right now. River and inland county products are not checked here.", h)
        self.assertNotIn("No NWS watches, warnings or advisories", h)

    def test_freshwater(self):
        h = self._box("freshwater")
        self.assertIn("No NWS alerts at this point right now. River gauges and counties elsewhere, including upstream, are not checked here.", h)

    def test_unavailable_not_clear(self):
        b = {"waterType": "saltwater", "issuedEt": "x", "items": []}
        h = brief._status_now_html(b, {"ok": False, "checkedAt": NOW.isoformat()}, _html.escape, NOW)
        self.assertIn("is-unknown", h)
        self.assertNotIn("mb-now-clear", h)

    def test_untrusted_empty_has_no_clear_line(self):
        b = {"waterType": "saltwater", "issuedEt": "x", "items": []}
        sn = {"ok": True, "trusted": False, "current": [], "checkedAt": NOW.isoformat()}
        h = brief._status_now_html(b, sn, _html.escape, NOW)
        self.assertNotIn("mb-now-clear", h)


class StoredBriefIsNeverRewritten(unittest.TestCase):
    """A stored (archived) brief keeps the exact words it was issued with; only new briefs get new text."""

    def test_page_renders_stored_text_verbatim(self):
        import test_brief_hazards_1124 as th
        VIEW = th.VIEW
        b, _ = th.Page()._page("crystal-coast")
        legacy = "No NWS marine advisories for this area."
        b["hazards"] = {"status": "clear", "current": [], "upcoming": [], "line": legacy}
        b["items"] = [list(it) for it in b["items"]]
        for it in b["items"]:
            if it[0] == "Advisories":
                it[1] = legacy
        b["items"] = [tuple(it) for it in b["items"]]
        out = brief.page(b, view_now=VIEW)
        self.assertIn(_html.escape(legacy), out)
        self.assertNotIn("River and inland county products are not checked.", out)
        self.assertEqual(b["hazards"]["line"], legacy)

    def test_no_stored_record_rewrite_code(self):
        # The only generators of the new words are the build functions and the live Status-now box.
        for name in ("brief.py", "brief_format.py"):
            self.assertNotRegex(_src(name), r"(?i)rewrite_(stored|archive)|migrate_(stored|archive)")


class NoOverbroadPhrases(unittest.TestCase):
    PUBLIC = ("signature_helm.py", "homepage_boot.py", "sprint_home.py", "dashboard.js", "lake.js", "brief.py",
              "brief_format.py", "byl_data.py", "byl_page.py")

    def test_old_phrases_gone_from_public_surfaces(self):
        for name in self.PUBLIC:
            s = _src(name)
            for old in OLD_PUBLIC:
                self.assertNotIn(old, s, "%s still has %r" % (name, old))
            self.assertNotRegex(s, r'"No advisories ')

    def test_every_clear_is_scoped(self):
        # every public Clear wording carries either a scope phrase or the point/marine qualifier
        for name in self.PUBLIC:
            s = _src(name)
            for m in re.finditer(r'No NWS (?:marine or coastal )?(?:alerts|marine advisories)[^"\']{0,60}', s):
                if name == "brief.py" and m.group(0) == 'No NWS alerts at issue.':
                    # the one deliberate unscoped string: share text for briefs stored before this release
                    self.assertIn("stored older brief keeps its old", s[m.start() - 300:m.start()])
                    continue
                self.assertRegex(s[m.start():m.start() + 400], r"not checked|marine|coastal|not an all-clear|not available",
                                 "%s: %s" % (name, m.group(0)))


if __name__ == "__main__":
    unittest.main()
