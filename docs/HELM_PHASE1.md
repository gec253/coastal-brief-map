# Signature Helm Phase 1 (private preview)

29 November 2026. Ed t605u. Shared masthead, navigation, typography, theme
styling and foundational visual tokens, behind the existing preview cookie.

## Route

Cookie-gated, noindex, no-store, `Vary: Cookie`. 404 without the preview
cookie. Public `/`, `/wind`, `/radar` and `/before-you-launch` are not
rewritten.

- `/preview/helm-phase1` — public Signature Helm homepage (saltwater default)
  with Phase 1 chrome. `?region=` selects an area, including freshwater.
- `/preview/helm-phase1/before-you-launch` — public Before You Launch index
  with the same chrome.
- `/preview/helm-phase1/before-you-launch/<ramp-id>` — a public ramp page
  with the same chrome. Official notices, readings and the Directions bar
  are unchanged.
- `/preview/helm-phase1/chrome.css` — Phase 1 tokens and masthead CSS.

Unlock from `/preview?key=…` as with other private previews, then open the
Phase 1 card.

## What this phase does and does not do

Does: one namespaced masthead (logo, “The Coastal Brief”, motto), section
navigation (Wind → `/wind`, Radar → `/radar`, Find a Ramp → `/ramps`, Before
You Launch in the full menu), refined tokens, navy-to-deep-Carolina-blue
dark theme, typography, 44 px targets, skip links, and the existing Light /
Dark / Auto theme system (`coastalBrief.theme`).

Does not: rebuild Conditions at a Glance, the four tool tiles, the hourly
wind strip, the photographic strip, or the two-lane seas and swell scale.
Those are later phases. No production homepage replacement.

## Baseline

Built from production commit `5e21475`. Phase 2 (Ed t607u) is built on this same preview route. See below.
Rollback point for Phase 2 is production commit `46a868a`.


## Phase 2 — Hourly wind forecast visualization (Ed t607u)

29 November 2026. Still cookie-gated on `/preview/helm-phase1` only. Public
`/`, `/wind`, `/radar` and `/before-you-launch` are not rewritten.

The plain rectangular hourly wind forecast bars on Before You Launch pages
in this preview are replaced with the approved R2 tape:

- Carolina-blue sustained-wind line and marks
- Aged-brass gust caps only when the NWS hourly period provides a gust
  (`gust_mph`). The current public hourly payload does not include gusts,
  so caps appear only if that field is present. Missing gusts are omitted,
  never invented.
- Downwind arrows at rotation `(dir + 180) mod 360`. Readouts and the
  accessible table keep the meteorological FROM label.
- Calm hours are marked at zero with no arrow. Variable or missing
  direction shows the speed and no arrow. A missing hour is a gap in the
  line, never a zero value.
- Speeds stay in mph (the unit already on the card). Hour labels every
  two hours, speeds at every plotted hour. Shorter than the previous bar
  chart. Light and dark use the Phase 1 tokens. `prefers-reduced-motion`
  is respected. A visually hidden table and a Forecast-tagged scrub
  readout provide a text alternative.

The observed-wind card and Regional Wind Reference card are unchanged and
stay separate from this Forecast tape. Falls Lake GFS model wind on the
preview homepage remains a single Forecast-labeled reading; it has no
hourly strip, so it is not redrawn.

The `/preview` hub lists a Signature Helm group: saltwater homepage, Falls
Lake homepage, and Cedar Point Before You Launch (Phase 2 wind).

No new application files were added. Styles live in
`preview/helm-phase1/chrome.css`. The tape is applied in `helm_phase1.py`
to preview HTML and to preview BYL JSON fragments; card values in the JSON
are unchanged.

The 29 November refinement (Ed t608u) keeps the same tape and data
rules. Y-axis ticks are evenly spaced (for example 0/5/10/15/20/25) and
never an odd leftover max such as 23 beside 20. The plot band is about
29% taller, speed and hour labels are larger on mobile, and the long
sentence legend is a compact graphical key (sustained line, gust cap,
downwind arrow) next to the Forecast tag. The NWS source line on the
card is unchanged.


