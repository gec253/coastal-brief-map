# Release A: operational integrity fixes (prepared, NOT deployed)

**Branch:** `ops/p32` (local, unpushed), based on main `33ab0b7`. It is a fast-forward of main. Scout holds merge and deploy authority, and Release A needs Ed's final approval.

## Groups (each group is code + its guard pins, then tests, then docs; every commit passes the full suite on its own)
| Group | Fix | Commits |
|---|---|---|
| G1 | D5 `ADS_FORCE_OFF` (force-off only) | code+pins → tests → docs |
| G2 | D4 lunar illumination at local noon ET, labelled | code+allowlist → tests → docs |
| G3 | D1 wind observation quality on all seven surfaces | code+pins → tests → docs |
| G4 | D3 source-supported swell precision | code+pins → tests → docs |
| G5 | these release documents | docs |

## Deploy procedure (Scout)
1. Fetch main. It must still be `33ab0b7`; otherwise rebase `ops/p32` and rerun the full suite.
2. Fast-forward main to the reviewed tip and push. Render auto-deploys the service; no env var changes.
3. Smoke-test production:
   - 11 public pages return 200; the sitemap has 103 URLs.
   - `/preview/*` returns 404 without the cookie.
   - `/api/ads` still reports the automatic decision. `manualPause` is absent unless `ADS_FORCE_OFF` is set.
   - The homepage wind tile shows no chip unless a calm report is contradicted.
4. Rollback: revert the groups newest first (G5, G4, G3, G2, G1), each group as a single unit (`git revert` its 3 commits). This was tested locally on a scratch branch, with the suite green after each step. Alternatively, redeploy `33ab0b7`.

## Safety evidence
- **Ad safeguard:**
  - `test_alert_display_1126.test_ad_safeguard_code_untouched` requires `_get_ads_automatic` to equal the reviewed `f4b091c` `get_ads` body, and every other ads/warning function to equal `f4b091c`.
  - `tests/test_ads_force_off.py` shows the flag can only force ads off, never on.
  - `data/ads.json` is unchanged.
- **Preview gating:**
  - Release A changes no route or gate. `git diff 33ab0b7..ops/p32 -- server.py` contains no `_preview_ok`, `send_error(404`, `ROUTE` or `/preview` lines.
  - The existing preview-404 tests (`test_helm_phase1`, `test_signature_helm_preview`, `test_radar_preview_1127`, ...) pass at every commit.
