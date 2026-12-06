# Homepage identity lanes (Ed t724u) — public on Helm homes (Ed t735u)

Public release candidate (Ed t735u): `helm_phase1.rf_apply(..., {"seas": "", "refine": True})` and `refine_edit_1204.apply(data, {}, True)` also run on public Signature Helm homes (six saltwater regions plus Falls Lake, Jordan Lake and Neuse River). Revert the public hook with `git revert a0984af` (editorial only). No new Render env var was added.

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

## Final checks (Ed t728u)

- Large blank areas in earlier full-page screenshots were a capture artifact, not a layout defect: production CSS puts
  `content-visibility:auto` on the `.chapter` sections, so a full-page capture leaves them unpainted. Scrolled viewport
  shots render them fully, and the largest vertical gap between content elements is 61 px (preview) vs 54 px (public) at
  390 px, 84 vs 51 px at 1280 px (section heading margins).
- Link inventory, public home vs preview home (Crystal Coast and Falls Lake, 390 and 1280): the only links removed are
  the two NEXT links ("NEXT I. On the Water" and "NEXT II. The Coast"); the only heading changes are "I. On the Water" →
  "On the Water" and "II. The Coast" → "The Coast". Region links are the same targets under the preview path.
  The preview also folds the duplicate Feedback openers into one footer "Send feedback" (earlier Phase 1 refinement,
  Ed t667u, not this module).

## Public release (Ed t735u)

Headings without Roman numerals, identity lanes, and the footer Send feedback control are the public default on Helm homes. Preview `?edit=0` and other query switches stay ignored on public pages.

## Rollback (this group only)

Revert `1132ef0` (code, removes the `server.py` editorial hook), `58b158e` (tests), `11413d1` (docs). Moon and Seas do not
depend on it.

## Release 2: public Tide heading and hi/lo-only ribbon (Ed t762u / t765u, Dec 6, 2026)
Branch `release/visual-2-1206` from production `2d84c1c`. Public `/` now applies `tide_heading_apply` (NEXT HIGH /
NEXT LOW TIDE from the official NOAA hi/lo type) and `tide_ribbon_hilo_apply` (high-and-low-predictions-only wording
and time-axis markers, with the f997a63 edge-marker inset) through `server._refine_step`, after
`refine_moon_1204.apply` and inside the existing refinement `try` (outer fallback unchanged). Exactly two call sites
each: the gated `_helm_phase1_route` and `_send_public_home`. Freshwater pages have no tide zone, so both helpers
return them unchanged. When no region id is passed (bare `/`, bare preview), the helpers use the page's selected
`<option>` region, so bare `/` and `/?region=crystal-coast` render the same instruments.
Also integrated: advisory readability fix (merge of `7ab4f6f`, `preview/helm/helm.css`).
Commits: advisory merge, code, tests, docs (see `git log 2d84c1c..release/visual-2-1206`).
Rollback (revert-based only): `git revert --no-edit <docs> <tests> <code>` then `git revert --no-edit -m 1 <merge>`;
the resulting tree equals `2d84c1c`.
