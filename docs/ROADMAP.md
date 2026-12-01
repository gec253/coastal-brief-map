# The Coastal Brief: development roadmap

Set by Ed Cogdell, Nov 13, 2026. "From the rivers to the sounds to the sea."
Updated Nov 14, 2026, with Ed's approval, to match the live site.

## Goal
Cover the whole North Carolina coast, from Corolla to Sunset Beach and out to offshore waters, with freshwater lakes and rivers as an equal pillar.

## Rules
- New regions are built privately first, at the same quality and function as the Crystal Coast and Hatteras dashboards.
- No new region goes public without Ed's review and approval.
- Use only geographically appropriate NOAA/NWS/USGS sources. Never present distant conditions as local; a station that isn't local is labeled with its real location.
- Build on the existing region architecture (data/regions.json, conditions.py). Don't create a parallel system.
- Scout alone merges and deploys. Specialists work on local branches.
- Making a region public on the map does not give it a Morning Brief. A public brief needs Ed's OK.

## Coastal expansion order
1. Wilmington / Wrightsville Beach: public Nov 14, 2026.
2. Nags Head / Outer Banks: public Nov 14, 2026.
3. Emerald Isle: public Nov 14, 2026 (town of Emerald Isle only; Swansboro is not included).
4. Topsail: public Nov 14, 2026 (Topsail Island, New River Inlet to New Topsail Inlet).
5. Carolina Beach / Kure Beach — next private preview, then Ed's review.
6. Corolla / Duck
7. The remaining NC beaches and coastal communities, in later waves

## Freshwater (in parallel)
Public: Falls Lake, Jordan Lake, Neuse River (Falls Dam to Goldsboro). Falls Lake has a public Morning Brief. There is no Morning Brief yet for Jordan Lake or the Neuse River.

Cape Fear River (Lillington to Lock 1) is the next freshwater expansion, accepted as a private-preview priority on 1 Dec 2026 (Ed t652u). The region was already configured (`previewReady`, not public). A working Signature Helm private preview is on `/preview/helm-phase1?region=cape-fear-river`. Public activation needs a separate approval. The accepted queue after Cape Fear is Kerr Lake, Roanoke River, Tar River, French Broad River, then the western trout-water package. See docs/HELM_PHASE1.md (Cape Fear section) and the 1 Dec statewide roadmap.

## Design
Live Nov 14, 2026 (Ed approved): Chartroom Folio homepage on public / (origin/main fb5041a), including the map region-zoom fix and the phone map overlay fix. Also live earlier that day: newspaper masthead with compact sticky folio, region picker, header Morning Brief link, and the 1200x630 share image (branding/og-masthead.jpg; og-preview.png kept). No chart texture on phones. See docs/IDENTITY.md.

Catch Wall, /lake, and Morning Brief pages have not yet been restyled in the Folio instrument look.

A lab mobile Lighthouse run on the live Folio homepage after fb5041a scored Performance 99, LCP 1.1s, CLS 0. A live PageSpeed phone check is planned for Nov 15.

## Live now (Nov 14, 2026)
Public saltwater dashboards: Crystal Coast, Hatteras, Wilmington, Nags Head, Emerald Isle, and Topsail.
Public freshwater pages: Falls Lake, Jordan Lake, and Neuse River.
Morning Briefs are public for Crystal Coast, Hatteras, and Falls Lake only. Preview briefs for Wilmington, Nags Head, Emerald Isle, and Topsail are cookie-gated, not published, and not archived.
Catch Wall uploads are on; every photo is moderated in /admin before it appears.
Also live Nov 14: robots.txt and sitemap.xml (public pages only), and AMZ152 shown alongside AMZ154 on the Hatteras marine tile.
Automatic Morning Brief publication for Crystal Coast and Hatteras is authorized through Nov 20, 2026, unless Ed extends it.

## Post-reset backlog (Ed t655u, 1 Dec 2026)
Recorded for the next development cycle; not started on 1 Dec:
- River terminology refinements.
- Desktop instrument-layout refinements.
Also preserve the accepted post-reset queue (Cape Fear completion, Kerr Lake and Roanoke River, and the Priority items below).

## Backlog: Priority (added Nov 29, 2026, Ed t588u; none started, each awaits Ed's authorization)
- Verified backup wind stations for Cedar Point and Emerald Isle: find and verify a backup observation source for each, so the Wind map keeps a trustworthy reading when the primary station is stale or offline.
- Evaluate Render hosting options and eliminate cold starts: compare plans and alternatives for the always-on behavior the free plan lacks (the free service sleeps and cold-starts), with cost stated before any change. No paid resource without Ed's approval.
- Resolve the 10 unclassified Before You Launch water locations: confirm each location's water type from authoritative data so it can be classified and shown correctly.

