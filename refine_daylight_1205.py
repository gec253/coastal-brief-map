"""Ed t744u (Dec 5, 2026), CBS-117: Daylight instrument. Release 2 (Ed t762u/t765u, Dec 6 2026): public too.

server.py calls apply() on the cookie-gated /preview/helm-phase1 home route and on public "/" (every public
region and bare "/", through server._refine_step, so a failure skips only this instrument).
  default          the Daylight instrument, placed in Conditions at a Glance immediately above the
                   Tide & Light (salt) or Sun & Moon (fresh) chart, plus the tide-chart tick clip fix
  ?daylight=off    the page without either change, for comparison

Sunrise and sunset come from brief_astro.sun_times (NOAA solar equations, computed locally), the same call
signature_helm.ribbon makes, at the region's anchor in data/regions.json and on the America/New_York date of
"now". If the result disagrees with the chart's own "Sunrise … · Sunset …" line, or anything is missing, the
instrument is not shown. Nothing is invented and no data logic changes. Region-generic: any region page that
has the chart (including Cape Fear's private preview) inherits it."""
from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import brief_astro

E = lambda s: html.escape(str(s), False)  # noqa: E731
ET = brief_astro.ET
_WD = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_REGIONS = Path(__file__).resolve().parent / "data" / "regions.json"


# ------------------------------------------------------------------ data (existing calculation only)

def anchor(rid: str) -> dict | None:
    """The region's official anchor from data/regions.json, as the page payload uses it."""
    try:
        for r in json.loads(_REGIONS.read_text(encoding="utf-8")).get("regions", []):
            if r.get("id") == rid:
                a = r.get("anchor") or {}
                if isinstance(a.get("lat"), (int, float)) and isinstance(a.get("lon"), (int, float)):
                    return {"label": a.get("label") or r.get("name") or rid, "lat": float(a["lat"]), "lon": float(a["lon"])}
    except (OSError, ValueError):
        return None
    return None


def clock(dt: datetime) -> tuple[str, str]:
    """('6:59', 'AM') in Eastern Time."""
    d = dt.astimezone(ET)
    return "%d:%02d" % ((d.hour % 12) or 12, d.minute), ("AM" if d.hour < 12 else "PM")


def date_label(on: date) -> str:
    return "%s, %s %d · Eastern Time (ET)" % (_WD[on.weekday()], on.strftime("%b"), on.day)


