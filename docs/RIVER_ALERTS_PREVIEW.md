# River, land and marine alert scope (private preview)

Authorized by Ed, t667u, River Flood Alerts decision A: steps 1 and 2 for **private preview only**. Step 3 (upstream notice) is on hold.
Branch `feat/river-alerts-preview`, off production 426e3e2. Not pushed.

## What it does

* **Step 1, wording.** On preview surfaces, a Clear states what was checked and what was not. Example (Wilmington):
  "No NWS watches, warnings or advisories for the areas checked. Checked: marine and coastal zones (...); and land and river-flood
  products for New Hanover County. River flood products for gauges in other counties, including upstream of this area, are not part of this check."
* **Step 2, coverage.** Alongside the existing marine / coastal zones (or the fresh-water point), one more request asks api.weather.gov for the
  region's official county zones (UGC `NCC###`, plus the same counties' inland forecast zones). Each product is labelled
  **Marine**, **Land** or **River** and shows the issuing office, issued and expires times in ET, and NWS's own WHERE line.
* Three states stay distinct: **Active**, **Clear** (every required check succeeded and returned nothing), **Unavailable**
  (a required fetch failed or an alert record could not be read). Failure always moves toward Unavailable. No last-known-good for alerts.

## Where it lives (and does not)

| Surface | Preview route (changed) | Public route (unchanged) |
|---|---|---|
| Signature Helm hazards bar | `/preview/helm-phase1` via `helm_phase1.home_page(public=False)` | `/` via `home_page(public=True)` |
| Before You Launch alerts card | `/preview/before-you-launch/*` via `byl_data.assemble(preview=True)` | `/before-you-launch/*` and the Helm BYL route (preview=False) |
| Morning Brief | `/preview/brief/<region>` via one call in the cookie-gated `server.py` route (`brief_preview.py` itself is byte-pinned and untouched) | `/brief`, stored briefs, archive |

New module `river_alerts.py` is imported only from those three preview-gated code paths (`helm_phase1.py`, `byl_data.py`, `server.py`) (a test enforces the list).
All preview routes are behind `_preview_ok()` (cookie = HMAC of PREVIEW_KEY).

### Public surfaces that still carry the old wording (not changed, by design)

Changing them would change public bytes, so they are left for a later, separately approved public release:
`dashboard.js` (735-736, 1140), `lake.js` 178, `sprint_home.py` (`_alerts`), `homepage_boot.py` (`render_alerts_html`),
`signature_helm.py` `hazards_html` (public Clear), `brief.py` / `brief_format.py` (issued-brief strings), the public BYL card, and public
`/api/*` payloads. The preview rewrites the Helm bar, the BYL card, and the preview brief page only.

## Incomplete coverage and source links (Ed t674u)

A known active product is never hidden because another required feed failed, in either direction (county feed down with a marine
warning, or marine feed down with a county or river product). The product is shown and coverage is labelled **incomplete**, naming the
missing feed ("Coverage incomplete: could not read marine and coastal zones. Other products may be in effect; check weather.gov."). A
failed feed with nothing active is Unavailable, never Clear. Every product carries its own NWS link (the alert's `@id`, an
`https://api.weather.gov/alerts/...` URL; anything else falls back to alerts.weather.gov) labelled "NWS alert text".

## Geography

Counties per region are explicit in `REGION_SCOPE`. Wilmington and Carolina/Kure use New Hanover only; Topsail uses Pender and Onslow; Falls Lake
is Wake and Durham (not Granville); the Neuse region is Wake, Johnston and Wayne. Greene, Lenoir and Pitt (Contentnea Creek / Hookerton) are in no region, so the
Contentnea warning cannot attach to a Neuse page. A ramp asks for its own county only (Castle Hayne = New Hanover `NCC129`), so the Burgaw
(Pender `NCC141`) advisory is never shown as in effect at Castle Hayne. It appears on Topsail and Holly Shelter, labelled River, with its WHERE line.

## Cache, cost, ads

