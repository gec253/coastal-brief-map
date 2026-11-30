# One lunar illumination: local noon, America/New_York (Ed t629u D4, authorized t630u)

`brief_astro.moon_at_local_noon(date)` is the only lunar value shown.
- It uses Meeus ch. 48 at 12:00 local time in America/New_York on the ET calendar date (`local_date_et`).
- There is no network call.
- It returns name, percentage, fraction, waxing, `calculatedAt` (ISO with offset: -05:00 EST, -04:00 EDT) and the label "calculated for local noon (12:00 PM ET)".

| Surface | How it uses the shared value |
|---|---|
| Homepage and regional pages | `signature_helm.moon` was "now" and is now noon, labelled |
| Morning Brief | `for_region`, unchanged values. New records add `calculatedFor`, which shows the label. |
| Before You Launch | `byl_data.sun_moon` and `byl_page`, labelled |

- **Midnight:** the ET date decides. For example, 04:59Z on Dec 1 is still Nov 30.
- **Daylight saving:** both transition days resolve noon at the correct offset.
- **Historical briefs:** issued briefs render their stored values exactly. No label is added to records that didn't carry `calculatedFor`, and nothing is rewritten.
- **Regional dashboards:** `dashboard.js` shows no illumination value, only a sky icon (`sk-moon`), so it has nothing to recalculate. The legacy public homepage and the Signature Helm preview both render through `signature_helm.page`, so both use `signature_helm.moon`. Swell precision is documented separately in `docs/SWELL_PRECISION.md`.
