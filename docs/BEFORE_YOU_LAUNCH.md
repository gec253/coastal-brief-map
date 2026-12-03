# Before You Launch (Phase 3B, private preview)

Private only: `/preview/before-you-launch/<ramp-id>` for the 79 pilot ramps, behind the existing preview cookie.
Without the cookie every path (page, `.json`, `byl.css`, `byl.js`) is 404. Pages are noindex, no-store, and not in the sitemap.

- `byl_data.py`: the data layer. It reads only `publishable` stations from `stations/ramp_stations.json`. Each source has its own cache TTL, timeout, concurrency limit and failure backoff:
  - NWS forecast 30 min, NWS alerts 5 min, USGS 10 min, USACE 6 h, CO-OPS 6 h.
- Stale thresholds:
  - USGS is Stale after 3 h and not shown after 24 h.
  - USACE is Stale after 36 h and not shown after 7 days.
  - The NWS forecast is Stale after 12 h and not shown after 36 h.
- `byl_page.py`: Summer's approved layout (design/before-you-launch @ c2a0d01).
  - The server renders the shell (recorded access, regulations, computed sun and moon). Readings arrive asynchronously and replace skeletons.
  - A failed source becomes an Unavailable card. Nothing is filled in.

## Labels
Observed, Forecast, Predicted, Related station, Computed, Stale, Unavailable, Recorded status (access).

## Integrity
- Access is the recorded status and never a live check. Missing data is uncertainty, not a sign of safety.
- Ramps with an unresolved water class (10) still get the NWS forecast, alerts and sun/moon. Water readings are withheld there.
- Freshwater pages (reservoir, natural lake, river) drop marine alerts.
- `downstream_river_flow` is labelled "River flow below the dam (measured)". No `dam_release_reported` source is verified, so none is shown.
- No Duke, Dominion, TVA or Cube readings are shown.

## Mockup reconciliation (what the pages really get)

| Instrument | Union Point (New Bern) | Cedar Point |
|---|---|---|
| NWS point forecast | Yes | Yes |
| NWS alerts (point) | Yes (estuary, so marine alerts are allowed) | Yes |
| Water level (observed) | Unavailable: no reviewed same-water gauge (Pollocksville rejected; no active USGS or CO-OPS level gauge near New Bern) | Not in the inventory |
| Tide predictions | Omitted: wind-driven water | Yes: Swansboro 8656613, same water, 0.8 mi |
| Observed wind | Unavailable: no reviewed station | Unavailable: no reviewed station |
| Marine / sound forecast | Unavailable: marine zone not reviewed | Unavailable: marine zone not reviewed |
| Water temperature | Unavailable | Unavailable |
| Sun & moon | Computed | Computed |
| Regulations | NCDMF and NCWRC, with an explanation (jurisdiction unresolved) | NCDMF (coastal) |

## Phase 3C (Ed t571u)

- **Coastal instrument review:** `scripts/review_byl_coastal.py` writes `stations/byl_coastal_review.json`, which is not served. It records a decision for every candidate wind station, NWS marine zone, CO-OPS water temperature and water level station, and NOAA chart, across the 49 coastal and estuarine pilot ramps. The rules are in the file header.
- **Instruments:**
  - Tide curve from NOAA predictions, with hourly harmonic predictions. For subordinate stations, the curve is drawn between NOAA's high/low times and says so.
  - Lake elevation with a 14-day USGS chart and the USACE guide curve (Falls and Jordan).
  - Observed wind, always labelled Related station, with a compass.
  - NWS hourly wind bars.
  - 24-hour series for measured discharge, river gauges and water level.
  - Marine zone forecast. Ocean zones are labelled "beyond the inlet".
  - NOAA nautical chart gateway.
- **Datums:**
  - USGS 62614 is NGVD29 and 62615 is NAVD88.
  - USACE "ft MSL" equals the USGS NGVD29 readings: midnight Nov 20 matched exactly, Falls 244.78 and Jordan 211.93.
  - CO-OPS readings are feet above MLLW. Gauge height uses a local gauge datum.
  - None of these is water depth. 00060 is measured discharge.
