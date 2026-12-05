# Running the tests

```bash
python3 -m venv .venv && . .venv/bin/activate        # a venv avoids "externally managed" pip errors
pip install -r requirements.txt                       # includes requirements-photos.txt: Pillow + pillow-heif
PREVIEW_KEY=localtest-000000000000000000 python3 -m unittest discover -s tests
python3 -m unittest discover -s tests -p "test_byl*.py"   # Before You Launch only
```

Core site code needs only the Python standard library. The photo tests need Pillow and
**pillow-heif** (iPhone HEIC); both are pinned in `requirements-photos.txt`. Without
pillow-heif, `tests.test_photos.PhotoPipeline.test_heic` errors with
`ModuleNotFoundError: pillow_heif`. A fresh `pip install -r requirements-photos.txt`
in a clean venv makes it pass (checked Nov 29, 2026: Pillow 13.0.0, pillow-heif 1.9.0).
Photo-upload setup is in `PHOTO_UPLOADS_SETUP.md`. Some tests also use node, Google
Chrome and Playwright; they skip with a stated reason when those are missing.

## Expected skips (2 on the maintenance box, Nov 29, 2026)

| Test | Why it skips | To run it |
|---|---|---|
| `test_catch_wall_public.PublicPages.test_share_open_opens_dialog_in_browser` | Needs a Playwright Python venv at `/tmp/pwvenv/bin/python` (`tests/test_catch_wall_public.py`, `skipTest("Playwright venv is not available")`). | Create that venv with Playwright installed. |
| `test_sprint_home_preview.Live.test_live_regions_render` | Live-network check, opt-in (`@unittest.skipUnless(SPRINT_LIVE == "1")`). | `SPRINT_LIVE=1`; it calls real upstream services. |

No test is skipped, expected-fail or suppressed to make the suite pass. If the count of
skips changes, find out why before merging.

The former intermittent 11-skip result (nine extra) was `tests/test_brief_design.py`
raising `SkipTest` when `cache/briefs/hatteras.json` or `falls-lake.json` was missing.
That directory is gitignored and ephemeral, so a fresh tree or a post-wipe run skipped
nine BriefPage tests; a later test could write the cache, and a rerun then reported the
documented 2 skips. Those tests now load committed fixtures
(`tests/fixtures/brief-hatteras-sample.json`, `tests/fixtures/brief-falls-lake-sample.json`)
and fail loudly if a fixture is missing. They never skip. Ed t643u §1 authorized adding
those two paths, exactly and with no wildcards, to the `test_nav_v2` allowlist.

Confirmed on 1 Dec 2026 in three fresh worktrees of `maint/d1` at `bb0b9e1` (no
`cache/briefs`), with test order default, reversed, and shuffled (`seed=20261201`):
each run was 1794 tests, 0 errors, and exactly those two skips. The two
date/photo failures that remain on isolated `maint/d1` (`test_contradicted_calm`,
`test_falls_lake_is_the_lake_hero`) are independent of skip count.

Remaining nondeterminism, not skip-related:

- Shuffled order (`seed=20261201`) also failed
  `test_sitemap.RobotsAndSitemap.test_sitemap_content_type_and_default_public_urls`
  and `test_both_kill_switches_leave_only_always_public_pages` because `/ramps`
  and `/ramps/map` appeared in the sitemap. `RobotsAndSitemap.setUp` pops
  `MORNING_BRIEF_ENABLED`, `FRESHWATER_ENABLED`, `PREVIEW_KEY` and `PUBLIC_BYL`,
  but not `PUBLIC_RAMPS` or `PUBLIC_RAMP_MAP`. A earlier test that turns those
  flags on can leak. Default and reverse order did not hit this. A fix would be
  to pop those two flags in that class's `setUp`/`setUpClass`; that amends
  `tests/test_sitemap.py`, which still matches production `b9dec48` and would
  need an allowlist addition.
- `test_freshwater_first_paint.NegativeCache.test_complete_failure_does_not_drop_or_restamp_valid_cache`
  failed once in a full suite (order-dependent cache) and passed in isolation;
  it did not recur in these three runs.
- `test_featured_home.Routes.test_no_cookie_section_absent_and_body_matches_pipeline`
  failed once during the G6 docs-revert suite and did not recur in later steps.

