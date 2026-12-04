# Nautical compass rose concepts (Ed t667u item 4, 2 Dec 2026)

**Concept and private preview only.** Nothing here is public, pushed or deployed.

Two variations of the Signature Wind Instrument dial, inspired by traditional nautical compass roses,
specified by Summer (design specialist):

- **A, Classic Rose**: a 16-point rose star under the needle (cardinal points to r64, intercardinal to r52,
  by-points to r40, each point split into a lit and a shaded facet, plus a thin brass circle at r30).
- **B, Mariner's Card** (Summer's preference, quieter): an 8-point hairline brass star (r60 / r44), no fills, and
  degree numerals every 30 degrees at r66 (030, 060, 120 ...). The numerals hide when the dial renders under
  200 px wide (phones); they show on desktop only. The needle is 20 wide instead of 18.

Both replace the arrowhead, shaft, tail and brass FROM rim marker with one elongated double-pointed lozenge
(140 tip to tip, each tip at r70), split lengthwise into two facets per half, with a brass hub (r8) and navy
pin (r2.5). The **red tip marks where the wind comes FROM** (`from_deg`). The **ivory/white tip is where it is
blowing TO**, at `arrow_deg = (from_deg + 180) % 360`, so the sitewide "graphics point downwind" rule is kept.
FROM wording stays meteorological. The legend under the dial reads "From (red tip)" and "Blowing to (white tip)"
(two 44 px rows, 14 px, ink text) and the dial has a `<title>` and aria-label such as "Wind from NNE 20 degrees,
blowing toward SSW. Red needle tip marks where wind comes from."

## How to see it (cookie-gated)

```
/preview/helm-phase1?region=crystal-coast&compass=a
/preview/helm-phase1?region=crystal-coast&compass=b
```

Without `compass=` the preview is unchanged. Any other value is ignored. The routes 404 without the preview cookie.

## Isolation

`compass_rose.py` is imported lazily by `server.py`, only inside the `/preview/helm-phase1` home handler and only
when the query contains `compass`. `helm_phase1.py` (which renders the instrument for the public Helm homepage
and public BYL pages too) is **not edited and does not import the module**. The preview HTML is post-processed:
the existing `wi-dial` SVGs are rebuilt from their own markup (same bezel, face, ticks and letters; the bearing is
read from `data-from-deg`), the legend is swapped, and one `<style id="cr-compass">` block is added. Public
output is therefore byte-identical.

## What is preserved

Wind speed, gust, bearing, phrase, source line, station, timestamp and the status tag are the existing
instrument's own output, untouched. The face stays stationary; only the needle rotates.

| State | Behavior |
| --- | --- |
| Observed / related | Solid two-colour needle. The "Related station" tag is unchanged. |
| Forecast | Same two-colour needle at 25% fill with a 2 px outline, dash 28/9 (visibly not observed). |
| Stale | Needle at 50% opacity, dashed stale bezel. |
| Calm | No needle. Ring (`--obs`, 3 px) with CALM, rose faint, reading says "Calm", never "0 kt" with a direction. |
| Variable | No needle. Dashed ink ring with VRB, speed still shown, "Variable". |
| Unavailable | No needle, no rose, face `--bg2`, ticks and letters at 45%, dashed hair bezel, never a zero. |

Harbor inset (52 px): needle only, no rose, N only, 1 px outline. Dial is at most 240 px inside a 300 px box on
desktop; the hero box on a 390 px phone is unchanged (about 177 px).

