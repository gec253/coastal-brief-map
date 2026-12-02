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
