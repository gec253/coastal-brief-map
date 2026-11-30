# Manual emergency ad pause: ADS_FORCE_OFF (Ed t629u D5, authorized t630u)

- **Values that pause ads:** `1`, `true`, `yes` or `on` (case-insensitive). Any other value, or no value, does nothing.
- **It can only turn ads off.** Nothing about it can turn ads on.
- **Where it applies:**
  - `server.get_ads()` checks it on every call, before any cached decision is returned.
  - Every ad path reads `/api/ads` through `get_ads()`. That is the client in `app.js`; the Morning Brief has no ad slot.
- **It is never written to `data/ads.json`.** The automatic safeguard keeps evaluating and saving its own state underneath (`_get_ads_automatic`, byte-identical to the previous `get_ads`): warnings, the 12-hour post-warning hold, outage fail-closed and the 15-minute safe-cache rule.
- **What `/api/ads` shows while it's on:**
  - `adsOn: false`, `mode: "paused"`, `manualPause: true`, `pauseReason: "manual"`
  - an `automatic` object with the automatic adsOn, mode, pauseReason, hardPause and holdUntil
  - no secrets
- **Removing it:** eligibility goes back to depending only on the automatic safeguard, with the same warnings, hold and fail-closed state as if it had never been set.

## How Ed sets or clears it (not done by Scout or tests)
1. In Render, open the existing service (srv-dbqades9v7es73bhcr20) → Environment.
2. To pause, add `ADS_FORCE_OFF` = `1`. To resume automatic control, delete it or set it to `0`. Then save.
3. Render applies environment changes by restarting or redeploying the service. "Save and deploy" usually takes about 1–2 minutes. The old instance keeps serving until the new one is live, so the pause starts when the new instance is live.
4. `/api/ads` responses are cacheable for 60 s, and a page that already loaded an ad keeps it until it is reloaded. Allow about 2–3 minutes for the change to show everywhere. **This control is not instantaneous.**
   Ads already showing in a browser tab that is open stay on screen until that tab is reloaded or navigates away, because the page asked `/api/ads` before the change. Clearing the variable is the same: it takes effect only after the restart or redeploy, and then eligibility comes from the automatic safeguard alone. The flag can never turn ads on.
5. To check: `/api/ads` shows `pauseReason: "manual"` while it's on. After it's removed, it shows the automatic reason (`warning`, `hold`, `unknown`, or `null` when clear).
