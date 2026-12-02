# Public all-clear wording (separate public release, not pushed)

Ed t674u item 2. Branch `fix/public-allclear-wording`, off production 7581971. **Wording only.**
Rollback target: 7581971.

## Why

Public pages check only marine and coastal zones (or one point on Falls Lake and Before You Launch), then said
"No NWS alerts right now". A Pender County river Flood Advisory (Burgaw, NE Cape Fear) was active at the same time.
A Clear now says what was checked and what was not. County and river coverage is the preview's job
(`feat/river-alerts-preview`) and is not part of this release.

## Rules kept

* No new fetches, no new county coverage, no CSS, no layout change beyond the added sentence.
* Unavailable stays distinct from Clear (`is-unknown`, "Alerts unavailable", Helm "Not yet confirmed" untouched).
* Active alerts render exactly as before; share descriptions still put active advisories first.
* Stored Morning Brief records are never read for rewriting or written. Only newly generated brief text and the live
  "Status now" box change. A stored brief renders its own stored words (`StoredBriefIsNeverRewritten`).
* Stored briefs keep their old share text too: the scoped share sentence is used only when the brief carries the new scoped line.
* The marine brief line "No NWS marine advisories for this area." and its share sentence are already scoped to marine advisories and are left as is.
* New brief clear lines still start with "No NWS", which `brief._adv_state` uses to classify them as clear.

## Wording

Coastal (marine and coastal zones): **No NWS marine or coastal alerts** / None right now for <zones>. River and inland county products are not checked here.
Point (Falls Lake, Jordan Lake, Neuse, BYL): **No NWS alerts at this point** / None right now at <place>. River gauges and counties elsewhere, including upstream, are not checked here.

See the PDF for the file:line before/after table. New tests: `tests/test_public_allclear_wording.py`.

## Rollback (updated Dec 2, Ed t677u)

The release is four commits on top of 7581971: a5bbf14 (code), 8fd46d5 (tests),
115fc75 (docs), 8a9d95e (guard amendments), plus this docs update.
To roll back, revert all release commits including the guard amendment commit
(`git revert --no-edit 7581971..HEAD`), confirm `git diff 7581971 HEAD` is empty,
run the full suite, and fast-forward push. Never force-push. Fallback: Render
manual deploy of 7581971.

## Known intermittent test (not weakened)

`test_spawn_places_particles_only_in_valid_uv_cells` (Wind Viewer particles)
uses Math.random and failed once during this release's runs, then passed on
three consecutive reruns. wind-lab.js is not touched by this release. The test
is left exactly as written; if it fails on a release candidate, rerun the suite
rather than editing it.

## Clear-state clamp amendment (Dec 2, Ed t678u)

The all-clear coverage sentence was clipped at 320px on `/dashboard` and `/lake`
by the existing three-line clamp on `.dash-alert .al-meta` (styles.css, Phase 3
layout-stability rule). 322e5b6 stays live; this is a narrowly scoped public
styles.css amendment on top of it.

What changed: one added rule, `.dash-alert.is-clear .al-meta`, sets
`display: block`, `-webkit-line-clamp: none`, `line-clamp: none`, and
`overflow: visible`. The shared `.dash-alert .al-meta` 3-line clamp is left
byte-identical, so Active warnings/advisories and Unavailable states keep the
same presentation as 322e5b6. No JavaScript change.

Rollback: revert the clear-clamp commits (code, tests, docs, and any later
approved guard amendment) so `git diff 322e5b6 HEAD` is empty, run the full
suite, and fast-forward push. Never force-push. Fallback: Render manual deploy
of 322e5b6.

## Clear-clamp guard amendment (Ed t680u)

Guard amendment commit follows the three clamp commits. Rollback reverts all of
them (`git revert --no-edit 322e5b6..HEAD`), confirm `git diff 322e5b6 HEAD` is empty,
suite, fast-forward. The intermittent wind particle test
(`test_spawn_places_particles_only_in_valid_uv_cells`, ~1 invalid particle of 4000
on rare runs) is documented for future maintenance and was not modified.
