# Morning Brief consistency preview (Ed t667u, December 2, 2026)

Private, cookie-gated preview of recommendations 1–6. Public `/brief` and every
public page stay byte-identical to production (426e3e2). Recommendation 7
(raising Morning Brief in the Helm menu) is not in this work.

## Route

- `/preview/brief-consistency?region=crystal-coast|hatteras|falls-lake`
- `/preview/brief-consistency/chrome.css`

404 without the preview cookie. Responses are `noindex`, `Cache-Control:
no-store`, and `Vary: Cookie`. A card on the private `/preview` index links here.

The handler copies the public brief pipeline (`brief.get`, `brief.page`,
Folio paint, polish, then the same nav and theme paint public `/brief` already
receives), then `brief_consistency.apply()` adds presentation-only chrome.
`apply()` is idempotent and never writes archives.

## What changes (preview only)

1. A navy site footer with the motto, license links, credits, the safety note,
   and a quiet “Send feedback” text link (no mid-page chip, no floating button).
   The footer, preview banner, theme control and feedback dialog are hidden in
   print.
2. Theme-control *styling* only: the existing segmented Light / Dark / Auto
   control stays beside Print. Typography, 44 px targets and a brass selected
   state match the Helm candidate. Theme logic is unchanged (`theme_toggle.py`
   is not modified; that work lives on `fix/auto-theme`).
3. The newspaper nameplate is kept. The motto lives in the footer, not in the
   masthead.
4. Section kickers and glance numerals are not restyled.
5. Print contrast for the selected region pill: ink fill, white type,
   `print-color-adjust: exact`, scoped to `html[data-brief-consistency]` so it
   beats the public `brief.css` print rule that was washing the pill out.
6. Shared navy, Carolina blue, ivory and brass tokens. `--page` and `--ink`
   are not pinned on the unscoped preview rule, so dark theme keeps the Brief’s
   own values (light ink on a dark page). The Helm page gradient is not imported.
   Print still uses the Brief’s flat light page.

## What is not changed

`brief.py`, `brief.css`, `styles.css`, `theme_toggle.py`, `nav_v2.py`,
`feedback.py`, `brief_preview.py`, `brief_strings.py`, stored historical briefs,
and `data/ads.json`.

## Isolation

Public routes never call `brief_consistency.apply()`. The preview CSS is not
linked from public pages. New tests in `tests/test_brief_consistency_preview.py`
assert the gate, the public absence of preview markers, editorial preservation,
the print rule, and that those protected sources still match 426e3e2.

## Allowlist

`tests/test_nav_v2.py` (`test_only_preview_files_changed_from_production`)
allows only a named set of files to differ from `b9dec48`. This preview adds
four files that are not yet on that list and will need Ed’s named approval
before the guard can pass:

- `brief_consistency.py`
- `preview/brief-consistency/chrome.css`
- `tests/test_brief_consistency_preview.py`
- `docs/BRIEF_CONSISTENCY_PREVIEW.md`

`server.py` is already on the allowlist. No existing test assertion was edited.
