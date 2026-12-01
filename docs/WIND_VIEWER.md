# /wind — dedicated wind viewer (private)

Phase 1 of the Wind & Radar Signature Experience (Ed, t349u, 19 Nov 2026). Branch `feature/wind-viewer-1119` from production `d000cfe`.

## What it is

A full-viewport "helm" page that animates the **NOAA NCEP GFS 0.25° 10 m wind model forecast** over coastal North Carolina. It is a **model forecast**, never a station or buoy reading, and the page says so in the top badge, the tap readout and the About note. Run time, valid time and forecast hour are shown in Eastern Time with an `ET` label; a separate `Now` clock shows the current ET time.

## Access

Public GFS viewer. The page is reachable without a preview cookie, is indexable and listed in the sitemap, and is linked from the showcase Open control when `HOME_SHOWCASE=1`. `?model=hrrr` and `/lab/wind` stay preview-gated. The shared particle engine is served at `/wind/engine.js` (not `/lab/wind.js`).

| Route | File |
|---|---|
| `/wind` | `wind.html` |
| `/wind.css` | `wind.css` (slim, ~9 KB; no homepage `styles.css`, no web fonts) |
| `/wind/viewer.js` | `wind-viewer.js` (UI: controls, readout, clock, forecast-hour step, tinted canvas basemap) |
| `/wind/engine.js` | `wind-lab.js` (shared particle engine + `WindMath`). `/lab/wind.js` stays private and is only used by `/lab/wind`. |
| `/api/wind-grid[?ahead=0/3/6/9/12]` | `windgrid.py` (GFS via NOMADS filter, cached 30 min per step) |

## Reused, not rebuilt

- `windgrid.py`: same NOMADS GRIB2 decoder. Added `ahead` (forecast-hour step, one extra NOMADS file per step, cached), plus `sample()`, `speed_kt()`, `from_deg()`, `compass()` for tests and spot checks.
- `wind-lab.js`: the same particle engine, refactored into `CBWind.layer(map, opts)` and `CBWindMath` (pure math, loadable in Node). The lab page bootstraps from the same file.
- Leaflet 1.x from `/vendor/leaflet`.

## Performance design

- The basemap is our own Census coastline (below), drawn into `<canvas>` tiles (an `L.GridLayer`), one tile per animation frame, so no tile can be the Largest Contentful Paint element and no frame commits several fresh tiles at once. The chrome, strip, legend and attribution are static HTML and paint first.
- Fixed grid rows (`top / strip / stage / controls`) and fixed-width clock: CLS 0.
- All scripts `defer`; Leaflet and the grid are preloaded; startup yields between map, tiles and particles.
- Phones (touch, short side < 600 px) draw at **30 fps**, DPR capped at 1.5, ≤ 1,100 particles. iPad and desktop draw every frame (**60 fps**), DPR ≤ 2, ≤ 2,200 particles. The engine backs off particles if frames run long, and stops when the tab is hidden, the map is off-screen or moving.
- `prefers-reduced-motion`: particles off by default; static colored arrows instead. The Flow/Pause button overrides and is remembered (`coastalBrief.windMotion`, shared with the lab).
- `?fps=30|60` and `?perf=1` (HUD) are test aids.

## Coastline basemap (replaces Esri on /wind, Nov 19 2026)

- **Source:** U.S. Census Bureau, *2025 Cartographic Boundary File (SHP), State and Equivalent Entities for United States, 1:500,000* — `cb_2025_us_state_500k`, https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_state_500k.zip (metadata dated 2026-05; zip sha256 `9cbfe171dad1555e11770c981d8f4db9e687a65c86f5bdae684eeb487e2e9b80`). Public domain; the use constraint asks that the Census Bureau be acknowledged as the source and that the data not be shown at scales larger than 1:500,000.
- **On-page attribution:** "Coastline: U.S. Census Bureau, 2025 cartographic boundary file, 1:500,000 (not endorsed by the Census Bureau)".
- **Build:** `python scripts/build_wind_coast.py cb_2025_us_state_500k.shp` (needs shapely + pyshp, offline only) unions the states, clips to 29–41°N, 85–68°W, simplifies, and writes delta-encoded 1e-4° rings with a bbox per polygon:
  - `wind-coast/lo.json` (tolerance 0.004°, zoom < 8; ~28 KB, ~12 KB gzipped)
  - `wind-coast/hi.json` (tolerance 0.0005°, zoom ≥ 8; ~78 KB, ~30 KB gzipped)