- **Caching:**
  - One shared USGS request (and one history request) serves every pilot page.
  - The NWS grid, CO-OPS station and marine zone caches are keyed by URL, so pages share them.
  - Last known good is used per source within a window. Alerts never use it.
  - Observation times still drive Stale and hide.
- **USACE:** `dsslake.txt` was last modified Fri Oct 23, 2026 at 1:35 PM ET, and its latest row is 22OCT2026. `dailyrep.pdf` was last modified Nov 20. The project pages (`fall.htm`, `jord.htm`) date from 2021. The site posts no outage notice, and no CWMS catalog entries were found for Falls. The cause is not published, and no substitute data is used.

### Phase 3C: instruments, interaction and the station map

- Charts (tide, lake elevation, gauge sparklines) can be scrubbed by dragging, tapping, or with the Left/Right arrow keys. The value under the cursor is read out in an `aria-live` line, and every value comes from the plotted official series. Nothing is interpolated except subordinate tide curves, which are labelled on the card.
- The station map is drawn to scale. It shows the ramp and only the reviewed stations used on the page (gauge, tide, water level/temperature, wind), each with its distance. Inland water comes from TIGER/Line. Coastal sounds are not in that layer, so coastal maps show a plain frame with a note rather than an invented coastline. Every map says "Illustration, not for navigation", and the Nautical charts section links the official NOAA chart.
- Slot heights are reserved for each card type so live data loads without layout shift.

## Phase 3C.1 (build and test only)

- **Sitewide wind standard.** A reported wind direction is where the wind comes FROM. Every arrow points where the air is going, at (FROM + 180) mod 360, allowing for the graphic's native orientation. Numbers and FROM labels keep the meteorological direction. Calm (under 0.5 kt, or BYL's under 1 kt) and variable or missing directions draw no arrow. Covered by `tests/test_wind_standard.py`.
  - **Fixed:** the Wind Viewer compass, the dashboard harbor mini-compass, the private tiles lab, and the legacy Hybrid tile dial (`sprint_home._dial`, not on public pages).
  - **Verified already correct:** the homepage brass helm dial, the dashboard main dial and its particles, the wind engine arrows, and the BYL compass and hourly arrows.
- **Tides.** Curves use NOAA CO-OPS 6-minute predictions (`interval=6`) at harmonic stations. Subordinate stations publish highs and lows only, so they get a high/low bar schedule with no line between bars. Nothing is interpolated.
- **Lake/river.** The guide curve (Falls 251.5, Jordan 216.0) is taken from the USACE `dsslake.txt` header ("each day of the year") and compared on the NGVD29 series (62614). History values were spot-checked against direct USGS requests. Gaps longer than 2 h (sparklines) or 9 h (14-day chart) are left blank and the chart says so.
- **Station maps.** Coastal and estuarine ramps use the NOAA ENC land areas already in the repo (`wind-coast/enc.json`, see BASEMAP.md), but only when the whole frame lies inside the ENC coverage mask. Otherwise the map shows a plain frame. The inland TIGER layer is not used on coastal ramps, because it has no sounds.
- **Charts.** NOAA has sunset its raster charts, and the old OnLineViewer pages say so. The gateway links to the NOAA ENC Viewer and the Chart Locator, and names the former chart only as an area reference.

## Wind-only distance exception (Ed t594u; public activation Ed t599u)

Authorized 29 Nov 2026. Public on exactly two ramps: Emerald Isle (`baa-emerald-isle`) and Gordon S. Myers at Cedar Point (`baa-gordon-s-myers-at-cedar-point`). The other 77 public Before You Launch ramps keep the existing 90-minute stale / 3-hour hide observed-wind path. Cookie-gated `/preview/before-you-launch` is unchanged in protection.

