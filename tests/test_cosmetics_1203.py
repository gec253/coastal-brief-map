"""Cosmetic fixes for 3 Dec 2026 (Ed t687u): dark-mode Access Source link contrast
and de-duplicated Regional Wind Reference source information.

Code changes are confined to preview/before-you-launch/byl.css (one dark-only
rule for a.lk2s) and the Regional Wind Reference note in byl_data.py. Existing
tests and guards are not edited.
"""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

import byl_data as B
import byl_page as P
import tests._clock as clock
from tests.test_byl import CEDAR, EMERALD, NOW, RECS
from tests.test_byl_wind_backup import runp

ROOT = Path(__file__).resolve().parents[1]
BASE = "e5b4798"

# Ed t823u Priority 2 (Dec 10, 2026): content-fingerprint hardening. FP_PIN_MANIFEST locks tests/_content_fingerprints.py.
FP_PIN_MANIFEST = "a8a1607c98350fd171f69c3facc613b0a582bb8bbb984c2622aa4dea59c7c920"  # FP-PIN
FP_PIN_PEER = "bd5798ae5e75707a2689381b7c8f22a5a834665db0cf50b9f1e3a4f524990fc6"  # FP-PIN (masked sha256 of tests/test_nav_v2.py)
CSS_PATH = "preview/before-you-launch/byl.css"
LIGHT_LK2S = (
    ".lk2s{color:var(--carolina);font-weight:600;text-decoration:underline;"
    "text-underline-offset:3px;overflow-wrap:anywhere}"
)
DARK_LK2S = "html.dark .lk2s,.dark .lk2s{color:#B3DDF5}"
# Measured in headless Chrome (iPhone UA): a.lk2s sits on section.card,
# whose dark background is --p1 #0F2F47. Before this change the link used
# dark --carolina #8CC9EA (7.68:1). Light --carolina #1D5381 on --p1 #FFFDF8
# is unchanged (7.93:1).
CARD_DARK_BG = "#0F2F47"
CARD_LIGHT_BG = "#FFFDF8"
BEFORE_DARK_FG = "#8CC9EA"
AFTER_DARK_FG = "#B3DDF5"
LIGHT_FG = "#1D5381"
EXCEPTIONS = (EMERALD, CEDAR)


def _rel_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a: str, b: str) -> float:
    l1, l2 = _rel_luminance(a), _rel_luminance(b)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _git_show(rev: str, rel: str) -> str:
    return subprocess.run(
        ["git", "show", "%s:%s" % (rev, rel)], cwd=ROOT,
        capture_output=True, text=True, check=True,
    ).stdout


class AccessSourceContrast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = (ROOT / CSS_PATH).read_text()
        cls.base = _git_show(BASE, CSS_PATH)

    def test_light_mode_source_link_rule_is_byte_unchanged(self):
        self.assertEqual(self.css.count(LIGHT_LK2S), 1)
        self.assertEqual(self.base.count(LIGHT_LK2S), 1)
        # The only CSS addition is the dark-mode override immediately after it.
        self.assertIn(LIGHT_LK2S + "\n" + "/* Dark-mode Access card Source link", self.css)
        self.assertNotIn(DARK_LK2S, self.base)

    def test_dark_mode_source_link_uses_pinned_color(self):
        self.assertEqual(self.css.count(DARK_LK2S), 1)
        self.assertIn("#B3DDF5", DARK_LK2S)
        # Light tokens and the unscoped .lk2s rule still point at --carolina.
        self.assertRegex(self.css, r":root\{[^}]*--carolina:#1D5381")
        self.assertRegex(self.css, r":root\{[^}]*--p1:#FFFDF8")
        self.assertRegex(self.css, r"html\.dark,\.dark\{[^}]*--p1:#0F2F47")

    def test_dark_contrast_meets_wcag_aa_and_improves_on_the_card(self):
        before = _contrast(BEFORE_DARK_FG, CARD_DARK_BG)
        after = _contrast(AFTER_DARK_FG, CARD_DARK_BG)
        self.assertAlmostEqual(before, 7.68, places=2)
        self.assertAlmostEqual(after, 9.60, places=2)
        self.assertGreaterEqual(after, 4.5)
        self.assertGreater(after, before)
        light = _contrast(LIGHT_FG, CARD_LIGHT_BG)
        self.assertAlmostEqual(light, 7.93, places=2)
        self.assertGreaterEqual(light, 4.5)

    def test_access_card_html_is_byte_identical_to_production(self):
        # Contrast is CSS-only; the Access card markup, including the Source link,
        # stays byte-identical to e5b4798.
        self.assertEqual(
            (ROOT / "byl_page.py").read_text(),
            _git_show(BASE, "byl_page.py"),
        )
        for sid in (CEDAR, EMERALD):
            self.assertIn('class="lk2s"', P.access_card(RECS[sid]))