- **Served** only through the gated routes `/wind/coast.js`, `/wind/coast-lo.json`, `/wind/coast-hi.json` (404 without access; `private, max-age=86400`). The raw `/wind-coast/` folder is denied.
- **Look:** the map background is the water colour; tiles fill land and stroke the shoreline from CSS vars `--map-bg`, `--coast-land`, `--coast-line` (day `#EAF1F4` / `#F6F1E7`; night `#0C2740` / `#1B4263`). Every legend colour is ≥ 3:1 against both (day worst 3.11 water / 3.15 land; night 4.72 / 3.24).
- **maxZoom is 9.5** (≈1:630,000 at 35°N) to respect the Census 1:500,000 display limit.
- **Not drawn:** inland lakes and rivers, creeks, marsh, small inlets narrower than the 1:500k generalisation, place labels. Land outside the clip box is absent (never visible; it is wider than the pan limits).
- `/lab/wind` and `/dashboard` still use Esri tiles — separate decision (Esri's keyless endpoints are not licensed for commercial use).

## Day / night theme (Nov 19 2026, Ed t354u)

- **Same preference as the rest of the site:** `localStorage["coastalBrief.theme"]` = `"light"` or `"dark"`, written by the Morning Brief and dashboard toggles. Nothing stored = follow the phone's appearance (`prefers-color-scheme`). `?theme=light|dark` overrides for one load (testing).
- **Before first paint:** the inline script in `wind.html`'s `<head>` sets `data-theme` before any CSS loads; the toggle icon is CSS-driven, so there is no flash of the wrong theme or icon.
- **Live, no reload:** the sun/moon button (top bar, 44 px, `aria-label="Night mode"` + `aria-pressed`) writes the same key. `/wind` also follows a change made in another tab (`storage` event), the phone switching appearance when nothing is stored, and Safari's back/forward cache (`pageshow`). A switch repaints the coastline tiles in place (`CBCoast.layer().restyle`) and swaps the particle palette (`CBWind.layer().setDark`); view, data, forecast hour and animation are untouched.
- **Known gap (not /wind):** the public homepage (`/`, hybrid) has no toggle and does not read the stored key; it follows only the phone's appearance. The Morning Brief and dashboard read the key on load but don't listen for changes made in other open tabs.

## HRRR prototype (private, Nov 19 2026, Ed t358u)

- `?model=hrrr` on `/wind` and `/api/wind-grid` only, behind the same preview gate (404 otherwise). GFS stays the default; the default payload is unchanged (no new fields).
- `hrrrgrid.py` (stdlib): NOMADS `filter_hrrr_2d.pl` 10 m UGRD/VGRD for 32-38N 80.5-72.5W (~175 KB), GRIB2 template 3.30 Lambert decode with a chunked unpack, bilinear regrid to 0.025° over the GFS box (281 x 201), rotation from grid-relative to true north (alpha = sin(38.5°) x (lon + 97.5°)), values to 0.1 m/s.
- Run choice: valid hour nearest now + step (0/3/6/9/12 h), newest run at least 50 min old, up to 3 runs back; f18 limit (f48 for 00/06/12/18Z). Cache: 10 min per step, decoded file per (run, fh); failures 5 min.
- Fallback: stale (>3 h), missing or failing sanity checks (|u|,|v| < 80 m/s, ≤0.1% missing) serves the GFS frame labelled `fallback: "HRRR unavailable"`; the page shows "GFS run" and "NOAA NCEP GFS 0.25° (HRRR unavailable)". One model per frame, never blended.
- Labels: text only in existing cells ("HRRR run"/"GFS run", attribution, tap readout); badge and layout unchanged.
- Not done: AWS byte-range fallback (full CONUS decode is ~4.5 MB/1.5 s on the box, too heavy for the 0.1 CPU plan).

## Known GFS limitations (harbors and sounds)

- **Grid ≈ 25 km** (0.25°). One cell can span an inlet, a barrier island and open ocean. Values between nodes are bilinearly interpolated, so coastline and sound detail is coarser than the smooth flow suggests.
- **Near-harbor readings run light.** In the 13 Nov checks, open water (Diamond Shoals buoy **41025**, Cape Lookout **CLKN7**) was close, while the Beaufort harbor station (**BFTN7**) read stronger than the 25 km cell. Expect the same in Pamlico/Albemarle/Core/Bogue sounds and around inlets.
- **Valid hour vs observation time.** The viewer shows the forecast hour nearest to now (GFS hourly files), so a comparison with a station reading can be up to 30 minutes apart, plus model-run latency (newest run is usually 4–6 hours old).
- **Future upgrade: HRRR 3 km** (free NOAA, hourly runs). Needs Lambert-conformal unprojection in `windgrid.py`. Recommended after Ed signs off on the GFS viewer.

The page carries a short version of this in its About (i) note.

## Tests

`tests/test_wind_viewer.py`: real GFS fixture decode, bounds and units, `ahead` URL selection and caching, knots and meteorological direction, bilinear interpolation against raw nodes, browser engine vs Python (Node), ET labels across EST/EDT, copy (MODEL FORECAST present; "observed"/"live" absent), controls and 44 px+ sizes, location prompt only after a tap, fps/reduced-motion/pausing hooks, route gating (public 404, cookie, flag), payload budget (no `styles.css`, no fonts, own assets < 50 KB). `tests/test_wind_theme.py`: shared key with app.js/brief.py, pre-paint script in `<head>` before CSS, live-sync hooks, toggle markup/aria/44 px/placement, in-place repaint, Esri-free. `tests/test_wind_coastline.py`: coastline data integrity (source, bounds, closed rings, bbox, no self-crossing on the Outer Banks, size budget), land/water at 17 known points in both LODs (Python and the browser module in Node), projection parity with Leaflet EPSG:3857, legend ≥ 3:1 on land and water in both themes, no Esri/third-party tiles on /wind, one-tile-per-frame drawing, maxZoom 9.5, gated coast routes.

## Asset budget and pin amendments (Ed t643u §5, 1 Dec 2026)

The official ceilings are unchanged: **80 KiB** own-asset (`wind.html` + `wind.css` + `wind-viewer.js` + `wind-lab.js` + `wind-coast.js`) and **18 KiB** CSS. Before this optimization the five-file total was 81,831 / 81,920 bytes (89 bytes of headroom) and `wind.css` was 18,376 / 18,432 (56 bytes).

The authorized change is a lossless comment and trailing/blank-whitespace strip of three named files. No identifiers, strings, tokens, or behavior were changed. `wind.html` and `wind-viewer.js` were left alone (`wind-viewer.js` already carries the approved D1 quality hunks). `preview/wind/wind.css` remains a byte-for-byte copy of `wind.css`. `preview/wind/engine.js` is a separate Phase A preview engine and was not modified.

| File | Previous pin | Previous SHA-256 | New SHA-256 | Before | After | Saved |
|---|---|---|---|---:|---:|---:|
| `wind-lab.js` | `8f17de6` (Ed t497u; same bytes at `b9dec48` and later frozen baselines) | `aca358bd4ee33fdef19da2fd6aa907f690c2b080803b11d6cb86dac99c371558` | `9b3d67481a278fc4088121d38f6383edc1caa2e7d8ca346b776e80dd7452a5f0` | 15,007 | 13,277 | 1,730 |
| `wind-coast.js` | `b9dec48` (same bytes at `8f17de6` and later frozen baselines) | `730ec70a00667dc987a4317a3be13046493223a7493003139f06ef026bed66d6` | `680d05d4719627f7b4effa09fed947df1e74db624af01166624a113d9634e067` | 7,708 | 6,168 | 1,540 |
| `wind.css` | `b9dec48` (same bytes at `21824b4` and `d0b0953`) | `e00ebe8c84521c950e4d0b29a04a5b18f70fc4f03c5c987f862b59757a6f5462` | `908b1f19d03ac1edfdcfed65c3ba95d2b1e66e1bae09b786e7ff106a016ce605` | 18,376 | 18,221 | 155 |

Own-asset total after the strip: **78,406 / 81,920** (headroom **3,514** bytes, up from 89). CSS: **18,221 / 18,432** (headroom **211** bytes, up from 56).

Equivalent replacement protection lives in `tests/_t643u_asset_pins.py`: each current file must be exactly the recorded lossless strip of the previously pinned bytes, and must match the new SHA-256. `tests/test_wind_phase_b4.AssetOptimizationPins` enforces that, plus the unchanged caps. Existing frozen-file guards (`test_signature_helm_preview`, `test_radar_preview_1127`, `test_alert_display_1126`, `test_whats_biting_preview`, and the B1/B3/B4 engine SHA checks) now route these three files through that helper instead of raw byte equality to the old pin.

Visual before/after screenshots of `/wind` (phone 390×844 and desktop 1440×900, light and dark, same GFS fixture, motion paused) are at `/workspace/ramps-1129/maint-d1-assets/` and were pixel-identical (0 changed pixels) in all eight captures, including the static wind-direction arrows (arrows point where the air goes; labels keep the meteorological FROM direction).