## Phase 3 — Integrated Signature Helm homepage (Ed t609u)

29 November 2026. Still cookie-gated on `/preview/helm-phase1` only. Public
`/`, `/wind`, `/radar` and `/before-you-launch` are not rewritten. Rollback
point is production commit `0e83a34`.

The preview homepage (saltwater default and `?region=falls-lake`) is restyled
as one marine instrument panel, following approved Design Refinement 2:

- One `.hp3-panel` of zones (wind compass, seas and swell, tide, water,
  atmospheric ledger, moon). Instruments and values are parsed from the
  already-rendered public homepage. Data logic, station assignments (CLKN7
  at the cape, 8656483 inshore, 41159 seas/swell, USGS 02087182 / 02087183
  and the 251.5 ft guide curve on Falls Lake) and source lines are unchanged.
- Two-lane seas and swell visualization on a shared feet scale, labelled
  Observed or Forecast from the existing tags, with source and time kept.
  A missing lane is shown as unavailable, never as zero or an invented value.
  Falls Lake has no seas instrument; GFS lake wind stays labelled Forecast.
- Four compact tiles: Wind → `/wind`, Radar → `/radar`, Find a Ramp →
  `/ramps?region=<region>`, Before You Launch → `/before-you-launch`
  (preview path inside this route). Saltwater three-up: Tide Charts,
  Forecasts, Nautical Charts. Freshwater three-up uses the destinations
  already on that page (Forecasts, Lake & River Gauges, Fishing Reports);
  a lake has no tide chart.
- A thin, credited, region-appropriate photo strip beneath the helm. Crystal
  Coast uses the existing docks night-strip (Photo: Ed Cogdell / The Coastal
  Brief), with the credit in a figcaption under the frame, not on the image.
  Falls Lake uses the existing licensed Falls Lake pier photograph (Sergiy
  Galyonkin, CC BY-SA 2.0, cropped from the original). No new image files
  and no unlicensed hotlinks.
- Navy, deep Carolina blue, warm ivory and restrained aged-brass tokens from
  Phase 1, in light and dark. Official NWS warnings stay first-screen with
  full details. Morning Brief, region picker `#rp`, `coastalBrief.theme`,
  skip link, motto, navigation, favicon, manifest, OG/Twitter, reduced-motion
  and advertising/privacy contracts are unchanged.

Styles live in `preview/helm-phase1/chrome.css`. The transform is
`apply_phase3()` in `helm_phase1.py`, applied only after the Phase 1 chrome
on the preview homepage. Before You Launch pages in this preview keep the
Phase 2 wind tape and are not redesigned in this phase.

No new application files were added.

## Concept B Signature Wind Instrument, Phase 1 (Ed t617u, 30 Nov 2026, preview only)

- Renderer: `render_wind_instrument(state, harbor=None, strip=None, size='hero'|'compact')` in the
  delimited "wind-instrument block" at the end of `helm_phase1.py`; CSS under `.wi*` in `chrome.css`.
- States come from `wind_instrument.py` (Data): `region_states` (salt home), `from_gfs` (Falls Lake),
  `from_byl_card` + `hourly_strip` (BYL). The same payload/grid is passed to `signature_helm.page`, so no
  extra upstream requests. Markup adapters (`wi_state_from_dial`, `wi_harbor_from_ledger`) are fallbacks only.
- True circle (`aspect-ratio:1/1`, viewBox 200x200), 8 labelled cardinal/intercardinal marks, downwind arrow
  rotated by `(from_deg+180)%360` (always derived from from_deg), brass FROM marker on the rim at from_deg.
- Calm / variable / unavailable: no arrow. Variable keeps its speed; calm is never "Unavailable"; missing is
  never zero. Hourly strip only when NWS hourly rows exist. Harbor wind is a separate inset (the ledger row moves).
