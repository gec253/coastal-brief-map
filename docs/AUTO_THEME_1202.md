# Auto theme repair (Ed t661u, Dec 2 2026)

Owner report: on thecoastalbrief.com, theme **Auto** stays Light and never switches to Dark.
Base: production `426e3e2` (Signature Helm Release B). Branch `fix/auto-theme`, local only. Not pushed, not deployed.

## Intended behaviour (code, docs and history agree; no discrepancy)

Auto is **device-controlled**, not sunrise/sunset-controlled. `theme_toggle.py` (c4ac86c, Ed t468u, Nov 25) says it in its
module docstring ("Auto follows prefers-color-scheme ... There is no sunset or time-of-day rule anywhere"), and
`tests/test_theme_1125.py::test_auto_follows_device_not_sunset` pins it. No sunrise/sunset/clock logic drives any theme in
the code base (the only `getHours` is tide-clock formatting; `data-night="b"` is a colour-token set, not a time rule).
Light and Dark are explicit choices stored in `localStorage["coastalBrief.theme"]`; no value means Auto.

An iPhone or Android set to "Automatic" appearance changes at sunset, so the sunset behaviour the owner sees is the
device's. The page has to follow the device.

## Root causes

Probed with Playwright (Chrome and WebKit, `emulate_media`) against production (read-only), starting in Light and
switching the emulated device to Dark without a reload. Only Before You Launch (1) failed reproducibly on production:

1. **Before You Launch never follows the device after load** (reproduced on production, both engines).
   `byl_page.THEME_JS` and `byl.js` read `matchMedia("(prefers-color-scheme: dark)")` once. There was no change listener, so a
   page opened in Light stayed Light for good when the phone went Dark. BYL is outside the shared theme system.
2. **The shared boot depended on one event only** (hardening; not a confirmed production defect by itself).
   `theme_toggle.BOOT` re-read the device only from the media-query `change` event. If that event is missed, or the tab slept
   (Safari suspends background tabs), Auto stays on the stale value until reload. In idle headless WebKit the event is deferred
   until the next rendering update, which made `/dashboard` look latched in one probe (Light, Dark, then stuck Dark). Forcing a
   rendering update (`requestAnimationFrame`) made production pass every time, so that probe result was an emulation artifact,
   not a production bug. I could not test a real iPhone, so the safety net stays as cheap insurance.
3. **`?theme=light|dark` is a hard override, but the control said Auto.** A tab opened from a link with `?theme=light` is forced
   Light while the control shows Auto selected, and Auto transitions are ignored. This matches "Auto stays Light".
4. **The ramp map treated a stale stored value as an explicit Light** (`PREF = stored || "auto"`), unlike the shared system.

Not causes (checked): no sunrise/sunset rule; the shared boot, the control wiring and the segmented/compact controls work on
every other public page (home/Helm, Wind, Radar, Morning Brief, Find a Ramp, dashboard, lake, catch wall, reports) in Chrome
and WebKit, both directions, live. A saved Light (from tapping Light earlier) correctly beats Auto; the control shows it.

## Fix (appearance unchanged)

* `theme_toggle.BOOT`: Auto re-reads the device on `visibilitychange` (visible), `focus`, `resize`, every `pageshow`
  (not only bfcache restores) and a 2 s check armed on `load`, in addition to the change event (addEventListener with
  addListener fallback, unchanged). Light and Dark never poll. With `?theme=` active the control and `data-theme-pref` report
  the forced choice instead of Auto; choosing Auto releases it. Boot stays first in `<head>`; no new flash.
* `byl_page.THEME_JS`: same live model for Before You Launch (change event with addListener fallback, wake, focus, pageshow,
  other-tab storage, 2 s check). A saved Light/Dark wins; anything else is Auto. Runs in `<head>` before the stylesheet.
* `ramp_map.py` head script and `preview/ramp-finder/map/map.js`: a stale stored value is Auto, and the map re-syncs on wake,
  focus, pageshow and a 2 s check.

Untouched: `app.js`, `wind-viewer.js`, `radar-viewer.js`, `dashboard.js`, `sprint_home.py`, `homepage_boot.py` (the protected files),
CSS, ads, Render, env, and every existing test assertion.

## Evidence

`evidence/` in the working tree (screenshots, JSON; not committed). Local server on the fix, emulated devices:

* Auto Light -> Dark -> Light -> Dark live (no reload) on 11 public pages x Chrome 390 / Chrome 1280 / WebKit iPhone 13 390 /
  WebKit 1280: 44 of 44 pass (`after-*.json`, `after-*-N-*.png`).
* Manual Light on a dark device and manual Dark on a light device hold through reload and a later device change, 44 of 44.
* No wrong-theme flash: with every stylesheet held back 2.5 s the theme is already correct when `<body>` exists, 4 cases x 11
  pages in Chrome and WebKit (`flash-cross-*.json`, "flash" section).
* Choice made on the home control carries across all 11 pages (`flash-cross-*.json`, "cross").
* Before: production Before You Launch in WebKit iPhone 13 failing the same sequence (`before-prod-webkit-390-byl-*`: it stays Light
  with the device Dark).

Honest limits: iPhone Safari and Android Chrome were **emulated** (Playwright WebKit with the iPhone 13 profile; Chrome with
`emulate_media`). No physical device was available, so a real sunset switch on a phone is not yet observed.

## Guard that needs Ed's named approval

`tests/test_nav_v2.py::Budget.test_only_preview_files_changed_from_production` compares `git diff --name-only b9dec48`
to a named allowlist. No existing assertion was changed. For this branch to pass that guard, these five paths would
need to be added to `authorized`, with Ed's named approval:

* `theme_toggle.py`
* `ramp_map.py`
* `preview/ramp-finder/map/map.js`
* `tests/test_auto_theme_1202.py`
* `docs/AUTO_THEME_1202.md`

`byl_page.py` is already on the list. The suite is otherwise expected to be 0 failures / 0 errors / 2 skips once
those names are authorized. Until then the budget test fails, by design.

## Ed t667u Decision E: isolation and the 2 s poll (integration, Dec 2, 2026)

* **Isolation.** The live-follow code is now served only to requests carrying the preview cookie. `theme_toggle.BOOT`,
  `byl_page.THEME_JS` and the served `/ramp-finder/map/map.js` are byte-identical to `426e3e2` for every public request;
  the live variants are `theme_toggle.BOOT_LIVE`, `byl_page.THEME_JS_LIVE` and `ramp_map.map_js(True)`, chosen per request
  through the `theme_toggle.LIVE` context variable set in `server.py` from `_preview_ok()`. Tests
  `PublicThemeUnchangedT667u` and `PublicThemeServedT667u` pin both sides.
* **2 s poll: removed.** Measured cost was negligible (about 0.15 µs per check, about 0.3 ms CPU per hour), but it was not
  needed: in WebKit with the iPhone 13 profile the live variant followed Light -> Dark -> Light on every page through the
  change event plus `visibilitychange`, `focus` and `pageshow`. Without a timer the page does no periodic work at all.
  If a physical iPhone still misses a sunset switch while the page is open and foregrounded, the poll can return in the
  preview only; that is the one case this removal trades away (the next wake, focus or reload still corrects it).
* **Physical iPhone check still outstanding.** Emulated WebKit only; Ed's phone test on the preview link is the acceptance step.
