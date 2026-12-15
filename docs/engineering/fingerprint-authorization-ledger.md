# Fingerprint authorization ledger

Permanent record of every authorized change to The Coastal Brief's content-fingerprint safeguard and the byte-pin
safeguards it works alongside. Established under Ed Cogdell's Dec 10 2026 evening engineering directive (t827u),
Priority 1. All times are Eastern Time (ET). Contains no secrets, credentials, contact details or private URLs.

## 1. What the safeguard is

- tests/_content_fingerprints.py (the manifest) holds:
  - PINS: the sha256 of every file that differs from the two isolation bases (e5b4798 and b9dec48);
  - ALLOWLISTS: the reviewed file-name allowlists of the two isolation tests.
- The two isolation tests enforce the manifest:
  - tests/test_cosmetics_1203.py (Isolation.test_only_expected_application_files_differ_from_e5b4798);
  - tests/test_nav_v2.py (Budget.test_only_preview_files_changed_from_production).
- Each test pins the manifest's sha256 (FP_PIN_MANIFEST). Each test also pins the masked sha256 of the other test
  (FP_PIN_PEER), where "masked" means the hash is taken with the FP-PIN lines removed.
- From commit 67623ca, verify() also reports any pinned file that no longer exists, including a file that is new
  relative to a base.
- This ledger is itself pinned in PINS and named in both allowlists. Editing or deleting it fails both isolation tests.

## 2. Fingerprint consistency does NOT establish authorization

Passing fingerprint checks prove only that the files, the manifest and the two tests agree with one another. They
never prove that a change was authorized.

Coordinated-change limitation (by design, shown by mutation M11): one commit that edits a file, its PINS line and
FP_PIN_MANIFEST in both tests passes every fingerprint check. Such a commit cannot hide its footprint: it must touch
tests/_content_fingerprints.py and both safeguard tests. Authorization therefore rests on:

- Ed's written, named authorization;
- an entry in this ledger with an authorization reference;
- review of the diff.

A fingerprint change without a ledger entry and a named authorization is unauthorized, even when every test passes.

## 3. Rules for a future change

1. Ed names the exact files and the guarding tests in writing.
2. Change only those files.
3. In a separate SAFEGUARD commit, change only the matching PINS lines (and ALLOWLISTS for a new file, which Ed must
   name). Re-lock FP_PIN_MANIFEST in both tests and FP_PIN_PEER as needed.
4. In the same commit, add a row to the ledger table in section 4. Each row records:
   - the file and what changed;
   - before and after sha256;
   - the purpose;
   - the associated commits;
   - the authorization reference.
5. Self-reference rule: a row cannot contain hashes that depend on the ledger itself. Those are the manifest's new
   sha256 and anything derived from it. They are written as "see commit message", and the full values are recorded
   in that SAFEGUARD commit's message and in the release preflight. The ledger never quotes its own sha256 or the SHA
   of the commit that adds the row. That row is described as "this commit (the commit that adds this row)", and its
   parent commit is named.

## 4. Ledger of authorized fingerprint changes

Authorization references are Ed's directive message ids.

### 4.1 Content-fingerprint manifest (tests/_content_fingerprints.py)

