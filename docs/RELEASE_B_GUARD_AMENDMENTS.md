# Release B guard and test amendments: FOR ED'S REVIEW (Ed t643u §4). NOT APPLIED on this branch.

Branch `release/b-candidate` (local only, not pushed, not activated). The exact before/after diff is
`docs/release-b-guard-amendments.patch` (applies cleanly with `git apply`). It is applied only on
`scratch/release-b-amend` to show the suite going green. No blanket re-pin: each line below changes one expectation,
and every substantive check in it is kept or moved to where the Helm puts the same thing.

## Classification of the 19 results from the activation rehearsal (17 failures, 2 errors)
| # | Test | Class | Resolution |
|---|------|-------|------------|
| 1 | test_launch_prep PublicRampsFlags.test_ramps_flag_on_list_and_detail_public | REGRESSION: Hatteras "Only Rodanthe is listed" note dropped | Fixed in code (0d647d9); passes, no amendment |
| 2 | test_home_b_toggle_1121 ToggleRoute.test_public_homepage_has_shared_control | REGRESSION: two theme radiogroups | Fixed in code (0d647d9); passes |
| 3 | test_theme_1125 EveryPublicRoute.test_nav_v2_off | REGRESSION: two theme radiogroups | Fixed in code; passes |
| 4-5 | test_theme_1125 EveryPublicRoute.test_nav_v2_env_on, test_preview_cookie_nav_v2_preview | Was the same regression (fixed); now fail only on the old masthead markup | A9 |
| 6 | test_theme_1125 test_homepage_control_in_masthead_ear (error) | Expectation: `cbm-tools` is now `hp1-tools` (control still inside the header, before `</header>`) | A10 |
| 7 | test_nav_v2 Homepage.test_wilmington_and_hatteras_link_to_their_lists (error) | Expectation: ramp link and coverage note now in the Essential tools chip row; "All NC ramps" still in the tools section | A7 |
| 8 | test_nav_v2 Homepage.test_home_nav_and_guides_cards | Expectation, DESIGN DECISION: Morning Brief and Find a Ramp moved from the top Sections row to the Menu (Find a Ramp is also the first panel chip) | A6, needs Ed's explicit OK |
| 9-11 | test_nav_v2 WaterChoice (salt, fresh, picker) | Expectation: `navrow` is now `hp1-wide`; `cluster` is now `hp3-panel` | A8 |
| 12-13 | test_featured_home Routes (no cookie; key set without cookie) | Expectation: the public pipeline is now `helm_phase1.home_page(public=True)`. Featured absent, no Vary: Cookie, no noindex, no-store all still asserted | A5 |
| 14 | test_helm_phase1 PublicUnchanged.test_public_pages_have_no_phase1_chrome | Expectation: this guard existed to keep "/" unchanged until Release B | A1: still enforced on /wind, /radar and BYL; home now also forbids hp1-flag, "Private preview", /preview/ and noindex, and requires /helm.css |
| 15 | test_helm_phase1 PublicUnchanged.test_public_homepage_keeps_existing_masthead | Expectation: Helm masthead | A2 |
| 16 | test_helm_phase1 Phase3Homepage.test_public_pages_do_not_get_phase3_markup | Expectation: the home carries the panel; still forbidden elsewhere | A3 |
| 17 | test_helm_tools_preview Routes.test_public_home_includes_tools_section_without_preview_labels | Expectation: class `mwt hp3-quay sh3-quay`, Menu `hp1-allnav`; All NC ramps, mwt-css, Find a Ramp once in the Menu, Tide Charts and Forecasts all still asserted | A4 |
| 18 | test_wind_quality FinishedBriefRendered.test_contradicted_calm | Baseline date-sensitive on cbcd7c7; FIXED by the ops release (main 3e43dd0), now passing | none |
| 19 | test_sprint_home_preview Refinement.test_falls_lake_is_the_lake_hero | Baseline date-sensitive on cbcd7c7; FIXED by the ops release (main 3e43dd0), now passing | none |

Substance was checked on the activated server for crystal-coast, hatteras, wilmington, emerald-isle, falls-lake and
jordan-lake, with NAV_V2 on and off. All passed: picker action "/", 9 options equal to the region list, selected region,
picker before the panel, the current water marked aria-current, the other water offered, Morning Brief and Find a Ramp
once each in the Menu, Tide Charts and Forecasts in the Menu, the regional ramps link, All NC ramps, the dashboard
link, id="fishing", mwt-css, one theme control in the header with its script after it, and no /preview/,
"Private preview" or noindex.

## Amendments (before -> after; exact text in the patch)
- A1 `test_helm_phase1.py` PublicUnchanged.test_public_pages_have_no_phase1_chrome: for "/" and "/?..." skip only the
  Helm CSS hooks (`data-helm-phase1`, `hp1-mast`, `data-helm-phase1-mast`). `/preview/helm-phase1/chrome.css` and
  `hp1-flag` stay forbidden. Adds: no "Private preview", no "/preview/", no "noindex", `href="/helm.css"`.
