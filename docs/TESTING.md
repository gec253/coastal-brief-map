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
and fail loudly if a fixture is missing. They never skip. Merging that change also
requires adding those two paths to the `test_nav_v2` allowlist (guard amendment; needs
approval).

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