class WindReferenceSourceText(unittest.TestCase):
    def setUp(self):
        clock.freeze_modules(self, NOW, "byl_data")

    def _ref(self, sid):
        d, _ = runp(sid, preview=True, knjm_age_min=76, coops_age_min=10)
        w = d["cards"]["wind_obs"]
        self.assertEqual(w["role"], "regional_wind_reference")
        return w, P.card_html(w)

    def test_source_information_is_said_once_and_keeps_required_elements(self):
        for sid in EXCEPTIONS:
            cfg = B.WIND_REFERENCE_EXCEPTION[sid]
            w, html = self._ref(sid)
            note = w["note"]
            src = w["source"]
            when = w["when"]
            dist = "%.1f mi %s" % (cfg["distance_mi"], cfg["direction"])

            # De-duplicated: the secondary observation time is no longer restated
            # as "Observed <time>." in the note; it remains on the source line.
            self.assertNotRegex(note, r"(?<!last )Observed ")
            self.assertIn(when, src + " " + html)
            self.assertIn(when, html)
            # Time appears in the visible source line, not again in the note.
            self.assertNotIn("Observed %s" % when, note)
            self.assertIn(when, html)
            visible_src = re.search(r'<details class="src srcd">([\s\S]*?)</summary>', html)
            self.assertIsNotNone(visible_src)
            self.assertIn(when, visible_src.group(1))

            # Station distance stays prominent in the note (visible, not only Details).
            self.assertIn(cfg["secondary_name"], note)
            self.assertIn(dist, note)
            self.assertIn("%s of this ramp" % dist, note)
            note_ps = re.findall(r'<p class="note">([^<]*)</p>', html)
            measured = next((n for n in note_ps if "Measured at" in n), None)
            self.assertIsNotNone(measured)
            self.assertIn(dist, measured)
            self.assertIn(cfg["secondary_name"], measured)

            # Disclosure that the reading was not measured at the ramp.
            self.assertIn("not measured at the ramp", html)
            self.assertIn("Local wind is unavailable", html)

            # Provenance that is unique (not a repeat of the source line) stays:
            # where it was measured, KNJM's last observation, official link.
            self.assertIn("east end of Bogue Sound", note)
            self.assertIn(cfg["primary_name"], note)
            self.assertIn(cfg["primary_id"], note)
            self.assertIn("last observed", note)
            self.assertIn("Official source: NOAA CO-OPS", html)
            self.assertIn("8656483", src)
            self.assertIn(dist, src)

    def test_both_exception_ramps_use_their_own_distance(self):
        notes = {}
        for sid in EXCEPTIONS:
            w, html = self._ref(sid)
            notes[sid] = w["note"]
            self.assertIn("%.1f mi" % B.WIND_REFERENCE_EXCEPTION[sid]["distance_mi"], w["note"])
            self.assertIn("%.1f mi" % B.WIND_REFERENCE_EXCEPTION[sid]["distance_mi"], html)
        self.assertIn("25.0 mi E", notes[CEDAR])
        self.assertIn("19.3 mi E", notes[EMERALD])
        self.assertNotEqual(notes[CEDAR], notes[EMERALD])

    def test_primary_fresh_path_is_unchanged(self):
        d, _ = runp(CEDAR, preview=True, knjm_age_min=10, coops_age_min=10)
        w = d["cards"]["wind_obs"]
        self.assertEqual(w["role"], "primary")
        self.assertEqual(w["note"], "Measured at the station, not at the ramp. Airport anemometer over land.")