## Fixed clocks

Many fixtures are dated (for example Nov 14 to Nov 27, 2026) while the application
judges "today" and staleness from the real clock. Tests that depend on that freeze the
clock themselves with `tests/_clock.py` (`freeze_freshwater`, `freeze_modules`) or, for
browser tests, `page.clock.set_fixed_time(...)`. Do not change an expected date or value
to make a dated test pass; freeze the clock to the fixture's own instant.

## Frozen-file guard

`tests/test_nav_v2.py::test_only_preview_files_changed_from_production` diffs the tree
against the approved production commit (`PROD`, now `b9dec48`). Only the files listed
one by one in that test may differ. Re-pinning `PROD` or adding a path needs Ed's
explicit approval.

## G6 rollback rehearsal (1 Dec 2026)

G6 is the three Morning Brief "Questionable reading" display commits on top of
`7095426` (`f5479d8` code, `8fffbf9` tests, `cbcd7c7` docs). The rehearsal
reverted them in that order on scratch branch `scratch/g6-rollback`, ending at
`3522b07`. The tree at `3522b07` is byte-identical to `7095426`
(tree `5222dc7abcef8b7a2179c2e80a12ba860125b7c7`).

Suites after each revert were not green, but the remaining problems were
already on the pre-G6 baseline, not leftovers of an incomplete revert:

| Step | Tip | Tests | Result |
|---|---|---|---|
| Docs revert | `7aab3b6` | 1781 | 3 failures, 11 skips |
| Tests revert | `443a272` | 1773 | 1 failure, 11 skips |
| Code revert | `3522b07` | 1773 | 1 failure, 11 skips |

The 11 skips were the later-fixed `test_brief_design.py` cache-miss behavior.
The durable failure was `test_falls_lake_is_the_lake_hero` (Falls Lake /
Jordan Lake photo-rotation, later authorized as a correction on `ops/c`).
`test_contradicted_calm` is a date-sensitive clock issue, later pinned on
`ops/c`. Step 1 also saw `test_no_cookie_section_absent_and_body_matches_pipeline`
(a known `test_featured_home` flake that did not recur in steps 2 or 3).
Logs: `/workspace/ramps-1129/maint-g6-logs/`.

## Catch Wall photograph-credit audit (item 43)

The preservation audit used to require the exact homepage caption
"Community photo · Catch Wall". That is one valid stored-credit form, but
the featured photograph can also be a licensed "Photo: …" credit or
"Community photo · Coastal Life" depending on the day's rotation or a
Catch Wall store timeout. Treating those as failures was a false flag; a
rerun on a different rotation could pass without any product change.

The audit rule (in the external helper `/workspace/ramps-1129/p31-audit/audit.py`,
not in this repository) now accepts only the stored-credit forms:

- `Community photo · Catch Wall`
- `Community photo · Coastal Life`
- `Photo:` followed by a name (licensed or attributed editorial credit)

Missing credits, empty credits, or invented wording still fail. This does
not manufacture metadata and does not waive the requirement that every
shown photograph have a real stored credit. A live audit of production
pages was not re-run as part of this note.

## Intermittent tests seen on 2–3 Dec 2026 (Ed t689u)


Documentation only. **No test was changed and no assertion was weakened.** Both failures are real assertions about real output; they are recorded so a rare red run is classified quickly and never "fixed" by loosening the test.

### 1. Tide label x-coordinate (`8.2` vs `8.1`)

