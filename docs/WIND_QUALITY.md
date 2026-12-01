# Wind observation quality flag (Ed t629u D3, authorized t630u)

A separate `quality` record sits beside every displayed observed wind reading. Three things stay separate:
- **Freshness:** the reading's `status` (ok, stale or unavailable). This is unchanged.
- **Source type:** `sourceRole` / `sourceType` (primary, coastal backup). This is unchanged.
- **Reliability:** `quality.status`, which is one of:
  - `ok`
  - `questionable`, labelled "Questionable · uncorroborated"
  - `unchecked`, which carries only a neutral note

The original value, station, time and units are never changed or replaced. No forecast or backup value is substituted.

## Rule (wind_quality.wind_quality)
The code lives in the new `wind_quality.py`, so the protected `conditions.py` is unchanged. It is attached on copies:
- `/api/conditions`, in server.py;
- the brief, through `build_salt`.

The cached payload and the readings are never mutated.

- Only a near-zero report is examined: sustained ≤ 2 kt, and gust ≤ 2 kt or not reported.
- A station counts as comparable only if all of these hold:
  - it is within 40 km and was observed within 60 minutes of the report;
  - it is fresh in the Wind Viewer station bundle;
  - its exposure class is the same as the reporting station's or more sheltered. The classes are offshore buoy, exposed coastal, and airfield/harbour (`wind_quality.WIND_EXPOSURE`). An exposed buoy blowing 20 kt says little about a sheltered harbour.
- If any comparable station reports ≤ 5 kt, the calm is corroborated and no flag is shown.
- A reading is **Questionable** only with two independent signs:
  - two comparable stations at ≥ 15 kt sustained; or
  - one such station plus this station's own ≥ 15 kt report in the previous 90 minutes, from an in-memory history only.
- A single stronger neighbour is never enough alone, and neither is a recent drop in speed. That is why a front passing through, where a neighbour is also light, is not flagged.
- If no comparable station is available, the status is `unchecked` and only a neutral note is shown.
- The NWS forecast range is quoted in the note as context only and never decides anything.

## Wording
The note reads: "Questionable, uncorroborated reading: <station> reports <n> kt at <time>, but <evidence>. Shown exactly as reported; nothing has been substituted." It never says broken or faulty.

## Surfaces (Ed t633u D1 / t634u: all seven)
Each surface shows a compact text chip, "Questionable reading", built from existing chip styles. The text carries the meaning, never colour alone, and there is no banner. Freshness chips (Stale / Not reporting), source-type chips (Observed, Related station, PARTIAL · coastal backup) and the reading itself (value, time, station, units) are unchanged and stay separate.

| Surface | Where |
|---|---|
| Public homepage wind tile, first paint **and** async refresh | `sprint_home.salt_model` → `tile_html` chip (`c-wq`, with the full note as its title). The async `/api/home-section` path returns the same `conditions_html(model)`. |
| Legacy public homepage (`signature_helm.page`) | `signature_helm.kind_badge`: `QUESTIONABLE READING` chip beside OBSERVED / STALE |
| Signature Helm homepage instrument (preview) | `helm_phase1._build_panel` → `wi_quality_chip` next to the classification tag. The pinned Concept B block is unchanged. |
| Homepage first-paint glance strip / its async refresh | `homepage_boot.render_glance_html` / `dashboard.js renderGlance`: wind sub-line starts "questionable reading · " |
| Regional dashboards | `dashboard.js qualityChip(r)` beside `statusChip(r)` (freshness) and `kindTag` (source type), plus the note in the source details |
| Wind Viewer station panel | `wind-viewer.js obsBody`: one extra line "Questionable reading · shown as reported". This adds 150 bytes; at D1, own assets were 81,831 of the 81,920-byte budget, so **no budget change**. The animation engine (`wind-lab.js`) was untouched at D1. Ed t643u §5 later restored headroom with a lossless comment/whitespace shrink of `wind-lab.js`, `wind-coast.js` and `wind.css` (see `docs/WIND_VIEWER.md`); the D1 `wind-viewer.js` hunk and both caps stayed unchanged. |
| Before You Launch | public card tag (`byl_page.card_html`) and preview instrument chip (`helm_phase1.wi_byl_wind_fragment`) |
| New Morning Briefs | the note in the wind line (`brief.build_salt`). Issued briefs are stored and never recomputed. |