- Layout: side by side from 300 px container width (375/390/430 phones), stacked below.
- BYL: wind_obs fragment and a visible timing line on the official alert ("In effect · until … · Severity").
- Dark theme: homepage `.haz` banner fill restored (chrome's text-colour `--haz` had washed out white text).

## Signature Helm Phase 2 — integration and visual balance (Ed t625u, 30 Nov 2026, preview only)

Still cookie-gated on `/preview/helm-phase1`. Public `/`, `/wind`, `/radar` and `/before-you-launch` are not
rewritten. Immediate rollback `6224634`; earlier rollback `253c96b`. Code lives in the delimited
"Phase 2 block" at the end of `helm_phase1.py` and the Phase 2 section at the end of `chrome.css`.

- **Swap fix: Wind & Radar showcase.** The preview homepage called `signature_helm.page` without the
  showcase variant, so the Wind & Radar section (region coverage, GFS/radar attribution and the radar
  disclaimer) and `/showcase.js` were missing. The preview route now passes the same
  `showcase.variant(q, rid)` and `handle_radar_meta` as public `/` (`server.py`, preview route only).
- **Verified unchanged:** Morning Brief links, `coastalBrief.theme` persistence across reloads and pages,
  `#rp` region selection for all nine regions, favicon, manifest, OG/Twitter, skip link, nav/footer,
  Find a Ramp vs Before You Launch as distinct destinations, official NWS banners, freshwater cold start
  (pending state + `/api/fresh-home` swap; same timing as public).
- **Before You Launch order:** official notices → (a confirmed closure/restriction access card, if any) →
  compact recorded access summary (headline and "recorded …" source line verbatim; "Access status
  unverified" stays uncertainty) → Wind instrument → detailed access card + sun → forecasts, water, map.
  Cards still load by `data-card` selector, so `byl.js` is unchanged.
- **Compact official NWS card (BYL):** status chip (Current / Upcoming from a stated onset / Active when the
  feed gives no onset), official title, "+N" other hazards by name, "Until … ET · Severity: …", Details
  (every headline + source) and Full NWS text, 44 px targets. About 104 px on phones (was 152). The
  homepage banner was already 92–109 px and is unchanged.
- **Tablet / desktop:** content width `min(100vw − 48px, 880px)` from 768 px and `min(100vw − 80px, 1200px)`
  from 1200 px for helm, strip, tools, showcase and chapters (aligned to one edge). Panel grid: wind beside
  seas/tide/water (tablet), wind + two instrument columns (desktop). Compass capped at 260/280 px. The docks
  strip uses the existing wide crops of the same credited photograph. BYL gets a wider column and, on
  desktop, wind beside the detailed access + sun. Below 768 px nothing in the wind instrument changes.
- **One publication:** brass "Know the Water" lane over the tools and "Live the Coast" lane over The Coast,
  "Next" links (Wind & Radar → I. On the Water → II. The Coast) and an onward row to Catch Wall, All Photos
  and Coastal Life (only destinations already on the page). Freshwater keeps no tide or chart tools.

### Maintenance backlog

- The full suite intermittently reports 11 skips instead of the 2 documented ones (nine extra, unnamed in
  the log). Logged for later test maintenance; not worked in Phase 2 (Ed t625u, directive 6).

## Signature Helm Phase 3 — BYL first screen, essential tools, grid fit (Ed t626u, 30 Nov 2026, preview only)

Code lives in the delimited "Phase 3 block" of `helm_phase1.py` (`sh3_home`, `sh3_byl`) and the "Signature Helm Phase 3 (Ed t626u)" section at the end of `preview/helm-phase1/chrome.css`. The root element is marked `data-helm-p3="home"` or `"byl"`. Nothing public changes, and no flags were touched.

- **Concept B wind instrument is unchanged.** Its size and every state are the same. The CSS hashes are pinned in `Phase3Css`. Phase 3 CSS has no `.wi` selectors.
- **BYL first screen.** Speed, gust and the phrase now sit fully above the trip bar at 375×812, 390×844 and 430×932. Warnings, confirmed closures and restrictions still come first.
  - The access summary is a single 44 px disclosure line: recorded status, "recorded <date> · not a live check", and Source. Expanding it shows the verbatim record and a link to #hp2-access. A closure keeps its full card.
  - The preview flag is one line.
  - Phone spacing is tightened and scoped to `html[data-helm-p3="byl"]`.
- **Trip bar.** Height drops from 73 to 61 px. Actions are 48 px. The safe-area inset and Driving directions are kept.
- **Essential tools row** (`nav.sh3-tools`), placed right after the wind instrument: Find a Ramp, Before You Launch, Tide Charts (salt), or Lake Level / River Gauges (fresh), then Forecasts, Wind and Radar.
  - Links come from the existing tool tiles. Those tiles are slimmed to the remaining tools ("Charts, briefs and regulations" or "More lake tools"), so nothing is duplicated.
  - Find a Ramp appears only when `PUBLIC_RAMPS` or `PUBLIC_RAMP_MAP` is on.
  - Chips are at least 44 px.
- **Tablet/desktop grid.** At ≥768 and ≥1200 the zones are placed by content, removing the empty instrument-grid cells, especially on Falls Lake. No filler content and no invented data.
- **Know the Water → Live the Coast.** Typography and spacing only. All credits are kept.
- **Feedback chip.** The public `/` Feedback chip (`p.fbrow`), which the t609u rebuild had dropped, is restored after the viewers block or the showcase.
- **Audit.** `PRESERVATION-AUDIT.md` (repo root, untracked working file) holds the 52-item individual audit: 52/52 PASS.
- **Rollback order:** 417ecf4, then 6224634, then 253c96b.

## Signature Helm Phase 3.1 — tablet grid and phone tools (Ed t629u, 30 Nov 2026, preview only)

CSS only, in the "Signature Helm Phase 3.1 (Ed t629u)" section at the end of `preview/helm-phase1/chrome.css`. No Python, public page, flag or Concept B rule changed (Phase 3.1 CSS has no `.wi` selectors; the Phase 2 instrument hashes still pass).

- **Saltwater tablet (768–1199 px).** The tools row sits between the wind and the other instruments in source order, so auto-placement had pushed seas, tide and water below it, leaving empty cells beside the wind and left of Seas & Swell (about 45% of the instrument grid). Seas, tide and water are now pinned to rows 1–3 beside the wind, as in Phase 2, and the tools row takes row 4 at full width. Desktop (≥1200) keeps the Phase 3 columns and puts the tools row on row 3. Falls Lake is unchanged.
- **Phone tools (≤767 px).** The single sideways-scrolling chip row hid four of the six tools (scrollWidth 870 vs 364 px at 390). It is now a grid with no sideways scroll: Find a Ramp and Before You Launch as two larger 48 px chips, and Tide Charts (Lake Level on a lake), Forecasts, Wind and Radar as one 4-up row of 58 px icon-over-label tiles. The Neuse, which has no gauge destination, gets three even tiles. Cost: +70 px of height (71 → 141 px).
- **Showcase.** The Wind & Radar showcase (wind and radar instrument tiles, coverage line, GFS and radar credits, NWS disclaimer) is untouched.

## Backlog only (Ed t629u Directive 6, 30 Nov 2026). Documented, not implemented.

1. **Offshore buoy coverage vs. regional warning-zone coverage.** Regional dashboards list only the warnings for their own nearshore zones (Crystal Coast and Wilmington did not show the 20–60 NM gales on 30 Nov), while the offshore buoys shown (e.g. 41159, 44086) sit in the 20–60 NM zones. Future: state on each dashboard which warning zones it covers and which zone each offshore buoy sits in, and link the adjacent offshore zone's active warnings. Never imply that an offshore reading is covered by a nearshore zone.
2. **WeatherAPI usage-monitoring access.** The usage endpoint returns 404 because it is gated, so the health check reports no headroom figure. Future: ask Ed whether an official, authorized usage view exists for the plan. Do not work around the gate.
3. **Official rip-current risk products.** Show the NWS surf-zone and rip-current risk (with zone, issuance and expiry) beside the marine warnings. Missing means unknown, never low risk.
4. **Freshwater gauge expansion.** Add USGS/USACE temperature, elevation and discharge gauges only where a stable official identifier exists. The Neuse currently has no gauge destination in its tools section, so its phone tools row shows five chips, not six.
5. **Northern Outer Banks station coverage.** DUCN7 returned 404. Document a primary/backup map (Duck Pier 8651370, FRF/CDIP 243 / 44086, Oregon Inlet 8652587) with coastal vs. offshore labels.
6. **Fishing-report freshness and source development.** Track the source and date on every report, mark stale ones (e.g. Bogue Inlet Pier report dated 15 Nov), and fill gaps only with dated, attributable sources. Never Fisherman's Post.
7. **Intermittent test skips.** An 11-skip run (9 extra skips) appears intermittently; the documented baseline is 2 skips (`test_share_open_opens_dialog_in_browser`, `test_live_regions_render`). The freshwater NegativeCache test is order-dependent. Future: find the shared state behind the extra skips.

## Phase 3.2 · Regional Wind Reference in the BYL instrument (Ed t633u D2, audit item 46)

Two exception ramps fall back to the Beaufort reference: Gordon S. Myers at Cedar Point and Emerald Isle. When KNJM is not fresh, `byl_data.select_preview_wind` substitutes the Beaufort, Duke Marine Lab (NOAA CO-OPS 8656483) reading, with `role: regional_wind_reference`. The preview `helm_phase1.wi_byl_wind_fragment` (outside the pinned Concept B block, which it reuses unchanged) then:

- titles the instrument **Regional Wind Reference** (never "Wind now");
- uses the classification tag **Regional reference**, and the dial's spoken label matches it;
- leads the note with "Local wind is unavailable. This reading was not measured at the ramp.", followed by the card's own note (station, 25.0 mi E, observation time, KNJM's last report). The Source line keeps the station, id, distance, direction and time.

The Concept B hero compass, arrow and direction phrase are unchanged (`tests/test_helm_phase1.py`, P32RegionalReference; the pinned block hash is unchanged). Primary and unavailable states still read "Wind now". The public BYL page was already correct and is unchanged. The rendered check is `p31-item46/item46.py`: 20 browser states, mutual exclusivity and labelling.

## D1 refinement pass (Ed t640u Track B, Dec 1 2026; preview only)
CSS only, appended to `preview/helm-phase1/chrome.css` under "Signature Helm D1 refinement". Every rule is scoped to
`html[data-helm-p3="home"]`, so Before You Launch and the public site are unaffected. The Concept B instrument is
untouched (Phase 3 hash test still passes; no `.wi` selector in the block). No markup, data, label or test changes.

- R1 One phone gutter: the photo strip uses the panel's 12 px edge instead of running to the screen edge (its rounded
  corners and border were being cut off); the "Know the Water" lane and the tools list align with it.