## Backlog: Maintenance (added Nov 29, 2026, Ed t590u; none started, each awaits Ed's authorization)
- Wind Viewer accessibility: axe reports `page-has-heading-one` on /wind (the viewer page has no level-one heading). Found Nov 29 while verifying the rate-limit/accessibility release; not caused by it. Fix with no visual change (for example a visually unchanged h1 or a labelled heading), then re-run axe in light and dark.
- Observation, lake-history preload timeout: after the 8:34 AM ET Nov 29 deploy the startup warm logged `byl history warm: error TimeoutError in 50.0s (0 series)` (one shared USGS P14D request for 3 lake gauges, started 8:34:18, timed out 8:35:08). Later checks showed the 14-day history recovering on demand: the first BYL JSON request for Falls Rolling View and Jordan Ebenezer returned pending=["usgs"] after about 9 s, and the next request returned pending=[] with a 57-point `hist`. Watch whether the warm times out again after cold starts; no change to the chart implementation was made.

## Backlog: Ramp Finder (after the Nov 28, 2026 public map launch)
Ed accepted the public map on Nov 28, 2026 (production 4722eb7). Refine these after more real use:
- Map/list filter sync: the map stores one access type and one status, so the directory's region, water and "in area" filters and multi-value choices do not carry across yet. Make the URL state fully shared, still never including location.
- Live result counts: the directory's "Showing N sites" line should update while you type, as the map's count already does.
- Navigation-flow refinements: entry from homepage region links, back-button behavior between list, map and detail pages, and how View map / List read on small phones.
Phase 3 "Before You Launch" is in research and design planning only; no implementation until Ed approves.

## Backlog: Deterministic regression-test maintenance (not started, awaiting Ed's authorization)
Deterministic regression-test maintenance: use a frozen clock for date-dependent fixtures, and de-flake test_featured_home and the Falls guide test (test_freshwater guide_251_5). The 19 known unique failures on 3c3338f, 2ea7733 and 4722eb7 are outdated clock-dependent fixtures, environment-dependent tests (live observation, headless layout, missing pillow_heif) or intermittent tests; none is a known site defect. Do not start without approval.

## Backlog: Radar place list (not started)
Radar place list: Falls Lake coordinate sourced from Wikidata; replace with USGS GNIS. Found Nov 28, 2026 while building the Before You Launch map names (the radar place list puts Falls Lake at 36.0167, -78.7167; the USGS GNIS point is 35.9040, -78.3957). Not started; do not change the radar place list until Ed approves.

## Operational candidate ops/c (Dec 1, 2026; Ed t640u), not deployed

### A1. Captain's take never reads missing information as favourable
- **Saltwater** (`brief.build_salt`). The advisory feed has three states, and the overnight trends (wind and seas) are either read or not:
  - **Feed read, active hazards:** the take leads with the most serious hazard (unchanged).
  - **Feed read and clear, trends read:** "No advisories and no big overnight changes in the readings." (the existing sentence, unchanged).
  - **Feed read and clear, trends missing:** `TAKE_CLEAR_NO_TRENDS`.
  - **Feed not read:** the take always leads with `TAKE_ADV_UNKNOWN` ("NWS advisories could not be read at issue time, so this brief cannot say whether any are in effect. Check NWS before heading out.").
    - If no other rule fires, it adds `TAKE_STEADY` when trends were read, or `TAKE_NO_TRENDS` when they were not.
- **Freshwater** (`brief.build_fresh`):
  - "close to normal for the date" only when the lake level, guide-curve offset and release band were all read; otherwise `TAKE_FRESH_NOT_READ`.
  - When the alert feed was not read, the take leads with `TAKE_FRESH_ALERTS_UNKNOWN`.
- Stored briefs are never rebuilt; their wording stays as published.
- Tests: `tests/test_brief_refine_1123.py::CaptainsTakeMissingInformation` (rendered page text).

