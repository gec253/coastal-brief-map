"""t453u NAV_V2 private preview: shared masthead, phone-first section nav, Guides cards.

Off by default (byte-identical public output); on with NAV_V2=1 or the preview cookie."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import nav_v2  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEY = "preview-test-key-24-chars-ok"
PROD = "b9dec48"

# Ed t823u Priority 2 (Dec 10, 2026): content-fingerprint hardening. FP_PIN_MANIFEST locks tests/_content_fingerprints.py.
FP_PIN_MANIFEST = "a8a1607c98350fd171f69c3facc613b0a582bb8bbb984c2622aa4dea59c7c920"  # FP-PIN
FP_PIN_PEER = "181f7682fc3292cce24b1143c8c70470af4e08e8cb33797d4678ae60ecc49ca5"  # FP-PIN (masked sha256 of tests/test_cosmetics_1203.py)
ENV_KEYS = ("PREVIEW_KEY", "NAV_V2", "MORNING_BRIEF_ENABLED", "FRESHWATER_ENABLED",
            "PUBLIC_WHATS_BITING", "PUBLIC_RAMPS", "PUBLIC_RAMP_MAP")
LIVE = {"PUBLIC_WHATS_BITING": "1", "PUBLIC_RAMPS": "1", "MORNING_BRIEF_ENABLED": "1", "FRESHWATER_ENABLED": "1"}


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _req(self, path, env=None, cookie=None):
        saved = {k: os.environ.get(k) for k in ENV_KEYS}
        try:
            for k in ENV_KEYS:
                os.environ.pop(k, None)
            for k, v in (env or {}).items():
                os.environ[k] = v
            conn = HTTPConnection("127.0.0.1", self.port, timeout=60)
            conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
            r = conn.getresponse()
            body = r.read()
            conn.close()
            return r.status, body
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def _cookie(self):
        return "%s=%s" % (self.server.PREVIEW_COOKIE, self.server._preview_cookie_value(KEY))


PAGES = (("/reports", "biting"), ("/reports/crystal-coast", "biting"), ("/ramps", "ramps"),
         ("/ramps/usace-jordan-poes-ridge", "ramps"), ("/feedback", ""))


class OffByDefault(Server):
    def test_no_v2_markup_without_flag_or_cookie(self):
        for path, _ in PAGES + (("/", "conditions"),):
            status, body = self._req(path, env=LIVE)
            self.assertEqual(status, 200, path)
            for marker in (b"data-nav-v2", b"cb-nav-v2", b'class="cbn"', b'class="cbg"'):
                self.assertNotIn(marker, body, path)

    def test_wrong_cookie_and_flag_values_stay_off(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        _, body = self._req("/reports", env=env, cookie="cb_preview=nope")
        self.assertNotIn(b"data-nav-v2", body)
        for v in ("0", "false", "off", ""):
            _, body = self._req("/ramps", env=dict(LIVE, NAV_V2=v))
            self.assertNotIn(b"data-nav-v2", body, v)

    def test_preview_cookie_turns_it_on(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        _, body = self._req("/reports", env=env, cookie=self._cookie())
        self.assertIn(b"data-nav-v2", body)


class SecondaryPages(Server):
    def test_one_masthead_one_nav_and_current_section(self):
        env = dict(LIVE, NAV_V2="1")
        for path, key in PAGES:
            status, body = self._req(path, env=env)
            self.assertEqual(status, 200, path)
            self.assertEqual(body.count(b"data-nav-v2"), 1, path)
            self.assertEqual(body.count(b'<nav class="cbn"'), 1, path)
            self.assertEqual(body.count(b'id="cb-nav-v2"'), 1, path)
            self.assertIn(b'class="cbm-name"><a href="/">The Coastal Brief</a>', body, path)
            nav = re.search(rb'<nav class="cbn".*?</nav>', body, re.S).group(0)
            cur = re.findall(rb'class="cbn-a cbn-(\w+)"[^>]*aria-current="page"', nav)
            self.assertEqual(cur, [key.encode()] if key else [], path)
            for label in (b"Conditions", b"Morning Brief", "What\u2019s Biting?".encode(), b"Find a Ramp",
                          b"Catch Wall", b"Coastal Life"):
                self.assertIn(label, nav, path)
            for old in (b'class="wb-top"', b'class="rf-top"', b'<header class="mh">'):
                self.assertNotIn(old, body, path)
            self.assertLessEqual(body.count(b'id="theme-toggle"'), 1, path)
            self.assertIn(b'class="skip"', body, path)

    def test_theme_toggle_kept_on_reports_and_ramps(self):
        # Ed t468u: the shared Light / Dark / Auto control, once, inside the new masthead tools.
        env = dict(LIVE, NAV_V2="1")
        for path in ("/reports", "/ramps"):
            _, body = self._req(path, env=env)
            self.assertEqual(body.count(b'role="radiogroup" aria-label="Color theme"'), 1, path)
            self.assertEqual(body.count(b'id="theme-toggle"'), 0, path)
            tools = body.index(b'<div class="cbm-tools">')
            self.assertLess(tools, body.index(b'role="radiogroup" aria-label="Color theme"'), path)

    def test_gated_items_follow_public_flags(self):
        env = {"NAV_V2": "1", "MORNING_BRIEF_ENABLED": "1", "PUBLIC_RAMPS": "1"}
        _, body = self._req("/ramps", env=env)
        nav = re.search(rb'<nav class="cbn".*?</nav>', body, re.S).group(0)
        self.assertNotIn("What\u2019s Biting?".encode(), nav)
        self.assertIn(b"Find a Ramp", nav)

    def test_no_brief_page_and_ramp_404s_unchanged(self):
        env = dict(LIVE, NAV_V2="1")
        status, body = self._req("/brief?region=wilmington", env=env)
        self.assertEqual(status, 404)
        self.assertIn(b"data-nav-v2", body)
        self.assertIn(b"No Morning Brief for this area", body)
        for path in ("/ramps.json", "/ramps/map"):
            status, _ = self._req(path, env=env)
            self.assertEqual(status, 404, path)
        # t550u: needs-review records are part of the public statewide directory and stay labeled.
        status, body = self._req("/ramps/local-atlantic-beach-west-bogue-sound", env=env)
        self.assertEqual(status, 200)
        self.assertIn(b"needs review", body.lower())


class Homepage(Server):
    def test_home_nav_and_guides_cards(self):
        env = dict(LIVE, NAV_V2="1")
        status, body = self._req("/?region=crystal-coast", env=env)
        self.assertEqual(status, 200)
        # Signature Helm masthead and Menu (t534u) replace the Hybrid masthead and the cbn / cbg blocks.
        self.assertIn(b'<header class="hp1-mast" data-helm-phase1-mast>', body)   # Release B: Helm masthead
        self.assertNotIn(b'<nav class="mh-sec"', body)
        self.assertNotIn(b'class="folio-guides"', body)
        nav = re.search(rb'<nav class="hp1-wide" aria-label="Sections">.*?</nav>', body, re.S).group(0)
        self.assertRegex(nav, rb'<a href="/\?region=crystal-coast" aria-current="page">Saltwater</a>')
        menu = re.search(rb'<details class="hp1-allnav".*?</details>', body, re.S).group(0)   # Helm Menu
        self.assertIn(b'>Morning Brief</a>', menu)
        self.assertIn(b'href="/ramps?region=crystal-coast">Find a Ramp</a>', menu)
        self.assertIn(b'id="fishing"', body)
        self.assertIn(b'href="/reports/crystal-coast"', body)
        tools = re.search(rb'<section class="mwt[^"]*" id="tools".*?</section>', body, re.S).group(0)
        row = re.search(rb'<nav class="sh3-tools".*?</nav>', body, re.S).group(0)   # Find a Ramp chip
        self.assertIn(b'href="/ramps?region=crystal-coast"', row)
        self.assertIn(b'href="/dashboard?region=crystal-coast"', tools)
        self.assertNotIn(b"not yet listed", tools)

    def test_wilmington_and_hatteras_link_to_their_lists(self):
        env = dict(LIVE, NAV_V2="1")
        _, body = self._req("/?region=wilmington", env=env)
        g = re.search(rb'<section class="mwt[^"]*" id="tools".*?</section>', body, re.S).group(0)
        row = re.search(rb'<nav class="sh3-tools".*?</nav>', body, re.S).group(0)   # Release B: chip row
        self.assertIn(b'href="/ramps?region=wilmington"', row)
        self.assertIn(b"All NC ramps", g)
        self.assertNotIn(b"Ramps are not yet listed for this area", g)
        _, body = self._req("/?region=hatteras", env=env)
        g = re.search(rb'<section class="mwt[^"]*" id="tools".*?</section>', body, re.S).group(0)
        row = re.search(rb'<nav class="sh3-tools".*?</nav>', body, re.S).group(0)
        self.assertIn(b'href="/ramps?region=hatteras"', row)
        self.assertIn(b"Hatteras Island coverage is limited. Only Rodanthe is listed.", row)
        self.assertIn(b"All NC ramps", g)
        self.assertNotIn(b"Ramps are not yet listed for this area", g)

    def test_freshwater_dashboard_card(self):
        self.assertIn('href="/lake?region=falls-lake"', nav_v2.guides_html("falls-lake"))

    def test_ramps_off_hides_find_a_ramp(self):
        env = {"NAV_V2": "1", "PUBLIC_WHATS_BITING": "1"}
        _, body = self._req("/", env=env)
        self.assertNotIn(b"Find a Ramp", body)


class WaterChoice(Server):
    """Ed t454u: obvious Saltwater / Freshwater choice and area picker on the homepage."""

    def _water(self, rid):
        _, body = self._req("/?region=%s" % rid, env=dict(LIVE, NAV_V2="1"))
        # Signature Helm: Saltwater / Freshwater choice in the section row, area picker in the panel (t534u).
        row = re.search(rb'<nav class="hp1-wide" aria-label="Sections">.*?</nav>', body, re.S)   # Release B
        m = re.search(rb'<select id="rp" name="region" class="region">.*?</select>', body, re.S)
        self.assertIsNotNone(row, rid)
        self.assertIsNotNone(m, rid)
        return body, row.group(0) + m.group(0)

    def test_salt_region_marks_saltwater_and_offers_freshwater(self):
        body, w = self._water("hatteras")
        self.assertIn(b'<a href="/?region=crystal-coast" aria-current="page">Saltwater</a>', w)
        self.assertIn(b'<a href="/?region=falls-lake">Freshwater</a>', w)
        self.assertIn(b'<option value="hatteras" selected>', w)
        self.assertLess(body.find(b'<select id="rp"'), body.find(b'<div class="hp3-panel'))   # Release B panel

    def test_fresh_region_marks_freshwater_and_offers_saltwater(self):
        _, w = self._water("jordan-lake")
        self.assertIn(b'<a href="/?region=falls-lake" aria-current="page">Freshwater</a>', w)
        self.assertIn(b'<a href="/?region=crystal-coast">Saltwater</a>', w)
        self.assertIn(b'<option value="jordan-lake" selected>', w)

    def test_picker_lists_exactly_the_public_regions_from_the_page(self):
        body, w = self._water("crystal-coast")
        rr = re.search(rb'<nav class="twin".*?</nav>', body, re.S).group(0)
        listed = re.findall(rb'href="/\?region=([a-z-]+)"', rr)
        opts = re.findall(rb'<option value="([a-z-]+)"', w)
        self.assertEqual(opts, listed)
        self.assertEqual(len(opts), 9)
        self.assertIn(b'<form class="picker" action="/" method="get">', body)
        self.assertIn(b'name="region"', w)

    def test_water_choice_only_with_nav_v2(self):
        _, body = self._req("/?region=hatteras", env=LIVE)
        self.assertNotIn(b'class="cbw"', body)


class IdentityPages(unittest.TestCase):
    """catch-wall.html carries the identity header used by Catch Wall, the brief, /dashboard and /lake."""

    def test_region_picker_toggle_and_brief_link_are_moved_not_rebuilt(self):
        src = (ROOT / "catch-wall.html").read_bytes()
        out = nav_v2.apply(src, "/catch-wall")
        self.assertNotIn(b'id="compact-bar"', out)
        self.assertEqual(out.count(b"data-region-nav"), src.count(b"data-region-nav"))
        self.assertEqual(out.count(b'id="rn-menu"'), 1)
        self.assertEqual(out.count(b'id="theme-toggle"'), 1)
        self.assertEqual(out.count(b'id="nav-brief"'), 1)
        self.assertIn(b'id="sticky-sentinel"', out)
        self.assertIn(b'<h1 class="cbm-name">', out)
        self.assertRegex(out, rb'class="cbn-a cbn-catch" href="/catch-wall" aria-current="page"')

    def test_unknown_pages_are_untouched(self):
        src = (ROOT / "catch-wall.html").read_bytes()
        for path in ("/wind", "/radar", "/preview", "/admin", "/ramps/map", "/api/conditions"):
            self.assertIs(nav_v2.apply(src, path), src, path)
        self.assertEqual(nav_v2.apply(b"<html><body>x</body></html>", "/reports"), b"<html><body>x</body></html>")


class Budget(unittest.TestCase):
    def test_css_is_small_and_adds_no_fonts_or_libraries(self):
        tag = nav_v2.style_tag(True).decode()
        self.assertLess(len(tag.encode()), 12000)
        self.assertNotIn("@import", tag)
        self.assertEqual(re.findall(r'url\("(/fonts/[^"]+)"\)', tag), ["/fonts/fraunces-var.woff2"])
        self.assertIn("min-height:46px", tag)
        self.assertIn("min-height:44px", tag)

    def test_only_preview_files_changed_from_production(self):
        proc = subprocess.run(["git", "diff", "--name-only", PROD, "--", "."], cwd=ROOT,
                              capture_output=True, text=True, check=True)
        changed = {x for x in proc.stdout.split() if x != "data/ads.json"}
        # Re-pinned to b9dec48 (Ed t591u, Nov 29, 2026): every application file in
        # production is now identical to b9dec48, so NO non-test, non-docs file may
        # differ. The only paths allowed to differ are exactly the files below, listed
        # one by one (no wildcards): this guard and the Nov 29 test-maintenance files.
        # The Nov 24 allowlist (nav_v2.py, server.py, freshwater.py, sprint_home.py,
        # fresh-home.js, preview/sprint-home/hybrid.css and four other test files) was
        # removed: those files are part of b9dec48 itself now, and allowing them would
        # let an unauthorized edit to them pass.
        authorized = {
            "tests/test_nav_v2.py",
            "tests/_clock.py",
            "tests/test_alert_display_1126.py", "tests/test_brief_refine_1123.py",
            "tests/test_freshwater_first_paint.py", "tests/test_freshwater_v4.py",
            "tests/test_homepage_boot.py", "tests/test_signature_helm_preview.py",
            "tests/test_wind_phase_b4.py",
            "tests/test_freshwater.py", "docs/ROADMAP.md", "docs/TESTING.md",
            # Ed t596u: gated wind-backup preview only. Production baseline stays b9dec48.
            "byl_data.py",
            "byl_page.py",
            "preview/before-you-launch/byl.css",
            "stations/byl_coastal_review.json",
            "tests/test_byl_wind_backup.py",
            "docs/BEFORE_YOU_LAUNCH.md",
            # Ed t606u: Signature Helm Phase 1 gated preview only. Production baseline stays b9dec48.
            "server.py",
            "helm_phase1.py",
            "preview/helm-phase1/chrome.css",
            "tests/test_helm_phase1.py",
            "docs/HELM_PHASE1.md",
            # Ed (Nov 30, via Scout): Signature Wind Instrument Phase 1 shared state module, private preview only.
            "wind_instrument.py",
            "tests/test_wind_instrument.py",
            # Ed t630u / t633u / t634u (Nov 30, 2026): Phase 3.2 operational groups, unpushed branch ops/p32.
            # Exactly these named files, no wildcards; each group adds its own lines.
            # Group D5 (ADS_FORCE_OFF):
            "tests/test_ads_force_off.py", "docs/ADS_FORCE_OFF.md",
            # Group D4 (lunar at local noon ET):
            "brief_astro.py", "signature_helm.py", "brief.py", "tests/test_lunar_noon.py", "docs/LUNAR.md",
            # Group D1 (wind observation quality):
            "wind_quality.py", "sprint_home.py", "homepage_boot.py", "dashboard.js", "wind-viewer.js",
            "tests/_t633u_pins.py", "tests/test_wind_quality.py", "docs/WIND_QUALITY.md",
            "tests/test_whats_biting_preview.py", "tests/test_radar_preview_1127.py", "tests/test_wind_phase_a_preview.py",
            # Group D3 (swell precision):
            "tests/test_launch_audit_1119.py", "tests/test_swell_precision.py", "docs/SWELL_PRECISION.md",
            # Release B guard amendments (A11, pending Ed's review): exactly these named files.
            "tests/test_helm_tools_preview.py", "tests/test_theme_1125.py", "tests/test_featured_home.py",
            "docs/RELEASE_B_GUARD_AMENDMENTS.md", "docs/release-b-guard-amendments.patch",
            # Group G5 (release documents):
            "docs/RELEASE_A_OPERATIONAL.md", "docs/RELEASE_B_HELM_ACTIVATION.md",
            "docs/MORNING_BRIEF_AUTOMATION.md",  # Ed t650u (Dec 1, 2026): automation doc corrected to the current publishing mechanism.
            "tests/test_sprint_home_preview.py",  # Ed t646u (Dec 1, 2026): Falls Lake county check scoped to the lake hero (hz).
            "brief.css",  # Ed t644u (Dec 1, 2026): own style for advisories not available (.mb-adv.is-unknown split from is-clear).
            # Ed t643u §1: Morning Brief design tests use committed fixtures (11-skip fix).
            "tests/test_brief_design.py",
            "tests/fixtures/brief-falls-lake-sample.json",
            # Ed t643u §5: named Wind Viewer asset-optimization files and pin amendments.
            "wind-lab.js", "wind-coast.js", "wind.css", "preview/wind/wind.css",
            "tests/_t643u_asset_pins.py",
            "tests/test_wind_phase_b1.py", "tests/test_wind_phase_b3.py",
            "docs/WIND_VIEWER.md",
            "tests/test_sitemap.py",
            # Ed t655u (Dec 1, 2026): Cape Fear private-preview corrections only
            # (Huske /lake datum, eight-launch filter). Public activation remains on HOLD.
            "lake.js",
            "folio_entry.py",
            "ramp_finder.py",
            "tests/test_cape_fear.py",
            # Ed t667u (Dec 2, 2026) Decision E: exactly these five Auto-theme files, named one by one
            # (byl_page.py is already listed above). Preview-only until Ed authorizes public behaviour.
            "theme_toggle.py",
            "ramp_map.py",
            "preview/ramp-finder/map/map.js",
            "tests/test_auto_theme_1202.py",
            "docs/AUTO_THEME_1202.md",
            # Ed t669u (Dec 2, 2026): exactly these four Morning Brief consistency preview files, named one by one.
            # Cookie-gated preview only; recommendation 7 (menu position) stays on hold.
            "brief_consistency.py",
            "preview/brief-consistency/chrome.css",
            "tests/test_brief_consistency_preview.py",
            "docs/BRIEF_CONSISTENCY_PREVIEW.md",
            # Ed t671u (Dec 2, 2026): exactly these three compass rose preview files (?compass=a|b on the gated
            # Helm preview only), named one by one.
            "compass_rose.py",
            "tests/test_compass_rose_1202.py",
            "docs/COMPASS_ROSE_1202.md",
            # Ed t674u (Dec 2, 2026): exactly these two new files, plus brief_format.py (the one edited file not yet named), for the separate
            # public all-clear wording release (the other files it edits are already named above). Public activation needs Ed's separate approval.
            "tests/test_public_allclear_wording.py",
            "docs/PUBLIC_ALLCLEAR_WORDING.md",
            "brief_format.py",   # only the Falls Lake clear line ("No NWS alerts at the dam point. ...")
            # Ed t678u (Dec 2, 2026): one-rule styles.css amendment lifting the 3-line clamp on
            # Clear alert boxes only, plus the new test file and the two additional pin tests
            # that hash or diff styles.css. Docs file already named above.
            "styles.css",
            "tests/test_clear_clamp_1202.py",
            "tests/test_ramp_finder_preview.py",
            # Ed t674u (Dec 2, 2026): exactly these three river alert preview files, named one by one.
            # Cookie-gated preview only; step 3 (upstream notice) stays on hold.
            "river_alerts.py",
            "tests/test_river_alerts_preview.py",
            "docs/RIVER_ALERTS_PREVIEW.md",
            # Ed t689u (Dec 3, 2026): exactly these two cosmetics files, named one by one.
            "tests/test_cosmetics_1203.py",
            "docs/COSMETICS_1203.md",
            # Ed t725u (Dec 4, 2026): exactly these nine Ed t724u preview files, named one by one (allowlist only).
            "refine_moon_1204.py", "tests/test_refine_moon_1204.py", "docs/REFINE_1204_MOON.md",
            "refine_seas_1204.py", "tests/test_refine_seas_1204.py", "docs/REFINE_1204_SEAS.md",
            "refine_edit_1204.py", "tests/test_refine_edit_1204.py", "docs/REFINE_1204_EDITORIAL.md",
            # Ed t748u (Dec 5, 2026): allowlist only, the three Daylight preview files, named one by one.
            "refine_daylight_1205.py",
            "tests/test_daylight_1205.py",
            "docs/DAYLIGHT_1205.md",
            # Ed t756u (Dec 5, 2026): allowlist only, exactly these nine freshwater-reliability files, named one by one.
            "freshwater.py",
            "fresh-home.js",
            "docs/FRESHWATER_RELIABILITY_1205.md",
            "tests/fresh_poll_harness_1205.js",
            "tests/test_fresh_iv_retry_1205.py",
            "tests/test_fresh_poll_wording_1205.py",
            "tests/test_fresh_warm_order_1205.py",
            "tests/test_hatteras_backup_label_1205.py",
            "tests/test_fresh_retry_guard_1205.py",
            # Ed t763u (Dec 5, 2026): allowlist only, exactly this one file (preview-b clock freeze authorized by Ed t763u).
            "tests/test_preview_b_1121.py",
            # Ed t750u / t762u (Dec 5, 2026): allowlist only, the three advisory-overflow files, named one by one.
            "preview/helm/helm.css",
            "tests/test_advisory_overflow_1205.py",
            "docs/ADVISORY_OVERFLOW_1205.md",
            # Ed t762u (Dec 5, 2026): Release 2 public integration, exactly this one new test file.
            "tests/test_release2_public_1205.py",
            # Ed t776u P1 / t782u (Dec 6, 2026): stale NWS alert correction, exactly these named files
            # (server.py, dashboard.js, freshwater.py, homepage_boot.py, lake.js and the amended tests are already listed above).
            "conditions.py",
            "tests/test_alert_safety_1206.py",
            "tests/test_identity_preview.py",
            # Ed t790u (Dec 7, 2026): freshwater alert refresh, exactly these two new test files (the changed application
            # files and amended tests are already listed above).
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
        }
        literal_allowlist = frozenset(authorized)  # Ed t823u P2: compared with the manifest below
        # Ed named authorization (Dec 9, 2026): windgrid.py + tests/test_windgrid_dedup.py only, hash-pinned.
        # Ed t821u named authorization (Dec 9, 2026): fingerprint lock on tests/_windgrid_allow.py itself.
        import hashlib as _hashlib
        self.assertEqual(_hashlib.sha256((ROOT / "tests/_windgrid_allow.py").read_bytes()).hexdigest(),
                         "9e877576ba62382e7a6807282508b17a9e3884c3bf3b5851b34cb8804537447f",
                         "tests/_windgrid_allow.py differs from the authorized version")
        from tests._windgrid_allow import allowed as _windgrid_allowed
        authorized |= _windgrid_allowed(ROOT)
        # Ed t823u Priority 2 (Dec 10, 2026): the content-fingerprint manifest is allowed by name only while its sha256 matches the pin.
        self.assertEqual(_hashlib.sha256((ROOT / "tests/_content_fingerprints.py").read_bytes()).hexdigest(), FP_PIN_MANIFEST,
                         "tests/_content_fingerprints.py differs from the authorized version")
        authorized.add("tests/_content_fingerprints.py")
        self.assertLessEqual(changed, authorized, changed - authorized)
        # Ed t823u Priority 2 (Dec 10, 2026): content fingerprints. Every existing assertion above and below is unchanged; these add that
        # any file differing from the base must also match its pinned sha256, the reviewed allowlist must be unchanged, and the two
        # safeguard tests must be the authorized versions (see tests/_content_fingerprints.py for how a legitimate change is authorized).
        from tests import _content_fingerprints as _fp
        self.assertEqual(_fp.masked_sha256(ROOT / "tests/test_cosmetics_1203.py"), FP_PIN_PEER,
                         "tests/test_cosmetics_1203.py (peer safeguard) differs from the authorized version")
        _fp_untracked = {x for x in subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT,
                                                   capture_output=True, text=True, check=True).stdout.split() if x != "data/ads.json"}
        _fp_problems = _fp.verify(ROOT, "nav_v2@b9dec48", changed | _fp_untracked, literal_allowlist, exempt=_windgrid_allowed(ROOT))
        self.assertEqual(_fp_problems, [], "content fingerprint check failed:\n  " + "\n  ".join(_fp_problems))


if __name__ == "__main__":
    unittest.main()
