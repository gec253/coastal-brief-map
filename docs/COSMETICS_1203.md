# Cosmetic corrections, 3 December 2026 (Ed t687u)

Local-only branch `fix/cosmetics-1203`, from production `e5b4798`. Not pushed, not deployed.

Two restrained corrections. No unrelated redesign. Wind calculations, source identifiers, timestamps, data-quality states and safeguards are unchanged.

## 1. Dark-mode Access card Source link

The Source link on the ramp Access card (Ramp details, class `a.lk2s`) is rendered by `byl_page.access_facts` and styled in `preview/before-you-launch/byl.css`. It is the only use of `.lk2s`.

Measured in headless Chrome with an iPhone user agent, the link sits on `section.card`, whose dark background is `--p1` `#0F2F47`.

| Theme | Foreground | Background | Contrast | Notes |
|-------|------------|------------|----------|-------|
| Dark, before | `#8CC9EA` (dark `--carolina`) | `#0F2F47` | **7.68:1** | Already met WCAG AA 4.5:1 |
| Dark, after | `#B3DDF5` | `#0F2F47` | **9.60:1** | Explicit dark-only rule; same family as dark `--pred` |
| Light (unchanged) | `#1D5381` (`--carolina`) | `#FFFDF8` (`--p1`) | **7.93:1** | The unscoped `.lk2s` rule is byte-identical to `e5b4798` |

The added rule is only:

```css
html.dark .lk2s,.dark .lk2s{color:#B3DDF5}
```

`byl_page.py` is unchanged, so Access card HTML is byte-identical to production.

## 2. Regional Wind Reference source information

Live for Emerald Isle (`baa-emerald-isle`, 19.3 mi E) and Gordon S. Myers at Cedar Point (`baa-gordon-s-myers-at-cedar-point`, 25.0 mi E) when KNJM is not fresh and NOAA CO-OPS 8656483 is.

The note previously restated the secondary observation time as “Observed 11:50 AM.” immediately above the source line, which already shows that time. The repeated clause is removed. Everything required stays visible:

- Station distance remains prominent in the note (“Measured at Beaufort, Duke Marine Lab, 25.0 mi E of this ramp, at the east end of Bogue Sound.”).
- Observation time remains on the source line (“NOAA CO-OPS 8656483 · 11:50 AM”).
- The disclosure remains in the banner: “Local wind is unavailable. This reading was not measured at the ramp.”
- KNJM’s last observation time, the official NOAA CO-OPS link, and the station identifier are unchanged.

Before (Cedar Point example):

> Measured at Beaufort, Duke Marine Lab, 25.0 mi E of this ramp, at the east end of Bogue Sound. Observed 11:50 AM. Bogue Field MCALF (KNJM) last observed 10:44 AM.

After:

> Measured at Beaufort, Duke Marine Lab, 25.0 mi E of this ramp, at the east end of Bogue Sound. Bogue Field MCALF (KNJM) last observed 10:44 AM.

The primary-fresh path (“Measured at the station, not at the ramp.”) is untouched. Layout, `src_d`, and the official source link are unchanged.

## Public routes

These surfaces are public when `PUBLIC_BYL` is on (activated Ed t599u for the two exception ramps; public BYL itself Ed t584u).

Routes whose **bytes or dark-mode painting** change:

- `/before-you-launch/byl.css` — the one added dark-mode rule. Served to every public Before You Launch page.
- `/before-you-launch/baa-emerald-isle` and `/before-you-launch/baa-gordon-s-myers-at-cedar-point` — HTML changes only when the Regional Wind Reference card is active (the de-duplicated note). Other states (local KNJM reading, both unavailable) are byte-identical to `e5b4798`.
- Every other `/before-you-launch/...` page is HTML-identical to `e5b4798`. In dark mode the Access card Source link uses the new color because they share `byl.css`.

All other public routes (`/`, `/wind`, `/radar`, `/ramps`, `/brief`, regional dashboards, assets other than `byl.css`) are byte-identical to `e5b4798`. With `PUBLIC_BYL` off, no public route changes (Before You Launch stays 404).

Cookie-gated `/preview/before-you-launch/...` pages pick up the same CSS and, on the two exception ramps, the same note.

## Tests

`tests/test_cosmetics_1203.py` pins the contrast values, the unchanged light-mode rule, the de-duplicated note, the three required elements, both ramp distances, and that the `byl_data.py` diff is only the note. Existing tests are not edited.

## Guard amendment required (not applied)

`tests/test_nav_v2.py`, test `Budget.test_only_preview_files_changed_from_production`, compares `git diff --name-only b9dec48`. The allowlist already names `byl_data.py`, `preview/before-you-launch/byl.css`, and `docs/BEFORE_YOU_LAUNCH.md`. It does **not** name the new test or this document.

- **File:** `tests/test_nav_v2.py`
- **Test:** `Budget.test_only_preview_files_changed_from_production`
- **Old expectation:** the `authorized` set does not include `tests/test_cosmetics_1203.py` or `docs/COSMETICS_1203.md`.
- **New expectation:** add exactly these two names, and no others:

```python
"tests/test_cosmetics_1203.py",  # Ed t687u: dark Access Source contrast and Regional Wind Reference source de-dupe
"docs/COSMETICS_1203.md",
```

No existing test or guard was edited on this branch. This amendment is recorded for owner approval by name before a push.

## Rollback

Revert-based fast-forward only: `git revert` the cosmetics commits back to `e5b4798`, confirm an empty diff against that SHA, run the full suite, then fast-forward push. Do not force-push.
