# Moon Phase instrument (Ed t724u, Dec 4, 2026) — private preview only

Module `refine_moon_1204.py`, applied only on the cookie-gated `/preview/helm-phase1` home route (404 without the
preview cookie). Public `/` never imports it; byte-identity against ca45454 was verified under a fixed clock with replayed
upstream data (salt and fresh, V1 on and off).

- Reading: `brief_astro.moon_at_local_noon` for today's ET date, the same call `signature_helm.moon` makes. If it
  disagrees with the page's own line (name or percent), the page is left unchanged. No calculation changed.
- Drawing: inline SVG, no external requests. Approximate near-side maria and craters (an artistic map, not data),
  fractal grain, brass bezel with 45° ticks on a navy sky. Lit region: limb on the right when waxing, left when waning
  (Northern Hemisphere), terminator a half-ellipse with semi-axis r·|1−2k|, softened 1.6 px.
- Layout: phase name (Fraunces), large percentage (Barlow Condensed), waxing/waning line, then the unchanged local-noon
  explanation; the moon sits on the right at clamp(128 px, 38vw, 184 px) and the card spans the ledger row.
- Switches: `?moon=off` (earlier line), `?moon_sample=<new|waxing-crescent|first-quarter|waxing-gibbous|full|waning-gibbous|last-quarter|waning-crescent>`
  (labelled SAMPLE, names today's real reading), `?moon_sheet=1` (today + 8 SAMPLE phases).
- Revert: this commit group only (module, one hook in server.py, tests/test_refine_moon_1204.py, this file).
