# Homepage identity lanes (Ed t724u) — private preview only

Runs after `helm_phase1.rf_refine_html` (which already removes the Roman numerals, the NEXT jump links and the
phrase over The Coast) on the cookie-gated `/preview/helm-phase1` home route; `?edit=0` shows rf_refine alone.

- "Know the Water" keeps its lane label without the descriptive line (the Tools heading below says it).
- "Live the Coast" is restored as a lane label above The Coast heading (rf_refine_html had removed it with the
  redundant introduction "Catch Wall, photography and Coastal Life", which repeats the onward links).
- Each primary heading appears once: On the Water, The Coast.
- Remaining duplication noted for Ed, not changed: "Marine & Water Tools" kicker plus "Charts, briefs and
  regulations" heading; the "Regulations" card inside On the Water repeats the Tools regulations link; the footer has
  both the motto and a "Send feedback" heading.
- Revert: this commit group only (module, hook lines in server.py, tests/test_refine_edit_1204.py, this file).

## Files (three of the nine Ed t724u paths; allowlisted by name, Ed t725u)

These paths are added to the file-path allowlists in tests/test_cosmetics_1203.py (Isolation.test_only_expected_application_files_differ_from_e5b4798) and tests/test_nav_v2.py (Budget.test_only_preview_files_changed_from_production). No other assertion or budget changes. Any further new file needs Ed's approval.

- `refine_edit_1204.py`: identity lanes after rf_refine_html; preview route only
- `tests/test_refine_edit_1204.py`: single headings, both identities, no numerals or NEXT intros
- `docs/REFINE_1204_EDITORIAL.md`: this document