- **The 8-mile assignment rule stays the default.** The wind-only exception is not extended to Shell Rock Landing, Willis Landing, Newport, or any other ramp without separate approval.
- **Runtime allowlist:** `byl_data.WIND_REFERENCE_EXCEPTION`. Documented in `stations/byl_coastal_review.json` under `wind_distance_exceptions` (the 8656483 rows on those two sites stay `decision: rejected` under the 8-mile rule; they are not accepted Related stations).
- **Public and preview.** Those two ramps use the chain on public `/before-you-launch/...` and on the cookie-gated preview. `assemble` selects the chain when the site is on the allowlist; the `preview` flag is not required.
- **Chain.** KNJM is primary, fresh for wind at 75 minutes. NOAA CO-OPS 8656483 (Beaufort, Duke Marine Lab) is the secondary Regional Wind Reference, fresh at 45 minutes, fetched only when KNJM wind is not fresh. The two are never blended. Forecast is never a fallback. If both are unusable, the card is Unavailable and names both last observation times. Official warnings stay visible in every wind state.
- **Per-kind freshness.** `byl_data.stale_after_s` keeps KNJM air temperature at 150 minutes and does not let that allowance apply to KNJM wind. Only the two exception ramps use these thresholds. Other public BYL ramps keep 90 minutes / 3 hours. Regional pages and the Wind Viewer are unchanged.
- **Label.** The distant reading is titled “Regional Wind Reference.” It must say that local wind is unavailable and that the reading was not measured at the ramp, and it must show the station name, distance and compass direction from the ramp, the observation time, KNJM’s last observation time, and a link to the official NOAA CO-OPS station page. Markup and CSS are the same as the approved preview.
- **Cache.** The secondary fetch uses the same CO-OPS datagetter URL as `conditions.coops_url` (`application=CoastalBrief`) so it can share a cache key with Crystal Coast harborWind when that entry is already present. The two cache stores are not merged.
- **Eastern ramps.** Existing nearest-station primaries are unchanged. KMRH as a tertiary is deferred.

## Cold-start race fix (Dec 1, 2026; Ed t640u A3)
- **Incident:** Tue Dec 1, 2:58:23 AM ET. `GET /before-you-launch/baa-beaufort` returned 503, and the log read `byl public error: KeyError`.
  - The instance had cold-started at 2:40:01 AM ET (free plan).
  - The index had already been served at 2:57:31 AM ET, so the sites/records cache was warm.
  - Beaufort was the first ramp page rendered after the restart, while Newport was rendering at the same moment (200 at 2:58:23.7).
- **Root cause:** `byl_page._geo()` published its "already loaded" key `_GEO["g"]` before `_GEO["coords"]`. A second request rendering at the same time saw `"g"`, skipped loading, and read `_GEO["coords"]` before it existed: `KeyError('coords')`, then 503.
  - It is not specific to Beaufort or to crawlers. Any two first renders after a cold start can collide.
  - Reproduced locally with 4–6 concurrent first renders: about half of the trials raised `KeyError('coords')`.
- **Fix:** the sentinel key is written last: `coords` before `g`, `areas` before `lab`, and `records` before `sites` in `resolve_request`.
  - No locking or behaviour change; pages are byte-identical.
  - A 503 was never cached and the next request recovered (Beaufort is 200 since).
- **Tests:** `tests/test_byl_wind_backup.py::ColdStartConcurrency`:
  - 25 cold starts × 6 concurrent first renders, all 200.
  - Sentinel ordering.
  - All upstreams down gives "unavailable" cards, never an all-clear.
  - An injected failure is a 503 that is not cached, and the next request returns 200.

## Cosmetic corrections (3 December 2026; Ed t687u)

Recorded in `docs/COSMETICS_1203.md`. Local branch `fix/cosmetics-1203` only; not pushed.

- **Dark-mode Access Source link.** `a.lk2s` on the Access card uses `#B3DDF5` in dark mode (9.60:1 on the card surface `#0F2F47`, up from 7.68:1). Light mode is unchanged.
- **Regional Wind Reference source line.** The note no longer restates the observation time already shown on the source line. Station distance stays prominent in the note, the time stays on the source line, and “This reading was not measured at the ramp.” stays in the banner.