### A1b. Advisory state is data, not sentence matching (Ed t643u)
- **Source of truth:** `b["hazards"]["status"]` from `brief_format.format_hazards`: `active` (feed read, hazards in effect or upcoming), `clear` (feed read, none) or `unknown` (feed not read or incomplete). `brief._adv_state(b)` returns it; `_advisory(b)` uses it.
- **Legacy records** with no `hazards` object fall back to their exact stored line (`NWS advisories/alerts were not available at issue time.` or "Could not…" → unknown; "No NWS…" → clear; anything else → active). Previously the unknown line was misread as **active**.
- **Page:** unavailable renders `mb-adv is-unknown` with its own `brief.css` rule (neutral card, dashed border, hollow dot), a "Not available" tag and the sentence "This brief cannot say whether any are in effect. Check NWS before heading out." It no longer shares the green all-clear style, and it is never the active/warning style.
- **Share/meta description:** unavailable adds "NWS advisories: not available at issue time; check NWS." (freshwater: "NWS alerts: …") straight after the issue sentence, so the 300-character cut can never drop it. Active and clear descriptions are unchanged.
- **Known, not changed here:** the active-hazard line is appended after the glance readings, so a long description can be cut before it. Proposed follow-up for Ed: move the active line ahead of the readings too.
- Tests: `tests/test_brief_refine_1123.py::AdvisoryStructuredStates` (salt and freshwater × active/clear/unknown: page block, Captain's take, description; legacy records; CSS rule).
- **Verified (Ed t644u):** light and dark themes at 390 px, all three states, salt and freshwater; unavailable text contrast 12.7–14.6:1, "Not available" is text (not colour only), `role="status"` with aria-label "Advisories: not available" / "Alerts: not available"; no horizontal overflow. All 58 stored briefs (brief-archive plus local cache and fixture) render byte-identical to cbcd7c7. `brief.css` is allowlisted in `tests/test_nav_v2.py` by one line (Ed t644u).

### Freshwater photo separation (Ed t644u)
- `sprint_home.REGION_PHOTOS` maps each freshwater region to its dedicated photo (Falls Lake pier, Jordan Lake Ebenezer, Cliffs of the Neuse). The Coastal Life rotation (`_character_photo`) never offers another region's dedicated photo; Falls Lake still excludes its own hero. Statewide editorial photos (Fontana, Linville, Cape Fear, Mattamuskeet) stay in every freshwater pool with their credits.
- The approved Nov 15 river layout is unchanged: the Neuse River mosaic keeps the Falls Lake frame (Neuse headwaters) in its wide cell, captioned as Falls Lake (existing test `test_river_view_keeps_weldon_hero`).
- Tests: `tests/test_freshwater.py::FreshwaterPhotoSeparation` walks every day (two years direct, one year rendered) for all three regions.
- Guards (Ed t646u): the six photo-fix hunks are approved by name (`t644u-photo`) in `tests/_t633u_pins.py`; everything else in `sprint_home.py` stays byte-pinned. `test_falls_lake_is_the_lake_hero` checks " County" only in the Falls Lake hero and its caption, so statewide photos keep their verified captions and credits.

### Morning Brief publishing status (Dec 1, 2026; Ed t643u §2 / t649u)
- Automatic publication is authorized **through 2026-12-31 (ET)**: Render env `MORNING_BRIEF_AUTO_UNTIL=2026-12-31` (set Dec 1, 7:14 AM ET; redeploy live 7:15 AM ET) and GitHub repository variable `MORNING_BRIEF_AUTO_UNTIL=2026-12-31` (set Dec 1, 7:14 AM ET). Code defaults (`brief.AUTO_PUBLISH_UNTIL`, workflow fallback) still read 2026-11-30, so removing either override pauses publication again.
- Dec 1 briefs were issued on request at **Tue Dec 1, 7:16 AM ET** (reason `on-request`, not backdated) by a manual `morning-brief-wake` run and archived to `brief-archive` (`archive/2026-12-01/`, `latest/`); the Nov 30 records are unchanged.
- `docs/MORNING_BRIEF_AUTOMATION.md` was corrected to this mechanism in ops/d (allowlist line approved, Ed t650u).

### ops/d (Dec 1, 2026; Ed t650u / t652u), not deployed
- **t652u corrections** (after owner review of the first candidate):
  - Photographer names in homepage credits are wrapped in `<span class="cr-name">` with `white-space:nowrap`, so a name such as Warren LeMay does not split across lines. The rest of the credit (license, "Photo:") is unchanged.
  - Share/og/twitter descriptions truncate at the last complete sentence that fits in 300 characters, or at a word boundary if no sentence end is available. A period is not appended when the kept text already ends with one, so "ET.." no longer appears. Advisory-first order is unchanged. Historical brief records are not edited; the description is computed at render.
  - A one-photo `.strip.one` uses the full available width with `height:auto`, `object-fit:cover`, and `max-height:420px`. 1600-wide sources are included in the srcset when present. The CSS lives in already-allowlisted `signature_helm.py` (inlined with `helm.css`) because `preview/helm/helm.css` is not on the nav_v2 production allowlist.
  - Statewide story titles were checked against the photographs. Changes (location and photographer credit kept):
    - Linville Falls: "Still water, early light" → "Falls plunging into the river" (the frame is a waterfall and running river, not still water).
    - Nantahala: "Rivers that raise families" → "A family at the river in last light" (silhouettes of people at a glittering river in low light; the previous title was editorial, not descriptive).
    - Fontana Lake dock (if it lands in a story slot): default "Still water, early light" → "A dock over the lake".
    - Cape Fear at Southport (if it lands in a story slot): default "Still water, early light" → "The river along the town docks".
    - Lake Mattamuskeet sunset was already accurate and is unchanged.
- **Homepage freshwater photos** (`signature_helm.py`, used by public `/` and the Signature Helm homepage): each region's dedicated photograph (`sprint_home.REGION_PHOTOS`) appears only on its own page. The strip and story slots use statewide photographs (`STATEWIDE_FRESH`: Fontana, Mattamuskeet, Linville, Cape Fear) captioned with the manifest `location` and credit; today's freshwater rotation pick skips other regions' photographs and the page's own. No photograph repeats on a page. Tests: `tests/test_freshwater.py::HomepagePhotoSeparation` (731 dates, both implementations).
- **Approved layout kept and flagged:** the sprint-home Neuse River mosaic still shows the Falls Lake frame (Nov 15 layout, `test_river_view_keeps_weldon_hero`).
- **Share descriptions:** the advisory state as issued now comes right after the issue sentence (official NWS names, warnings first, each once; `CURRENT`/`UPCOMING`; unavailable and clear stated differently; paused noted). Stored brief records are not changed; the description is computed when a page is rendered, so stored briefs now show the new description text. All 58 stored briefs render identically apart from the three description meta tags. Tests: `tests/test_brief_refine_1123.py::ShareDescriptionAdvisoryFirst`.

### ops/c preservation audit record (Dec 1, 2026)
- 50/52 verified against live conditions; items 28 and 51 verified using controlled warning fixtures (not live).
- The fixture (local only, `c-audit/fixture/`) injects an NWS Gale Warning into saltwater regions and an empty alert feed for Falls Lake. It is not live warning verification.

### A2. Morning Brief publishing: resumption and policy proposal (needs Ed's approval; no code change in this candidate)
- **Why Dec 1 did not publish:** the authorization safeguard. `brief.AUTO_PUBLISH_UNTIL` and the workflow `AUTO_UNTIL` both default to 2026-11-30, so after that date the server builds nothing and the workflow skips. The site shows "publication is paused" with the last brief, clearly dated.
- **Dated extension, no code needed (recommended for now):** set both existing overrides to the same date Ed chooses, for example `2026-12-31`:
  - Render env `MORNING_BRIEF_AUTO_UNTIL` (a Render config change: Ed's approval, applied by Scout). This restarts the service.
  - GitHub repository variable `MORNING_BRIEF_AUTO_UNTIL` (repo setting: Ed's approval).
  - The safeguard stays exactly as it is and simply moves its end date. Changing the code defaults would also touch `.github/`, which the nav_v2 production-diff guard does not allow, so the overrides are the narrower route.
- **Today's missed brief, honestly:** once both overrides are set, run the `morning-brief-wake` workflow by hand (`workflow_dispatch` is allowed after the 5:15 window).
  - The server builds each region with its real build time as `issuedAt` and reason `on-request`, so the page reads "issued Tue Dec 1, <actual time> ET".
  - The workflow then verifies and archives it to `brief-archive`. Nothing is backdated, and the Nov 30 records stay as archived.
  - **Caveat:** if the brief is not archived, a free-plan spin-down loses the in-memory copy, and the next page view builds a new one with a new honest timestamp. Archive by running the workflow.
- **Proposal: standing authorization with an explicit pause (for Ed's decision):**
  1. Replace the fixed end date with a **rolling window**: briefs may publish while `today <= last_review + 30 days`. `last_review` is a date Ed sets (env or repo variable), renewed monthly with one confirmation, not a code change.
  2. Add an **emergency pause flag** (`MORNING_BRIEF_PAUSE=1`, env plus repo variable). It stops all new builds immediately on restart and shows the existing paused notice. It never deletes or alters published briefs.
  3. Keep every existing safeguard:
     - The validation gate: a failed brief is never published.
     - "Never backdate": `issuedAt` is always the build time.
     - At most one build per region per day.
     - The archive of record.
     - The paused notice with the last brief clearly dated.
     - Missing data stays labelled as missing.
  4. Items 1–2 change the authorization logic, so they need Ed's explicit approval and their own reviewed branch with tests.