Colours (Summer's spec). Light: red `#9E2A2B` / `#7A1F21`, white `#FFFFFF` / `#E9E4D8`, 1.5 px `--ink` outline.
Dark: red `#E0574C` / `#B8443B`, ivory `#F6F1E7` / `#D9D2C2`, 1.5 px brass `#C4A36A` outline. Brass stays on the
bezel and hub. Rose A facets are opaque equivalents of ink at 14% / 28% (light) and ivory at 10% / 20% (dark),
so overlapping points do not darken each other.

## Small deviations from the spec (for Summer and Ed to confirm)

1. **Calm and variable rings** use the existing r26 and r30 (not r22) and no hub is drawn inside them: the 22 px
   word CALM or VRB is about 44 px wide and cannot sit inside an r22 ring over an r8 hub.
2. **Needle and the existing arrow-tip test.** `tests/test_wind_instrument.py` / `test_helm_phase1.py` still pin
   the old `WI_ARROW` and are untouched. Per Ed's rule they were not edited; new tests for the preview needle are in
   `tests/test_compass_rose_1202.py` (tips r70 to r71.2, red tip == from_deg, white tip == (from + 180) % 360).
3. B's degree numerals can sit under the needle tip when the wind comes from near 30, 60 ... degrees.

## Guard

The Nov 29 guard `test_only_preview_files_changed_from_production` lists changed files one by one. This branch adds
`compass_rose.py`, `tests/test_compass_rose_1202.py` and `docs/COMPASS_ROSE_1202.md`, which are not on that list,
so the suite shows exactly that one expected failure until Ed names them. `server.py` is already allowlisted.
Nothing in the guard was loosened.

## Rollback

Delete the branch. Nothing was pushed. To switch the concept off in a pushed preview, revert the one
`compass` hook in `server.py`; without the query parameter nothing renders differently.

Scope note: the Before You Launch preview fills its wind card in the browser, so the server hook does not reach it;
this concept covers the homepage instrument (hero and harbor inset) only.


## B finishing touches (Ed t671u, 2 Dec 2026)

Ed prefers Concept B, Mariner's Card, pending his iPhone review, and approved the
allowlist for `compass_rose.py`, `tests/test_compass_rose_1202.py` and this file.
Summer's finishing touches are applied on the same branch. A is unchanged except
for two shared preview-only details that naturally apply to both: the new `--wi-red`
/ `--wi-red-shade` tokens, and the cardinal letters at r81.5 in 22 px / weight 700 / `--ink`
(N stays ink, never red or brass). Intercardinals stay 13 px / weight 600 / `--ink2`.
Those letter and colour rules live only in the injected `cr-compass` style; `chrome.css`
is not edited. The public `WindInstrumentLetterClearance` test still inspects the
unmodified `helm_phase1` dial and continues to pass. A new preview-only clearance
test covers the rewritten letters and the new needle.

B refinements:

1. Red tokens: light `#A3202B` / `#7E1820`; dark `#E5524A` / `#BC3E37`.
2. Rose: stroke 1.5 in `--brass-ink` (`#7A5C24` light, `#E0C48A` dark). Cardinals at r64
   with base half-width 8, and lit / shaded facets (brass 16% / `#7A5C24` 30% light,
   `#E0C48A` 16% dark (t671u Summer deltas: was 22%), via `color-mix` over the dial face). Intercardinals at r44,
   half-width 6, outline only. 1 px brass circle at r30. The farthest point, including
   half the stroke, is r64.75 and does not cross r70.
3. Legend: one centred 20 px line, swatch then “From” then swatch then “Blowing to” (no middot or other separator glyph),
   with 10×4 lozenge swatches (red, and white with a 1 px ink outline), 13 px Source Sans 3 / 600 / `--ink2`,
   6 px from swatch to text, 14 px between the two items, 6 px below the dial. The
   aria-label and `<title>` still say that the red tip marks where the wind comes from.
4. Light white half: lit `#FFFFFF`, shaded `#DCD5C6`, 2 px `#0B2A3D` outline, and a
   0.75 ink spine along the white half (hidden in dark). Dark needle colours and the
   1.5 brass outline are unchanged.
5. Degree numerals move to r76 (9 px Barlow Condensed / 600 / `--ink2`), still desktop
   only (hidden when the dial is under 200 px). They are rotated to sit tangent to the
   ring so their inner edge stays at r72.85, clear of the needle at r70–71. They do not
   touch the tick ring (outer edge about r79.5, ticks still start at r83), so the tick
   inner edge was not pushed to r84. A new test requires every numeral's inner edge to
   be at r ≥ 72 and forbids overlap with any letter.

Calm and variable still use the existing r26 / r30 rings, with no hub inside, because
the word CALM does not fit in Summer's smaller ring over the hub. Wind calculations,
states (including related and the “Questionable reading” chip) and source lines are
unchanged.

Ed has approved these three files for the Nov 29 allowlist. The guard on this branch
still fails until integration adds them, which is expected; nothing else in the suite
should fail.

## Summer deltas (still Ed t671u)

Three small follow-ups on B only:

1. The legend has no separator character between “From” and “Blowing to”. Spacing alone (14 px) separates the two items.
2. Dark theme only: rose outline stroke is 1.25 px at 0.8 opacity, and the shaded cardinal facet is `#E0C48A` at 16% (was 22%). Light is unchanged.
3. Degree numerals at r76 were re-checked on a 2× crop of the 1280 px dial with the needle at 30°.

## Wave 1 — Helm Before You Launch (Ed t676u)

B is frozen and officially accepted. Wave 1 extends that same preview treatment to the
Helm Before You Launch wind card, still cookie-gated and still only when the URL asks
for it (`?compass=b`, or `?compass=a` for the unchosen concept).

On `/preview/helm-phase1/before-you-launch/…`:

* The HTML shell, which has no dial until `byl.js` loads the JSON, gets the `cr-compass`
  stylesheet (and the preview flag) from `compass_rose.apply()`, even when no `wi-dial`
  is present yet.
* The `wind_obs` fragment is rewritten in Python inside `upgrade_byl_json()` before
  `json.dumps`, so escaped JSON quotes are never regex-matched. `server.py` passes a
  `rewrite_wind` callback only when the preview cookie and a valid `compass` query are
  present. The BYL page script fetches `pathname.json` without that query, and private pages
  send `Referrer-Policy: no-referrer`, so the JSON route honors `?compass=` on the
  same-page `Referer` if present and a path-scoped `cb_compass` cookie set on the HTML
  shell. `helm_phase1.py` does not import this module.
* Without `?compass=a|b` the preview BYL page is unchanged. Public `/` and
  `/before-you-launch` ignore the query and stay byte-identical (homepage photo URLs
  that rotate between two renders are not part of the compass markup).
* Needle geometry, states (observed / related / forecast / stale / calm / variable /
  unavailable, plus the questionable-reading chip), sources and timestamps are the
  same rules already pinned for the homepage dial. Wind calculations are untouched.

No new files were added. The allowlisted files touched are `compass_rose.py`,
`helm_phase1.py`, `server.py`, this document and `tests/test_compass_rose_1202.py`.

## BYL integration follow-up (Ed t677u)

This branch was rebased onto production `322e5b6` (the public all-clear wording
release). The wording change is untouched: Wave 1 still only edits
`compass_rose.py`, `helm_phase1.py`, `server.py`, this document and
`tests/test_compass_rose_1202.py`.

Related-station labeling is now pinned next to the frozen B dial. After rewrite,
a typical BYL related-station card (for example Cedar Point using Bogue Field)
still shows the **Related station** tag, the station name, the distance, and
“Measured at the station, not at the ramp,” in the same `wind_obs` card as the
dial (visible text, not only SVG aria). When local wind is unavailable and a
distant station is used instead, the rewrite keeps the **Regional Wind
Reference** title, the distance, and “This reading was not measured at the
ramp,” and does not fall back to a “Wind now” title. Wind calculations are
unchanged.

The Helm preview BYL trip bar is `position: sticky; bottom: 0` (not fixed).
`main` already has `padding-bottom: calc(var(--barh, 76px) + env(safe-area-inset-bottom, 0px) + 16px)`,
and `byl.js` sets `--barh` from the bar’s height. Phase 3 chrome does not zero
that padding. A 390×844 iPhone-viewport check on Cedar Point (2 Dec 2026)
measured the bar at 61 px and `--barh: 61px`. At rest the hourly strip sat
below the fold, not under the bar; after scrolling, the strip sat fully above
the bar with about 8 px of gap. No preview CSS change was required. (Playwright
WebKit could not launch on this box because of missing host libraries; the
measurement used Chromium at the same 390×844 viewport.)

Wave 2 (regional `/dashboard` full B dial and the compact Wind Viewer inset,
via the already-authorized `preview/compass-rose/compass-b.js`, preview-cookie
only) was not started. It is a medium piece of work: a faithful JS port of the
frozen B geometry, cookie-gated hooks that leave public `/dashboard` and
`/wind` byte-identical to `322e5b6`, named allowlist additions, and isolation
plus geometry-parity tests. Estimate a half-day to a day; it can follow once
usage and approval allow.

## Pointer revision, two arrow variations (Ed t685u, 3 Dec 2026)

Private preview only. Yesterday’s accepted Mariner’s Card diamond needle is
preserved as the default and the fallback. Dashboard and Wind Viewer compass
work remains on hold until a pointer is accepted.

The two variations are Summer’s homepage-concept prototype (branch
`design/compass-arrow`, `b8ee96e`, based on `6f9c2bf` — not production),
adopted onto production tip `e5b4798` without inventing new geometry. Her
lean toward V1 Classic is design input only, not owner approval.

A preview-only query parameter selects the pointer on the same cookie-gated
Helm preview routes already used for `?compass=a|b`. `?pointer=arrow1` alone
implies Concept B.

* `?compass=b&pointer=arrowA` or `?pointer=arrow1` — **V1 Classic**
* `?compass=b&pointer=arrowB` or `?pointer=arrow2` — **V2 Fletched / mariner’s arrow**
* `?compass=b` (no `pointer`, or `pointer=needle`, or an unrecognized value) —
  accepted red-and-white diamond, byte-identical to production tip `e5b4798`

Arrows are B only; `?compass=a&pointer=...` ignores the pointer.

### What is unchanged

The face, traditional nautical rose, brass detailing, cardinal lettering,
typography, proportions and Light/Dark styling are the same. Wind calculations,
source lines, timestamps and data-quality states are untouched. Calm and
variable still show no pointer and no hub (calm is never drawn as
zero-with-direction; variable keeps its speed). Unavailable still shows no
pointer and no rose. Public `/`, `/wind` and `/dashboard` ignore both
`compass` and `pointer`.

The existing `CSS` constant, diamond `needle_svg()`, and `apply(..., variant)`
output without a pointer are byte-identical to the accepted 2 Dec design.

### Convention

Graphics point where the air is going. The numerical reading remains the
meteorological FROM bearing. For the arrows, the head is drawn at north in
native coordinates and the group is rotated by `(from_deg + 180) % 360`, so
the head points TO. A south wind (from 180°) points the arrow north; a
northeast wind (from 45°) points it southwest; a 30° wind points it at 210° (SSW).

Under the hero dial the red/white swatch key is replaced by one 13 px
full-width row (Source Sans 3 / 600 / `--ink2`, a 16×6 mini arrow swatch, no
separator glyphs), sitting between the reading and the source line because the
line is wider than the 160 px dial column on a phone:

> Arrow shows where the wind is blowing

The svg `aria-label` and `<title>` read, for example:

> Wind from NNE 20 degrees, blowing toward SSW. Arrow points where the wind is blowing.

Harbor insets stay compact and use a bolder, vane-less silhouette so the arrow
still reads at 52 px. Nothing animates, so `prefers-reduced-motion` is
respected by construction.

### The two variations (Summer’s geometry, adopted unchanged)

Tips at r69.5; with the 1.5 px round-joined outline the farthest paint is
r70.25, inside the numeral and letter rings. Hub is brass r6 with a 1 px
outline in the outline colour and a navy r2 pin (the diamond hub stays r8 / r2.5).

* **V1 Classic.** One silhouette: tip (0, -69.5), head to y -31.5 and 15 wide,
  back barbs sweeping in to the shaft at y -36, shaft 5.5 wide, squared tail at
  y 56 with a slight notch to y 50.5. Solid red fill, 1.5 round-joined outline.
* **V2 Fletched / mariner’s arrow.** The same head, a 5 wide shaft, two vanes
  flaring from y 30 to 6.5 either side at y 40, running to y 57 and cut into a
  swallowtail (centre notch at y 48.5). Faceted: the left half is the lit red,
  the right half is the shade, with two 0.75 shaft/vane separator lines. Same outline.

### Colours and contrast (re-verified 3 Dec 2026 against the BYL / Helm faces)

| Theme | Part | Colour | on face 1 `#FFFDF8` / `#123651` | on face 2 `#E6EEF2` / `#081F2E` |
| --- | --- | --- | --- | --- |
| Light | V1 fill, V2 lit half | `#A3202B` | 7.38 | 6.39 |
| Light | V2 shade half | `#7E1820` | 10.13 | 8.77 |
| Light | outline | `#0B2A3D` (ink) | 14.62 | 12.65 |
| Dark | V1 fill | `#E5524A` | 3.37 | 4.53 |
| Dark | V2 lit half | `#F0645B` | 3.99 | 5.36 |
| Dark | V2 shade half | `#D84F46` | 3.07 | 4.12 |
| Dark | outline | `#F6F1E7` (ivory) | 11.16 | 14.97 |

Every ratio is at least 3:1. The accepted dark shade `#BC3E37` is only 2.32:1
on `#123651`, so V2 in dark lifts both halves; V1 and all light colours keep
the B baseline.

Forecast is drawn exactly like observed: solid red fill, the same continuous
1.5 px outline, fully opaque, so the rose never shows through (Ed t716u, 3 Dec
2026; it replaced "25% fill with a 2 px dashed red outline, dash 14/6", which
looked broken over the brass rose in production). Forecast is told apart by the
"Forecast" badge, the source line and the data-quality wording, not by the arrow.
Stale is still the whole arrow at 50% opacity.

### Wiring

`compass_rose.pointer_opt(q)` / `resolve(q)` read `pointer`. `apply()` and
`rewrite()` take an optional third argument that defaults to `""`. `server.py`
passes the resolved pair on the same lazy, cookie-gated `/preview/helm-phase1`
home and Before You Launch routes (including the path-scoped `cb_pointer`
cookie, next to `cb_compass`). No public handler imports this module. No new
files were added; the allowlisted files touched are `compass_rose.py`,
`server.py`, this document and `tests/test_compass_rose_1202.py`.

## BylWave1 fixture clock (Ed t688u, 3 Dec 2026)

Four Before You Launch Compass B tests in `tests/test_compass_rose_1202.py`
(`BylWave1`) used a fixed sample observation time of 2 Dec 2026, 6:48 AM ET.
`helm_phase1` passes `datetime.now()` into `wind_instrument.from_byl_card`, which
treats a reading older than `conditions.MAX_AGE_H` (12 hours) as unavailable.
Once the real clock moved past that window, the four tests failed even though
the instrument itself was unchanged.

Those tests now freeze `helm_phase1.datetime.now` at 2 Dec 2026, 7:00 AM ET
(twelve minutes after the fixture, well inside the 12-hour window) via the
existing `tests/_clock.freeze_modules` helper. Assertions, `MAX_AGE_H`, and
production code are unchanged. The freeze is independent of the real date, so
the same tests will not age out again tomorrow.

## V1 Classic as the standard wind instrument (Ed t690u, 3 Dec 2026), private preview only

Local branch `feat/v1-instruments-1203` (from `integ/arrow-bylwave1-1203`). Nothing public changes; nothing pushed.

**Selector.** `?instrument=v1` resolves to Compass B + `arrow1` (V1 Classic). `&pointer=needle` keeps the
diamond as a private fallback. Without a query every surface renders exactly as before.

**Convention.** The arrowhead points where the wind is blowing (rotation `(from_deg + 180) % 360`).
Numeric readings stay the meteorological FROM bearing ("From the North · Blowing South"). Legend:
"Arrow shows where the wind is blowing". Aria: "Wind from X N degrees, blowing toward Y. Arrow points where the wind is blowing."

| Surface | Preview URL (cookie required) | How |
|---|---|---|
| Signature Helm hero dial | `/preview/helm-phase1?region=crystal-coast&instrument=v1` | server-side `compass_rose.apply` (adopted V1) |
| Harbor Wind inset | same page | compact 52 px V1 silhouette, no vanes |
| Before You Launch | `/preview/helm-phase1/before-you-launch/<ramp>?instrument=v1` | existing BYL hook, pointer cookie for JSON |
| Regional Dashboard | `/preview/helm-phase1/dashboard?region=crystal-coast&instrument=v1` | cookie-gated copy of `/dashboard` + `client_v1(..., "dash")` overlay |
| Compact Wind Viewer | `/preview/helm-phase1/wind?instrument=v1` | cookie-gated copy of `/wind` + `client_v1(..., "wind")` overlay |

**Dashboard / Wind Viewer overlay.** `dashboard.js`, `wind-viewer.js`, `wind.html` and `styles.css` are not
edited (public bytes). A style + script block is injected before `</body>` of the preview copies only:
- Dashboard: `#wind-needle` keeps its FROM rotation, spring and reduced-motion handling; its contents become V1
  with an inner `rotate(180)` so the head points downwind. Arrow outer radius 88.9 vs numerals/cardinals at ~90+
  (measured clearance at every width). The speed readout gets a face-coloured halo so the shaft never hides it.
  "Blowing toward Y" is added under the FROM line, the old "pointer sits on the side the wind is blowing from"
  sentence is removed from the caption, and the legend row follows the dial. Harbor `.mini-compass` gets the compact V1.
- Wind Viewer: `#w-cmp-needle` already rotates `(dirDeg + 180)`, so no flip. FORECAST readings get the dashed
  outline (`v1-fc`). The 72 px widget carries the legend as its title plus screen-reader text.
- The overlay never touches the hide/show state: calm, variable, no-direction and unavailable keep the rings with no arrow.
  Forecast chevrons, Seas & Swell, particle animation and its caps (30 fps, DPR 1.5, 1,100 particles) are unchanged.

**Colours (both themes).** Light fill #A3202B / outline #0B2A3D; dark fill #E5524A / outline #F6F1E7; brass hub #C4A36A.
Outline contrast is at least 6.4:1 on every dial face. The dark legend text #DCE6EC is 9.4:1.

**Guards.** No guard or existing test edited. `server.py` still has exactly two lazy `import compass_rose`
statements: the dashboard/wind copies share the Helm route block and its gated import.

## Compact Wind Viewer arrow clearance and full-rotation checks (Ed t694u, 3 Dec 2026)

Preview only. No public file changed.

- **Finding.** In the V1 Classic Wind Viewer compass (viewBox 64, ring r28) the arrow tip painted to r24.4. The N/E/S/W letters (7 px bold, inner ink edge about r20) were inside that reach, so the arrow painted over a letter whenever the wind was within about 15° of a cardinal (83 of 360 whole-degree bearings in the measurement).
- **Smallest fix.** `WV_TIP = 18.8` (was 24): only the scale of the compact arrow changes (`WV_SCALE = 18.8 / 69.5`). Shape, outline, hub, red/white colours, forecast dashing, the rotation (`from + 180`) and the "arrow shows where the wind is blowing" key are unchanged, so direction is exactly as accurate as before. The arrow is about 22% shorter; the tail (0.75 of the head length) is 14 units.
- **Result (measured in Chrome, ink boxes, 0 to 359 in 1° steps).** Minimum clearance 0.86 units (at the N bearing); 0 bearings collide. The earlier scale gave −0.43 (overlap).
- **Regional Dashboard.** Same method on the full dial (viewBox 300, tip r88, paint r88.95, conservative text boxes taken from `getBBox`, which include font descent): minimum clearance 1.05 units at the N bearing, then 2.05 at S, 6.78 at W, 9.84 at E and 20+ at every diagonal numeral. 0 bearings collide, so no dashboard change was needed.
- **Tests (appended to `tests/test_compass_rose_1202.py`, none changed).** `WindViewerArrowClearanceT694u` (clearance at least 0.5 at every bearing; the old r24 scale really did collide; the tip is pinned and the rotation stays unflipped) and `DashboardArrowClearanceT694u` (clearance at least 1.0 at every bearing, generous boxes).
- **Not verified here.** Real iOS Safari rendering (WebKit is unavailable on this box); the Chrome measurements and screenshots are the evidence.

## Freshwater swap kept the old instrument (CBS-107, Ed t701u / t703u)

Preview only. No public file changed.

- **Finding.** `/preview/helm-phase1?region=falls-lake&instrument=v1` (and jordan-lake, neuse-river, cape-fear-river) sent V1 HTML, but a few seconds later the freshwater fill script (`FRESH_JS` in `signature_helm.py`) re-fetched the page as `?region=<id>` only and swapped `#helm`. The preview query was dropped, so the swapped card was the old Concept B instrument. Saltwater has no swap, so it was unaffected.
- **Smallest fix.** `compass_rose.apply()` rewrites that one fetch URL in preview HTML to append the resolved, fixed `&compass=<a|b>[&pointer=<arrow1|arrow2>]`. `signature_helm.py` (shared with public) is untouched, and `apply()` only runs when the preview URL asks for compass, pointer or instrument, so public HTML is byte-identical.
- **Tests (appended to `tests/test_compass_rose_1202.py`, none changed).** `FreshSwapV1T703u`: patched URL for all four lakes; unchanged without `instrument`; public pages carry no patch; the re-fetch URL renders V1 (no `wi-arrow`, no "Blowing to") when the wind zone is present.
- **Region picker (Ed t702u).** The same fix also covers the region picker (both `change` handlers that navigate with `?region=` and the no-script form, via two hidden `compass`/`pointer` inputs), so switching region in the preview keeps V1. Reload and theme toggle already kept it (the URL query stays; the toggle is script-only). Tests: `FreshAsyncRefreshKeepsInstrumentT703u` pins the freshwater first paint to the loading shell (the only state that carries `FRESH_JS`) so it does not depend on a warm cache.

## Public V1 release candidate: PUBLIC_V1_INSTRUMENT (CBS-107, Ed t704u / t705u)

**One setting.** `PUBLIC_V1_INSTRUMENT` on the Render service. On = `1`, `true`, `on` or `yes` (any letter case, spaces ignored). Absent, empty, `0`, `false`, `off` or any other value = off. It is read from the environment on every request (`launch_flags.flag_on`), never cached at import. Off is byte-identical to the previous release.

**On renders what `?instrument=v1` renders in the private preview** (Mariner's Card B plus the V1 Classic arrow) on:

| Public surface | How |
|---|---|
| `/` and `/?region=` (all public saltwater regions, falls-lake, jordan-lake, neuse-river), including the freshwater `FRESH_JS` swap | `compass_rose.public_home()` in `_send_public_home`; the swap re-fetches the plain public URL, which the flag renders as V1, so it persists through every refresh |
| `/dashboard` | `compass_rose.public_view(…, "dash")` in `_send_html` (the same client overlay as the preview) |
| `/wind` | `compass_rose.public_view(…, "wind")` |
| `/before-you-launch/<ramp>` (shell and `.json`) | `compass_rose.public_byl()` after the public cache: shell gets the V1 and instrument styles, JSON gets only the `wind_obs` fragment (shared Concept B card plus V1, same builder as the preview). The public cache keeps the untouched response, so a flag flip needs no flush |

Not touched: ads, ad pause (`ADS_FORCE_OFF`), alert states, data, routes, preview auth. Cape Fear is not a public region, so no public path reaches it. Private preview behaves as before whether the flag is on or off.

Tests (new only): `PublicV1ReleaseCandidateT704u`.

### V1 failure handling and logging (CBS-107, Ed t707u / t708u)

Only the V1 transform is guarded, never the base render. `compass_rose.public_home` (home and freshwater home), `public_view` (`/dashboard`, `/wind`) and `public_byl` (BYL HTML and JSON, and its stylesheet extraction) catch any exception, return the bytes they were given (the established, flag-off page: status 200, rest of the page and its scripts untouched) and call `log_fallback`. V1 markup is never served without its stylesheet (an empty BYL stylesheet counts as a failure and is not cached). A failure in the base render (the page builders, `resolve_request`, the senders) is not caught by any of this and behaves exactly as with the flag off. Visitors see no technical text.

**Log line** (stderr, so it appears in Render logs): `V1_FALLBACK surface=<home|freshwater|dashboard|wind|byl> err=<ExceptionClassName>[ suppressed=<N>]`. It carries the surface and the exception class name only, never the message, URL, query, headers, cookies or traceback.

**Rate limit.** `FALLBACK_LOG_WINDOW_S = 300` seconds, per surface, thread-safe (one lock), monotonic clock (`_fb_clock`, injectable in tests), standard library only. The first failure on a surface is always logged. Repeats inside the window are counted, not logged. The first failure after the window is logged with `suppressed=<count since the last line>`, and a new window starts. A different surface has its own window. `log_fallback` never raises.

**Recovery.** There is no sticky state in the fallback: once the fault is gone the very next request renders V1 again, with no restart or cache flush (the public BYL cache holds the untouched response).

### Named test correction: preview ramp needle-angle tests (CBS-107, Ed t709u)

Two existing tests compared the needle tip bearing with the live wind-from bearing using a linear comparison on unfrozen live data. When the live wind was exactly north the needle tip evaluated to 360.0 while the card said 0.0, so they failed (`360.0 != 0.0`) on any day the wind was north, on 47fc38b as well. Each test runs in two classes (`Isolation`, `HubCompassLinksT675u`). No production code changed.

Authorized tests (`tests/test_compass_rose_1202.py`):
1. `test_helm_byl_shell_and_json_opt_in_with_cookie_and_flag`
2. `test_byl_json_honors_compass_on_the_page_referer`

| | Before | After |
|---|---|---|
| Inputs | live wind, unfrozen clock | first line of each test: `_freeze_clock_and_replay_upstream(self)` (fixed clock, upstream replayed) |
| Red tip | `self.assertAlmostEqual(C.bearing_of(red), frm, places=1)` | `_assert_bearing(self, C.bearing_of(red), frm)` |
| White tip | `self.assertAlmostEqual(C.bearing_of(white), (frm + 180) % 360, places=1)` | `_assert_bearing(self, C.bearing_of(white), (frm + 180) % 360)` |

`_assert_bearing` is `assertAlmostEqual(_circ_diff(actual, expected), 0.0, places=1)` with `_circ_diff(a, b) = ((a - b + 180) % 360) - 180`: the SAME tolerance (under 0.05 degrees), measured as the minimal angle so 0 and 360 are equal. Every other assertion in both tests is unchanged. New tests in `NeedleNorthBoundaryT709u`: wind-from 359, 0, 1 and 360 for both variants checked against the expected needle angle; the circular difference itself; and a negative test showing that opposite (180), quarter turns (90, -90), 2x the tolerance (0.1 degree), 2 degrees, and a needle drawn for the wrong wind all still fail the comparison at each of those bearings.

### Named test correction: OFF-value parity test (CBS-107, Ed t710u)

`PublicV1ReleaseCandidateT704u.test_off_values_are_byte_identical_to_unset_on_every_public_surface` once failed because the dashboard "Updated" badge read `1:06 PM ET` on one request and `1:05 PM ET` on the next. Cause: the conditions payload (`generatedAt`, rendered by `homepage_boot.et_time`) is cached for 90 s on the REAL clock; an entry stamped by an earlier test or thread expired between the two renders and was rebuilt from the test's frozen clock. The comparison stays strictly byte-for-byte, with no normalisation. The test now calls `_isolate_time_caches(self)` after `_freeze_clock_and_replay_upstream(self)`: the conditions, freshwater, wind-station and BYL page/public caches accept no stored entries, the disk fetch cache is bypassed, and the per-client rate limiter is fresh (its 429 body carries a real-time `retry_after`); all restored afterwards. It also asserts that every surface returned 200, so a degenerate comparison (for example two 503s) cannot pass. No production code changed.

Timestamps on the compared surfaces and where each comes from (all deterministic inside the test): the "Updated h:mm ET" badge on the homes and the dashboard (conditions/freshwater `generatedAt`, frozen clock); observation, tide and forecast times (replayed upstream data); weekday/date labels, same-day logic and sunrise/sunset/moon (frozen `datetime.now`); the dashboard's ISO and epoch values (replayed forecast and tide points on the frozen date); BYL "when", hour and date key (frozen `byl_data`/`server` clocks, replayed NWS data); the Catch Wall photo (frozen date seed, disk media cache bypassed); the rate-limit 429 `retry_after` (fresh limiter, never reached). `/wind` and the BYL index contain no timestamps. Only the one test was changed; `_freeze_clock_and_replay_upstream` itself is untouched.

## Forecast arrow drawn solid (CBS-107, Ed t716u, narrow V1 code-freeze exception)

Ed saw the public Falls Lake forecast arrow (25% fill, dashed 2 px outline, dash 14/6) looking broken, with the brass
rose showing through, and chose the solid Wilmington (observed) treatment for forecast. Authorization: t716u, forecast
arrow styling only.

| | Before (1a82b74) | After |
|---|---|---|
| `ARROW_CSS` (home, BYL) | `.cr-k-forecast .cr-ar-fill,.cr-k-forecast .cr-ar-shade{fill-opacity:.25}` `.cr-k-forecast .cr-ar-out{stroke:var(--wi-red);stroke-width:2;stroke-dasharray:14 6}` `.cr-k-forecast .cr-ar-vane{opacity:.25}` | the three rules are removed; a forecast arrow uses the observed rules |
| `_V1_CLIENT_CSS` (`/dashboard`, `/wind`) | `.v1-fc .v1-fill{fill-opacity:.25}.v1-fc .v1-out{stroke:#A3202B;stroke-dasharray:14 6}` and the dark `.v1-fc .v1-out{stroke:#E5524A}` | both removed. `wind-viewer` still toggles the `v1-fc` marker class; it carries no style |

Unchanged: arrow shape, size, rotation `(from + 180) % 360`, hub and pivot, colours (light `#A3202B` / `#0B2A3D`, dark `#E5524A` / `#F6F1E7`), the Forecast badge, source line, all data logic, calm / variable / unavailable (no arrow), stale
(`.cr-k-stale .cr-needle{opacity:.5}` is a different kind from forecast and is kept as specified; a stale arrow is translucent by design), the legacy `helm_phase1` / `chrome.css` flag-off instrument, and the unused diamond-needle fallback
(`.cr-k-forecast .cr-ol` dash 28/9, `fill-opacity:.25`, still pinned by `test_forecast_and_stale_keep_their_kind`).

Tests (`tests/test_compass_rose_1202.py`): `V1ClientOverlay.test_forecast_outline_is_dashed` became `test_forecast_outline_is_solid` (the only existing test changed); new class `ForecastArrowSolidT716u` (5 tests).


## Preview inherits public V1 by default (Ed t732u)

When `PUBLIC_V1_INSTRUMENT` is on, every cookie-gated `/preview/helm-phase1` surface now renders the same V1 instrument the public site uses (Mariner's Card B + the V1 Classic solid forecast arrow), with no `instrument` or `compass` parameter required.

Inheritance runs only when the request has no `compass`, `pointer` or `instrument` query (for BYL JSON, after the existing Referer and `cb_compass` cookie resolution). It calls the same functions the public routes already use: `public_home` on the Helm home (all six saltwater regions, Falls / Jordan / Neuse, and Cape Fear's private preview), `public_view` on the gated Dashboard and Wind Viewer copies, and `public_byl` on the gated Before You Launch HTML shell and JSON (with the path mapped to the public `/before-you-launch/...` shape that function expects). `carry=False`; the flag is re-read on every request, including freshwater `#helm` swap refetches of `?region=` only. The existing V1 fallback and logging are unchanged.

Explicit comparison parameters keep today's behaviour: `?compass=a`, `?compass=b`, `?instrument=v1`, `?pointer=needle`, and invalid values. When the flag is off, the default preview is still the legacy instrument. Public `/`, `/dashboard`, `/wind` and `/before-you-launch` are untouched. Preview auth is unchanged (404 without the cookie).

No `compass_rose.py` edits. No new files. Tests: the authorized amendment of `PublicV1ReleaseCandidateT704u.test_preview_auth_and_preview_default_are_unchanged_by_the_flag`, plus new class `PreviewInheritsPublicV1T732u` in `tests/test_compass_rose_1202.py`.
