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

`tests/test_nav_v2.py` `Budget.test_only_preview_files_changed_from_production` names these three river-alert files
(Ed t674u): `river_alerts.py`, `tests/test_river_alerts_preview.py`, and `docs/RIVER_ALERTS_PREVIEW.md`. They are already allowlisted in production `e5b4798`. The Falls Lake Durham amendment (Ed t695u) changes `river_alerts.py` and `tests/test_river_alerts_preview.py`; it does not amend the guard.

## Geographic verification (Ed t687u, 3 Dec 2026)

Reconciled against official NWS sources on Thursday, December 3, 2026 (America/New_York). No zone, county, forecast
point or gauge was invented. Step 3 (an “upstream on this river, not in effect here” notice) remains on **HOLD**.
`REGION_SCOPE` was not changed: every Wilmington and Pender assignment already matches the official geography below.

### The discrepancy

The Northeast Cape Fear flows from Pender County into New Hanover County and joins the Cape Fear at Wilmington.
Castle Hayne (Wilmington region, New Hanover) is downstream of the official Burgaw forecast point (Pender). Holly
Shelter, Sawpit Landing and Shelter Creek sit in Pender on the same river. A Pender-only river product is therefore
in effect at the Pender ramps and on the Topsail region page, and is **not** in effect at Castle Hayne or on the
Wilmington region page, unless NWS also codes New Hanover.

The 2 Dec 2026 acceptance PDF said “Wilmington and Carolina/Kure Helm or brief pages also carry the Pender County
check.” That sentence is incorrect. The code, the tests (`test_wilmington_region_never_asks_for_pender`,
`test_castle_hayne_checks_new_hanover_not_pender`, `test_burgaw_product_reaches_pender_pages_not_new_hanover_pages`)
and the official UGC all agree: Wilmington and Carolina/Kure query New Hanover only. A Burgaw (Pender `NCC141`)
product must not be shown as in effect there. The Clear wording already says that gauges in other counties, including
upstream, are not part of this check. The optional upstream notice is Step 3 and stays on hold.

### Official identifiers (checked 3 Dec 2026)

County zones (`https://api.weather.gov/zones?type=county&area=NC`, 100 of 100 names and IDs match `NC_COUNTY_ZONE`):

| Place | County UGC | Official name | Forecast office | Source |
|---|---|---|---|---|
| New Hanover | `NCC129` | New Hanover | ILM | `https://api.weather.gov/zones/county/NCC129` |
| Pender | `NCC141` | Pender | ILM | `https://api.weather.gov/zones/county/NCC141` |
| Onslow | `NCC133` | Onslow | MHX | `https://api.weather.gov/zones/county/NCC133` |
| Brunswick | `NCC019` | Brunswick | ILM | `https://api.weather.gov/zones/county/NCC019` |
| Bladen | `NCC017` | Bladen | ILM | `https://api.weather.gov/zones/county/NCC017` |
| Sampson | `NCC163` | Sampson | RAH | `https://api.weather.gov/zones/county/NCC163` |
| Duplin | `NCC061` | Duplin | (county zone; forecast office MHX at Chinquapin) | `https://api.weather.gov/zones/county/NCC061` |

Public and marine forecast zones (`https://api.weather.gov/zones/forecast/{id}`):

| UGC | Official name | CWA | Used on |
|---|---|---|---|
| `NCZ107` | Inland New Hanover | ILM | Wilmington and Carolina/Kure extra |
| `NCZ108` | Coastal New Hanover | ILM | Wilmington and Carolina/Kure `alertZones` |
| `NCZ105` | Inland Pender | ILM | Topsail extra |
| `NCZ106` | Coastal Pender | ILM | Topsail `alertZones` |
| `NCZ198` | Inland Onslow | MHX | Topsail extra |
| `NCZ199` | Coastal Onslow | MHX | Topsail `alertZones` |
| `AMZ250` | Coastal waters from Surf City to Cape Fear NC out 20 nm | ILM | Wilmington, Carolina/Kure, Topsail `alertZones` |
| `AMZ158` | S of Cape Lookout NC to Surf City NC out to 20 NM | MHX | Topsail `alertZones` |

NWS Wilmington office coverage: `https://api.weather.gov/offices/ILM` and `https://www.weather.gov/ilm/`. ILM
responsible North Carolina counties are Bladen `NCC017`, Brunswick `NCC019`, Columbus `NCC047`, New Hanover
`NCC129`, Pender `NCC141` and Robeson `NCC155`. Onslow is MHX, not ILM. ILM being the office for both New Hanover
and Pender does not put Pender products in effect on a New Hanover page.

### Forecast points and gauges (NWPS / AHPS)

Metadata from `https://api.water.noaa.gov/nwps/v1/gauges/{LID}` and the public pages `https://water.noaa.gov/gauges/{LID}`:

| LID | Official name | County | WFO | USGS | Upstream / downstream | Public page |
|---|---|---|---|---|---|---|
| `CHIN7` | N.E. Cape Fear River near Chinquapin | Duplin | MHX | 02108000 | (none) / `BGWN7` | `https://water.noaa.gov/gauges/CHIN7` |
| `BGWN7` | N.E. Cape Fear River near Burgaw | Pender | ILM | 02108566 | `CHIN7` / `WLON7` | `https://water.noaa.gov/gauges/BGWN7` |
| `WLON7` | Cape Fear River at Wilmington (IN MLLW) | New Hanover | ILM | (tidal MLLW site) | `CPFN7` / `STHN7` | `https://water.noaa.gov/gauges/WLON7` |
| `CPFN7` | Cape Fear River at Lock 1 | Bladen | ILM | 02105769 | `CFEN7` / `WLON7` | `https://water.noaa.gov/gauges/CPFN7` |
| `STHN7` | Cape Fear River at Southport | Brunswick | ILM | | `WLON7` / (none) | `https://water.noaa.gov/gauges/STHN7` |
| `TOMN7` | Black River near Tomahawk | Sampson | RAH | 02106500 | (none listed) | `https://water.noaa.gov/gauges/TOMN7` |

