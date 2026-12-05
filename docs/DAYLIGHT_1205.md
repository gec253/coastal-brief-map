# Daylight instrument (CBS-117) — preview only

Ed t744u, Dec 5, 2026. Branch `feature/daylight-1205` from `9b06c2e`.

## What it is
- `refine_daylight_1205.py`: a Daylight instrument in Conditions at a Glance, placed immediately above the
  Tide & Light (salt) / Sun & Moon (fresh) chart. Large bold sunrise and sunset times, inline SVG sunrise and
  sunset illustrations (no external assets), Helm brass/ink styling with light and dark rules.
- Date and zone line, e.g. `Sat, Dec 5 · Eastern Time (ET)`; footnote `Calculated for <anchor> · NOAA solar
  equations · Eastern Standard Time (UTC−5)` (EDT/UTC−4 in summer). Tag reads `Calculated`, like the moon.
- Times: `brief_astro.sun_times` at the region anchor in `data/regions.json` on the America/New_York date of
  now, the same call `signature_helm.ribbon` makes. If the result disagrees with the chart's own
  "Sunrise … · Sunset …" line, or anything is missing, nothing is shown. No new API, no new math.
- Region-generic: any region page with the chart gets it. All nine public regions verified in preview;
  Cape Fear's private preview inherits it (no Cape Fear code touched).
- Clip fix: tide-chart tick labels (`.rb-ticks`) within 20% of either end are eased from centred toward
  the edge (translateX 0% at the left end, −100% at the right end, continuous), so `↑ Sat 6:59 AM` no
  longer runs ~3 px past the strip at 390 px. Middle labels are unchanged.

## Gating
- `server.py`: two lines inside `_helm_phase1_route` (cookie-gated `/preview/helm-phase1`, 404 without the
  cookie, noindex, no-store, Vary: Cookie). Public `/` never imports the module.
- `?daylight=off` on the preview shows the page without the instrument or the clip fix.
- Public output with preview off: byte-identical to 9b06c2e (92 public pages, record/replay).

## Rollback
Preview only: revert the branch commits, or never merge. Production is unaffected.

## Tests
`tests/test_daylight_1205.py` (20 tests): per-region times vs the existing calculation, date and zone label,
DST and midnight, preview auth, public never carries it, source gating, clip-fix geometry.