The corroborator lookup (`wind_stations.assemble`, 2 s budget) runs only for a near-zero report (≤2 kt), so ordinary first paints do no extra work.

## Guard amendments (Ed t633u D1, narrowly)
`tests/_t633u_pins.py` lists the exact approved hunks for `sprint_home.py`, `homepage_boot.py`, `dashboard.js` and `wind-viewer.js`. Five guards keep their previous pins, but now check "previous pinned bytes + exactly these hunks":
- `test_signature_helm_preview.Frozen`
- `test_whats_biting_preview.ProtectedSurfacesUnchanged`
- `test_alert_display_1126.test_protected_public_files_unchanged`
- `test_radar_preview_1127`
- `test_wind_phase_a_preview`

Any other edit to those files still fails. `test_nav_v2` lists the D1 files by name. The asset budgets are unchanged.

## Morning Brief: designation visible without expanding (Ed t636u)
- A new brief's wind line already carries the "Questionable, uncorroborated reading: ..." note in Full readings, which phones (≤600 px) collapse.
- The At a glance wind tile and the generated share/meta description now show the existing designation as text: `Questionable reading · from SW`. The description reads `Wind 0 kt (observed), Questionable reading · from SW.`. Wind is the first glance item, so the 300-character cut never removes it.
- Display only (`brief._glance`): the designation is parsed from the wind line itself. Speed, direction, gusts, observation time, station, source and units are unchanged, with no station substitution and no wind-selection change.
- No designation when the line has no questionable note: genuine calm, normal wind, unchecked calm ("Calm report not cross-checked"), missing quality metadata, stale observations, forecast wind and recovery. Stored briefs render as stored, and nothing is rewritten.
- Tests: `tests/test_wind_quality.py::FinishedBriefRendered` asserts the rendered page, not the wiring. No guard amendments and no asset changes.

## Bogue Field (KNJM) on the two exception ramps (Track C, Dec 1 2026)

The Cedar Point and Emerald Isle Before You Launch pages use `byl_data.select_preview_wind` (KNJM primary, Beaufort 8656483 as Regional Wind Reference when KNJM is not fresh). Until this change that path did not attach a quality record, so a contradicted calm at KNJM could not show "Questionable reading" there. Other public BYL ramps already attached quality through `wind_obs()`.

The same `wind_quality()` rule now runs on both legs of that path. Values, station, time, source and units are unchanged. Unavailable cards still carry no designation. Missing corroboration is `unchecked` (the "not cross-checked" note), never verified and never questionable.

Comparable stations are taken from the production catalog (`data/wind-stations.json`). KNJM is an airfield at 34.69403, -77.02945. Only stations within 40 km with airfield or harbor exposure can corroborate it (coastal and offshore stations are more exposed and are not used). Catalog stations that meet that rule:

| Station | Exposure | Distance from KNJM | Source |
|---|---|---|---|
| KNKT Cherry Point MCAS | airfield | 26.7 km | NWS ASOS |
| 8656483 Beaufort, Duke Marine Lab | harbor | 32.9 km | NOAA CO-OPS |
| KMRH Michael J. Smith Field, Beaufort | airfield | 34.3 km | NWS ASOS |
| KNCA New River MCAS, Jacksonville | airfield | 37.6 km | NWS ASOS |

KEWN (New Bern, 42.2 km) and CLKN7 (Cape Lookout, 46.8 km, coastal) are outside the radius or exposure rule and are not used. When the card is the Regional Wind Reference, quality is judged on 8656483, not by substituting KNJM.

Tests: `tests/test_wind_quality.py::KNJMExceptionRampQuality`. Fixtures use the catalog coordinates above. No quality metadata is manufactured.
