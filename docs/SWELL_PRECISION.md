# Swell period precision (Ed t633u D3, t634u)

A swell period is shown at the precision the source gives. A source value of 10.5 s shows as **10.5 s**, not 11 s. A whole-second value shows as **11 s**, never 11.0 s.

| Surface | Code |
|---|---|
| Homepage swell tile (public homepage, legacy homepage and Helm, which all read the same tile) | `sprint_home.period_s` in `_swell_tile` |
| Regional dashboards | `dashboard.js periodTxt` (was `fmt(v, 1)`, which turned 11 into 11.0) |
| New Morning Briefs | `brief.period_s` in the `build_salt` swell line |

- **Stored briefs** keep the text they were issued with; they are never recomputed.
- **Dominant wave period** (NDBC whole seconds) is unchanged.
- **Guards:** `test_launch_audit_1119.SwellRow` now expects "0.3 ft at 11.1 s" for its 11.1 s source (was "11 s"). The `sprint_home.py` and `dashboard.js` hunks are listed under G4 in `tests/_t633u_pins.py`.
- **Tests:** `tests/test_swell_precision.py`.
