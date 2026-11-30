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