class Isolation(unittest.TestCase):
    def test_only_expected_application_files_differ_from_e5b4798(self):
        """Whole-repo isolation against e5b4798 (restored, Ed t693u): tracked diffs and
        untracked files must all be in the named set below. Nothing else may change."""
        proc = subprocess.run(
            ["git", "diff", "--name-only", BASE, "--", "."],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        changed = {x for x in proc.stdout.split() + untracked.stdout.split() if x != "data/ads.json"}
        allowed = {
            "byl_data.py",
            "preview/before-you-launch/byl.css",
            "tests/test_cosmetics_1203.py",
            "docs/COSMETICS_1203.md",
            "docs/BEFORE_YOU_LAUNCH.md",
            # Clock/arrow branch integ/arrow-bylwave1-1203 (Ed t685u-t688u, preview only):
            "compass_rose.py",                  # arrow pointer module, cookie-gated preview
            "server.py",                        # three hunks, all inside cookie-gated preview routes
            "tests/test_compass_rose_1202.py",  # clock fix and arrow tests
            "docs/COMPASS_ROSE_1202.md",        # arrow/clock docs
            # River coverage docs (Ed t689u):
            "docs/RIVER_ALERTS_PREVIEW.md",
            # Intermittent-test notes, in the already-allowlisted file (Ed t689u):
            "docs/TESTING.md",
            # Falls Lake Durham coverage (preview only), named by Ed t695u and approved for this check by Ed t697u:
            "river_alerts.py",                  # REGION_SCOPE["falls-lake"]: Wake + Durham + NCZ025
            "tests/test_river_alerts_preview.py",  # Falls Lake scope and failed-feed regression tests
            # Guard amendment approved by name (Ed t689u): cosmetics names only.
            "tests/test_nav_v2.py",
            # Ed t725u (Dec 4, 2026): exactly these nine Ed t724u preview files, named one by one (allowlist only).
            "refine_moon_1204.py", "tests/test_refine_moon_1204.py", "docs/REFINE_1204_MOON.md",
            "refine_seas_1204.py", "tests/test_refine_seas_1204.py", "docs/REFINE_1204_SEAS.md",
            "refine_edit_1204.py", "tests/test_refine_edit_1204.py", "docs/REFINE_1204_EDITORIAL.md",
            # Ed t739u (Dec 4, 2026): allowlist only, the two files amended under Ed t738ua0.
            "tests/test_featured_home.py",
            "tests/test_helm_phase1.py",
            # Ed t748u (Dec 5, 2026): allowlist only, the three Daylight preview files, named one by one.
            "refine_daylight_1205.py",
            "tests/test_daylight_1205.py",
            "docs/DAYLIGHT_1205.md",
            # Ed t756u (Dec 5, 2026): allowlist only, exactly these 15 freshwater-reliability files, named one by one.
            "freshwater.py",
            "fresh-home.js",
            "signature_helm.py",
            "wind_instrument.py",
            "docs/FRESHWATER_RELIABILITY_1205.md",
            "tests/fresh_poll_harness_1205.js",
            "tests/test_fresh_iv_retry_1205.py",
            "tests/test_fresh_poll_wording_1205.py",
            "tests/test_fresh_warm_order_1205.py",
            "tests/test_hatteras_backup_label_1205.py",
            "tests/test_fresh_retry_guard_1205.py",
            "tests/test_alert_display_1126.py",
            "tests/test_freshwater_v4.py",
            "tests/test_signature_helm_preview.py",
            "tests/test_wind_instrument.py",
            # Ed t761u (Dec 5, 2026): allowlist only, exactly this one file (Retry-test race fix authorized by Ed t760u).
            "tests/test_freshwater_first_paint.py",
            # Ed t763u (Dec 5, 2026): allowlist only, exactly this one file (preview-b clock freeze authorized by Ed t763u).
            "tests/test_preview_b_1121.py",
            # Ed t750u / t762u (Dec 5, 2026): allowlist only, the three advisory-overflow files, named one by one.
            "preview/helm/helm.css",
            "tests/test_advisory_overflow_1205.py",
            "docs/ADVISORY_OVERFLOW_1205.md",
            # Ed t762u (Dec 5, 2026): Release 2 public integration, exactly this one new test file.
            "tests/test_release2_public_1205.py",
            # Ed t776u P1 / t782u (Dec 6, 2026): stale NWS alert correction, exactly these 16 files (brief.py: Ed t786u), named one by one.
            "dashboard.js",
            "conditions.py",
            "homepage_boot.py",
            "lake.js",
            "brief.py",   # Ed t786u: retired-host NWS links only
            "tests/test_alert_safety_1206.py",
            "tests/_t633u_pins.py",
            "tests/test_public_allclear_wording.py",
            "tests/test_clear_clamp_1202.py",
            "tests/test_alert_display_1126.py",
            "tests/test_ramp_finder_preview.py",
            "tests/test_signature_helm_preview.py",
            "tests/test_brief_consistency_preview.py",
            "tests/test_cape_fear.py",
            "tests/test_identity_preview.py",
            "tests/test_freshwater_first_paint.py",
            # Ed t790u (Dec 7, 2026): freshwater alert refresh, exactly these three files, named one by one
            # (freshwater.py, signature_helm.py, lake.js and the amended tests are already listed above).
            "sprint_home.py",
            "tests/test_freshwater_alert_refresh_1207.py",
            "tests/fw_alert_clock_harness.js",
            # Ed t820u Priority 2 (Dec 9, 2026): saltwater upstream diagnostic logging, exactly these two new files (server.py already listed).
            "salt_upstream_log.py",
            "tests/test_salt_upstream_log.py",
            # Ed t827u Priority 1 (Dec 10, 2026 evening): X-CB-Release tests and the permanent fingerprint authorization ledger.
            "tests/test_release_header_1211.py",
            # Ed (Dec 15, 2026), proposed authorization reference CB-2026-12-15-P3-PROD-01-TESTS: regression tests for the snapshot 410 retirement and the ads.json restriction (server.py already listed).
            "tests/test_endpoint_corrections_1215.py",
            "docs/engineering/fingerprint-authorization-ledger.md",
            # Ed t852u/t853u (Dec 12, 2026): Morning Brief prevention candidate dd83c0b, exactly these three new-to-this-base files (brief.py and server.py already listed).
            ".github/scripts/morning_brief.py",
            ".github/workflows/morning-brief-wake.yml",
            "tests/test_mb_prevention_1211.py",
            # Ed t856u/t857u (Dec 12 2026): desktop photo correction d5cb6e4, exactly these two stylesheets (preview/helm/helm.css and signature_helm.py already listed).
            "folio-chrome.css",
            "preview/catch-wall/catch-wall.css",
            # Ed t858u/t859u (Dec 12 2026): tests/test_whats_biting_preview.py amended by the fifth protected-test amendment; newly differs from e5b4798.
            "tests/test_whats_biting_preview.py",
        }
        literal_allowlist = frozenset(allowed)  # Ed t823u P2: compared with the manifest below
        # Ed named authorization (Dec 9, 2026): windgrid.py + tests/test_windgrid_dedup.py only, hash-pinned.
        # Ed t821u named authorization (Dec 9, 2026): fingerprint lock on tests/_windgrid_allow.py itself.
        import hashlib as _hashlib
        self.assertEqual(_hashlib.sha256((ROOT / "tests/_windgrid_allow.py").read_bytes()).hexdigest(),
                         "9e877576ba62382e7a6807282508b17a9e3884c3bf3b5851b34cb8804537447f",
                         "tests/_windgrid_allow.py differs from the authorized version")
        from tests._windgrid_allow import allowed as _windgrid_allowed
        allowed |= _windgrid_allowed(ROOT)
        # Ed t823u Priority 2 (Dec 10, 2026): the content-fingerprint manifest is allowed by name only while its sha256 matches the pin.
        self.assertEqual(_hashlib.sha256((ROOT / "tests/_content_fingerprints.py").read_bytes()).hexdigest(), FP_PIN_MANIFEST,
                         "tests/_content_fingerprints.py differs from the authorized version")
        allowed.add("tests/_content_fingerprints.py")
        self.assertTrue(changed <= allowed, changed - allowed)
        # Ed t823u Priority 2 (Dec 10, 2026): content fingerprints. Every existing assertion above and below is unchanged; these add that
        # any file differing from the base must also match its pinned sha256, the reviewed allowlist must be unchanged, and the two
        # safeguard tests must be the authorized versions (see tests/_content_fingerprints.py for how a legitimate change is authorized).
        from tests import _content_fingerprints as _fp
        self.assertEqual(_fp.masked_sha256(ROOT / "tests/test_nav_v2.py"), FP_PIN_PEER,
                         "tests/test_nav_v2.py (peer safeguard) differs from the authorized version")
        _fp_problems = _fp.verify(ROOT, "cosmetics_1203@e5b4798", changed, literal_allowlist, exempt=_windgrid_allowed(ROOT))
        self.assertEqual(_fp_problems, [], "content fingerprint check failed:\n  " + "\n  ".join(_fp_problems))
        self.assertIn("byl_data.py", changed)
        self.assertIn("preview/before-you-launch/byl.css", changed)

    def test_only_expected_byl_files_differ_from_e5b4798(self):
        """Within the Before You Launch files, exactly byl_data.py and byl.css differ."""
        proc = subprocess.run(
            ["git", "diff", "--name-only", BASE, "--", "."],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        changed = {x for x in proc.stdout.split()
                   if x.startswith(("byl_", "preview/before-you-launch/", "stations/byl_"))}
        self.assertEqual(changed, {"byl_data.py", "preview/before-you-launch/byl.css"})

    def test_byl_data_diff_is_only_the_reference_note(self):
        base = _git_show(BASE, "byl_data.py")
        now = (ROOT / "byl_data.py").read_text()
        old = (
            '"Observed %s. %s (%s) last observed %s."\n'
            '            % (cfg["secondary_name"], cfg["distance_mi"], cfg["direction"], _fmt(st),\n'
            '               cfg["primary_name"], cfg["primary_id"], last_p)'
        )
        new = (
            '"%s (%s) last observed %s."\n'
            '            % (cfg["secondary_name"], cfg["distance_mi"], cfg["direction"],\n'
            '               cfg["primary_name"], cfg["primary_id"], last_p)'
        )
        self.assertIn(old, base)
        self.assertNotIn(old, now)
        self.assertEqual(now, base.replace(old, new, 1))


if __name__ == "__main__":
    unittest.main()