- R2 Water and lake-level readings sit directly on the panel instead of in a second card inside it.
- R3 One kind chip style: section tags and ledger tags share a pill with a filled dot for observed and a ring for
  predicted or forecast, matching the wind tag. The word always stays, so colour is never the only cue. Ledger chips
  rise from 9 px to 10 px.
- R4 The saltwater ledger (air, barometer, moon) fills the panel width on tablet and desktop (it used 3 of 4 or 6
  columns). Falls Lake desktop ledger stacks label and value so nothing is squeezed. Desktop tools row chips share
  the full width.
- R5 One heading per tools section: the small "Marine & Water Tools" kicker is hidden because the "Know the Water"
  lane directly above already introduces it; the "Charts, briefs and regulations" heading stays.
- R6 Touch targets (Ed t643u §3): on phones the region picker, the Saltwater/Freshwater region list, the
  Regulations links, the licence links and "All Photos" are at least 44 px. Measured on all nine regions at 375, 390
  and 430: every primary control is >= 44 px; only links inside running footer credit sentences are smaller
  (inline-text exception).

### Polish pass and Summer review (Ed t646u / t647u, 1 Dec 2026)

- **P1** One label scale: zone kickers 13 px (as the Wind heading), ledger labels 12 px (as the Tide & light ribbon); zone headers share the Wind header's 22 px height.
- **P2** One status chip: section and ledger chips take the Wind chip's size and sentence case (12 px Source Sans, 4/8 px padding, 7 px dot or ring).
- **P3** One reading scale: tide, lake level and water temperature in 40 px condensed tabular numerals (wind speed stays 64 px); ledger values 22 px (19 px in the narrow Falls Lake desktop column).
- **S1** Phones: tools row after the instruments (wind, seas, tide, water / wind, lake, water), as from 768 px up.
- **S3** The leftover tools card keeps a card width (220-320 px) instead of a 3-column track.
- **S4** Accuracy: no "Observed" chip on a water reading that is not reporting (Jordan Lake, Neuse).
- **Held for Ed:** S2 (wind phrase wrapping at ≤420 px) targets `.wi-phrase`, which three existing guards protect (Phase 2 mobile wind, Phase 3.1 compass, Phase 3 Concept B untouched). The rule and its test are kept in the worktree under `work/` for review; not applied. P4 (unboxing harbor wind) is held for the same reason.