| # | Commit (ET) | Files / change | Before sha256 | After sha256 | Purpose | Authorization |
|---|---|---|---|---|---|---|
| 1 | 32bfff4 (Dec 10 2026, 5:31 PM) | tests/_content_fingerprints.py created: 122 PINS and the two reviewed ALLOWLISTS at the accepted baseline | — | manifest 233bf91e7f5a61d5db2c57ba7bb685cc6b83c80cac047d375c6ec8cc206071b8 | Initial content baseline (no enforcement yet) | t823u Priority 2 (named) |
| 2 | 4c74bac (Dec 10 2026, 5:32 PM) | tests/test_cosmetics_1203.py and tests/test_nav_v2.py: enforcement added (FP_PIN_MANIFEST, FP_PIN_PEER, verify()); every existing assertion unchanged | — | manifest unchanged (233bf91e...) | Enforce content fingerprints in both isolation tests | t823u Priority 2 (named) |
| 3 | 394293e (Dec 10 2026, 8:10 PM) | PINS updated for 14 files (conditions.py, dashboard.js, freshwater.py, server.py, tests/_t633u_pins.py and 9 named tests); new PINS and ALLOWLISTS entries for salt_upstream_log.py and tests/test_salt_upstream_log.py; manifest and peer re-lock | manifest 233bf91e...; server.py b9c4eb4b2336e4baa0a1f0c2fda80e2ded532061564d5fb98acd8761b978aec3 | manifest 3fa95666b6059dfd561eeb15b58c0cbaef27617f34db0fee3ed977a919efb8d9; server.py acac08917fd95062ddecb0c2137e3e787d59578a97a9b9e681a47a3ae330f65e | Reviewed reliability-bundle changes (freshwater ET day 7d6e1fe; saltwater logging e0a65b9..15c3695; actual-station labels f686acc, 7e65244; pins ab09c81). Full per-file before/after is in the commit message | t825u (Dec 10, 8:06 PM) P4C (named file list) |
| 4 | 21b76b9 (Dec 10 2026, 8:13 PM) | PINS update: salt_upstream_log.py 1db8a5dc... → a6f045189ecd0c4129b79cbd3184748ab336be6a7f0de095efe583ab5ea181cb; tests/test_salt_upstream_log.py 108b0d80... → f62860ca5076b6b657095ee306d56e64cb64f6e033493e4efcfda0237eb6e261; manifest re-lock (peer values unchanged) | manifest 3fa95666... | manifest eafed8a82e5baa8e0ef0db472588467f97d1e9302ae07ae1447e76953515ec17 | Portable freshwater pool-thread detection (9597c10, 94e0b80) | t825u P4C/P4D |
| 5 | 67623ca (Dec 11 2026, 5:54 AM) | verify(): every pinned file must exist (+5 lines; closes mutation gap M5); FP_PIN_MANIFEST re-lock in both tests; FP_PIN_PEER unchanged (7b14d71b... / 1ce29f74...) | manifest eafed8a8... | manifest 73866dca5216996d0a1f952933fdfaccb3a2eb96ed21ea2509626fa034d03595 | Deleted-file safeguard correction | t827u Priority 1 ("six-line deleted-file fingerprint safeguard correction, including the necessary manifest re-lock in both safeguard tests") |
| 6 | This commit (the commit that adds this row; parent 46665b6) | PINS update: server.py; PINS new entries plus ALLOWLISTS (both keys) and both test literal allowlists: tests/test_release_header_1211.py and docs/engineering/fingerprint-authorization-ledger.md; manifest and peer re-lock | server.py acac08917fd95062ddecb0c2137e3e787d59578a97a9b9e681a47a3ae330f65e; manifest 73866dca... | server.py fd86fc27def9e4813fb0e4071a2f1c73c39e89d4aae9ce799369afd661fd32e0; tests/test_release_header_1211.py b66650cfe74f21a58d2eacb5955d00eb639222e1c80bdcf695d15da4db7533ed; ledger, manifest and peer values: see commit message (self-reference rule) | X-CB-Release runtime identity header (0e9118e) and its tests (46665b6); protection of this ledger | t827u Priority 1 (add X-CB-Release to the reliability candidate; establish and protect this ledger) |
| 7 | This commit (the commit that adds this row; parent dd83c0b) | PINS update: brief.py and server.py; PINS new entries plus ALLOWLISTS (both keys) and both test literal allowlists: .github/scripts/morning_brief.py, .github/workflows/morning-brief-wake.yml and tests/test_mb_prevention_1211.py; PINS updates for the amended tests/test_brief_consistency_preview.py and tests/test_river_alerts_preview.py (brief.py hunks and re-pin to dd83c0b only); ledger re-pin; manifest and peer re-lock in both safeguard tests | brief.py 1d89cc0c7f463721d45b9a4c9ab958cb6742fbe50ba7d16bb9c36eb83073ed72; server.py fd86fc27def9e4813fb0e4071a2f1c73c39e89d4aae9ce799369afd661fd32e0; morning_brief.py 0f12427212bfc19521e69c04b633a913a249a34fdebcc049685451969f08d8cc; morning-brief-wake.yml c6ec3f2fe5d2b2babd31486e24d0ad4af768d857bae83072d6c5981c98f71bd2; manifest, ledger and peer values: see commit message (self-reference rule) | brief.py 50b0375be80af118f611143faa4fbd1b1f30e852867ea86d2c2a14b85cfb3f40; server.py b55a95899b96ec59f91389be2a85e6821b769f47d8942e5acf7e5d44697f9a42 (explicit six-line-class scope: authenticated origin in /api/brief/wake via _wake_origin); .github/scripts/morning_brief.py c9852393d4426564429d0c77bbc739e123988ec39bf3599661104881c74cf078; .github/workflows/morning-brief-wake.yml eac346022af9741076b70e71c472f7aa8825ec87e4f7c2cec5a81b0eeaf729d3; tests/test_mb_prevention_1211.py 5d2d29ac1f315e50c2e923da98908d02861af4b1cbb01f92bcb5452246fe734e; manifest, ledger and peer values: see commit message | Reviewed application candidate dd83c0b (chain 79d1e82, 4ba1ffb, 4a834db, dd83c0b; supersedes 4a834db): Morning Brief publication integrity and delayed-schedule recovery (4:30-9:30 AM ET window, two added cron slots, neutral on-request wording, origin separated from timing); authenticated publication provenance (MORNING_BRIEF_WAKE_TOKEN, hmac.compare_digest, anonymous 5:15-5:45 AM scheduled fallback removed, fail-closed to on-request); strict credential confinement: the wake token is sent only to the exact trusted HTTPS wake endpoint and stripped on every redirect elsewhere. Improves delayed scheduled-run recovery and provenance; cannot recover a morning when GitHub creates no scheduled runs. Fingerprint consistency does not independently establish authorization; the authorization is the owner message cited here | t851u (Phase Three corrective authorization, Dec 12 2026, Option 1); t852u (named authorization and final release preparation, Dec 12 2026); t853u (revised named authorization approving dd83c0b and the five exact hashes, Dec 12 2026) |
| 8 | 250590c (parent d5cb6e4) and the follow-on safeguard commit that updates this row (parent 250590c) | PINS update: preview/helm/helm.css and signature_helm.py; PINS new entries plus ALLOWLISTS (both keys) and both test literal allowlists: folio-chrome.css and preview/catch-wall/catch-wall.css (the earlier hold on stylesheet coverage was superseded by t857u; verify() unchanged, no exemptions); PINS updates for the amended tests/test_river_alerts_preview.py (IsolationAndAds.test_protected_files_are_byte_identical_to_production: signature_helm.py -> d5cb6e4 only) and tests/test_advisory_overflow_1205.py (HelmHazardWrapCss.test_helm_css_diff_is_only_the_two_wrap_rules: accommodates only the exact 805-character block d5cb6e4 appended to preview/helm/helm.css, read byte for byte from that commit; all other assertions unchanged); FP_PIN_MANIFEST re-lock and FP_PIN_PEER re-locks in tests/test_cosmetics_1203.py and tests/test_nav_v2.py; follow-on commit: PINS update for the amended tests/test_whats_biting_preview.py (ProtectedSurfacesUnchanged.test_protected_paths_match_3bfca7e: t444u["folio-chrome.css"] = "d5cb6e4" added before the protected-path loop; every other protected path, baseline reference and assertion unchanged), ledger re-pin, and FP_PIN_MANIFEST and FP_PIN_PEER re-locks in both tests; also in the follow-on commit: tests/test_whats_biting_preview.py added to the literal allowed set in tests/test_cosmetics_1203.py (Isolation.test_only_expected_application_files_differ_from_e5b4798) and to ALLOWLISTS["cosmetics_1203@e5b4798"] only, because the amended file newly differs from e5b4798 | preview/helm/helm.css 7606fd26f3818dcec14f318f0ba372f25b468ede71e5bea12d458e72b0e63181; signature_helm.py 1fec85b1dfa229c0c9c446fe204b1e33238d89b62ad33c593f5e1d572e4ca3ad; folio-chrome.css 5ff3387af359edabe63db7dc7a4c59300524a80dd29e17f20ad30e814ff523f7 (unpinned); preview/catch-wall/catch-wall.css 19503dbf70f6888334675ca82e70c6175c7e72fac19d1ce5e6625db006387a74 (unpinned); tests/test_river_alerts_preview.py e53aa4f3abd1f5507cc39823b41f83d188e422af3f3a38e85f83863b15a6e0ae; tests/test_advisory_overflow_1205.py 272756eb6050fbf2ed915efb77ce8d32ec06325c689afa64c2c37823117e844c; tests/test_whats_biting_preview.py 70e8949aa8fadaf546a07b5114417cfab73ccb432562453efb2a1b9b1e048a62; manifest, ledger and peer values: see commit message (self-reference rule) | preview/helm/helm.css 5c9b873f60760026d3d5ebdd185d61197076c77b90e5eab23b9b3c8efe4e5ba7; signature_helm.py 8a8ad29e0d112b5a734eadec16df11e12b6912c973f42edb309219e42aa3bf03; folio-chrome.css 9793ef95b6863e6e03979e4e7aa9a2a1cae372d369586d23dc398a999dd9bd58; preview/catch-wall/catch-wall.css 2ab806376999f2f3abdcd1cee080b1978a82a5023ac01373525309849b4a0956; tests/test_river_alerts_preview.py b63b795cd800468814c890847c75c770cedacd169bf444af9a785cc601901373; tests/test_advisory_overflow_1205.py fada5e8435cf797d76502af73b232b46852a8937b9c54769e62f66820589d950; tests/test_whats_biting_preview.py f505adbfc5f9830798d7d8ef4cf71b823f783333bcf752ff898ee1b0fafe29fc; manifest, ledger and peer values: see commit message | Reviewed application candidate d5cb6e4 (cherry-pick of d083bc8 onto accepted baseline b5ec1d4): desktop photo correction, exactly four application files (folio-chrome.css missing closing brace; preview/helm/helm.css desktop-only natural-ratio mosaic and constrained rotating/Coast photos; signature_helm.py desktop sizes strings; preview/catch-wall/catch-wall.css desktop lightbox shows the whole photo). Mobile at or below 767 px unchanged. Prior visual acceptance: the desktop/mobile visual verification of d083bc8 (Dec 11 2026) is retained because the integrated application bytes are identical. Fingerprint consistency does not independently establish authorization; the authorization is the owner message cited here | t856u (Dec 12 2026: integration of d083bc8 onto b5ec1d4, named fingerprint authorization for helm.css and signature_helm.py, manifest and peer re-locks, Ledger Row 8); t857u (Dec 12 2026: supplemental named authorization for the two stylesheet pins and allowlists, the river-alerts and advisory-overflow test amendments, superseding the hold on stylesheet coverage); t858u (Dec 12 2026: final supplemental named authorization for the fifth protected-test amendment in tests/test_whats_biting_preview.py, the ledger re-pin and the dependent re-locks, in a separate follow-on safeguard commit); t859u (Dec 12 2026: final allowlist authorization adding tests/test_whats_biting_preview.py to those two cosmetics locations only, with the exact amended fingerprint f505adbf…29fc, plus the Ledger Row 8 update, ledger re-pin and dependent re-locks) |
| 9 | This commit (the commit that adds this row; parent 74002e1) | PINS update: server.py; ledger re-pin; FP_PIN_MANIFEST re-lock in tests/test_cosmetics_1203.py and tests/test_nav_v2.py; no ALLOWLISTS change, no new file, FP_PIN_PEER unchanged | server.py b55a95899b96ec59f91389be2a85e6821b769f47d8942e5acf7e5d44697f9a42; manifest, ledger and peer values: see commit message (self-reference rule) | server.py 3b7877178f6d50d5b812c5297dfc40719ebadfffc8271d5375ebef705e01bc2c; manifest, ledger and peer values: see commit message | Reviewed application candidate 74002e1: /api/snapshot and /data/snapshot.json return HTTP 410 Gone with an explanatory JSON body (one-time Nov 10 2026 capture, not current conditions, not an all-clear; links /api/conditions and https://www.weather.gov/alerts; no readings, counts or clear fields; Cache-Control no-store). server.py scope: constants _SNAPSHOT_RETIRED_PATHS and _SNAPSHOT_GONE, function _snapshot_retired_path, method Handler._send_snapshot_gone, the former /api/snapshot branch in Handler.do_GET and the first lines of Handler.do_HEAD. No ad or alert function touched; data/ads.json unchanged. Fingerprint consistency does not independently establish authorization; the authorization is the owner message cited here | CB-2026-12-15-P3-PROD-01 |
| 10 | This commit (the commit that adds this row; its parent is the application commit that applies reviewed candidate 7fb3e57) | PINS update: server.py; ledger re-pin; FP_PIN_MANIFEST re-lock in tests/test_cosmetics_1203.py and tests/test_nav_v2.py; no ALLOWLISTS change, no new file, FP_PIN_PEER unchanged | server.py 3b7877178f6d50d5b812c5297dfc40719ebadfffc8271d5375ebef705e01bc2c; manifest, ledger and peer values: see commit message (self-reference rule) | server.py 780e4cbd8631ab607f1c4202705e8762077655cb9fd4163f4720ff5361c0b367; manifest, ledger and peer values: see commit message | Reviewed application candidate 7fb3e57: public requests for /data/ads.json (and its path variants, including //data/ads.json) return 404. server.py scope: constant _STATIC_DENY_EXACT, function _collapsed_target_path, one added check in _static_allowed, and the static-allow condition at the two call sites in Handler.do_GET and Handler.do_HEAD. The other eight data/*.json files, /api/ads, the ad-safeguard functions and data/ads.json are unchanged; ads remain disabled. Fingerprint consistency does not independently establish authorization; the authorization is the owner message cited here | CB-2026-12-15-P3-PROD-01 |
| 11 | This commit (the commit that adds this row; its parent is the commit that adds tests/test_endpoint_corrections_1215.py) | PINS new entry plus ALLOWLISTS (both keys) and both test literal allowlists: tests/test_endpoint_corrections_1215.py; ledger and manifest re-pin; FP_PIN_MANIFEST re-lock and FP_PIN_PEER re-lock (both tests edited) in tests/test_cosmetics_1203.py and tests/test_nav_v2.py; server.py unchanged | server.py unchanged; manifest, ledger and peer values: see commit message (self-reference rule) | tests/test_endpoint_corrections_1215.py 3486b4cea56b151e3b67ccaf7e8793aa42b0f23959928fea4551a8b4614ddbfd; manifest, ledger and peer values: see commit message | Regression tests for the two reviewed endpoint corrections (snapshot retirement 74002e1 and ads.json restriction 7fb3e57): 410 for both snapshot paths and their path variants, 404 for /data/ads.json and its path variants (including //data/ads.json, encoded and case variants), /api/ads still served, the other eight data/*.json files unchanged. The file does not change server.py, data or any served file. Fingerprint consistency does not independently establish authorization; the authorization is the owner message cited here | CB-2026-12-15-P3-PROD-01-TESTS |

### 4.2 Related named-authorization safeguard changes (byte pins and name allowlists, not the manifest)

| Commit (ET) | Files | Change | Authorization |
|---|---|---|---|
| windgrid pins (Dec 9 2026) | tests/_windgrid_allow.py (hash-pins windgrid.py and tests/test_windgrid_dedup.py) | Hash-pinned allowance; lock on tests/_windgrid_allow.py itself (9e877576...) | Ed named authorization, Dec 9; t821u |
| 6a2669d (Dec 9 2026, 4:31 PM) | tests/test_cosmetics_1203.py, tests/test_nav_v2.py | Name allowlist: exactly salt_upstream_log.py and tests/test_salt_upstream_log.py | t820u P2 (named) |
| 6c30515 (Dec 9 2026, 4:31 PM) | tests/test_alert_safety_1206.py | Behavior-based rewrite of the alert-safe fallback install check | t820u P2 (named) |
| 69d1ae2 (Dec 10 2026, 5:30 PM) | tests/test_alert_display_1126.py, tests/test_signature_helm_preview.py | freshwater.py re-pinned to 7d6e1fe | t823u Priority 3-A (named) |
| ab09c81 (Dec 10 2026, 8:09 PM) | 7 byte-pin tests and tests/_t633u_pins.py | conditions.py → 7e65244, dashboard.js → f686acc, 2 exact dashboard.js hunks | t825u P4A (named) |

## 5. X-CB-Release (runtime identity) — what it does and does not prove

server.py sends X-CB-Release on every response. Its value is the first 7 hex characters of the commit the running
process started from. The source is, in order:

1. RENDER_GIT_COMMIT;
2. otherwise, the local checkout's git HEAD;
3. otherwise, "unknown".

The value is never hardcoded.

The header is evidence of the running build's identity only. It is not proof of complete application integrity. It
cannot show that the served files, templates, data or configuration match the commit. Live file-byte comparison on
both public addresses (cache-bypassed) and other runtime evidence remain required after every deployment (Ed, Dec 8
2026; restated in t828u). A matching header together with a matching Render deploy SHA is still not sufficient on its
own.