- **Tests:** `tests/test_compass_rose_1202.py` `Isolation.test_public_home_and_byl_stay_byte_identical_with_compass_query`, and the same method as run again by the subclass `HubCompassLinksT675u`.
- **Symptom:** the plain public page and the `?compass=b` page differ in one byte: the `x` attribute of the tide **H** label, `x="8.2"` against `x="8.1"`.
- **Cause (hypothesis, consistent with the code, not proven by a captured failure):** `byl_page.tide_svg` draws the curve over a window anchored on the render time (6 hours back to 18 hours ahead), so every x position, including the clamped label `x`, is a function of "now". The test fetches the two URLs back to back. If the two renders straddle a boundary where the scaled position rounds to a different tenth, one label moves by 0.1. The compass code does not touch tide markup (the compass-on and compass-off output are identical when rendered at the same instant).
- **Why it is not a regression:** it appeared on the tide-curve-digit flake already known before Dec 2, it is one tenth of a unit on one label, and it did not recur in the full runs on `integ/accept-1203`.
- **Rerun policy:** rerun only the named test (`python3 -m unittest tests.test_compass_rose_1202.Isolation.test_public_home_and_byl_stay_byte_identical_with_compass_query` and the `HubCompassLinksT675u` equivalent), up to two times. Pass on a rerun: record it as the known flake and continue. Fail three times in a row, or any difference other than that label `x`: treat as a real regression and stop.
- **Proper fix, not done here (needs Ed's named approval to touch a test):** give both fetches one frozen clock, as `BylWave1` now does (Ed t688u).

### 2. Freshwater first paint: `fresh-retry` missing

- **Test:** `tests/test_freshwater_first_paint.py` `NavAndWaterSwitch.test_water_switch_stays_above_conditions_with_nav_on_or_off`.
- **Symptom:** `AssertionError: 'id="fresh-retry"' not found` in the rendered fresh-water homepage during a full-suite run (seen on `fix/cosmetics-1203` before its commits). On unmodified `e5b4798` and on the branch it passes when run alone.
- **Cause (hypothesis, not proven):** the retry control is only rendered when the freshwater payload is in its "upstream failed" state. In a full run the upstream fetches are stubbed to fail (`freshwater upstream ... error TypeError` in the log), but the payload cache and background fetch threads are shared across the suite. An earlier test can leave a warm or partially filled cache, so the page renders the loaded state and omits the retry link. That makes it order- and timing-dependent, independent of the cosmetics, arrow or river changes.
- **Rerun policy:** rerun that single test up to two times, alone. Pass: record it as the known flake and continue. Fails three times alone: real regression; stop.
- **Proper fix, not done here:** reset the freshwater cache in the test's `setUp`. That edits an existing test, so it needs Ed's named authorization.

### Release gate

The suite must be 0 failures and 0 errors with 2 skips. A run that is red only on the tests above is accepted after the reruns above pass, and the rerun results are written into the release report. Any other red result blocks the push.

## Tide instrument heading preview (Ed t744u, 5 Dec 2026)

Private preview only, on cookie-gated `/preview/helm-phase1`. The Tide instrument
kicker and aria-label become **NEXT HIGH TIDE** or **NEXT LOW TIDE** from the
verified NOAA hi/lo type (`H` or `L` only). A missing or unknown type uses the
neutral **NEXT TIDE**. Times, heights, units, sources, the Predicted label and
subsequent-tide copy are unchanged. Public `/` does not call
`refine_edit_1204.tide_heading_apply`, so public HTML stays byte-identical to
production. Rollback: revert the `tide_heading_apply` hook in `server.py` and
the heading helpers in `refine_edit_1204.py`. Focused tests:
`tests.test_refine_edit_1204.TideNextHeadingT744u` and
`TideNextHeadingPreviewAuthT744u`.

## Tide & Light hi/lo-only preview (Ed t748u, 5 Dec 2026)

Private preview only, on cookie-gated `/preview/helm-phase1`. When official high
and low events exist but the continuous 6-minute curve is missing, the Tide &
Light legend becomes **High and low predictions only.** instead of
`TIDE_OFF` ("Tide predictions are unavailable right now."). If no official
events are present either, `TIDE_OFF` is unchanged. Accurately placed H/L
markers sit on the existing time axis (short bottom ticks and a label row with
time and predicted height). Labels that would overlap drop to the next row;
rows carry no height meaning. A mark at the window edge is not drawn inside
the rounded SVG (its 6 px corner radius would clip it): the tick stays at the
true event time in a row under the chart, and the label is clamped
horizontally so it stays fully inside the figure. No connecting path, fill, or
height-scaled curve is drawn. Public `/` does not call `refine_edit_1204.tide_ribbon_hilo_apply`, so
public HTML stays byte-identical to production. Rollback: revert the
`tide_ribbon_hilo_apply` hook in `server.py` and the ribbon helpers in
`refine_edit_1204.py` (this piece is in its own commits, independent of the
Tide heading). Focused tests: `TideRibbonHiloT748u` and the preview-auth
cases in `TideNextHeadingPreviewAuthT744u`.

