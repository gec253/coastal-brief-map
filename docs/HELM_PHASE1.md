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