* Reuses the five-minute alert path: `conditions.nws_json(url, conditions.TTL_ALERTS)` (300 s) for Helm and Brief; BYL source `nws_alerts` (ttl 300, lkg 0).
* No scheduled service, no paid service, free api.weather.gov only.
* No ad logic changed. River `FL.*` / `FA.*` / `FF.*` products are informational and do not enter `HARD_PAUSE_VTEC` or `SOFT_VTEC`.
* Stored Morning Brief records are never read for rewriting or written; only the rendered preview HTML and meta tags are rewritten.
* Share descriptions: live active products come first ("NWS now: Flood Advisory (River)."), then the issued advisory sentence, then readings.

## Date note

The Burgaw Flood Advisory ends `2026-12-06T01:00:00-05:00`. NWS text says "until late Saturday night"; that is **1:00 AM ET Sunday, December 6, 2026**.
Times are formatted from the ISO value, so the weekday is computed, never typed.

## Allowlist guard

`tests/test_nav_v2.py` `Budget.test_only_preview_files_changed_from_production` lists the files a preview branch may change. New files
(`river_alerts.py`, `tests/test_river_alerts_preview.py`, `docs/RIVER_ALERTS_PREVIEW.md`) are not on it.
That guard is not edited here; it needs Ed's named approval to add them before any merge.

## Geographic coverage notes (Ed t692u, 3 Dec 2026)

These notes document existing behavior. They do not change `REGION_SCOPE`, alert queries, tests, or public pages. Step 3 (upstream notice) remains on hold.

### Wilmington and Rices Creek

Wilmington and Carolina/Kure regional pages keep their existing scope: New Hanover County only (`NCC129`), plus Inland New Hanover `NCZ107` and the marine and coastal zones `AMZ250` and `NCZ108`. That scope is intentional and is unchanged. It does not query Brunswick `NCC019` or Inland Brunswick `NCZ109`.

Rices Creek (`baa-rices-creek`, Winnabow) is a published Wilmington-area ramp. The official NWS point `https://api.weather.gov/points/34.1467,-78.0687` is Brunswick County `NCC019` and Inland Brunswick `NCZ109` (office ILM). A Before You Launch preview card does not use the regional page scope. It queries alerts at the ramp's own coordinates and the ramp's listed county zone (`river_alerts.byl_card`). For Rices Creek that county is already Brunswick, so the card checks `NCC019` and names Brunswick County in the Clear wording. A Brunswick product is not shown as in effect on the Wilmington regional page.

### Neuse River region and the Neuse River ramp directory

The preview region `neuse-river` is "Neuse River (Falls Dam to Goldsboro)." Its `REGION_SCOPE` is Wake, Johnston and Wayne only. Greene, Lenoir and Pitt (Contentnea Creek / Hookerton) remain in no region, so a Contentnea warning cannot attach to the Neuse regional page.

The Before You Launch / ramp-directory area labeled "Neuse River" is a broader grouping of 25 published pilot ramps. It includes ramps downstream of Goldsboro whose official counties are Craven, Jones, Lenoir or Pamlico. Those counties are not added to `neuse-river` `REGION_SCOPE`. Each ramp's preview BYL card still checks that ramp's own listed county and coordinates, independently of the regional page. Binding a BYL card to the regional scope would be a regression.

### Falls Lake Durham County (Ed t695u, 3 Dec 2026)

`REGION_SCOPE["falls-lake"]` is now `{"counties": ["Wake", "Durham"], "extra": ["NCZ025"]}`. The regional Helm and preview Brief query the dam point (`35.9411,-78.5833`), Wake `NCC183`, Durham `NCC063`, Wake forecast zone `NCZ041` (existing `alertZones`), and Durham forecast zone `NCZ025`. Granville (`NCC077`, `NCZ008`) is not in the alert scope.

USACE states that the main body of the lake is in Wake and Durham counties and that some embayments extend into Granville County. The region area string in `data/regions.json` ("Neuse River basin · Wake, Durham & Granville counties") describes that geography and was not edited. Preview Clear and Unavailable wording names only the monitored counties, for example:

* Clear: "Checked: alerts at the Falls Lake Dam (USGS 02087182); and land and river-flood products for Wake and Durham counties. River flood products for gauges in other counties, including upstream of this area, are not part of this check."
* Unavailable (county feed down): "Could not read: Wake and Durham counties (land and river-flood products). This page cannot say whether any marine, land or river-flood products are in effect."

Granville is not presented as alert coverage. Jordan Lake's scope is unchanged (Chatham and Durham). `data/regions.json` was not edited. Step 3 remains on hold.
