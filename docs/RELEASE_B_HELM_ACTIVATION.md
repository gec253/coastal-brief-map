# Release B: Signature Helm public activation (procedure only, NOT activated)

Release B is a separate decision from Release A. **Nothing in this repository activates it.** No flag or route was changed, and Release A neither contains nor depends on it.

## Preconditions
- Item 46 PASS (accepted; 20/20 browser states correct).
- 52/52 preservation audit.
- Ed's explicit authorization for public activation.

## Exact change (to be made later as its own reviewable branch, e.g. `release/helm-public`)
1. In `server.py` `_send_public_home(rid, sc)`, render `helm_phase1.home_page(rid, showcase_v=..., radar_meta=...)` in **public mode**. Keep the existing fallback chain: Helm, then the current `signature_helm.page`, then the dashboard.
2. Serve the Helm stylesheet at a public, cacheable path, for example `/helm.css` (copy `helm_phase1.CSS_FILE`). Do **not** ungate `/preview/helm-phase1/chrome.css`.
3. Public Helm output must contain no preview markers: no `hp1-flag` "Private preview" banner, no `noindex` and no `/preview/` links. Add tests asserting this.
4. **Keep `_helm_phase1_route` cookie-gated.** Every `/preview/*` path must still return 404 without the cookie, with `Vary: Cookie` and `no-store`. Add a test that requests every `/preview/helm-phase1*` path without a cookie and expects 404.
5. Ads:
   - The page keeps calling `/api/ads`, and ad slots stay below `#hazards`.
   - The automatic safeguard and `ADS_FORCE_OFF` are not touched.
   - Preservation audit item 49 (no ad markup above `#hazards`) must pass on the public Helm.
6. Update the nav_v2 allowlist with only the named files above.

## Rollback
Revert the release branch's merge commit, or redeploy the previous main. There is no data migration.

## Evidence that it cannot weaken safeguards
- The ad decision lives only in `server.get_ads` / `_get_ads_automatic` (guarded by hash and body equality). Release B touches neither.
- The preview cookie check (`_preview_ok`) stays the only gate for `/preview/*`. The required 404 test fails if anything is exposed.
