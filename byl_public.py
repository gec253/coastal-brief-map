"""Public Before You Launch release (Ed t584u). Inert unless PUBLIC_BYL is on.

With the flag off nothing here changes a response: /before-you-launch is not routed (plain 404 like any
unknown path), Find a Ramp keeps its wording and links, and the sitemap is unchanged. The cookie-gated
/preview/before-you-launch environment is separate and never uses this cache or these headers.
"""
from __future__ import annotations

import json
import threading
import time

import launch_flags

FLAG = "PUBLIC_BYL"
BASE = "/before-you-launch"

# Short-duration caching. Pending (still loading) JSON is never cached anywhere.
HTML_TTL = 300      # page shell only (skeleton cards, computed sun times); readings arrive by JSON
JSON_TTL = 15       # complete readings: every card keeps its own source and observation time
ASSET_TTL = 3600    # byl.css, byl.js
# Rate limits (reuse server._rate_limit / SlidingWindowLimiter).
PER_IP_LIMIT, PER_IP_WINDOW = 180, 60        # one page view is about 25 requests (shell, assets, polls)
ASSEMBLE_LIMIT, ASSEMBLE_WINDOW = 600, 60    # all clients together: uncached JSON assembles per minute

OLD_WORDING = "Status not stated"
NEW_WORDING = "Access status unverified"


def on() -> bool:
    """Opt-in only: 1, true, on or yes. Unset, empty, 0, false or off is off."""
    return launch_flags.flag_on(FLAG)


def is_path(path: str) -> bool:
    return path == BASE or path.startswith(BASE + "/")


_IDS: list = []


def supported_ids() -> frozenset:
    if not _IDS:
        import byl_data
        _IDS.append(frozenset(byl_data.load_sites()))
    return _IDS[0]


def sitemap_paths() -> list:
    return [BASE] + [f"{BASE}/{i}" for i in sorted(supported_ids())]


def cache_control(path: str, ctype: str, body: bytes) -> str | None:
    """Public Cache-Control for a 200 response, or None for "do not cache" (no-store)."""
    if path.endswith((".css", ".js")):
        return f"public, max-age={ASSET_TTL}"
    if ctype.startswith("application/json"):
        try:
            if json.loads(body).get("pending"):
                return None
        except Exception:
            return None
        return f"public, max-age={JSON_TTL}"
    if ctype.startswith("text/html"):
        return f"public, max-age={HTML_TTL}"
    return None


class MicroCache:
    """Server-side cache for public responses only, keyed by public path. Bounded: 79 pages x 2 + index + 2 assets."""

    def __init__(self, max_items: int = 400):
        self._d: dict = {}
        self._lock = threading.Lock()
        self._max = max_items

    def get(self, key, now=None):
        now = time.time() if now is None else now
        with self._lock:
            hit = self._d.get(key)
            if hit and hit[0] > now:
                return hit[1]
            self._d.pop(key, None)
            return None

    def put(self, key, value, ttl: int, now=None):
        now = time.time() if now is None else now
        with self._lock:
            if len(self._d) >= self._max:
                self._d.clear()
            self._d[key] = (now + ttl, value)

    def clear(self):
        with self._lock:
            self._d.clear()


CACHE = MicroCache()


def ttl_for(cc: str | None) -> int:
    if not cc:
        return 0
    return int(cc.rsplit("=", 1)[1])


# ---------- Find a Ramp integration (only with the flag on)
ENTRY_CSS = ('<style>.byl-entry{display:flex;align-items:center;gap:12px;margin:12px 0 16px;padding:12px 14px;min-height:44px;'
             'border:2px solid var(--brass,#B08D57);border-radius:12px;background:var(--card,#fff);color:var(--ink,#071C29);text-decoration:none}'
             '.byl-entry b{display:block;font-family:var(--f-display,Georgia,serif);font-size:1.08rem;color:var(--ink,#071C29)}'
             '.byl-entry span{display:block;font-size:.9rem;color:var(--muted,#55606a)}.byl-entry .go{margin-left:auto;font-size:1.4rem;color:var(--brass-ink,#7a5d2e)}'
             '.byl-entry:focus-visible{outline:3px solid var(--brass,#B08D57);outline-offset:2px}</style>')


def list_banner(n: int) -> str:
    return (ENTRY_CSS + f'<a class="byl-entry" href="{BASE}" data-byl="index"><span><b>Before you launch</b>'
            f'<span>Water readings, forecasts and official warnings for {n} supported ramps, each with its source and time. '
            'Not every ramp is covered.</span></span><span class="go" aria-hidden="true">&rsaquo;</span></a>')


def detail_entry(rid: str) -> str:
    return (ENTRY_CSS + f'<a class="byl-entry" href="{BASE}/{rid}" data-byl="ramp"><span><b>Before you launch at this ramp</b>'
            '<span>Water readings, forecast, wind and official warnings, each with its source and time.</span></span>'
            '<span class="go" aria-hidden="true">&rsaquo;</span></a>')


def decorate_ramps(path: str, ctype: str, body: bytes) -> bytes:
    """Flag-on only (the caller checks). Standardize the access wording and add BYL entry points:
    one banner on the /ramps list and one link on each of the 79 supported ramp pages, nowhere else."""
    if not isinstance(body, (bytes, bytearray)):
        return body
    text = body.decode("utf-8")
    text = text.replace(OLD_WORDING, NEW_WORDING)
    if ctype.startswith("text/html"):
        p = path.rstrip("/") or "/ramps"
        ids = supported_ids()
        if p == "/ramps":
            i = text.find('<p class="lead">')
            j = text.find("</p>", i) if i >= 0 else -1
            if j >= 0:
                text = text[:j + 4] + list_banner(len(ids)) + text[j + 4:]
        elif p.startswith("/ramps/"):
            rid = p[len("/ramps/"):]
            marker = '<p class="rf-disclaimer">'
            if rid in ids and marker in text:
                text = text.replace(marker, detail_entry(rid) + marker, 1)
    return text.encode("utf-8")