## Cape Fear River private preview (Ed t652u, 1 Dec 2026)

Cookie-gated on `/preview/helm-phase1?region=cape-fear-river` only. Public `/` and the
public region picker are unchanged. Public activation requires a separate approval.

The page reuses the freshwater-river / Neuse Helm layout (anchor gauge at Fayetteville,
USGS 02104000) for the main stem from Lillington to Lock 1. Four official gauges and
year-round NWS NWPS forecasts were verified live the morning of 1 Dec 2026. Water
temperature is shown as not available: Lillington USGS 00010 is discontinued, and Lock 1
00010 is not current (last 9 Dec 2025). Tributary gauges are not used.

**Huske Lock datum.** Official NWPS hydronote at STPN7: subtract 32.09 ft from AHPS
levels to match USGS 02105500. Confirmed three ways on 1 Dec 2026: the hydronote; live
AHPS 34.33 ft minus USGS gage height 2.24 ft; and USGS gage altitude 28.07 ft NAVD88
minus the NWPS vertical datum value −4.02 ft NAVD88. The Helm river instrument plots
the AHPS equivalent against NWS flood stages (AHPS) and keeps the USGS numeral
separate. Because the hero gauge is Fayetteville, a page-level note also states
the official 32.09 ft conversion and the AHPS equivalent of the live Huske reading.
Ed t655u (1 Dec 2026) authorized a narrowly scoped allowlist addition for `lake.js`:
the /lake gauge card now shows USGS and AHPS equivalents separately and compares
flood stages on the AHPS scale. Public activation remains on HOLD.