NWPS lists `BGWN7` downstream as `WLON7`. That is a reach-network fact, not a reason to treat a Pender flood product
as in effect at Wilmington, or a Wilmington tide reading as a Burgaw flood reading. `TOMN7` is Sampson County,
office RAH, forecast zone `NCZ089` Sampson (`https://api.weather.gov/zones/forecast/NCZ089`). It is not in the
Wilmington, Topsail or Cape Fear River (Lillington to Lock 1) scopes, and it was not added.

The Cape Fear River preview region stays Harnett, Cumberland and Bladen (Lillington to Lock 1). That matches the
main-stem points `LLLN7`–`CPFN7`. It does not include Wilmington, Pender, the Northeast Cape Fear, or the Black River.

### Point lookups (`https://api.weather.gov/points/{lat},{lon}`)

| Location | Coordinates | County zone | Forecast zone | CWA |
|---|---|---|---|---|
| Castle Hayne ramp | 34.3635, −77.8966 | `NCC129` | `NCZ107` Inland New Hanover | ILM |
| Dram Tree Park | 34.2275, −77.9503 | `NCC129` | `NCZ107` Inland New Hanover | ILM |
| Cape Fear at Wilmington (`WLON7`) | 34.2267, −77.9533 | `NCC129` | `NCZ107` Inland New Hanover | ILM |
| Wrightsville Beach ramp | 34.2184, −77.8112 | `NCC129` | `NCZ108` Coastal New Hanover | ILM |
| Carolina Beach / Kure anchor | 34.0317, −77.8933 | `NCC129` | `NCZ108` Coastal New Hanover | ILM |
| Burgaw gauge (`BGWN7`) | 34.5983, −77.8753 | `NCC141` | `NCZ105` Inland Pender | ILM |
| Holly Shelter ramp | 34.5486, −77.8163 | `NCC141` | `NCZ105` Inland Pender | ILM |
| Sawpit Landing | 34.5865, −77.8218 | `NCC141` | `NCZ105` Inland Pender | ILM |
| Shelter Creek | 34.6124, −77.8032 | `NCC141` | `NCZ105` Inland Pender | ILM |
| Hampstead ramp | 34.4063, −77.6060 | `NCC141` | `NCZ106` Coastal Pender | ILM |
| Surf City ramp | 34.4287, −77.5500 | `NCC141` | `NCZ106` Coastal Pender | ILM |
| Black River near Tomahawk (`TOMN7`) | 34.7547, −78.2892 | `NCC163` | `NCZ089` Sampson | RAH |

A BYL card uses the ramp’s listed county only. Those listing counties match the point lookups above.

## Geographic coverage notes (Ed t692u and t695u, 3 Dec 2026)

These notes document decisions Ed accepted on 3 Dec 2026 (t692u, t695u). Wilmington's New Hanover-only regional scope is unchanged. Step 3 (upstream notice) remains on hold.

The earlier "Related finding, not changed" note (t687u) had flagged Rices Creek's Brunswick County assignment for a later named decision. That decision is now recorded below.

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

## Steps 1 and 2 — owner acceptance checklist

Private preview only. Step 3 remains on hold. Public activation needs a separate authorization.

1. **Clear wording (Step 1).** On Wilmington Helm and the Castle Hayne card, a Clear names the areas actually
   checked (marine and coastal zones; New Hanover County land and river-flood products) and states that river flood
   products for gauges in other counties, including upstream, are not part of this check. It does not read as an
   all-clear for Pender or for the Northeast Cape Fear at Burgaw.
2. **Wilmington and Carolina/Kure geography (Step 2).** Those pages query `AMZ250`, `NCZ108`, `NCZ107` and
   `NCC129` only. They do not query Pender `NCC141` or Inland Pender `NCZ105`. A fixture or live Pender-only product
   leaves these pages Clear (or Unavailable if a required New Hanover or marine feed failed), never Active for that
   product.
3. **Topsail geography (Step 2).** The Topsail page queries `NCZ199`, `NCZ106`, `AMZ158`, `AMZ250`, plus `NCZ105`,
   `NCZ198`, `NCC141` and `NCC133`. A Pender (`NCC141`) river product appears here, labelled **River**, with the
   official WHERE line (for example “Northeast Cape Fear River near Burgaw”), office, issued and expires times, and
   its own “NWS alert text” link.
4. **Ramp cards.** Castle Hayne asks for New Hanover `NCC129` only and does not show a Pender-only product as in
   effect. Holly Shelter (and Sawpit Landing / Shelter Creek, when opened) ask for Pender `NCC141` and do show that
   product, labelled River, with the WHERE line. No card implies coverage of a county it did not query.
5. **Four states stay distinct.** **Active** shows the official product. **Incomplete** still shows a known active
   product and names the feed that could not be read (“Coverage incomplete: … Other products may be in effect; check
   weather.gov.”). **Unavailable** is used when a required feed failed and nothing active is known; it never reads as
   Clear. **Clear** is used only when every required check succeeded and returned nothing.
6. **Safeguards preserved.** Marine / land / river labels remain distinct. Active warnings are never suppressed
   because another feed is down. Official source links remain. Incomplete coverage is named. No public route
   changes. No advertising, domain, DNS, or environment changes. Step 3 is not started.