- A2 same file, test_public_homepage_keeps_existing_masthead: `<header class="bridge">` -> `<header class="hp1-mast" data-helm-phase1-mast>`.
- A3 same file, Phase3Homepage: home paths assert `hp3-panel` present; the other public paths keep all three negatives.
- A4 `test_helm_tools_preview.py`: `'class="mwt"'` -> regex `class="mwt[ "]`; `<details class="allnav"` -> `<details class="hp1-allnav"`.
- A5 `test_featured_home.py` `_public_pipeline`: `signature_helm.page(...)` -> `helm_phase1.home_page(..., public=True)`.
- A6 `test_nav_v2.py` test_home_nav_and_guides_cards: bridge -> hp1-mast; Sections nav `nav.nav` -> `nav.hp1-wide` (Saltwater
  aria-current kept); Morning Brief and Find a Ramp asserted in the Menu `details.hp1-allnav`; the ramps link asserted
  in the `nav.sh3-tools` chip row; the tools section regex accepts `mwt hp3-quay sh3-quay` (dashboard link kept).
- A7 same file, test_wilmington_and_hatteras_link_to_their_lists: the ramps link and the Hatteras note are asserted in
  `nav.sh3-tools`; "All NC ramps" and "not yet listed" are still checked in the tools section.
- A8 same file, WaterChoice._water: `<div class="navrow">` -> `<nav class="hp1-wide" aria-label="Sections">`; and
  `<div class="cluster` -> `<div class="hp3-panel` for picker-before-panel.
- A9 `test_theme_1125.py` `_all` (Helm branch): bridge -> hp1-mast; `nav.nav` -> `nav.hp1-wide`.
- A10 same file, test_homepage_control_in_masthead_ear: `<div class="cbm-tools">` -> `<div class="hp1-tools">`.
- A11 `test_nav_v2.py` Budget allowlist: add exactly `tests/test_helm_tools_preview.py`, `tests/test_theme_1125.py`,
  `tests/test_featured_home.py`, `docs/RELEASE_B_GUARD_AMENDMENTS.md` and `docs/release-b-guard-amendments.patch`.
  The Release B code files (server.py, helm_phase1.py, preview/helm-phase1/chrome.css) are already listed. No
  allowlist line is needed for the `/helm.css` route.

## Suite results (same rules: no servers during the run, ads.json restored)
- `release/b-candidate` code and tests (b23ec78, on main 3e43dd0): 1823 run, 2 skips; failures = the 12 expectation tests plus 2
  errors (A1-A10) plus the 2 baseline date-sensitive failures.
- With this document and the patch file added (this commit): the Budget allowlist guard also flags the two new
  docs files (covered by A11).
- With A1-A11 applied (`scratch/release-b-amend`): only the 2 baseline date-sensitive failures, 0 errors, 2 skips.

## Reversibility (rehearsed on scratch/release-b-revert)
- Activation unit = 40f4f7d (activation) + b23ec78 (its tests) + ccecb2b (this document). Reverting those three
  leaves the public homepage as today, and the full suite returns to the baseline (1818 run on main 3e43dd0, 0 failures,
  2 skips; the 2 date-sensitive tests were fixed by the ops release). The fixes in 0d647d9 stay and only affect the private preview (one theme control; ramp notes).
- Reverting the activation commit alone leaves its own Release B tests failing, so revert the unit together.
- Reverting all five Release B commits (40f4f7d, 0d647d9, b23ec78, ccecb2b, a7f484c and this update) gives a tree byte-identical to `preview/helm-d1` (verified on the 3e43dd0 base).
- Production rollback: revert the unit or redeploy the previous main; no data migration.

## Update 1 Dec 2026 (rebased on main 3e43dd0; polish P1-P3 and Summer S1/S3/S4 carried)
- Branch rebuilt as `preview/helm-d1` (main 3e43dd0 + D1 + polish + Summer items) + the five Release B commits.
  The Release B CSS (one theme control, `.sh3-note`) sits before the Summer block, as it did after D1.
- Patch regenerated against the new base (`git diff release/b-candidate scratch/release-b-amend-polish`). Same
  A1-A11 content; A11 merges with the ops allowlist lines (brief.css, test_sprint_home_preview.py), which stay.
- The polish and Summer CSS add no new failures and need no new amendment. Summer S1 moves the tools row (and the
  Hatteras coverage note inside it) after the instruments on phones; the note's test still passes.
- Suites (no servers on the tested tree, ads.json restored): candidate 1823 run, 14 failures + 2 errors, 2 skips =
  the 13 expectation tests + the Budget allowlist (A11) + 2 errors (A7, A10), plus one run-to-run flake in
  test_wind_phase_a_preview (random particle spawn, 1 of 4000; passes on rerun 3/3; no wind code touched).
  With A1-A11 (`scratch/release-b-amend-polish`): 1823 run, 0 failures, 0 errors, 2 skips.
