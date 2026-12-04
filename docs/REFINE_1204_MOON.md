# Moon Phase instrument (Ed t724u, Dec 4, 2026) — public on Helm homes (Ed t735u)

Public release candidate (Ed t735u): `refine_moon_1204.apply(data, {})` also runs on public Signature Helm homes (six saltwater regions plus Falls Lake, Jordan Lake and Neuse River), after `publicize_home` and before V1. Preview query switches stay ignored on public pages. Revert the public hook with `git revert f6bd0ac` (moon only). No new Render env var was added.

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

## Files (three of the nine Ed t724u paths; allowlisted by name, Ed t725u)

These paths are added to the file-path allowlists in tests/test_cosmetics_1203.py (Isolation.test_only_expected_application_files_differ_from_e5b4798) and tests/test_nav_v2.py (Budget.test_only_preview_files_changed_from_production). No other assertion or budget changes. Any further new file needs Ed's approval.

- `refine_moon_1204.py`: Moon Phase instrument renderer and review sheet; preview route only
- `tests/test_refine_moon_1204.py`: Moon geometry, shared reading, SAMPLE labelling, gating and public-ignore tests
- `docs/REFINE_1204_MOON.md`: this document

## Revision (Ed t725u)

- Dark mode: the unlit part is an earthshine-grey shade (`#141E26` at 0.8 opacity) over the same crater texture, with a
  faint limb rim, so the dark side is visible but clearly unlit. Light mode shade is `#0A1C28` at 0.86. Geometry is
  unchanged: the lit region is still drawn from `brief_astro.moon_at_local_noon` illumination and waxing/waning
  (Northern Hemisphere: waxing lit on the right, waning lit on the left).
- Tablet/desktop (≥768 px): the moon cell spans two ledger columns (max 520 px) instead of the full row, so it sits beside
  Air and Barometer with no empty band; moon 168 px, name 28 px, percentage 52 px. Phones keep the full-width card,
  the large moon and the large percentage.
- All eight primary phases verified on `?moon_sheet=1` (SAMPLE-labelled), light and dark, 375–1280 px.

## Final checks (Ed t728u)

- Disc and bezel are truly circular: at 375/390/430/768/1280 px, light and dark, Crystal Coast and Falls Lake, the SVG,
  the brass bezel and the limb circle measured 1:1 in the browser (limb 111.2 × 111.1 px is sub-pixel rounding).
- 375 px edge clearance: the bezel sat 2.9 px from the card's right edge, which was too tight, so the card now has
  `padding-right:14px` (about 16.9 px visible clearance; 41 px to the screen edge). Same at 768 and 1280.

## Public release (Ed t735u)

The frozen preview design is wired on public `/` and `/?region=…` Helm homes only. Cape Fear stays 404 publicly. `/dashboard`, `/wind`, `/radar`, `/brief`, `/lake`, `/sitemap`, `/ramps`, Before You Launch and other non-home surfaces are unchanged. Preview gating, SAMPLE sheets and `?moon_sample` remain cookie-gated.

## Rollback (this group only)

Revert, newest first: the t728u clearance commits (code `2562e7a`, tests `6324cd3`), then t725u code `cb90ffb`, tests
`bf7d94e`, docs `a3a630a`, then t724u code `9a4b1d7` (this also removes the `server.py` moon hook), tests `7d7634a`,
docs `0b687e3`. Seas and Editorial do not depend on the moon. The allowlist commits (`a066303`, `cb38231`) can stay.