def zone_note(dt: datetime) -> str:
    """EST or EDT as that instant has it, so the reader can tell through a DST change."""
    d = dt.astimezone(ET)
    off = d.utcoffset()
    hours = int(off.total_seconds() // 3600) if off is not None else -5
    name = "Eastern Daylight Time" if d.dst() else "Eastern Standard Time"
    return "%s (UTC−%d)" % (name, abs(hours))


def reading(rid: str, now: datetime | None = None) -> dict | None:
    """Today's (America/New_York date of now) sunrise and sunset for the region, or None."""
    a = anchor(rid)
    if not a:
        return None
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    on = now.astimezone(ET).date()
    s = brief_astro.sun_times(a["lat"], a["lon"], on)
    if not s:
        return None
    return {"rid": rid, "place": a["label"], "date": on, "sunrise": s["sunrise"], "sunset": s["sunset"]}


# ------------------------------------------------------------------ illustrations (inline SVG, no assets)

def _sun_svg(kind: str) -> str:
    rise = kind == "rise"
    rays = "".join('<line x1="40" y1="34" x2="%.1f" y2="%.1f"/>' % (40 + 23 * c, 34 + 23 * s)
                   for c, s in ((-1, 0), (-.87, -.5), (-.5, -.87), (0, -1), (.5, -.87), (.87, -.5), (1, 0)))
    arrow = ('<path d="M40 5 l-5 6 h3.2 v6 h3.6 v-6 H45Z" class="dl-ar"/>' if rise else
             '<path d="M40 18 l-5 -6 h3.2 v-6 h3.6 v6 H45Z" class="dl-ar"/>')
    return ('<svg class="dl-svg dl-%s" viewBox="0 0 80 50" aria-hidden="true" focusable="false">'
            '<g class="dl-rays">%s</g><path d="M26 34 a14 14 0 0 1 28 0Z" class="dl-sun"/>'
            '<line x1="6" y1="34.5" x2="74" y2="34.5" class="dl-hz"/>'
            '<path d="M16 40 h14 M36 40 h10 M52 40 h12 M24 45 h10 M42 45 h14" class="dl-wv"/>%s</svg>') % (
        "rise" if rise else "set", rays, arrow)


SVG_RISE, SVG_SET = _sun_svg("rise"), _sun_svg("set")


def instrument(r: dict) -> str:
    rh, ra = clock(r["sunrise"])
    sh, sa = clock(r["sunset"])
    label = "Daylight, %s. Sunrise %s %s, sunset %s %s, Eastern Time, at %s." % (
        date_label(r["date"]).split(" · ")[0], rh, ra, sh, sa, r["place"])
    half = ('<div class="dl-half dl-h-%s">%s<p class="dl-k">%s</p>'
            '<p class="dl-t"><time datetime="%s">%s<small>%s</small></time></p></div>')
    return ('<section class="dl-inst" id="daylight" role="group" aria-label="%s">'
            '<div class="hp3-zone-h"><p class="kicker">Daylight</p><span class="hp3-tag dl-tag">Calculated</span></div>'
            '<p class="dl-date">%s</p><div class="dl-pair">%s%s</div>'
            '<p class="src dl-src">Calculated for %s · NOAA solar equations · %s</p></section>') % (
        E(label), E(date_label(r["date"])),
        half % ("rise", SVG_RISE, "Sunrise", r["sunrise"].isoformat(timespec="minutes"), rh, ra),
        half % ("set", SVG_SET, "Sunset", r["sunset"].isoformat(timespec="minutes"), sh, sa),
        E(r["place"]), E(zone_note(r["sunrise"])))


# ------------------------------------------------------------------ page edits

_SEL = re.compile(r'<option value="([a-z0-9-]{1,40})" selected>')
_RBSUN = re.compile(r'<span class="rb-sun">Sunrise (?:[A-Z][a-z]{2} )?(\d{1,2}:\d{2}) (AM|PM) ET · Sunset (?:[A-Z][a-z]{2} )?(\d{1,2}:\d{2}) (AM|PM) ET</span>')
_RIBBON = '<div class="hp3-ribbon">'
_TICK = re.compile(r'(<div class="rb-ticks" aria-hidden="true">)([\s\S]*?)(</div>)')
_CENTER = re.compile(r'style="left:(\d{1,3}(?:\.\d+)?)%;transform:translateX\(-50%\)"')
EDGE = 20.0   # percent of the strip within which a centred label is eased toward the edge


def tick_shift(pct: float) -> float:
    """translateX percentage that keeps a label anchored at left:pct% inside the strip. Centred (-50) in the
    middle; eased linearly to 0 at the left edge and -100 at the right edge, so a label never extends past
    either end while it stays at its own time (continuous, no jump)."""
    p = min(max(float(pct), 0.0), 100.0)
    if p < EDGE:
        return -50.0 * p / EDGE
    if p > 100.0 - EDGE:
        return -50.0 - 50.0 * (p - (100.0 - EDGE)) / EDGE
    return -50.0


def fix_ticks(text: str) -> str:
    """Clip fix (Ed t736u/t744u): the '↑ Sat 6:59 AM' sunrise tick at 390 px ran ~3 px past the strip."""
    def one(m):
        pct = float(m.group(1))
        sh = tick_shift(pct)
        if sh == -50.0:
            return m.group(0)
        return 'style="left:%s%%;transform:translateX(%.1f%%)"' % (m.group(1), sh)
    return _TICK.sub(lambda t: t.group(1) + _CENTER.sub(one, t.group(2)) + t.group(3), text, count=1)


def region_of(text: str) -> str:
    m = _SEL.search(text)
    return m.group(1) if m else ""


def daylight_apply(text: str, now: datetime | None = None) -> str:
    i = text.find(_RIBBON)
    rid = region_of(text)
    m = _RBSUN.search(text)
    if i < 0 or not rid or not m:
        return text   # no chart, or sun times unavailable: nothing is shown
    r = reading(rid, now)
    if not r:
        return text
    if (clock(r["sunrise"]), clock(r["sunset"])) != ((m.group(1), m.group(2)), (m.group(3), m.group(4))):
        return text   # never show times that disagree with the chart's own line
    return text[:i] + instrument(r) + text[i:]


DAYLIGHT_CSS = """
.dl-inst{padding:12px 14px 12px;border-top:1px solid var(--hair);min-width:0}
/* Ed t748u: heading uses the shared .hp3-zone-h .kicker rule (same as Tide):
   600 13px Barlow Condensed, letter-spacing .12em, uppercase, color var(--ink2). */
.dl-date{margin:4px 0 0;font:600 13px/1.3 "Barlow Condensed",sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--brass-ink)}
.dl-pair{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px}
.dl-half{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:auto auto;column-gap:10px;align-items:center;
  padding:8px 10px;border:1px solid var(--hair);border-radius:10px;background:var(--p1);min-width:0}
.dl-svg{grid-row:1/span 2;width:56px;height:auto;display:block}
.dl-k{margin:0;font:600 12px "Barlow Condensed",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--ink2)}
.dl-t{margin:0;line-height:1}
.dl-t time{font:700 38px/1 "Barlow Condensed",sans-serif;font-variant-numeric:tabular-nums;color:var(--ink);white-space:nowrap}
.dl-t small{font-size:17px;font-weight:600;margin-left:3px;letter-spacing:.04em;color:var(--ink2)}
.dl-src{margin:8px 0 0;font-size:12.5px;line-height:1.4;color:var(--ink2)}
.dl-rays line{stroke:#D9A441;stroke-width:2.2;stroke-linecap:round}
.dl-sun{fill:#F2B544;stroke:#B9781D;stroke-width:1.2}
.dl-set .dl-rays line{stroke:#D9773F}.dl-set .dl-sun{fill:#EE8A4A;stroke:#A9521F}
.dl-hz{stroke:var(--ink);stroke-width:2;stroke-linecap:round}
.dl-wv{fill:none;stroke:var(--carolina);stroke-width:1.8;stroke-linecap:round;opacity:.8}
.dl-ar{fill:var(--brass-ink)}
html[data-theme="dark"] .dl-sun,html.dark .dl-sun{fill:#F6C25A;stroke:#F6C25A}
html[data-theme="dark"] .dl-set .dl-sun,html.dark .dl-set .dl-sun{fill:#F29A5E;stroke:#F29A5E}
html[data-theme="dark"] .dl-half,html.dark .dl-half{background:rgba(7,28,41,.55)}
@media (max-width:359px){.dl-t time{font-size:32px}.dl-svg{width:46px}}
@media (min-width:768px){.dl-pair{max-width:640px}.dl-t time{font-size:44px}.dl-svg{width:64px}}
@media (min-width:1200px){html[data-helm-p3="home"] .sh3-panel-fresh>.dl-inst{grid-column:1/-1;grid-row:4}
  html[data-helm-p3="home"] .sh3-panel-fresh>.hp3-ribbon{grid-row:5}}
"""


def _inject(text: str, tag: str) -> str:
    text = text.replace("</head>", '<style id="refine-daylight">%s</style>\n</head>' % DAYLIGHT_CSS, 1)
    return re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>Ed t744u: %s</b> · " % E(tag), text, count=1)


def apply(data: bytes, q: dict, now: datetime | None = None) -> bytes:
    """Never raises: on any failure the page is returned unchanged."""
    try:
        if ((q.get("daylight") or [""])[0] or "").strip().lower() in ("off", "0", "no"):
            return data
        text = data.decode("utf-8")
        t2 = fix_ticks(daylight_apply(text, now))
        if t2 == text:
            return data
        return _inject(t2, "Daylight instrument (CBS-117)").encode("utf-8")
    except Exception:
        return data
