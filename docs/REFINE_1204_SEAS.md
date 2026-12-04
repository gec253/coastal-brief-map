# Seas & Swell Concept B, twin graduated tubes (Ed t724u) — private preview only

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
