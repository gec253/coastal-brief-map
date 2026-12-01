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