**Photographs.** There is no in-scope photograph of Lillington-to-Lock 1 in the library.
The Southport photograph is downstream of Lock 1 and is not shown as a local view.

**Boat launches.** Eight NCWRC trailer launches sit on the main stem in this reach
(Lillington, Fayetteville, Huske Lock, Tar Heel, Tory Hole, Lock and Dam 2, Elwells
Ferry, Lock and Dam 1). Avents Ferry is upstream of Lillington; Dram Tree Park is
downstream of Lock 1; Northeast Cape Fear and Black River sites are out of scope.
Ed t655u wired `/ramps?region=cape-fear-river` for those eight launches only
(`folio_entry.py` RAMP_REGIONS and `ramp_finder.py`). They remain listed under
Elsewhere: Coastal Plain; no other region's list changes. The public Area
dropdown is unchanged. Public activation remains on HOLD.

### Post-reset backlog (Ed t655u)

Recorded for the next development cycle; not started:

- River terminology refinements.
- Desktop instrument-layout refinements.

The preview hub lists a Cape Fear River homepage card next to the Falls Lake card.

## Refinement candidates (Ed t661u, Dec 2, 2026) — private preview only

`helm_phase1.rf_apply()` is applied by `server.py` to the cookie-gated `/preview/helm-phase1` route only, and only
when the query string asks for it. Public `/` never calls it, and without the parameters the preview output is unchanged.

