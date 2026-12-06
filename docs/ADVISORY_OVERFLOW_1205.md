# Advisory overflow on narrow phones (Ed t748u)

Branch `fix/advisory-overflow-1205` from production `9b06c2e`. **Not pushed.**

A narrowly scoped wrap correction for the Helm official-notice time line. Warning
content, terminology and prominence are unchanged. Independently reversible:
two CSS rules in `preview/helm/helm.css` (inlined on public `/` and preview Helm).

## Root cause

`preview/helm/helm.css` set `white-space:nowrap` on `.t` and `.haz-rows .t`. That
span holds the official time/meta line.

On public Helm the line is short (`until 11:00 AM ET`) and does not overflow at
supported phone widths.

On the gated Helm preview, river-alert wording is
`In effect · Issued <date> · Expires <date>`. Freshwater first paint
(`Checking NWS alerts…`) makes `river_alerts.apply_helm` return before it can
inject its preview-only wrap CSS (`#rv-css`, Ed t674u). After readings load, the
page swaps `#helm` and does not copy that `<head>` style. The long nowrap line
then runs past the viewport. At 390 CSS px, light theme, a same-day Dense Fog
Advisory issued/expires line extended **8.5 px** past the right edge (a next-day
Flood Advisory was **5.5 px** past). The same nowrap also overflowed warnings,
watches, advisories, statements and river products whenever the meta line was
long, in both themes.

## Fix

In `preview/helm/helm.css` only:

* `.t` and `.haz-rows .t`: `white-space:normal; overflow-wrap:anywhere; min-width:0`
* `.haz-rows .ie` (LAND / MARINE / RIVER and status badges): still `white-space:nowrap`

No ellipsis, line-clamp, hidden overflow, or font shrink. Markup and alert
wording are unchanged.

## Measurements (headless Chrome, fixture alerts, ads.json restored)

Viewports: 320, 360, 375, 390, 414, 430. Themes: light and dark. Overflow is
`span.t` bounding-box right minus viewport width, or `#hazards` scrollWidth −
clientWidth when the box itself overflowed.

| Surface | Case | Width | Theme | Before (past / inner) | After |
|---|---|---:|---|---|---|
| Preview (issued line, no `#rv-css`) | Dense Fog Advisory, expires today | 390 | light/dark | 8.5 px past; box 21 px | 0 |
| Preview | Dense Fog Advisory, expires Sunday | 390 | light/dark | 12 px past; box 24 px | 0 |
| Preview | Dense Fog Advisory, expires today | 320 | both | 78.5 px past; box 91 px | 0 |
| Preview | Flood Advisory (river) | 390 | both | 5.5 px past; box 18 px | 0 |
| Preview | Tornado Warning | 390 | both | 2.1 px past; box 14 px | 0 |
| Public `/` | Dense Fog Advisory `until 11:00 AM ET` | 320–430 | both | 0 | 0 |
| Public `/` | Same advisory `until Sun 10:00 AM ET`; Freeze Watch; Special Weather Statement; Areal Flood Advisory; Severe Thunderstorm Warning | 390 (and 320 where shot) | both | 0 | 0 |

After the change, every issued/expires string was still present in full. Public
short-form layout at 390 light was visually unchanged.

Live public Falls Lake on 5 Dec 2026 (real same-day Dense Fog Advisory,
`until 11:00 AM ET`) also measured 0 overflow at all six widths in both themes.

Salt-region fixture pages did not paint `#hazards` in this harness (unrelated
region-picker links in a horizontal strip were already wider than the phone;
not part of this correction).

## Commits (do not push)

* `bb669c8` code: wrap the Helm hazard time line
* `dbfbac6` tests: `tests/test_advisory_overflow_1205.py`
* (docs: this file, next commit)

## Rollback

Revert only the code commit to restore production CSS:

```
git revert --no-edit bb669c8
```

Fast-forward only. Never force-push or `reset --hard`.

## Preview-only alternative

A smaller preview-only change would inject `river_alerts.HELM_CSS` even when
first paint still says `Checking NWS alerts…`, so the post-load swap inherits
the wrap rules. That would not change public `helm.css`. It would not make
public pages safe if a longer official time line appears there later.

## Protected-test authorization still needed

This public CSS file, plus the new test and docs files, are **not** on the
allowlists. Do not amend those tests without Ed's named authorization. Needed:

* `test_cosmetics_1203.Isolation.test_only_expected_application_files_differ_from_e5b4798`
* `test_nav_v2.Budget.test_only_preview_files_changed_from_production`

Add exactly:

* `preview/helm/helm.css`
* `tests/test_advisory_overflow_1205.py`
* `docs/ADVISORY_OVERFLOW_1205.md`

## Review shots

`/workspace/advisory-1205-review/shots/before/` and `.../shots/after/`, plus
live reference shots in `.../shots/live/`. Metrics: `measure_before.json`,
`measure_after.json`, `measure_live.json`.
