# Freshwater reliability, branch `fix/freshwater-reliability-1205` (Ed t750u, Dec 5, 2026)

Branch only. Nothing here is pushed, deployed, or activated. Built from `6e83232`. No secrets, no Render or
Cloudflare changes, no paid services. Every item is its own commit and reverts with
`git revert <sha>` (revert-based rollback; never `reset --hard`).

| # | Item | Code commit | Test commit | Public pages touched |
|---|------|-------------|-------------|----------------------|
| 1 | Accurate wording past the 60 s window | `76be63f`, follow-up `8035b64` | `10a7a2a` | Yes: `fresh-home.js` (freshwater tab) and the inline `FRESH_JS` in `signature_helm.py` (homepage `/`) |
| 2 | Loaded readings are never relabelled or replaced | `3fd85c9` | `10a7a2a` | Yes: `fresh-home.js` |
| 3 | Public regions warm first and in bounded parallel | `ca71620` | `6732fbd` | Server behavior only (no markup change) |
| 4 | One bounded `usgs_iv` retry on a fast 502/503 | `254f6c3` | `0b82e40` | Server behavior only (no markup change) |
| 5 | Persistent cache: evaluated only | none | none | none |
| 6 | Hatteras backup label | `a1660b5` | `defcdc8` | Yes: Hatteras wind instrument tag on the helm homepage |

## 1. Wording while a fetch is in flight
- `data.pending` (the server still has an official fetch in flight) is the signal.
- 0 to 60 s: unchanged ("Loading official readings…", 2 s polling).
- 60 to 150 s and still pending: "Still waiting on official readings…", 5 s polling, no Retry button.
- At 150 s and still pending: "Still waiting on official readings. Try again in a moment." plus Retry. Never "unavailable".
- Not pending and not complete at 60 s (the source failed or returned nothing): "Readings unavailable" plus Retry, as before.
- The visitor's own request failing after 60 s: the neutral wording above, because that is not proof the source failed.
- Retry now restores `data-fresh-pending` so a second slow fetch gets the same wording.
- Missing data stays uncertainty, never safety. Active, Clear and Unavailable alert states are untouched.

## 2. Preserve loaded readings
- `shouldApply` refuses a loading shell when the live section is already loaded.
- The "Readings still unavailable" retry-after text only goes in the loading slot or the retry box, never into a loaded tile
  (it used to fall through to any `[role=status]` element).
- The inline homepage script already swapped only non-pending pages and only relabelled a still-pending section.

## 3. Warm order
- `warm_groups()` returns (public, private). Public means `enabled` in `regions.json` (Falls, Neuse, Jordan); private is Cape Fear.
- The warmer starts the public refreshes together (`WARM_PARALLEL = 3`), waits for them, then does Cape Fear alone.
  Real USGS concurrency is still capped at 4 by `USGS_CONCURRENCY`. Cold-start time for the public set becomes the slowest
  region instead of the sum. `warm_ids()` keeps its contract, now public first.

## 4. Bounded `usgs_iv` retry
- Only for HTTP 502/503 that came back within 10 s, after a 1 s backoff, once.
- The second attempt's timeout is trimmed so both attempts together stay within `FETCH_TIMEOUT` (45 s), inside `RESULT_TIMEOUT` (50 s).
  A retry that cannot get at least 15 s is skipped. Timeouts and slow failures are never retried. The stats retry is unchanged.
- Cost: at most one extra upstream request per failing IV fetch.

## 5. Persistent-cache feasibility (evaluation only, nothing implemented)
Facts: Render free web services lose memory and local disk on spin-down (the existing `cache/` directory is wiped too), so
every wake is a cold cache. About 10 boots overnight.

| Option | Pros | Cons | Needs |
|--------|------|------|-------|
| A. Commit a last-good snapshot to the repo | No new service | Public repo; every refresh is a commit and an auto-deploy restart; data is hours or days old; deploy churn | Not recommended |
| B. Browser `localStorage` of the last good payload per region | Zero cost, no server change, no secrets; instant paint for returning visitors | First-time visitors gain nothing; per visitor; stale-as-current risk if mislabeled; touches the frozen design | Ed's authorization (public page) and wording sign-off |
| C. Render free Key Value or Postgres as a snapshot store | Survives web spin-down; shared by all visitors | New Render resource and `DATABASE_URL`/`REDIS_URL` env var; free Postgres expires after 30 days; free Key Value is not durable; adds a dependency to a public path | Explicit authorization for a new resource and env change |
| D. External keep-awake ping (for example a scheduled GitHub Action) | Removes cold starts altogether | A new scheduled service; changes the free-plan usage profile | Explicitly out of bounds without authorization |
| E. Status quo plus items 1 to 4 | No new surface | Cold visits still wait on USGS | None |

Labeling rules for any stored reading: show the source observation time and the retrieval time in ET
("Observed 6:40 AM ET, saved 7:02 AM ET"), mark it Stale once past the station's `staleAfterMin`, never present it as current,
keep it visibly distinct from a live Observed reading, never carry it into alert states, and drop it after a hard age ceiling
(suggest 6 h for gauges, 24 h for daily statistics). A missing or expired snapshot is Unavailable, never zero.

Recommendation: ship items 1 to 4 first and re-measure. If cold visits still hurt, B is the cheapest honest step
(free, reversible, labeled); C only with a separate authorization.

## 6. Hatteras backup terminology
- When buoy 41025 is not usable and USCG 8654467 supplies the wind, `wind_instrument.region_wind` now labels it
  "Coastal backup station" instead of "Related station". The kind (`related`), styling, station name and the
  "Coastal backup, USCG Station Hatteras…" note are unchanged. BYL related-station cards keep "Related station".
- The wind tile on `sprint_home` already says "Wind · coastal backup" plus a PARTIAL badge and is unchanged.

## What each change needs before it can go public
- Public deployment of anything above: Ed's separate authorization (the parent merges and deploys).
- Protected files and tests: see the final report. Several existing guards pin `freshwater.py` and `fresh-home.js` to the
  production bytes, assert that `usgs_iv` never retries, assert the "RELATED STATION" label for the Hatteras backup, and
  allowlist the files a branch may change. Each needs a named amendment from Ed. None was edited here.
