# Signature Helm Phase 1 (private preview)

29 November 2026. Ed t605u. Shared masthead, navigation, typography, theme
styling and foundational visual tokens, behind the existing preview cookie.

## Route

Cookie-gated, noindex, no-store, `Vary: Cookie`. 404 without the preview
cookie. Public `/`, `/wind`, `/radar` and `/before-you-launch` are not
rewritten.

- `/preview/helm-phase1` — public Signature Helm homepage (saltwater default)
  with Phase 1 chrome. `?region=` selects an area, including freshwater.
- `/preview/helm-phase1/before-you-launch` — public Before You Launch index
  with the same chrome.
- `/preview/helm-phase1/before-you-launch/<ramp-id>` — a public ramp page
  with the same chrome. Official notices, readings and the Directions bar
  are unchanged.
- `/preview/helm-phase1/chrome.css` — Phase 1 tokens and masthead CSS.

Unlock from `/preview?key=…` as with other private previews, then open the
Phase 1 card.

## What this phase does and does not do

Does: one namespaced masthead (logo, “The Coastal Brief”, motto), section
navigation (Wind → `/wind`, Radar → `/radar`, Find a Ramp → `/ramps`, Before
You Launch in the full menu), refined tokens, navy-to-deep-Carolina-blue
dark theme, typography, 44 px targets, skip links, and the existing Light /
Dark / Auto theme system (`coastalBrief.theme`).

Does not: rebuild Conditions at a Glance, the four tool tiles, the hourly
wind strip, the photographic strip, or the two-lane seas and swell scale.
Those are later phases. No production homepage replacement.

## Baseline

Built from production commit `5e21475`. Do not push until Ed has approved
any frozen-file guard allowlist additions required for the new files.