| Query | What it shows |
|---|---|
| `?seas=a` | Seas & Swell option A (recommended): seas as the lead numeral line, swell as a quieter second line, and a slim two-column vertical gauge on one fixed 0–10 ft scale with brass ticks every 2 ft. Navy fill = observed; dashed outline = forecast. |
| `?seas=b` | Option B: larger numerals only, no graphic. |
| `?seas=c` | Option C: one restrained line-profile symbol beside each label (decorative, labelled "not drawn to scale") plus numerals. |
| `?refine=1` | One heading per section (On the Water, The Coast) in the display serif with a single brass hairline; Roman numerals, the NEXT jumps, the "Live the Coast" lane and the phrase above The Coast removed; 48 px / 72 px section top spacing; Feedback moved off the seam above On the Water to a quiet "Send feedback" link beside the footer motto (the menu entry stays). |

Rules kept by every option: same readings, station, source and timestamp as the current panel (parsed from the existing
`seas_lanes_html` markup, nothing fetched or computed); a missing reading reads "Not reporting" and draws no bar; seas and
swell are never merged; the gauge never zooms in, and a reading above 10 ft extends the scale to the next 2 ft step.

Making any of these the default needs Ed's named approval: the current defaults are pinned by existing assertions
(`tests/test_helm_phase1.py` Phase 2 order test for `#ow-h` / `#cl-h` / `hp2-lane-coast`, the Feedback chip position tests,
and `tests/test_signature_helm_preview.py` for the phrase and chip).


### Summer review (Ed t661u, applied locally)

Option A is the chosen Seas & Swell treatment. Option B stays as the numerals-only alternative and is also the automatic fallback when the seas card is narrower than 300 px (the 88 px gauge is hidden). Option C remains behind `?seas=c` and is not recommended.

On option A, the period and direction sit on their own line under the numeral, and the gauge column is fixed at 88 px so the detail line does not wrap at 390 px. At 1024 px and up the seas card uses align-self:start so it no longer stretches to the row and leaves a large empty lower area. The 0–10 ft scale is unchanged (a 0.3 ft swell bar is not inflated). The seas label is "Seas · combined wave height". The spectrum line is one sans footnote, "Swell split from the wave spectrum · &lt;time ET&gt;", with the real timestamp. Source, buoy and distance stay on their own line.

In the light theme, gauge ticks and the base line use the darker brass (`--brass-ink`) so the lines meet 3:1 and the tick numerals meet 4.5:1. Dark theme keeps the current brass. Bar value labels have a knockout stroke in the card background color (`paint-order:stroke`) so they stay clear of the gridlines. Source and time text is 12.5 px, muted, 4.5:1, only on this query-gated preview path.

The Coast heading has 20 px of space before the photograph. The footer "Send feedback" link is a 44 px tap target; a 12 px margin under the link leaves a visible gap of about 24 px.

### Ed t667u Decision B (Dec 2, 2026): gated preview default and readings above 10 ft

`/preview/helm-phase1` (preview cookie) now defaults to Seas & Swell option A with the refined headings and footer
Feedback; `?seas=b` is the narrow-card fallback and `?seas=off&refine=0` shows the earlier Phase 3 lanes. Public pages
are unchanged (Decision D hold). A reading above 10 ft never clips: the scale extends to the next 2 ft step (12.5 ft ->
0–14 ft, 18 ft -> 0–18 ft) and a visible note says so ("Gauge scale extended to 0–14 ft for this reading (normally
0–10 ft)."). Bar labels are the reading to one decimal, matching the numeral. Checked at 390 and 1280 px, both themes
(`evidence/over10/`).

`?compass=a|b` (Ed t667u item 4, t671u) swaps in the nautical compass rose concepts; see `docs/COMPASS_ROSE_1202.md`.
