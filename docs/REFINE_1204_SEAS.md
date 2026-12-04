# Seas & Swell Concept B, twin graduated tubes (Ed t724u) — public on Helm homes (Ed t735u)

Public release candidate (Ed t735u): `refine_seas_1204.apply(data, {})` also runs on public Signature Helm homes (six saltwater regions plus Falls Lake, Jordan Lake and Neuse River). Revert the public hook with `git revert 787218e` (seas only). No new Render env var was added.

`?seas=tubes` on the cookie-gated `/preview/helm-phase1` home route. Concept A is the existing default (`?seas=a`,
helm_phase1 rf gauge) and is untouched; public `seas_lanes_html` is unchanged.

- Two separate instruments side by side, each with its own column, big numeral, and a graduated tube on the same
  scale as Concept A (`helm_phase1.rf_scale_top`: fixed 0–10 ft, extended in 2 ft steps above 10 ft, said in the footnote).
- Readings, periods, directions, swell spectrum time, source and Observed/Forecast tag come from the page's own card via
  `helm_phase1.rf_parse_seas`. Forecast: dashed outline fill. Stale: dashed bezel, dimmed, STALE tag. Missing: "Not
  reporting", no fill (never a zero bar).
- Footnote: "Two separate readings on the same 0–10 ft scale. Do not add them."
- Revert: this commit group only (module, hook lines in server.py, tests/test_refine_seas_1204.py, this file).

## Files (three of the nine Ed t724u paths; allowlisted by name, Ed t725u)

These paths are added to the file-path allowlists in tests/test_cosmetics_1203.py (Isolation.test_only_expected_application_files_differ_from_e5b4798) and tests/test_nav_v2.py (Budget.test_only_preview_files_changed_from_production). No other assertion or budget changes. Any further new file needs Ed's approval.

- `refine_seas_1204.py`: Seas & Swell Concept B (twin graduated tubes) renderer; preview route only
- `tests/test_refine_seas_1204.py`: Concept B readings, shared scale, zero/fractional/missing/stale/extreme tests
- `docs/REFINE_1204_SEAS.md`: this document

## Revision (Ed t725u)

- Tubes are shorter and wider (32 px glass, 122 px graduated span instead of 162 px), large numerals kept.
- One fixed, comparable 0–10 ft gauge on both tubes. A reading above 10 ft fills the tube, shows a brass chevron and
  "OFF SCALE" above it and a heavier bezel, and a footnote says e.g. "Seas 14.2 ft is above the 0–10 ft gauge"; the
  numeral is always the page's exact value (never capped).
- 0 ft is a real reading (pointer at 0, thin fill); missing is "Not reporting" with no fill and no pointer (never zero);
  stale keeps the number, dims it and dashes the tube, with the STALE tag.
- Edge-case review sheet: `?seas=tubes&seas_sheet=1` (today's real card plus SAMPLE 0, 0.3, missing, stale, 14.2 ft).
- Default: Concept B stays on `?seas=tubes`. Making it the preview default would break the protected hub test
  `test_compass_rose_1202 ... test_hub_links_are_gated_and_helm_default_includes_refinements`, which asserts `rf-seas-a`
  on the default preview, so it was not changed.

## Default (Ed t728u): Concept B is now the preview default

- On the cookie-gated `/preview/helm-phase1` route Concept B (twin tubes) is the default. Concept A (the existing shared
  gauge) stays selectable for comparison with `?seas=a` (the existing switch) or `?seas=gauge`. `?seas=b`, `?seas=c`,
  `?seas=off` and `?seas=0` keep their earlier helm_phase1 meanings; `?seas=tubes` still works.
- Only `refine_seas_1204.wants()` changed (inside the nine files). Public pages never reach this module.
- Named test amendment (Ed t728u #3): `test_hub_links_are_gated_and_helm_default_includes_refinements` now expects
  `sb-pair` (Concept B) and no `rf-seas-a`; every gating and isolation assertion is unchanged.

## Public release (Ed t735u)

Concept B is the public default on Helm homes, matching the approved preview. Concept A remains selectable on the cookie-gated preview (`?seas=a` or `?seas=gauge`). Public query parameters cannot switch seas variants. Readings still come from the page's own card; missing is never zero-filled and values above 10 ft are never capped.

## Rollback (this group only)

Revert, newest first: t728u default code `fe2658d` **together with** the named test amendment `2a49222` (the hub test
expects B, so these two go as a pair) and our own test commit `1407a33`; then t725u code `8d413f1`, tests `fbac4bd`, docs
`86758cb`; then t724u code `2ec2ba3` (removes the `server.py` seas hook), tests `f449d49`, docs `021c61c`. To go back to
Concept A as the default without removing B, revert only `fe2658d`, `1407a33` and `2a49222`.
