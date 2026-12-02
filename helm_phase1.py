"""Signature Helm Phase 1 (Ed t605u, 29 Nov 2026). PRIVATE PREVIEW.

Shared masthead, navigation, typography, theme styling and foundational visual
tokens, applied only on cookie-gated /preview/helm-phase1 routes. Public "/",
"/wind", "/radar" and "/before-you-launch" are never rewritten: this module is
not imported on those paths' success path except as a sibling of other preview
handlers, and apply() is only called from the preview route.

Presentation only. Conditions data, station assignments, official warnings,
advertising pause logic and privacy/preview protections are unchanged.
"""
from __future__ import annotations

import html
import json
import math
import re
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
ROUTE = "/preview/helm-phase1"
CSS_HREF = "/preview/helm-phase1/chrome.css"
CSS_FILE = ROOT / "preview" / "helm-phase1" / "chrome.css"
BYL_PREFIX = ROUTE + "/before-you-launch"
PUBLIC_BYL = "/before-you-launch"
MARKER = b"data-helm-phase1"

_RID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRESH = ("falls-lake", "jordan-lake", "neuse-river", "cape-fear-river")

_ICO_SUN = (
    '<svg class="hp1-ico" viewBox="0 0 18 18" aria-hidden="true" focusable="false">'
    '<circle cx="9" cy="9" r="3"/><path d="M9 2v2M9 14v2M2 9h2M14 9h2M4 4l1.5 1.5'
    'M12.5 12.5L14 14M14 4l-1.5 1.5M4 14l1.5-1.5"/></svg>'
)
_ICO_MENU = (
    '<svg class="hp1-ico" viewBox="0 0 18 18" aria-hidden="true" focusable="false">'
    '<path d="M3 5h12M3 9h12M3 13h12"/></svg>'
)


def _esc(s, quote: bool = True) -> str:
    return html.escape(str(s or ""), quote=quote)


def css_bytes() -> bytes:
    return CSS_FILE.read_bytes()


def _rid(query: str) -> str:
    rid = ((parse_qs(query or "").get("region") or [""])[0] or "").strip().lower()
    return rid if (_RID.match(rid) and len(rid) <= 40) else ""


def _brief_on() -> bool:
    try:
        import site_chrome
        return bool(site_chrome.brief_on())
    except Exception:
        return False


def _ramps_on() -> bool:
    try:
        import launch_flags
        return bool(launch_flags.ramps_public())
    except Exception:
        return False


def _wb_on() -> bool:
    try:
        import launch_flags
        return bool(launch_flags.whats_biting_public())
    except Exception:
        return False


def _byl_on() -> bool:
    try:
        import byl_public
        return bool(byl_public.on())
    except Exception:
        return False


def _brief_href(rid: str) -> str:
    try:
        import site_chrome
        target, _ok = site_chrome.brief_target(rid or None)
        return "/brief?region=%s" % target
    except Exception:
        return "/brief?region=%s" % (rid or "crystal-coast")


def _ramps_href(rid: str) -> str:
    try:
        import folio_entry
        return folio_entry.ramps_entry(rid or None)[0]
    except Exception:
        return "/ramps?region=%s" % rid if rid else "/ramps"


def _reports_href(rid: str) -> str:
    if rid:
        return "/reports/%s" % rid
    return "/reports"


def _home_href(rid: str = "") -> str:
    return "%s?region=%s" % (ROUTE, rid) if rid else ROUTE


def _balanced(data: bytes, start: int, tag: bytes) -> int:
    """Index just after the closing tag that balances the opener at start."""
    open_t, close_t = b"<" + tag, b"</" + tag + b">"
    i = data.find(open_t, start)
    if i < 0:
        return -1
    depth, k = 0, i
    while True:
        o = data.find(open_t, k + 1)
        c = data.find(close_t, k + 1)
        if c < 0:
            return -1
        if 0 <= o < c:
            depth += 1
            k = o
            continue
        if depth == 0:
            return c + len(close_t)
        depth -= 1
        k = c


def _is_fresh(rid: str) -> bool:
    return rid in FRESH


def _current_section(path: str, rid: str) -> str:
    p = (path or "").rstrip("/") or "/"
    if p.startswith(BYL_PREFIX) or p.startswith(PUBLIC_BYL):
        return "byl"
    if p in ("/", ROUTE) or p + "/" == ROUTE + "/":
        return "fresh" if _is_fresh(rid) else "salt"
    return ""


def wide_items(rid: str, fresh: bool, current: str) -> list[tuple[str, str, bool]]:
    """Primary row shown from 1100 px. Destinations match the live Signature Helm row, plus BYL in the menu only."""
    salt = _home_href("crystal-coast")
    fr = _home_href("falls-lake")
    return [
        ("Saltwater", salt, current == "salt"),
        ("Freshwater", fr, current == "fresh"),
        ("Wind", "/wind", False),
        ("Radar", "/radar", False),
        ("Reports", "/reports" if _wb_on() else "#fishing", current == ""),
    ]


def menu_items(rid: str, fresh: bool, current: str, *, byl_back: tuple[str, str] | None = None) -> list[tuple[str, str, str]]:
    """(kind, href or '', label). kind is 'a' or 'feedback'. Every live destination is kept; BYL is added."""
    items: list[tuple[str, str, str]] = [
        ("a", _home_href("crystal-coast"), "Conditions · Saltwater"),
        ("a", _home_href("falls-lake"), "Conditions · Freshwater"),
    ]
    if byl_back:
        items.append(("a", byl_back[0], byl_back[1]))
    if _ramps_on():
        items.append(("a", _ramps_href(rid), "Find a Ramp"))
    # Always listed in this preview: Ed t605u, a full-menu destination.
    items.append(("a", BYL_PREFIX, "Before You Launch"))
    if fresh:
        items.append(("a", "/lake?region=%s#fw-fc" % (rid or "falls-lake"), "Forecasts"))
        items.append(("a", "/lake?region=%s" % (rid or "falls-lake"), "Lake & River Gauges"))
    else:
        dash = "/dashboard?region=%s" % (rid or "crystal-coast")
        items += [
            ("a", dash + "#tide-search", "Tide Charts"),
            ("a", dash + "#forecast", "Forecasts"),
            ("a", dash + "#map-chart", "Nautical Charts"),
        ]
    if current != "byl":
        items.append(("a", "#rp", "Choose your water"))
    if _brief_on():
        items.append(("a", _brief_href(rid), "Morning Brief"))
    items += [
        ("a", "/wind", "Wind Viewer"),
        ("a", "/radar", "Radar Viewer"),
    ]
    if _wb_on():
        items.append(("a", _reports_href(rid), "Fishing Reports"))
    if current != "byl":
        items += [
            ("a", "#regs", "Regulations"),
            ("a", "#tools", "Marine & Water Tools"),
        ]
    items += [
        ("a", "/catch-wall", "Catch Wall"),
        ("a", "/coastal-life", "Coastal Life"),
        ("a", "/photos", "All Photos"),
    ]
    return items


def _menu_html(items: list[tuple[str, str, str]], feedback_html: str = "") -> str:
    lis = []
    for kind, href, label in items:
        lis.append("<li><a href=\"%s\">%s</a></li>" % (_esc(href), _esc(label, False)))
    if feedback_html:
        lis.append("<li>%s</li>" % feedback_html)
    else:
        lis.append('<li><a href="/feedback">Feedback</a></li>')
    return "".join(lis)


def masthead_html(
    *,
    rid: str,
    fresh: bool,
    current: str,
    theme_slot: str,
    home_href: str,
    feedback_html: str = "",
    byl_back: tuple[str, str] | None = None,
) -> str:
    wide = "".join(
        '<a href="%s"%s>%s</a>' % (_esc(h), ' aria-current="page"' if cur else "", _esc(n, False))
        for n, h, cur in wide_items(rid, fresh, current)
    )
    menu = _menu_html(menu_items(rid, fresh, current, byl_back=byl_back), feedback_html)
    return (
        '<header class="hp1-mast" data-helm-phase1-mast>'
        '<div class="hp1-mast-in">'
        '<a class="hp1-brand" href="%s">'
        '<img src="/branding/favicon.svg?v=20261121" width="32" height="32" alt="">'
        '<span class="hp1-wm"><b>The Coastal Brief</b>'
        "<i>Know the Water. Live the Coast.</i></span></a>"
        '<nav class="hp1-wide" aria-label="Sections">%s</nav>'
        '<div class="hp1-tools">%s'
        '<details class="hp1-allnav">'
        '<summary aria-label="All sections menu">%s'
        '<span class="hp1-vis hp1-vis-wide">Menu</span></summary>'
        "<ul>%s</ul></details></div></div></header>"
        % (_esc(home_href), wide, theme_slot, _ICO_MENU, menu)
    )


def homepage_theme_slot() -> str:
    import theme_toggle
    # Release B: exactly one theme control in the markup (the site's compact Light/Dark/Auto control,
    # already used by the Wind and Radar viewers), shown at every width. Before, a phone popover and a
    # desktop segmented control were both rendered, so the page carried two radiogroups.
    return '<div class="hp1-theme-sm hp1-theme-one">%s</div>' % theme_toggle.control_html(compact=True)


def byl_theme_slot(existing: str) -> str:
    """Keep the live BYL Light/Dark/Auto buttons (coastalBrief.theme + html.dark) in a compact wrap."""
    inner = existing.strip() or (
        '<span class="th" role="group" aria-label="Theme">'
        '<button type="button" data-t="auto">Auto</button>'
        '<button type="button" data-t="light">Light</button>'
        '<button type="button" data-t="dark">Dark</button></span>'
    )
    return (
        '<details class="hp1-theme-wrap">'
        '<summary aria-label="Color theme">%s'
        '<span class="hp1-vis hp1-vis-wide">Theme</span></summary>%s</details>'
        % (_ICO_SUN, inner)
    )


_FB = re.compile(
    rb'<button\b[^>]*data-feedback-open[^>]*>.*?</button>',
    re.S,
)
_TH = re.compile(
    rb'<span class="th"[^>]*>.*?</span>',
    re.S,
)
_SKIP = re.compile(rb'<a class="skip"[^>]*>.*?</a>', re.S)


def _feedback_from(data: bytes) -> str:
    m = _FB.search(data)
    return m.group(0).decode("utf-8") if m else ""


def _inject_head(data: bytes) -> bytes:
    if CSS_HREF.encode() in data:
        return data
    link = (
        '<link rel="stylesheet" href="%s">'
        '<meta name="robots" content="noindex, nofollow">'
        % CSS_HREF
    ).encode("utf-8")
    # Keep existing OG / Twitter / canonical. Force noindex for the preview route.
    data = data.replace(
        b'name="robots" content="index, follow"',
        b'name="robots" content="noindex, nofollow"',
    )
    head = data.find(b"</head>")
    if head < 0:
        return data
    return data[:head] + link + data[head:]


def _mark_html(data: bytes) -> bytes:
    if re.search(rb"<html\b[^>]*\bdata-helm-phase1\b", data):
        return data
    data = re.sub(
        rb"<html\b([^>]*)>",
        lambda m: b"<html" + m.group(1) + b" " + MARKER + b">",
        data,
        count=1,
    )
    return data


def _flag(*, phase: str = "1") -> bytes:
    if phase == "3":
        return (
            b'<p class="hp1-flag"><b>Private preview</b> Signature Helm Phase 3 '
            b"\xc2\xb7 integrated instrument panel, seas and swell, tools and photo strip. "
            b"Not public.</p>"
        )
    return (
        b'<p class="hp1-flag"><b>Private preview</b> Signature Helm Phase 1 '
        b"\xc2\xb7 shared masthead, navigation, typography and theme tokens. "
        b"Not public. The instrument panel is unchanged.</p>"
    )

def _ensure_skip(data: bytes, target: bytes = b"#main") -> bytes:
    if b'class="skip"' in data:
        return data
    skip = b'<a class="skip" href="' + target + b'">Skip to content</a>'
    body = re.search(rb"<body\b[^>]*>", data)
    if not body:
        return data
    return data[: body.end()] + skip + data[body.end() :]


def _rewrite_home_links(data: bytes) -> bytes:
    data = data.replace(b'href="/?region=', b'href="%s?region=' % ROUTE.encode())
    data = data.replace(b"href='/?region=", b"href='%s?region=" % ROUTE.encode())
    data = data.replace(b'action="/"', b'action="%s"' % ROUTE.encode())
    data = data.replace(b'location.href="/?region=', b'location.href="%s?region=' % ROUTE.encode())
    # Brand / home links that publicize() pointed at "/".
    data = data.replace(b'href="/"></a>', b'href="%s"></a>' % ROUTE.encode())  # unlikely
    # The new masthead already points at the preview home; also retarget leftover brand links.
    data = re.sub(
        rb'(<a class="hp1-brand" href=)"/"',
        rb'\1"%s"' % ROUTE.encode(),
        data,
    )
    return data


def _rewrite_byl_links(data: bytes) -> bytes:
    # Page links stay inside the preview; CSS/JS keep the public asset URLs.
    def _sub(m: re.Match[bytes]) -> bytes:
        rest = m.group(1)
        if rest.startswith(b"/byl.css") or rest.startswith(b"/byl.js") or rest.endswith(b".css") or rest.endswith(b".js"):
            return m.group(0)
        return b'href="%s' % BYL_PREFIX.encode() + rest
    return re.sub(rb'href="/before-you-launch([^"]*)', _sub, data)



ET = ZoneInfo("America/New_York")
# Sitewide 16-point compass; downwind arrow rotation is (dir + 180) mod 360.
DIRS = {d: i * 22.5 for i, d in enumerate(
    ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
     "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
)}
_BAR_RE = re.compile(
    r'<p class="note">Hourly wind forecast, mph</p>\s*<svg class="chart"[^>]*>.*?</svg>',
    re.I | re.S,
)


def arrow_rotation(direction) -> float | None:
    """Downwind arrow angle in degrees, or None when direction is missing/variable."""
    d = str(direction or "").strip().upper()
    if d not in DIRS:
        return None
    return (DIRS[d] + 180) % 360


def _parse_t(v):
    dt = datetime.fromisoformat(str(v))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ET)
    return dt.astimezone(ET)


def _hour_lbl(dt: datetime) -> str:
    return dt.strftime("%-I%p").lower().replace("m", "")


def _num(v):
    if v is None or v is False:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def _hours(hourly):
    """Expand a list of hour dicts onto a regular 1-hour axis. Missing hours are None."""
    rows = []
    for h in hourly or []:
        if not isinstance(h, dict) or not h.get("t"):
            continue
        try:
            dt = _parse_t(h["t"])
        except (TypeError, ValueError):
            continue
        rows.append((dt, h))
    if not rows:
        return []
    rows.sort(key=lambda x: x[0])
    start = rows[0][0].replace(minute=0, second=0, microsecond=0)
    end = rows[-1][0].replace(minute=0, second=0, microsecond=0)
    by = {r[0].replace(minute=0, second=0, microsecond=0): r[1] for r in rows}
    out = []
    t = start
    # Cap at 18 hours so a bad span cannot inflate the tape.
    for _ in range(19):
        out.append((t, by.get(t)))
        if t >= end:
            break
        t = t + timedelta(hours=1)
    return out


def axis_ticks(data_max) -> list[int]:
    """Evenly spaced y-axis ticks ending on a nice ceiling. Never a leftover odd max."""
    m = max(float(data_max or 0), 0)
    if m <= 10:
        top, step = 10, 5
    elif m < 15:
        top, step = 15, 5
    elif m < 20:
        top, step = 20, 5
    elif m < 25:
        top, step = 25, 5
    elif m < 30:
        top, step = 30, 10
    else:
        top = int((m + 9) // 10) * 10
        if top <= m:
            top += 10
        step = 10
    return list(range(0, top + 1, step))


def wind_tape_html(hourly) -> str:
    """Refined hourly forecast tape for the Phase 1 preview only.

    Carolina-blue sustained line and marks; aged-brass gust caps only when the
    source provides a gust; downwind arrows at (dir+180) mod 360. Missing hours
    are a gap, never a zero. Calm has no arrow. Variable/unknown direction has
    a speed mark but no arrow. Speeds stay in mph, the unit of the NWS hourly
    values already on the card. No values are invented.
    """
    axis = _hours(hourly)
    plotted = []
    for dt, h in axis:
        if not h:
            plotted.append((dt, None, None, None, False, None))
            continue
        mph = _num(h.get("mph"))
        gust = _num(h.get("gust_mph"))
        calm = bool(h.get("calm")) or (mph is not None and mph == 0)
        rot = None if calm or mph is None or mph <= 0 else arrow_rotation(h.get("dir"))
        plotted.append((dt, mph, gust, rot, calm, h.get("dir")))
    if not any(p[1] is not None for p in plotted):
        return ""

    vals = [p[1] for p in plotted if p[1] is not None]
    gusts = [p[2] for p in plotted if p[2] is not None]
    ticks = axis_ticks(max(vals + gusts + [0]))
    top = ticks[-1]

    # Plot band is ~29% taller than the first Phase 2 tape (56 → 72 viewBox units).
    W, H = 720, 150
    left, right, plot_top, base = 50, 708, 26, 98
    plot_h = base - plot_top
    n = len(plotted)
    span = max(n - 1, 1)

    def X(i):
        return left + (right - left) * (i / span)

    def Y(v):
        return base - (float(v) / top) * plot_h

    def f(n):
        return f"{n:.1f}"

    grid = []
    for tv in ticks:
        y = Y(tv)
        grid.append(
            f'<line x1="{left}" y1="{f(y)}" x2="{right}" y2="{f(y)}" '
            f'stroke="var(--grid)" stroke-width="1"/>'
            f'<text class="hp1-wt-tick" x="{left-5}" y="{f(y+3)}" text-anchor="end">{int(tv)}</text>'
        )
    grid.append(
        f'<text class="hp1-wt-unit" x="{left-5}" y="{f(plot_top-8)}" text-anchor="end">MPH</text>'
    )

    # Sustained line, broken at missing hours (never drawn through a gap or as zero).
    segs, cur = [], []
    for i, (dt, mph, gust, rot, calm, d) in enumerate(plotted):
        if mph is None:
            if cur:
                segs.append(cur)
                cur = []
            continue
        cur.append((X(i), Y(mph)))
    if cur:
        segs.append(cur)
    lines = []
    for seg in segs:
        if len(seg) == 1:
            # A lone hour still gets a mark (drawn below); no zero-length line.
            continue
        pts = " ".join(f"{f(x)},{f(y)}" for x, y in seg)
        lines.append(
            f'<polyline points="{pts}" fill="none" stroke="var(--carolina)" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    marks, table_rows, scrub = [], [], []
    for i, (dt, mph, gust, rot, calm, d) in enumerate(plotted):
        x = X(i)
        when = _hour_lbl(dt)
        when_long = dt.strftime("%-I %p").replace(" 0", " ")
        if mph is None:
            table_rows.append(
                f"<tr><th scope='row'>{_esc(when_long)}</th><td>missing</td><td></td><td></td></tr>"
            )
            continue
        y = Y(mph)
        if gust is not None:
            gy = Y(gust)
            marks.append(
                f'<line class="hp1-wt-gust" x1="{f(x)}" y1="{f(y)}" x2="{f(x)}" y2="{f(gy)}" '
                f'stroke="var(--brass)" stroke-width="1.4"/>'
                f'<line class="hp1-wt-gust-cap" x1="{f(x-3.6)}" y1="{f(gy)}" x2="{f(x+3.6)}" y2="{f(gy)}" '
                f'stroke="var(--brass)" stroke-width="1.6" stroke-linecap="round"/>'
            )
        marks.append(
            f'<circle class="hp1-wt-sust" cx="{f(x)}" cy="{f(y)}" r="3.3" '
            f'fill="var(--carolina)" stroke="var(--p1)" stroke-width="1"/>'
        )
        # Speeds at every hour, slightly above the highest of sustained/gust.
        label_y = min(y, Y(gust) if gust is not None else y) - 9
        label_y = max(plot_top - 2, label_y)
        marks.append(
            f'<text class="hp1-wt-mph" x="{f(x)}" y="{f(label_y)}" text-anchor="middle">'
            f'{int(round(mph))}</text>'
        )
        if rot is not None:
            marks.append(
                f'<g class="hp1-wt-arrow" transform="translate({f(x)},{f(base+18)}) rotate({rot:g})">'
                f'<path d="M0 5.5 L0 -6.5 M-2.8 -2.8 L0 -6.5 L2.8 -2.8" fill="none" '
                f'stroke="var(--ink)" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"/>'
                f'</g>'
            )
        if i % 2 == 0 or i == n - 1:
            marks.append(
                f'<text class="hp1-wt-hour" x="{f(x)}" y="{f(base+40)}" text-anchor="middle">{_esc(when)}</text>'
            )
        from_lbl = "Calm" if calm or mph == 0 else (
            ("from " + str(d).strip().upper()) if arrow_rotation(d) is not None else "direction variable or not reported"
        )
        gust_lbl = f", gust {int(round(gust))} mph" if gust is not None else ""
        if calm or mph == 0:
            spoken = f"{when_long} · Calm"
        else:
            spoken = f"{when_long} · {int(round(mph))} mph {from_lbl}{gust_lbl}"
        table_rows.append(
            f"<tr><th scope='row'>{_esc(when_long)}</th>"
            f"<td>{'Calm' if calm or mph == 0 else int(round(mph))}</td>"
            f"<td>{_esc(from_lbl)}</td>"
            f"<td>{'' if gust is None else int(round(gust))}</td></tr>"
        )
        scrub.append([round(x, 1), spoken])

    title = "Hourly wind forecast, mph, labeled Forecast"
    desc = (
        "Carolina-blue marks are forecast sustained wind in mph. Brass caps are "
        "forecast gusts when the source provides them. Arrows point downwind. "
        "Direction labels use the meteorological from direction. Missing hours "
        "are left as a gap and are never drawn as zero."
    )
    scrub_attr = _esc(json.dumps(scrub, separators=(",", ":")))
    svg = (
        f'<svg class="chart hp1-wind-tape" viewBox="0 0 {W} {H}" width="100%" role="img" '
        f'tabindex="0" aria-labelledby="hp1-wt-title hp1-wt-desc" data-hint="Forecast" '
        f'data-scrub="{scrub_attr}">'
        f'<title id="hp1-wt-title">{_esc(title)}</title>'
        f'<desc id="hp1-wt-desc">{_esc(desc)}</desc>'
        + "".join(grid) + "".join(lines) + "".join(marks)
        + "</svg>"
    )
    table = (
        '<table class="hp1-sr-only">'
        "<caption>Hourly wind forecast in mph, labeled Forecast</caption>"
        "<thead><tr><th scope='col'>Time</th><th scope='col'>Sustained (mph)</th>"
        "<th scope='col'>From</th><th scope='col'>Gust (mph)</th></tr></thead>"
        "<tbody>" + "".join(table_rows) + "</tbody></table>"
    )
    note = (
        '<div class="hp1-wind-note">'
        '<span class="hp1-wind-tag">Forecast</span>'
        '<span class="hp1-wind-legend" aria-hidden="true">'
        '<span class="hp1-wind-leg"><i class="hp1-wind-leg-s"></i> Sustained</span>'
        '<span class="hp1-wind-leg"><i class="hp1-wind-leg-g"></i> Gust</span>'
        '<span class="hp1-wind-leg"><i class="hp1-wind-leg-a"></i> Downwind</span>'
        '</span></div>'
    )
    return '<div class="hp1-wind-wrap">' + note + svg + table + "</div>"


def replace_hourly_wind(markup: str, hourly=None) -> str:
    """Swap the rectangular forecast bars for the Phase 2 tape when present."""
    if not markup or "Hourly wind forecast, mph" not in markup:
        return markup
    html = wind_tape_html(hourly or [])
    if not html:
        return markup
    new, n = _BAR_RE.subn(lambda _m: html, markup, count=1)
    return new if n else markup


WI_REF_LABEL = "Regional reference"
WI_REF_NOTE = "Local wind is unavailable. This reading was not measured at the ramp."


WI_Q_CHIP = '<span class="wi-tag wi-t-stale wi-q"><i aria-hidden="true"></i>Questionable reading</span>'


def wi_quality_chip(inst: str, questionable: bool) -> str:
    """Ed t633u D1: add the compact observation-quality chip (text, not colour alone) beside the instrument's
    classification tag. Freshness, source type and the reading itself are untouched; the pinned block is reused."""
    if not questionable or "wi-q" in inst:
        return inst
    return inst.replace("</h3>", "</h3>" + WI_Q_CHIP, 1)


def wi_byl_wind_fragment(card, hourly=None) -> str:
    """BYL wind slot (Ed t633u D2, audit item 46). A distant Regional Wind Reference that stands in for unavailable
    local wind is never presented as current wind at the ramp: it keeps its own title, classification and note.
    The Concept B instrument (wi_byl_fragment and render_wind_instrument, the pinned block) is reused unchanged."""
    q = isinstance(card, dict) and card.get("quality") == "questionable"
    if not (isinstance(card, dict) and card.get("role") == "regional_wind_reference"):
        return wi_quality_chip(wi_byl_fragment(card, hourly), q)
    try:
        import wind_instrument
        from datetime import timezone
        now = datetime.now(timezone.utc)
        st = wind_instrument.from_byl_card(card, now=now)
        strip = wind_instrument.hourly_strip(hourly or [], now=now, hours=8)
    except Exception:  # same fallback adapter as wi_byl_fragment
        st, strip = wi_state_from_byl(card), wi_strip_from_hourly(hourly)
    st = dict(st, label=WI_REF_LABEL, note=WI_REF_NOTE + ((" " + str(card.get("note"))) if card.get("note") else ""))
    inner = render_wind_instrument(st, strip=strip, size="hero", title="Regional Wind Reference")
    return '<section class="card slot s-wind wi-card wi-card-ref" data-card="wind_obs">%s</section>' % inner


def upgrade_byl_json(data: bytes, rewrite_wind=None) -> bytes:
    """Rewrite forecast-bar HTML inside preview BYL JSON fragments only. Card values are unchanged."""
    try:
        d = json.loads(data)
    except (TypeError, ValueError, json.JSONDecodeError):
        return data
    if not isinstance(d, dict):
        return data
    cards = d.get("cards") or {}
    hourly = None
    if isinstance(cards, dict):
        fc = cards.get("forecast") or {}
        if isinstance(fc, dict) and fc.get("hourly"):
            hourly = fc["hourly"]
    fr = d.get("fragments")
    if not isinstance(fr, dict):
        return data
    changed = False
    # Concept B Signature Wind Instrument + compact official banner (Ed t617u).
    if isinstance(cards, dict) and isinstance(fr.get("wind_obs"), str) and isinstance(cards.get("wind_obs"), dict):
        fr["wind_obs"] = wi_byl_wind_fragment(cards["wind_obs"], hourly)
        changed = True
    # Optional preview-only rewrite of the wind card (compass rose), applied to the HTML
    # fragment before json.dumps so quoted JSON never has to be regex-matched.
    if rewrite_wind and isinstance(fr.get("wind_obs"), str):
        new_w = rewrite_wind(fr["wind_obs"])
        if new_w != fr["wind_obs"]:
            fr["wind_obs"] = new_w
            changed = True
    if isinstance(cards, dict) and isinstance(fr.get("alerts"), str):
        new_al = wi_byl_alerts(fr["alerts"], cards.get("alerts"))
        if new_al != fr["alerts"]:
            fr["alerts"] = new_al
            changed = True
    for k, val in list(fr.items()):
        if not isinstance(val, str):
            continue
        new = replace_hourly_wind(val, hourly) if hourly else val
        if new != val:
            fr[k] = new
            changed = True
    if not changed:
        return data
    d["fragments"] = fr
    return json.dumps(d, default=str).encode("utf-8")



def _inject_cape_fear_picker(data: bytes, rid: str) -> bytes:
    """Add the Cape Fear preview to the region picker on this gated route only.

    The public homepage uses signature_helm.publicize() and must not list this
    region. Label is "Preview only" (not "Private preview") so a stray copy of
    this markup cannot fail the publicize label guard.
    """
    open_t = b'<select id="rp" name="region" class="region">'
    i = data.find(open_t)
    if i < 0:
        return data
    j = data.find(b"</select>", i)
    if j < 0:
        return data
    selected = b" selected" if rid == "cape-fear-river" else b""
    group = (
        b'<optgroup label="Preview only">'
        b'<option value="cape-fear-river"%s>Cape Fear River (Lillington to Lock 1)</option>'
        b"</optgroup>"
    ) % selected
    if b'value="cape-fear-river"' in data[i:j]:
        return data
    return data[:j] + group + data[j:]


def apply_home(data: bytes, rid: str, wind: dict | None = None, public: bool = False) -> bytes:
    if not data or MARKER in data:
        return data
    fresh = _is_fresh(rid)
    current = "fresh" if fresh else "salt"
    i = data.find(b'<header class="bridge">')
    if i < 0:
        return data
    j = _balanced(data, i, b"header")
    if j < 0:
        return data
    fb = _feedback_from(data)
    mh = masthead_html(
        rid=rid,
        fresh=fresh,
        current=current,
        theme_slot=homepage_theme_slot(),
        home_href=_home_href(rid) if rid else ROUTE,
        feedback_html=fb,
    ).encode("utf-8")
    data = data[:i] + _flag(phase="3") + mh + data[j:]
    data = _inject_head(data)
    data = _mark_html(data)
    data = _rewrite_home_links(data)
    if not public:
        data = _inject_cape_fear_picker(data, rid)
    data = _ensure_skip(data, b"#helm")
    data = apply_phase3(data, rid, wind)
    data = p2_home(data, rid)
    data = sh3_home(data, rid)
    return data


def apply_byl(data: bytes, path: str) -> bytes:
    if not data or MARKER in data:
        return data
    i = data.find(b'<header class="mast">')
    end = _balanced(data, i, b"header") if i >= 0 else -1
    existing_th = ""
    back = None
    if i >= 0 and end > 0:
        head = data[i:end]
        tm = _TH.search(head)
        if tm:
            existing_th = tm.group(0).decode("utf-8")
        bm = re.search(rb'<a class="back" href="([^"]*)"[^>]*aria-label="([^"]*)"', head)
        if bm:
            href = bm.group(1).decode("utf-8")
            if href.startswith(PUBLIC_BYL):
                href = BYL_PREFIX + href[len(PUBLIC_BYL) :]
            elif href == "/ramps":
                href = "/ramps"
            back = (href, html.unescape(bm.group(2).decode("utf-8")))
        data = data[:i] + data[end:]
        insert_at = i
    else:
        body = re.search(rb"<body\b[^>]*>", data)
        insert_at = body.end() if body else 0
    # Region is not in the BYL URL; default the conditions links to Crystal Coast.
    rid = "crystal-coast"
    mh = masthead_html(
        rid=rid,
        fresh=False,
        current="byl",
        theme_slot=byl_theme_slot(existing_th),
        home_href=ROUTE,
        byl_back=back,
    ).encode("utf-8")
    data = data[:insert_at] + _flag() + mh + data[insert_at:]
    data = _inject_head(data)
    data = _mark_html(data)
    data = _rewrite_byl_links(data)
    data = _ensure_skip(data, b"#main")
    # Phase 2: if the forecast bars were already in the HTML, swap them. The
    # usual path is the .json fragments (upgrade_byl_json), which carry the hour data.
    text_html = data.decode("utf-8", "replace")
    swapped = replace_hourly_wind(text_html, None)
    if swapped != text_html:
        data = swapped.encode("utf-8")
    return sh3_byl(p2_byl(data))


PUBLIC_CSS_HREF = "/helm.css"


def publicize_home(data: bytes) -> bytes:
    """Release B dry run: strip preview markers from a Helm home page for public "/"."""
    data = re.sub(rb'<p class="hp1-flag[^"]*">.*?</p>', b"", data, count=1, flags=re.S)
    data = data.replace(b'<meta name="robots" content="noindex, nofollow">', b"")
    data = data.replace(CSS_HREF.encode(), PUBLIC_CSS_HREF.encode())
    data = data.replace(BYL_PREFIX.encode(), PUBLIC_BYL.encode())
    data = data.replace((ROUTE + "?").encode(), b"/?").replace(('"' + ROUTE + '"').encode(), b'"/"')
    if b'name="robots"' not in data:
        data = data.replace(b"</head>", b'<meta name="robots" content="index, follow"></head>', 1)
    return data


def home_page(rid: str | None, showcase_v: str | None = None, radar_meta=None, public: bool = False) -> bytes:
    """Public Signature Helm homepage with Phase 1 chrome, for the preview route only.

    Phase 2 (Ed t625u): the preview passes the same showcase variant and radar metadata as public "/",
    so the Wind & Radar showcase (coverage + attribution) is no longer lost in the swap."""
    import signature_helm
    kw, wind = wi_home_states(rid)
    if showcase_v:
        kw["showcase_v"] = showcase_v
    if radar_meta is not None:
        kw["radar_meta"] = radar_meta
    data = signature_helm.page(rid, public=True, **kw)
    out = apply_home(data, rid or "", wind, public=public)
    if public:
        return publicize_home(out)
    import river_alerts   # preview only: scoped Clear wording plus county land and river products (Ed t667u)
    return river_alerts.apply_helm(out, rid)


def wi_home_states(rid: str | None) -> tuple[dict, dict | None]:
    """Wind states from the Data Specialist's wind_instrument module, reusing the payloads the page
    builds from (no extra upstream requests: the same payload/grid is passed to signature_helm.page)."""
    try:
        import signature_helm
        import sprint_home
        import wind_instrument
        from datetime import timezone
        now = datetime.now(timezone.utc)
        vr = signature_helm.valid_region(rid)
        if vr in signature_helm.FRESH_IDS:
            g = signature_helm._grid()
            anchor = ((sprint_home.fresh_loading_model(vr) or {}).get("region") or {}).get("anchor") or {}
            lat, lon = _num(anchor.get("lat")), _num(anchor.get("lon"))
            if lat is None or lon is None:
                return {"grid": g}, None
            return {"grid": g}, {"wind": wind_instrument.from_gfs(g, lat, lon), "harbor": None, "strip": []}
        p = signature_helm._salt(vr or rid)
        if not p:
            return {}, None
        st = wind_instrument.region_states(vr or rid, p.get("readings"), now)
        return {"salt_payload": p}, {"wind": st.get("wind"), "harbor": st.get("harbor"), "strip": []}
    except Exception:
        return {}, None


def byl_response(sub: str, rewrite_wind=None) -> tuple[int, str, bytes]:
    """Public Before You Launch page or asset, with Phase 1 chrome on HTML only.

    rewrite_wind, if set, is applied to the wind_obs HTML fragment inside upgrade_byl_json
    before json.dumps (preview compass rose). It is unused on the HTML shell.
    """
    import byl_page
    public_path = PUBLIC_BYL + (("/%s" % sub) if sub else "")
    # Trailing slash on the index.
    if sub.endswith("/") and sub != "/":
        public_path = PUBLIC_BYL + "/" + sub.strip("/")
    status, ctype, body = byl_page.resolve_request(public_path, public=True)
    if status != 200:
        return status, ctype or "", b""
    data = body.encode("utf-8") if isinstance(body, str) else body
    if str(ctype).startswith("text/html"):
        data = apply_byl(data, public_path)
    elif str(ctype).startswith("application/json"):
        data = upgrade_byl_json(data, rewrite_wind=rewrite_wind)
    return status, ctype, data


# --- Phase 3: integrated homepage (Ed t609u, preview only) ---

def _balanced_s(s: str, start: int, tag: str) -> int:
    """Index just after the closing tag that balances the opener at start."""
    open_t, close_t = "<" + tag, "</" + tag + ">"
    i = s.find(open_t, start)
    if i < 0:
        return -1
    depth, k = 0, i
    while True:
        o = s.find(open_t, k + 1)
        c = s.find(close_t, k + 1)
        if c < 0:
            return -1
        if 0 <= o < c:
            depth += 1
            k = o
            continue
        if depth == 0:
            return c + len(close_t)
        depth -= 1
        k = c


def _open_by_class(s: str, tag: str, cls: str, start: int = 0) -> int:
    pat = re.compile(
        r"<%s\b[^>]*\bclass=\"[^\"]*\b%s\b[^\"]*\"" % (tag, re.escape(cls)),
        re.I,
    )
    m = pat.search(s, start)
    return m.start() if m else -1


def _slice_by_class(s: str, tag: str, cls: str, start: int = 0) -> tuple[int, int, str]:
    i = _open_by_class(s, tag, cls, start)
    if i < 0:
        return -1, -1, ""
    j = _balanced_s(s, i, tag)
    if j < 0:
        return -1, -1, ""
    return i, j, s[i:j]


def _inner(html: str) -> str:
    a = html.find(">")
    if a < 0:
        return html
    # strip matching close
    close = html.rfind("<")
    return html[a + 1 : close]


def _attr_class(html: str) -> str:
    m = re.search(r"\bclass=\"([^\"]*)\"", html)
    return m.group(1) if m else ""


def _fmt_ft(v: float | None) -> str:
    if v is None:
        return ""
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return s or "0"


def _parse_leading_ft(text: str) -> float | None:
    m = re.search(
        r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(?:<small>\s*)?ft\b",
        text,
        re.I,
    )
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


def _parse_period(text: str) -> str:
    m = re.search(r"(\d+(?:\.\d+)?)\s*s\b", text, re.I)
    return ("%s s" % m.group(1)) if m else ""


def _parse_from(text: str) -> str:
    m = re.search(r"\bfrom\s+([A-Z]{1,3}|[A-Za-z][A-Za-z\-]+(?:\s+[A-Za-z]+)?)", text)
    return ("from %s" % m.group(1)) if m else ""


def _looks_unavailable(text: str) -> bool:
    t = re.sub(r"<[^>]+>", " ", text)
    t = re.sub(r"\s+", " ", t).strip().lower()
    if not t:
        return True
    return any(
        k in t
        for k in (
            "unavailable",
            "not reported",
            "not available",
            "no swell",
            "off-line",
            "offline",
            "no reading",
        )
    ) or t in ("—", "–", "-", "n/a")


def _nice_feet_max(vals: list[float]) -> float:
    """Shared scale for available heights only. Never a fake zero maximum."""
    present = [v for v in vals if v is not None and v > 0]
    if not present:
        return 0
    m = max(present)
    for top in (1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 30):
        if m <= top:
            return float(top)
    return float(int(m) + 2)


def seas_lanes_html(
    *,
    seas_ft: float | None,
    seas_detail: str,
    swell_ft: float | None,
    swell_detail: str,
    src: str,
    kind: str = "Observed",
    note: str = "",
) -> str:
    """Two-lane seas and swell visualization. Missing lanes are unavailable, never zero."""
    top = _nice_feet_max([seas_ft, swell_ft])
    x0, x1, y_seas, y_swell = 16.0, 310.0, 28.0, 56.0

    def _bar(val: float | None, y: float, label: str, cls: str) -> str:
        if val is None or top <= 0:
            return (
                '<text x="16" y="%.1f" class="hp3-sv-lab hp3-sv-unav">%s unavailable</text>'
                % (y - 8, html.escape(label, False))
            )
        x = x0 + (max(val, 0) / top) * (x1 - x0)
        return (
            '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="%s" />'
            '<circle cx="%.1f" cy="%.1f" r="5.5" class="%s-cap" />'
            '<text x="16" y="%.1f" class="hp3-sv-lab %s-lab">%s %s</text>'
            % (x0, y, x, y, cls, x, y, cls, y - 8, cls, html.escape(label, False), html.escape(_fmt_ft(val), False))
        )

    ticks = []
    if top > 0:
        n = 3 if top in (3, 6, 12) else (4 if top >= 4 else 2)
        step = top / n
        for i in range(n + 1):
            v = i * step
            x = x0 + (v / top) * (x1 - x0)
            ticks.append(
                '<text x="%.1f" y="84" text-anchor="middle" class="hp3-sv-tick">%s</text>'
                % (x, _fmt_ft(v))
            )
    axis = (
        '<text x="0" y="12" class="hp3-sv-unit">FEET</text>'
        '<line x1="16" y1="72" x2="310" y2="72" class="hp3-sv-axis" />'
        + "".join(ticks)
    )
    parts = []
    seas_txt = "seas %s feet" % _fmt_ft(seas_ft) if seas_ft is not None else "seas unavailable"
    swell_txt = "swell %s feet" % _fmt_ft(swell_ft) if swell_ft is not None else "swell unavailable"
    aria = "%s %s and %s. Seas and swell are separate measurements." % (kind, seas_txt, swell_txt)
    kv = []
    if seas_detail:
        kv.append('<div class="hp3-kv"><span>%s</span></div>' % seas_detail)
    elif seas_ft is not None:
        kv.append('<div class="hp3-kv"><span>Seas %s ft</span></div>' % html.escape(_fmt_ft(seas_ft)))
    else:
        kv.append('<div class="hp3-kv hp3-kv-unav"><span>Seas unavailable</span></div>')
    if swell_detail:
        kv.append('<div class="hp3-kv" id="swell-in-seas"><span>%s</span></div>' % swell_detail)
    elif swell_ft is not None:
        kv.append(
            '<div class="hp3-kv" id="swell-in-seas"><span>Swell %s ft</span></div>'
            % html.escape(_fmt_ft(swell_ft))
        )
    else:
        kv.append('<div class="hp3-kv hp3-kv-unav" id="swell-in-seas"><span>Swell unavailable</span></div>')
    if note:
        kv.append('<p class="note">%s</p>' % note)
    src_html = ('<p class="src">%s</p>' % src) if src else ""
    tag_cls = "t-obs" if kind.lower().startswith("obs") else (
        "t-fcst" if "forecast" in kind.lower() else "t-pred"
    )
    return (
        '<article class="hp3-zone hp3-seas" role="group" aria-label="Seas and swell">'
        '<div class="hp3-zone-h"><p class="kicker">Seas and swell</p>'
        '<span class="hp3-tag %s">%s</span></div>'
        '<svg class="hp3-seas-viz" viewBox="0 0 320 90" width="100%%" height="90" role="img" aria-label="%s">'
        "%s%s%s</svg>%s%s</article>"
        % (
            tag_cls,
            html.escape(kind, False),
            html.escape(aria, False),
            axis,
            _bar(seas_ft, y_seas, "SEAS", "hp3-sv-seas"),
            _bar(swell_ft, y_swell, "SWELL", "hp3-sv-swell"),
            "".join(kv),
            src_html,
        )
    )


def _rewrite_seas_cell(seas_html: str) -> str:
    """Turn the existing seas cell into two lanes using only values already in the markup."""
    kind = "Observed"
    if re.search(r"\bfcst\b|\bFORECAST\b", seas_html):
        kind = "Forecast"
    elif re.search(r"\bpred\b|\bPREDICTED\b", seas_html):
        kind = "Predicted"
    num_m = re.search(r'<p class="num[^"]*">([\s\S]*?)</p>', seas_html)
    sub_m = re.search(r'<p class="sub"[^>]*>([\s\S]*?)</p>', seas_html)
    note_m = re.search(r'<p class="note"[^>]*>([\s\S]*?)</p>', seas_html)
    swell_m = re.search(
        r'<(?:p|div)[^>]*\bid="swell-in-seas"[^>]*>([\s\S]*?)</(?:p|div)>'
        r'|<(?:p|div)[^>]*\bclass="[^"]*\bswell\b[^"]*"[^>]*>([\s\S]*?)</(?:p|div)>',
        seas_html,
    )
    srcs = re.findall(r'<p class="src"[^>]*>([\s\S]*?)</p>', seas_html)
    num_html = num_m.group(1) if num_m else ""
    seas_ft = None if _looks_unavailable(num_html) else _parse_leading_ft(num_html)
    if seas_ft is None and num_html and not _looks_unavailable(num_html):
        # Numeric cell without a unit still counts if it is clearly a height.
        m = re.search(r"(\d+(?:\.\d+)?)", num_html)
        if m and "off" not in _attr_class(seas_html).split():
            # Only accept when the unit ft is in the same cell number.
            seas_ft = None
    seas_detail_raw = ""
    bits = []
    if seas_ft is not None:
        bits.append("Seas %s ft" % _fmt_ft(seas_ft))
    if sub_m:
        sub_txt = re.sub(r"\s+", " ", sub_m.group(1)).strip()
        sub_plain = re.sub(r"<[^>]+>", "", sub_txt).strip()
        if sub_plain:
            bits.append(sub_plain)
    seas_detail = html.escape(" · ".join(bits), False) if bits else ""
    swell_html = ""
    if swell_m:
        swell_html = swell_m.group(1) or swell_m.group(2) or ""
    swell_ft = None
    swell_detail = ""
    if swell_html:
        if _looks_unavailable(swell_html):
            swell_ft = None
        else:
            swell_ft = _parse_leading_ft(swell_html)
        # Keep the original swell wording (including source/time notes).
        swell_plain = re.sub(r"</?span[^>]*>", "", swell_html)
        swell_plain = re.sub(r"<em>", " ", swell_plain)
        swell_plain = re.sub(r"</em>", "", swell_plain)
        swell_plain = re.sub(r"<[^>]+>", " ", swell_plain)
        swell_plain = re.sub(r"\s+", " ", swell_plain).strip()
        if swell_plain:
            if not swell_plain.lower().startswith("swell"):
                swell_plain = "Swell " + swell_plain
            swell_detail = html.escape(swell_plain, False)
    note = ""
    if note_m:
        note = note_m.group(1)
    src = " ".join(srcs)
    return seas_lanes_html(
        seas_ft=seas_ft,
        seas_detail=seas_detail,
        swell_ft=swell_ft,
        swell_detail=swell_detail,
        src=src,
        kind=kind,
        note=note,
    )


def _wrap_zone(inner: str, kind_label: str, title: str, cls: str, aria: str) -> str:
    tag = "t-obs"
    lab = kind_label
    low = (kind_label or "").lower()
    if "forecast" in low:
        tag = "t-fcst"
    elif "predict" in low:
        tag = "t-pred"
    elif "comput" in low:
        tag = "t-comp"
    head = ""
    if title:
        head = (
            '<div class="hp3-zone-h"><p class="kicker">%s</p>'
            '<span class="hp3-tag %s">%s</span></div>'
            % (html.escape(title, False), tag, html.escape(lab or "Observed", False))
        )
    return '<article class="hp3-zone %s" role="group" aria-label="%s">%s%s</article>' % (
        cls,
        html.escape(aria, False),
        head,
        inner,
    )


def _kind_from(block: str, default: str = "Observed") -> str:
    if re.search(r"\bfcst\b|\bFORECAST\b", block):
        return "Forecast"
    if re.search(r"\bpred\b|\bPREDICTED\b", block):
        return "Predicted"
    if re.search(r"\bcomp\b|\bCOMPUTED\b", block):
        return "Computed"
    return default


def _strip_lbl(block: str) -> str:
    """Keep the instrument, drop the old cell label now provided by the zone heading."""
    return re.sub(r'<div class="lbl">[\s\S]*?</div>', "", block, count=1)


def _build_panel(cluster: str, fresh: bool, wind: dict | None = None) -> str:
    dial = _slice_by_class(cluster, "div", "dial-wrap")
    seas = _slice_by_class(cluster, "div", "seas")
    # "lake" also appears on the cluster itself (class="cluster fresh lake").
    lake = (-1, -1, "")
    k = cluster.find('<div class="cell lake"')
    if k >= 0:
        end = _balanced_s(cluster, k, "div")
        if end > k:
            lake = (k, end, cluster[k:end])
    water = _slice_by_class(cluster, "div", "water")
    nextlow = _slice_by_class(cluster, "div", "nextlow")
    ribbon = _slice_by_class(cluster, "figure", "ribbon")
    ledger = _slice_by_class(cluster, "div", "ledger")
    zones = []
    harbor = None
    if ledger[0] >= 0 and not fresh:
        harbor, new_ledger = wi_harbor_from_ledger(ledger[2])
        ledger = (ledger[0], ledger[1], new_ledger)
        if wind is not None:
            harbor = wind.get("harbor")  # Data state wins; the ledger row is still removed (moved here)
    if dial[0] >= 0:
        # Concept B Signature Wind Instrument (Ed t617u): one shared renderer.
        if wind is not None and isinstance(wind.get("wind"), dict):
            st, note, strip = wind["wind"], "", wind.get("strip") or []
        else:  # fallback adapter from the existing dial markup
            (st, note), strip = wi_state_from_dial(dial[2], fresh), []
        kind = WI_LABELS.get(wi_normalize(st)["kind"], "Observed")
        zones.append(
            '<article class="hp3-zone hp3-wind wi-zone" role="group" aria-label="Wind, %s">%s</article>'
            % (html.escape(kind.lower(), True),
               wi_quality_chip(render_wind_instrument(st, harbor=harbor, strip=strip, note=note), "QUESTIONABLE READING" in dial[2]))
        )
    if seas[0] >= 0:
        zones.append(_rewrite_seas_cell(seas[2]))
    elif lake[0] >= 0:
        kind = _kind_from(lake[2], "Observed")
        zones.append(
            _wrap_zone(_strip_lbl(lake[2]), kind, "Lake level", "hp3-lake", "Lake level")
        )
    if nextlow[0] >= 0:
        kind = _kind_from(nextlow[2], "Predicted")
        zones.append(
            _wrap_zone(_strip_lbl(nextlow[2]), kind, "Tide", "hp3-tide", "Tide, predicted")
        )
    if water[0] >= 0:
        kind = _kind_from(water[2], "Observed")
        zones.append(
            _wrap_zone(_strip_lbl(water[2]), kind, "Water", "hp3-water", "Water temperature")
        )
    body = '<div class="hp3-zones %s">%s</div>' % ("fresh" if fresh else "salt", "".join(zones))
    if ribbon[0] >= 0:
        body += '<div class="hp3-ribbon">%s</div>' % ribbon[2]
    if ledger[0] >= 0:
        body += ledger[2]
    water_cls = "fresh" if fresh else "salt"
    return (
        '<div class="hp3-panel" aria-label="Marine instrument panel" data-water="%s">%s</div>'
        % (water_cls, body)
    )


def _ico(kind: str) -> str:
    if kind == "wind":
        d = (
            '<circle cx="14" cy="14" r="11"/>'
            '<path d="M14 5v6M14 17v6M5 14h6M17 14h6"/>'
            '<path d="M14 14 L9 20"/>'
        )
    elif kind == "radar":
        d = (
            '<circle cx="14" cy="14" r="11"/>'
            '<path d="M14 14 L22 9"/>'
            '<circle cx="14" cy="14" r="5"/>'
            '<circle cx="14" cy="14" r="1.6" fill="currentColor" stroke="none"/>'
        )
    elif kind == "ramp":
        d = '<path d="M4 20h20M6 20V9h8l6 11"/><path d="M10 13h4"/>'
    elif kind == "byl":
        d = '<rect x="5" y="4" width="18" height="20" rx="2"/><path d="M9 9h10M9 13h10M9 17h6"/>'
    elif kind == "tide":
        d = '<path d="M4 16c2 4 6 4 8 0s6-4 8 0 6 4 8 0"/><path d="M4 10c2 4 6 4 8 0s6-4 8 0 6 4 8 0"/>'
    elif kind == "forecast":
        d = '<circle cx="14" cy="14" r="11"/><path d="M14 8v6l4 3"/>'
    elif kind == "chart":
        d = '<rect x="5" y="5" width="18" height="18" rx="2"/><path d="M5 18h18M12 5v18M5 11h18"/>'
    elif kind == "gauge":
        d = '<path d="M5 2v20M5 5h4M5 9h3M5 13h4M5 17h3M12 15c2 0 2-1.5 4-1.5s2 1.5 4 1.5M12 19c2 0 2-1.5 4-1.5s2 1.5 4 1.5"/>'
    else:
        d = '<circle cx="14" cy="14" r="11"/>'
    return '<svg class="hp3-ico" viewBox="0 0 28 28" aria-hidden="true">%s</svg>' % d


def _qcard(href: str, title: str, go: str, kind: str, tag: str = "", tag_cls: str = "") -> str:
    t = ""
    if tag:
        t = '<span class="hp3-tag %s">%s</span>' % (tag_cls, html.escape(tag, False))
    return (
        '<a class="hp3-qcard" href="%s">%s<h3>%s</h3>%s<span class="hp3-go">%s</span></a>'
        % (_esc(href), _ico(kind), html.escape(title, False), t, html.escape(go, False))
    )


def _t3(href: str, title: str, sub: str, kind: str) -> str:
    return (
        '<a class="hp3-t3" href="%s">%s<span><b>%s</b><span>%s</span></span></a>'
        % (_esc(href), _ico(kind), html.escape(title, False), html.escape(sub, False))
    )


def _text_of(html_frag: str) -> str:
    t = re.sub(r"<[^>]+>", " ", html_frag)
    return re.sub(r"\s+", " ", t).strip()


def _iter_anchors(section: str):
    """Yield (href, inner_text) for each <a> in section. No nested anchors."""
    for m in re.finditer(r'<a\b[^>]*href="([^"]*)"[^>]*>([\s\S]*?)</a>', section):
        yield m.group(1), m.group(2)


def _find_anchor_href(section: str, pred) -> str:
    for href, inner in _iter_anchors(section):
        if pred(href, inner):
            return href
    return ""


def _build_quay(html: str, rid: str, fresh: bool, tools: str, gates: str) -> str:
    ramps = _ramps_href(rid)
    # Prefer the regional ramp href already on the page.
    m = re.search(r'href="(/ramps\?region=[^"]+)"', tools) or re.search(
        r'href="(/ramps\?region=[^"]+)"', html
    )
    if m:
        ramps = m.group(1)
    scope = "Boat ramps"
    sm = re.search(r'class="mwt-scope[^"]*"[^>]*>([^<]+)', tools)
    if sm:
        scope = _text_of(sm.group(1)) or scope
    byl = BYL_PREFIX
    dash = "/lake?region=%s" % (rid or "falls-lake") if fresh else "/dashboard?region=%s" % (rid or "crystal-coast")
    # Existing tool destinations, never invented.
    tide_h = _find_anchor_href(tools, lambda h, w: "tide-search" in h or "Tide Charts" in w)
    fcst_h = _find_anchor_href(tools, lambda h, w: "#forecast" in h or "#fw-fc" in h or ">Forecasts<" in w or "Forecasts</" in w)
    chart_h = _find_anchor_href(tools, lambda h, w: "map-chart" in h or "Nautical" in w)
    gauge_h = _find_anchor_href(tools, lambda h, w: "Lake" in w and "Gauge" in w)
    reports_h = _find_anchor_href(tools + html, lambda h, w: h.startswith("/reports") and "Fishing" in w)
    dash_h = _find_anchor_href(
        tools,
        lambda h, w: "Full dashboard" in w
        or (h.split("#")[0] in (dash, "/dashboard", "/lake") and "Full dashboard" in w)
        or (h == dash and "#" not in h),
    )
    all_ramps = "/ramps" if 'href="/ramps"' in tools or 'href="/ramps"' in html else ""
    brief_h = _brief_href(rid) if _brief_on() else ""

    tiles = "".join(
        [
            _qcard("/wind", "Wind", "Viewer", "wind", "Forecast", "t-fcst"),
            _qcard("/radar", "Radar", "Viewer", "radar", "Observed", "t-obs"),
            _qcard(ramps, "Find a Ramp", scope or "Ramp list", "ramp"),
            _qcard(byl, "Before You Launch", "Statewide plans", "byl"),
        ]
    )
    pri = []
    if not fresh:
        if tide_h:
            pri.append(_t3(tide_h, "Tide Charts", "NOAA predictions · highs, lows, curve", "tide"))
        if fcst_h:
            pri.append(_t3(fcst_h, "Forecasts", "NWS marine zone and local forecast", "forecast"))
        if chart_h:
            pri.append(_t3(chart_h, "Nautical Charts", "Official NOAA ENC", "chart"))
    else:
        if fcst_h:
            pri.append(_t3(fcst_h, "Forecasts", "NWS point forecast at the dam", "forecast"))
        if gauge_h:
            pri.append(_t3(gauge_h, "Lake & River Gauges", "Pool level, dam release, inflows, river stages", "gauge"))
        if reports_h:
            pri.append(_t3(reports_h, "Fishing Reports", "Latest dated reports for this water", "chart"))
    more = []
    if dash_h:
        more.append('<a href="%s">Full dashboard</a>' % _esc(dash_h))
    elif not fresh:
        more.append('<a href="%s">Full dashboard</a>' % _esc(dash))
    if all_ramps and all_ramps != ramps:
        more.append('<a href="%s">All NC ramps</a>' % _esc(all_ramps))
    if brief_h:
        more.append('<a href="%s">Morning Brief</a>' % _esc(brief_h))
    if reports_h and not any("Fishing Reports" in p for p in pri):
        more.append('<a href="%s">Fishing Reports</a>' % _esc(reports_h))
    more.append('<a href="#regs">Regulations</a>')
    pri_html = ('<div class="hp3-tools-pri" aria-label="Charts and forecasts">%s</div>' % "".join(pri)) if pri else ""
    return (
        '<section class="mwt hp3-quay" id="tools" aria-labelledby="mwt-h">'
        '<p class="kicker">Marine &amp; Water Tools</p>'
        '<h2 id="mwt-h" class="mwt-h">Open the instruments</h2>'
        '<div class="hp3-quay-grid">%s</div>%s'
        '<div class="hp3-more">%s</div>'
        "</section>"
        '<span id="gates"></span><h2 id="gates-h" class="vh">Wind and Radar Viewers</h2>'
        % (tiles, pri_html, "".join(more))
    )


SALT_STRIP_CREDIT = "Photo: Ed Cogdell / The Coastal Brief"
SALT_STRIP_ALT = (
    "Two long wooden docks over sound-side water, with marsh grass and red glasswort in the foreground"
)



def _wrap_strip_media(fig: str) -> str:
    """Keep images in a clipped frame so a figcaption can sit beneath (not on) the photo."""
    i = fig.find(">")
    j = fig.rfind("</figure>")
    if i < 0 or j < 0:
        return fig
    open_t, inner = fig[: i + 1], fig[i + 1 : j]
    cap_m = re.search(r"(<figcaption[\s\S]*</figcaption>)\s*$", inner)
    if cap_m:
        media, cap = inner[: cap_m.start()], cap_m.group(1)
    else:
        media, cap = inner, ""
    if "hp3-strip-media" in media:
        return fig
    return "%s<div class=\"hp3-strip-media\">%s</div>%s</figure>" % (open_t, media, cap)

def _credit_figcaption(credit_html: str) -> str:
    return '<figcaption class="hp3-strip-cap"><span class="cr">%s</span></figcaption>' % credit_html


def _fresh_strip_from_ramp(tools: str) -> str:
    """Reuse the already-credited regional ramp photograph as a thin strip."""
    fig = re.search(r'<figure class="mwt-ramp">([\s\S]*?)</figure>', tools)
    if not fig:
        return ""
    inner = fig.group(1)
    pic = re.search(r"<picture[\s\S]*?</picture>", inner)
    cap = re.search(r"<figcaption[^>]*>([\s\S]*?)</figcaption>", inner)
    if not pic:
        return ""
    credit = cap.group(1).strip() if cap else ""
    # The ramp caption is often "Photo: Place · Photo: Author, license".
    # Keep it verbatim so the license line is not rewritten.
    if not credit:
        credit = "Photograph credited on the original plate."
    # Make the picture decorative-height via CSS; keep alt and sources.
    return _wrap_strip_media(
        '<figure class="strip hp3-strip" data-hp3-strip="fresh">%s%s</figure>'
        % (pic.group(0), _credit_figcaption(credit))
    )


def _salt_strip(existing: str) -> str:
    """Keep the existing licensed docks strip and add a figcaption credit (not on-image)."""
    if existing:
        fig = existing
        if 'class="strip"' in fig and "hp3-strip" not in _attr_class(fig):
            fig = fig.replace('class="strip"', 'class="strip hp3-strip"', 1)
        elif "class='strip'" in fig and "hp3-strip" not in _attr_class(fig):
            fig = fig.replace("class='strip'", "class='strip hp3-strip'", 1)
        if "<figcaption" not in fig:
            fig = fig.replace(
                "</figure>",
                _credit_figcaption(html.escape(SALT_STRIP_CREDIT, False)) + "</figure>",
                1,
            )
        return _wrap_strip_media(fig)
    # Fallback only if the page omitted the strip script: same files already on the site.
    return _wrap_strip_media(
        '<figure class="strip hp3-strip" data-hp3-strip="salt">'
        '<picture class="nstrip-l"><img src="/static/night-strip/docks-phone-l-390.jpg" '
        'alt="%s" width="195" height="88" loading="lazy" decoding="async"></picture>'
        '<picture class="nstrip-r"><img src="/static/night-strip/docks-phone-r-390.jpg" '
        'alt="" width="195" height="88" loading="lazy" decoding="async"></picture>'
        "%s</figure>"
        % (html.escape(SALT_STRIP_ALT, False), _credit_figcaption(html.escape(SALT_STRIP_CREDIT, False)))
    )


def _apply_phase3_html(text: str, rid: str, wind: dict | None = None) -> str:
    fresh = _is_fresh(rid)
    helm_i = text.find('<section class="helm"')
    if helm_i < 0:
        return text
    helm_j = _balanced_s(text, helm_i, "section")
    if helm_j < 0:
        return text
    helm = text[helm_i:helm_j]
    cl_i, cl_j, cluster = _slice_by_class(helm, "div", "cluster")
    if cl_i < 0:
        return text
    panel = _build_panel(cluster, fresh, wind)
    helm = helm[:cl_i] + panel + helm[cl_j:]

    tools_i = text.find('<section class="mwt"')
    tools_j = _balanced_s(text, tools_i, "section") if tools_i >= 0 else -1
    tools = text[tools_i:tools_j] if tools_i >= 0 and tools_j > tools_i else ""

    gates_i = text.find('<section class="gates"')
    gates_j = _balanced_s(text, gates_i, "section") if gates_i >= 0 else -1
    gates = text[gates_i:gates_j] if gates_i >= 0 and gates_j > gates_i else ""

    quay = _build_quay(text, rid, fresh, tools, gates)

    # Existing photographic strip (salt night-strip or a freshwater plate).
    strip_i, strip_j, strip_fig = _slice_by_class(text, "figure", "strip")
    if fresh:
        new_strip = _fresh_strip_from_ramp(tools)
        if not new_strip and strip_fig:
            # Keep a credited existing strip rather than invent a photo.
            new_strip = strip_fig.replace('class="strip one"', 'class="strip one hp3-strip"', 1)
            new_strip = new_strip.replace('class="strip"', 'class="strip hp3-strip"', 1)
            new_strip = _wrap_strip_media(new_strip)
    else:
        new_strip = _salt_strip(strip_fig)

    # Reassemble: head + helm + strip + quay + remainder, dropping old tools, gates, and the later strip.
    # Work from the original with the helm already rewritten by splicing the whole document.
    head = text[:helm_i]
    # After helm, skip original tools and gates; they are replaced by quay.
    after_helm = text[helm_j:]
    # Remove tools and gates from after_helm (indices are in full text).
    def _cut(s: str, start: int, end: int, original_base: int) -> str:
        if start < 0 or end < 0:
            return s
        a, b = start - original_base, end - original_base
        if 0 <= a < b <= len(s):
            return s[:a] + s[b:]
        return s

    remainder = after_helm
    # Cut from the end so earlier indices stay valid when both are in after_helm.
    cuts = []
    if gates_i >= helm_j and gates_j > gates_i:
        cuts.append((gates_i, gates_j))
    if tools_i >= helm_j and tools_j > tools_i:
        cuts.append((tools_i, tools_j))
    # The salt/fresh strip that lived in The Coast: remove it after we move it.
    if strip_i >= helm_j and strip_j > strip_i:
        cuts.append((strip_i, strip_j))
    for a, b in sorted(cuts, reverse=True):
        remainder = _cut(remainder, a, b, helm_j)

    # Mark the document as Phase 3 and return.
    out = head + helm + (new_strip or "") + quay + remainder
    if "data-helm-phase3" not in out:
        out = re.sub(
            r"<html\b([^>]*)>",
            r"<html\1 data-helm-phase3>",
            out,
            count=1,
        )
    return out


def apply_phase3(data: bytes, rid: str, wind: dict | None = None) -> bytes:
    """Preview-only homepage transform: one instrument panel, two-lane seas, tiles, credited strip."""
    if not data or b'class="cluster' not in data:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    try:
        out = _apply_phase3_html(text, rid or "", wind)
    except Exception:
        return data
    return out.encode("utf-8")


# ===== BEGIN wind-instrument block: Concept B Signature Wind Instrument, Phase 1 (Ed t617u, 30 Nov 2026, preview only) =====
# Self-contained (uses only _num, _parse_t, _hour_lbl, _kind_from, DIRS, html, re) so it can move to a shared module.
#
# One renderer for the preview homepage (salt + fresh) and Before You Launch.
# State dict keys (Data Specialist contract): kind, speed_kt, gust_kt, gust_same,
# from_deg, from_name, blowing_name, arrow_deg, phrase, label, station_name, time,
# age_min, source. Missing keys are tolerated; a missing value is shown as
# unavailable, never as zero. The arrow points DOWNWIND: arrow_deg = (from_deg+180)%360,
# rotating the north-up arrow graphic clockwise.

WI_KINDS = ("observed", "forecast", "related", "stale", "calm", "variable", "unavailable")
WI_LABELS = {
    "observed": "Observed",
    "forecast": "Forecast",
    "related": "Related station",
    "stale": "Stale",
    "calm": "Calm",
    "variable": "Variable",
    "unavailable": "Unavailable",
}
_WI_ALIAS = {"obs": "observed", "fcst": "forecast", "model": "forecast", "rel": "related",
             "regional": "related", "off": "unavailable", "unav": "unavailable", "vrb": "variable"}
_WI_16 = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")
_WI_NAMES = {
    "N": "North", "NNE": "North-Northeast", "NE": "Northeast", "ENE": "East-Northeast",
    "E": "East", "ESE": "East-Southeast", "SE": "Southeast", "SSE": "South-Southeast",
    "S": "South", "SSW": "South-Southwest", "SW": "Southwest", "WSW": "West-Southwest",
    "W": "West", "WNW": "West-Northwest", "NW": "Northwest", "NNW": "North-Northwest",
}


def wi_point(deg) -> str:
    """16-point compass abbreviation for a bearing, '' when missing."""
    d = _num(deg)
    if d is None:
        return ""
    return _WI_16[int(((d % 360) + 11.25) // 22.5) % 16]


_WI_8 = ("North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest")


def wi_name8(deg) -> str:
    """8-point name in words (45-degree sectors centred on each point). Not used in the phrase."""
    d = _num(deg)
    if d is None:
        return ""
    return _WI_8[int(((d % 360) + 22.5) // 45) % 8]


def wi_name16(deg) -> str:
    """16-point name in words, same sectors as wi_point / conditions.compass."""
    p = wi_point(deg)
    return _WI_NAMES.get(p, "") if p else ""


def wi_clock(v) -> str:
    """'5:24 AM ET' from an ISO time; non-ISO text (already formatted) passes through."""
    if not v:
        return ""
    t = str(v)
    if re.match(r"^\d{4}-\d\d-\d\dT", t):
        try:
            return _parse_t(t).strftime("%-I:%M %p ET")
        except (TypeError, ValueError):
            return t
    return t


def wi_arrow_deg(from_deg) -> float | None:
    """Downwind arrow rotation: where the air is going, (from+180) % 360."""
    d = _num(from_deg)
    if d is None:
        return None
    return round((d + 180.0) % 360.0, 1)


def _wi_kind(state: dict) -> str:
    k = str(state.get("kind") or "").strip().lower()
    k = _WI_ALIAS.get(k, k)
    if k not in WI_KINDS:
        k = "observed" if _num(state.get("speed_kt")) is not None else "unavailable"
    return k


def _wi_int(v) -> str:
    n = _num(v)
    return "" if n is None else str(int(round(n)))


def wi_normalize(state) -> dict:
    """Fill derived keys (names, arrow, phrase) without inventing readings."""
    s = dict(state or {}) if isinstance(state, dict) else {}
    kind = _wi_kind(s)
    # Data contract: calm / variable are booleans that can sit under forecast/related/stale kinds.
    calm = bool(s.get("calm")) or kind == "calm"
    variable = (bool(s.get("variable")) or kind == "variable") and not calm
    s["calm"], s["variable"] = calm, variable
    frm = _num(s.get("from_deg"))
    if frm is not None:
        frm = frm % 360
    if kind == "unavailable" or calm or variable:
        frm = None  # no direction to mark, and no arrow
    pt = wi_point(frm)
    arrow = _num(s.get("arrow_deg"))
    if frm is not None:
        # Always derive from from_deg so a bad arrow_deg can never point upwind.
        arrow = wi_arrow_deg(frm)
    else:
        arrow = None
    # Always derive 16-point names from the bearing so the phrase matches the abbreviation
    # (never "WSW 240°" beside "From the Southwest" or "From the West").
    from_name = wi_name16(frm) if frm is not None else ""
    blowing = wi_name16(arrow) if arrow is not None else ""
    phrase = s.get("phrase") or ""
    if arrow is not None and from_name and blowing:
        phrase = "From the %s · Blowing %s" % (from_name, blowing)
    elif not phrase:
        phrase = "Calm" if calm else ("Variable direction" if variable else "")
    if kind == "forecast" and s.get("valid_time") and not s.get("time"):
        s["time"] = "valid " + wi_clock(s["valid_time"])
    s["time"] = wi_clock(s.get("time") or s.get("when_text"))
    s.update(kind=kind, from_deg=frm, from_short=pt or (s.get("from_short") if frm is not None else ""), arrow_deg=arrow, from_name=from_name,
             blowing_name=blowing, phrase=phrase, label=s.get("label") or WI_LABELS[kind])
    if kind == "unavailable":
        s["speed_kt"] = None
        s["gust_kt"] = None
    return s


def _wi_ticks(compact: bool = False) -> str:
    """Marine-bezel ticks between the letters (r84-90). Hero: no tick within 10 degrees of a letter.
    Compact (harbor inset, N letter only): cardinal ticks at E/S/W instead."""
    import math as _m
    out = []
    for i in range(72):
        a = i * 5
        off = min(a % 45, 45 - a % 45)
        if compact:
            if a % 90 != 0 or a == 0:
                continue
            r1, r2, cls = 90.0, 76.0, "wi-tk wi-tk-c"
        else:
            if off < 10:
                continue
            r1, r2, cls = (90.0, 83.0, "wi-tk wi-tk-m") if a % 15 == 0 else (90.0, 86.0, "wi-tk")
        rad = _m.radians(a)
        out.append('<line class="%s" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>' % (
            cls, r1 * _m.sin(rad), -r1 * _m.cos(rad), r2 * _m.sin(rad), -r2 * _m.cos(rad)))
    return "".join(out)


_WI_TICKS = _wi_ticks()
_WI_TICKS_COMPACT = _wi_ticks(compact=True)


# Letter ring: (centre radius, half-size of the glyph box) in viewBox units. The arrow stays inside
# min(r - half) at every bearing, so no letter is ever covered (Ed, 30 Nov).
WI_LABEL_R = {"cardinal": (82.0, 10.0), "intercardinal": (83.0, 6.5)}


def _wi_cards() -> str:
    import math as _m
    out = []
    for i, n in enumerate(("N", "NE", "E", "SE", "S", "SW", "W", "NW")):
        a = _m.radians(i * 45)
        major = i % 2 == 0
        r = WI_LABEL_R["cardinal"][0] if major else WI_LABEL_R["intercardinal"][0]
        x, y = r * _m.sin(a), -r * _m.cos(a)
        out.append('<text class="wi-cd%s" x="%.1f" y="%.1f">%s</text>' % (
            "" if major else " wi-cd-i", x, y, n))
    return "".join(out)


_WI_CARDS = _wi_cards()

# Native orientation: arrow tip at the top (north). rotate(arrow_deg) turns it clockwise.
WI_ARROW = (
    '<line class="wi-shaft" x1="0" y1="56" x2="0" y2="-38"/>'
    '<path class="wi-head" d="M0 -70 L17 -34 L0 -42 L-17 -34 Z"/>'
    '<path class="wi-tail" d="M-10 67 L0 55 L10 67"/>'
)
WI_FROM = '<path class="wi-from" d="M0 -92 L-9 -105 L9 -105 Z"/>'  # on the brass rim, outboard of the letters


def wi_dial_svg(s: dict, size: str = "hero") -> str:
    kind = s["kind"]
    arrow = s.get("arrow_deg")
    frm = s.get("from_deg")
    parts = [
        '<circle class="wi-bezel" r="95"/>',
        '<circle class="wi-face" r="91"/>',
        '<g class="wi-ticks">%s</g>' % (_WI_TICKS_COMPACT if size == "compact" else _WI_TICKS),
    ]
    if size != "compact":
        parts.append('<g class="wi-cards">%s</g>' % _WI_CARDS)
    else:
        parts.append('<text class="wi-cd wi-cd-n" x="0" y="-74">N</text>')
    if arrow is not None:
        parts.append('<g class="wi-arrow" data-arrow-deg="%s" transform="rotate(%s)">%s</g>' % (
            _fmt_deg(arrow), _fmt_deg(arrow), WI_ARROW))
    elif s.get("calm"):
        parts.append('<circle class="wi-calm-ring" r="26"/><text class="wi-mid" y="1">CALM</text>')
    elif s.get("variable"):
        parts.append('<circle class="wi-vrb-ring" r="30"/><text class="wi-mid" y="1">VRB</text>')
    elif kind == "unavailable":
        parts.append('<text class="wi-mid wi-mid-off" y="1">—</text>')
    if frm is not None:
        parts.append('<g class="wi-from-g" data-from-deg="%s" transform="rotate(%s)">%s</g>' % (
            _fmt_deg(frm), _fmt_deg(frm), WI_FROM))
    if arrow is not None:
        parts.append('<circle class="wi-hub" r="7"/>')
    return (
        '<svg class="wi-dial" viewBox="-100 -100 200 200" role="img" aria-label="%s" '
        'focusable="false">%s</svg>' % (html.escape(_wi_aria(s), True), "".join(parts))
    )


def _fmt_deg(v) -> str:
    v = float(v)
    return str(int(v)) if v == int(v) else ("%.1f" % v)


def _wi_aria(s: dict) -> str:
    kind = s["kind"]
    sp, gu = _wi_int(s.get("speed_kt")), _wi_int(s.get("gust_kt"))
    lab = s.get("label") or WI_LABELS[kind]
    if kind == "unavailable":
        return "Wind compass: %s. No reading." % lab
    bits = ["Wind compass, %s." % lab.lower()]
    if s.get("calm"):
        bits.append("Calm.")
    elif s.get("variable"):
        bits.append("Direction variable.")
    elif s.get("from_name"):
        bits.append("Brass marker on the rim at the %s, where the wind comes from; the arrow points %s, where it is blowing." % (
            s["from_name"], s.get("blowing_name") or ""))
    if sp:
        bits.append("%s knots%s." % (sp, (", gusts %s" % gu) if gu and not s.get("gust_same") else ""))
    return " ".join(bits)


def wi_label_text(lab: str) -> str:
    """Data labels are upper case ('RELATED STATION', 'FORECAST (valid 6:00 AM ET)'); show sentence case
    for the words before any parenthetical so the time stays as given."""
    lab = str(lab or "")
    head, sep, rest = lab.partition("(")
    if head.strip() and head.upper() == head:
        head = head.capitalize()
    return head + sep + rest


def _wi_tag(s: dict) -> str:
    kind = s["kind"]
    lab = wi_label_text(s.get("label") or WI_LABELS[kind])
    age = _num(s.get("age_min"))
    if kind == "stale" and age is not None and "min" not in lab:
        lab = "%s · %d min old" % (lab, int(round(age)))
    return '<span class="wi-tag wi-t-%s"><i aria-hidden="true"></i>%s</span>' % (kind, html.escape(lab, False))


def _wi_readings(s: dict, size: str) -> str:
    kind = s["kind"]
    sp = _wi_int(s.get("speed_kt"))
    gu = _wi_int(s.get("gust_kt"))
    out = []
    if kind == "unavailable":
        out.append('<p class="wi-spd wi-spd-off">—</p><p class="wi-gust">Wind reading unavailable</p>')
        return "".join(out)
    calm = bool(s.get("calm"))
    if calm:
        out.append('<p class="wi-spd wi-spd-calm">Calm%s</p>' % (
            ('<small> %s kt</small>' % sp) if sp not in ("", "0") else ""))
    elif sp:
        out.append('<p class="wi-spd">%s<small>kt</small></p>' % sp)
    else:
        out.append('<p class="wi-spd wi-spd-off">—<small>kt</small></p>')
    if not calm:
        if s.get("gust_same") and sp:
            out.append('<p class="wi-gust">Gust %s kt <span>(same as sustained)</span></p>' % sp)
        elif gu:
            out.append('<p class="wi-gust">Gust <b>%s</b> kt</p>' % gu)
        elif size != "compact" and kind != "forecast":
            out.append('<p class="wi-gust wi-dim">Gust not reported</p>')
    if s.get("variable"):
        out.append('<p class="wi-dir">Variable</p>')
    elif s.get("from_short") and s.get("from_deg") is not None:
        out.append('<p class="wi-dir">%s <span>%s°</span></p>' % (
            html.escape(s["from_short"], False), _fmt_deg(round(s["from_deg"]))))
    if s.get("phrase") and size != "compact" and s.get("arrow_deg") is not None:
        # Wrap at the middot on a narrow readings column so a 16-point phrase does not overflow.
        ph = s["phrase"]
        if " · " in ph:
            a, b = ph.split(" · ", 1)
            ph_html = '%s<span class="wi-ph-sep"> · </span>%s' % (html.escape(a, False), html.escape(b, False))
        else:
            ph_html = html.escape(ph, False)
        out.append('<p class="wi-phrase">%s</p>' % ph_html)
    return "".join(out)


def _wi_src(s: dict) -> str:
    name = str(s.get("station_name") or "")
    sid = str(s.get("station_id") or "")
    bits = [b for b in (name, sid if sid and sid not in name else "", s.get("time")) if b]
    if s.get("kind") == "forecast" and s.get("run_time"):
        bits.append("run " + wi_clock(s["run_time"]))
    src = str(s.get("source") or "")
    line = " · ".join(html.escape(str(b), False) for b in bits)
    if src and src not in name and not src.startswith("http") and len(src) < 80:
        line = (line + (" · " if line else "")) + html.escape(str(src), False)
    return ('<p class="wi-src"><b>Source</b> %s</p>' % line) if line else ""


def _wi_strip(strip) -> str:
    rows = []
    for h in (strip or [])[:8]:
        if not isinstance(h, dict):
            continue
        sp = _wi_int(h.get("speed_kt"))
        frm = _num(h.get("from_deg"))
        t = str(h.get("time") or "")
        if re.match(r"^\d{4}-\d\d-\d\dT", t):
            try:
                t = _hour_lbl(_parse_t(t))
            except (TypeError, ValueError):
                pass
        t = html.escape(t, False)
        if not t or (not sp and frm is None):
            continue
        arr = ""
        if frm is not None:
            arr = ('<svg class="wi-sa" viewBox="-10 -10 20 20" aria-hidden="true" focusable="false">'
                   '<g transform="rotate(%s)"><path d="M0 -9 L6 3 L0 0 L-6 3 Z"/><line x1="0" y1="0" x2="0" y2="8"/></g></svg>'
                   % _fmt_deg(wi_arrow_deg(frm)))
        fs = html.escape(str(h.get("from_short") or wi_point(frm)), False)
        rows.append('<li><span class="wi-st">%s</span>%s<span class="wi-ss">%s</span>'
                    '<span class="wi-sd">%s</span></li>' % (t, arr, sp or "—", fs))
    if not rows:
        return ""
    return ('<div class="wi-strip" role="group" aria-label="NWS hourly wind forecast, knots">'
            '<p class="wi-strip-h">NWS hourly · kt <span class="wi-tag wi-t-forecast"><i aria-hidden="true"></i>Forecast</span></p>'
            '<ol>%s</ol></div>' % "".join(rows))


def _wi_harbor(h) -> str:
    if not isinstance(h, dict) or not h:
        return ""
    s = wi_normalize(h)
    return (
        '<div class="wi-harbor" role="group" aria-label="Harbor wind, a separate station">'
        '<div class="wi-hb-dial">%s</div><div class="wi-hb-read"><p class="wi-hb-h">Harbor wind %s</p>'
        '<p class="wi-hb-v">%s</p>%s</div></div>'
    ) % (
        wi_dial_svg(s, "compact"),
        _wi_tag(s),
        _wi_hb_value(s),
        _wi_src(s),
    )


def _wi_hb_value(s: dict) -> str:
    if s["kind"] == "unavailable":
        return "Unavailable"
    if s.get("calm"):
        return "Calm"
    sp, gu = _wi_int(s.get("speed_kt")), _wi_int(s.get("gust_kt"))
    d = "Variable" if s.get("variable") else (s.get("from_short") or "")
    v = ("%s %s kt" % (d, sp)).strip() if sp else (d or "—")
    if gu and not s.get("gust_same"):
        v += " · gust %s" % gu
    return html.escape(v, False)


def render_wind_instrument(state, harbor=None, strip=None, size: str = "hero",
                           title: str = "Wind", note: str = "") -> str:
    """Concept B Signature Wind Instrument. size: 'hero' (side by side where width
    permits, stacked below 300 px) or 'compact'."""
    s = wi_normalize(state)
    size = "compact" if size == "compact" else "hero"
    note = note or s.get("note") or ""
    note_html = ('<p class="wi-note">%s</p>' % html.escape(note, False)) if note else ""
    return (
        '<div class="wi wi--%s wi--%s%s" data-wi-kind="%s">'
        '<div class="wi-head"><h3 class="wi-title">%s</h3>%s</div>'
        '<div class="wi-body"><div class="wi-dialbox">%s'
        '<p class="wi-key" aria-hidden="true"><i class="wi-k-from"></i>From <i class="wi-k-to"></i>Blowing to</p></div>'
        '<div class="wi-read">%s</div></div>%s%s%s%s</div>'
    ) % (
        size, s["kind"], (" wi--is-calm" if s.get("calm") else "") + (" wi--is-variable" if s.get("variable") else ""),
        s["kind"], html.escape(title, False), _wi_tag(s),
        wi_dial_svg(s, size), _wi_readings(s, size),
        _wi_src(s), note_html, _wi_strip(strip), _wi_harbor(harbor),
    )


# --- Adapters from existing helm markup/data (stubs until the Data state dict lands) ---

_WI_DIR_RE = re.compile(r'<span class="dir">\s*(?:from\s+)?([^<]*?)\s*</span>', re.I)


def wi_state_from_dial(block: str, fresh: bool = False) -> tuple[dict, str]:
    """Adapter: existing homepage dial-wrap markup -> state dict, plus any model note."""
    kind = _kind_from(block, "Forecast" if fresh else "Observed").lower()
    if 'aria-label="Wind, unavailable"' in block or 'dial-read off' in block:
        kind = "unavailable"
    rot = re.search(r'<g transform="rotate\(([-\d.]+) 80 80\)">', block)
    big = re.search(r'<span class="big">\s*([\d.]+)\s*<small>', block)
    gust = re.search(r'GUST <b>([\d.]+)</b>', block)
    dm = _WI_DIR_RE.search(block)
    dtxt = (dm.group(1) if dm else "").strip()
    src = re.search(r'<p class="src">([\s\S]*?)</p>', block)
    sub = re.search(r'<p class="sub">([\s\S]*?)</p>', block)
    st = {"kind": kind}
    if big:
        st["speed_kt"] = float(big.group(1))
    if gust:
        st["gust_kt"] = float(gust.group(1))
    if dtxt.lower() == "calm" or ('class="dial-read"' in block and dtxt.lower() == "calm"):
        st["kind"] = "calm"
    elif dtxt.upper() in ("VRB", "VARIABLE"):
        st["kind"] = "variable"
    elif rot and kind != "unavailable":
        st["from_deg"] = float(rot.group(1)) % 360  # dial_html rotates to the FROM bearing
    if src:
        st["station_name"] = html.unescape(re.sub(r"<[^>]+>", "", src.group(1))).strip()
    if kind == "forecast":
        st["label"] = "Forecast · model" if "GFS" in (st.get("station_name") or "") else "Forecast"
    note = html.unescape(re.sub(r"<[^>]+>", "", sub.group(1))).strip() if sub else ""
    return st, note


_WI_HARBOR_RE = re.compile(
    r'<div class="led"><span class="lk">HARBOR WIND\s*<i class="k ([a-z]+)">([^<]*)</i></span>'
    r'<b>([^<]*)</b><span class="ls">([^<]*)</span></div>'
)


def wi_harbor_from_ledger(ledger: str) -> tuple[dict | None, str]:
    """Adapter: the ledger's HARBOR WIND row -> harbor state, and the ledger without it."""
    m = _WI_HARBOR_RE.search(ledger or "")
    if not m:
        return None, ledger
    k, val, ls = m.group(1), html.unescape(m.group(3)).strip(), html.unescape(m.group(4)).strip()
    st = {"kind": {"obs": "observed", "fcst": "forecast", "off": "unavailable", "stale": "stale"}.get(k, "observed")}
    vm = re.match(r"^(Calm|VRB|[NESW]{1,3})?\s*([\d.]+)?\s*kt?\s*(?:G\s*([\d.]+))?", val, re.I)
    if val.lower().startswith("calm"):
        st["kind"] = "calm"
    elif vm and vm.group(2):
        st["speed_kt"] = float(vm.group(2))
        if vm.group(3):
            st["gust_kt"] = float(vm.group(3))
        d = (vm.group(1) or "").upper()
        if d == "VRB":
            st["kind"] = "variable"
        elif d in DIRS:
            st["from_deg"] = DIRS[d]
    elif st["kind"] != "unavailable":
        st["kind"] = "unavailable"
    parts = [p.strip() for p in ls.split("·")]
    if parts:
        st["time"] = parts[-1] if re.search(r"\d:\d\d", parts[-1]) else ""
        st["station_name"] = " · ".join(parts[:-1] if st["time"] else parts)
    return st, ledger[: m.start()] + ledger[m.end():]


def wi_state_from_byl(card) -> dict:
    """Adapter: BYL cards.wind_obs -> state dict."""
    c = card if isinstance(card, dict) else {}
    kind = {"obs": "observed", "rel": "related", "fcst": "forecast", "stale": "stale",
            "un": "unavailable", "unav": "unavailable"}.get(str(c.get("kind") or ""), "observed")
    st = {"kind": kind, "label": c.get("tag") or None}
    if _num(c.get("kt")) is not None:
        st["speed_kt"] = _num(c.get("kt"))
    if _num(c.get("gust_kt")) is not None:
        st["gust_kt"] = _num(c.get("gust_kt"))
    if c.get("calm"):
        st["kind"] = "calm"
        st["label"] = None
    elif str(c.get("dir") or "").upper() in ("VRB", "VARIABLE"):
        st["kind"] = "variable"
        st["label"] = None
    elif _num(c.get("deg")) is not None:
        st["from_deg"] = _num(c.get("deg"))
    if st.get("speed_kt") is None and st["kind"] not in ("calm",):
        st["kind"], st["label"] = "unavailable", None
    st["station_name"] = c.get("source") or ""
    st["time"] = c.get("when") or ""
    return st


def wi_strip_from_hourly(hourly, limit: int = 8) -> list[dict]:
    """Adapter: BYL forecast hourly (mph) -> strip rows in knots. Missing stays missing."""
    out = []
    for h in hourly or []:
        if not isinstance(h, dict) or not h.get("t"):
            continue
        try:
            dt = _parse_t(h["t"])
        except (TypeError, ValueError):
            continue
        mph = _num(h.get("mph"))
        d = str(h.get("dir") or "").upper()
        out.append({"time": _hour_lbl(dt), "speed_kt": None if mph is None else round(mph / 1.15078),
                    "from_deg": DIRS.get(d), "from_short": d if d in DIRS else ""})
        if len(out) >= limit:
            break
    return out


def wi_byl_fragment(card, hourly=None) -> str:
    try:
        import wind_instrument
        from datetime import timezone
        now = datetime.now(timezone.utc)
        st = wind_instrument.from_byl_card(card, now=now)
        strip = wind_instrument.hourly_strip(hourly or [], now=now, hours=8)
    except Exception:  # fallback adapter
        st, strip = wi_state_from_byl(card), wi_strip_from_hourly(hourly)
    inner = render_wind_instrument(st, strip=strip, size="hero", title="Wind now")
    return '<section class="card slot s-wind wi-card" data-card="wind_obs">%s</section>' % inner


def wi_byl_alerts(fragment: str, card) -> str:
    """Compact official banner. Phase 2 (Ed t625u) rebuilds it in p2_warn_html (below)."""
    return p2_warn_html(fragment, card)
# ===== END wind-instrument block =====


# ===== BEGIN Phase 2 block: Signature Helm integration and visual balance (Ed t625u, 30 Nov 2026, preview only) =====
# Presentation only. Never changes readings, station choices, alert content or public routes.
P2_MARK = "data-helm-p2"
_P2_FLAG_HOME = ('<p class="hp1-flag"><b>Private preview</b> Signature Helm Phase 2 · integrated homepage, '
                 'Concept B wind, tablet and desktop grid. Not public.</p>')
_P2_FLAG_BYL = ('<p class="hp1-flag"><b>Private preview</b> Signature Helm Phase 2 · Before You Launch: '
                'wind above the access details, compact official notice. Not public.</p>')
_P2_CLOSURE = re.compile(
    r"(?i)\b(clos(?:ed|ure|ing)|restrict\w*|limited|no (?:public )?launch|unsafe|danger\w*|hazard\w*|"
    r"warning|advisory|do not|prohibit\w*|out of service|under construction|damaged)\b"
)


def _p2_text(frag: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", frag or ""))).strip()


def _p2_mark(text: str, kind: str) -> str:
    if P2_MARK in text[:4000]:
        return text
    return re.sub(r"<html\b([^>]*)>", r'<html\1 %s="%s">' % (P2_MARK, kind), text, count=1)


# --- Official warnings: compact card (BYL) --------------------------------------------------------

def p2_alert_status(a: dict, now: datetime | None = None) -> tuple[str, str]:
    """('Current'|'Upcoming'|'Active', css). Upcoming only when the alert states a future onset.
    The BYL card carries no onset field today, so it reads 'Active' (listed by NWS as an active alert)."""
    now = now or datetime.now(ET)
    for k in ("onset", "effective", "starts", "begins"):
        v = a.get(k) if isinstance(a, dict) else None
        if not v:
            continue
        try:
            t = _parse_t(v)
        except (TypeError, ValueError):
            t = None
        if t is None:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=ET)
        if t > now:
            return "Upcoming", "up"
        return "Current", "cur"
    return "Active", "act"


def p2_warn_html(fragment: str, card, now: datetime | None = None) -> str:
    """Rebuild the official NWS alert card as a compact banner (~90-110 px on phones).
    Keeps: official title(s) verbatim, timing, severity, current/upcoming status, +N other hazards,
    the Details expansion with every headline and source line, and the Full NWS text link."""
    if not fragment or not isinstance(card, dict) or "hp2-warn" in fragment:
        return fragment
    items = [a for a in (card.get("alerts") or []) if isinstance(a, dict) and a.get("event")]
    if not items or 'data-card="alerts"' not in fragment:
        return fragment
    a = items[0]
    events = list(dict.fromkeys(str(x["event"]) for x in items))
    others = events[1:]
    st, st_cls = p2_alert_status(a, now)
    bits = []
    if st == "Upcoming":
        for k in ("onset", "effective", "starts", "begins"):
            if a.get(k):
                try:
                    bits.append("From " + _parse_t(a[k]).astimezone(ET).strftime("%-I:%M %p ET"))
                except (TypeError, ValueError, AttributeError):
                    pass
                break
    try:
        if a.get("ends"):
            t = _parse_t(a["ends"])
            bits.append(("until " if bits else "Until ") + t.astimezone(ET).strftime("%-I:%M %p ET"))
    except (TypeError, ValueError, AttributeError):
        pass
    if a.get("severity"):
        bits.append("Severity: %s" % a["severity"])
    when_line = " · ".join(bits)
    det = re.search(r"<details>[\s\S]*?</details>", fragment)
    details = det.group(0) if det else ""
    if details:
        details = details.replace("<details>", '<details class="hp2-w-det">', 1).replace(
            "<summary>Details</summary>",
            '<summary aria-label="Details for %d NWS alert%s">Details</summary>' % (len(items), "" if len(items) == 1 else "s"),
            1,
        )
    lk = re.search(r'<a class="lk2" href="([^"]*)"[^>]*>', fragment)
    link = lk.group(1) if lk else html.escape(str(card.get("link") or "https://www.weather.gov/"), True)
    ext = re.search(r'Full NWS text(<svg[\s\S]*?</svg>)', fragment)
    eyebrow = re.search(r'<div class="eyebrow">([\s\S]*?)</div>', fragment)
    eb = eyebrow.group(1) if eyebrow else "Official notice · NWS"
    more = ""
    if others:
        more = '<span class="hp2-w-more"><b>+%d</b> %s</span>' % (len(others), html.escape(", ".join(others), False))
    sev = str(a.get("severity") or "")
    return (
        '<section class="card adv slot s-alerts hp2-warn hp2-w-%s" data-card="alerts" role="alert" '
        'aria-label="Official NWS notice: %s">'
        '<div class="hp2-w-top"><span class="hp2-w-st">%s</span><h3 class="hp2-w-t">%s</h3>%s</div>'
        '%s'
        '<div class="hp2-w-act">%s<a class="lk2 hp2-w-lk" href="%s" rel="noopener">Full NWS text%s</a>'
        '<span class="hp2-w-src">%s</span></div></section>'
        % (
            st_cls,
            html.escape(", ".join(events), True),
            st,
            html.escape(events[0], False),
            more,
            ('<p class="hp2-w-when wi-when" data-sev="%s">%s</p>' % (html.escape(sev, True), html.escape(when_line, False))) if when_line else "",
            details,
            link,
            ext.group(1) if ext else "",
            eb,
        )
    )


# --- Before You Launch order ------------------------------------------------------------------------

def p2_access_is_critical(access_card: str) -> bool:
    """A confirmed closure, restriction or safety notice in the recorded access card."""
    m = re.search(r"<h3>([\s\S]*?)</h3>", access_card or "")
    head = _p2_text(m.group(1)) if m else ""
    if not head or "unverified" in head.lower():
        return False
    if re.search(r"(?i)not a live open/closed", head):
        head = re.sub(r"(?i)not a live open/closed\w*", "", head)
    return bool(_P2_CLOSURE.search(head))


def p2_access_summary(access_card: str) -> str:
    """Compact recorded access status: headline and the 'recorded ... ' source line, verbatim."""
    m = re.search(r"<h3>([\s\S]*?)</h3>", access_card)
    if not m:
        return ""
    head = m.group(1)
    src = re.search(r'<p class="src"[^>]*><span>([\s\S]*?)</span></p>', access_card)
    src_html = src.group(1) if src else ""
    tagm = re.search(r'<span class="tag t-rec">[\s\S]*?</span>', access_card)
    return (
        '<aside class="hp2-acc" aria-label="Recorded access status">'
        '<p class="hp2-acc-h"><span class="lbl">Access</span>%s<b>%s</b></p>'
        '%s<a class="hp2-acc-lk" href="#hp2-access">Ramp access details</a></aside>'
        % (tagm.group(0) if tagm else "", head, ('<p class="hp2-acc-src">%s</p>' % src_html) if src_html else "")
    )


def p2_byl_html(text: str) -> str:
    """Preview BYL order: official notices -> (confirmed closure/restriction) -> compact access summary
    -> Wind instrument -> detailed access card + sun -> forecasts, water, map ... (unchanged)."""
    if 'class="hp2-acc"' in text or "hp2-windsec" in text:
        return text
    mi = text.find("<main")
    if mi < 0:
        return text
    acc_i = text.find('<section class="card"><div class="acc">', mi)
    acc_j = _balanced_s(text, acc_i, "section") if acc_i >= 0 else -1
    if acc_i < 0 or acc_j < 0:
        return text
    acc = text[acc_i:acc_j]
    # Sun card directly after access (kept beside it).
    sun_i = text.find('<section class="card rd sunrow"', acc_j)
    sun_j = _balanced_s(text, sun_i, "section") if sun_i == acc_j else -1
    sun = text[sun_i:sun_j] if sun_j > 0 else ""
    w_m = re.search(r'<section class="card[^"]*" data-card="wind_obs"', text[mi:])
    wind = ""
    if w_m:
        w_i = mi + w_m.start()
        w_j = _balanced_s(text, w_i, "section")
        if w_j > w_i:
            wind = text[w_i:w_j]
            text = text[:w_i] + text[w_j:]
    # Recompute after the wind cut (wind is after access in the public order).
    acc_i = text.find(acc, mi)
    end = acc_i + len(acc) + len(sun)
    critical = p2_access_is_critical(acc)
    acc_d = acc.replace('<section class="card">', '<section class="card hp2-acc-card%s" id="hp2-access">'
                        % (" hp2-acc-crit" if critical else ""), 1)
    wind_sec = (
        '<section class="sec hp2-windsec"><h2>Wind<em>NWS · NOAA</em></h2>%s</section>' % wind
    ) if wind else ""
    if critical:
        # A confirmed closure / restriction stays prominent above the wind.
        block = acc_d + wind_sec + ('<div class="hp2-side">%s</div>' % sun if sun else "")
    else:
        block = p2_access_summary(acc) + wind_sec + '<div class="hp2-side">%s%s</div>' % (acc_d, sun)
    return text[:acc_i] + block + text[end:]


def p2_byl(data: bytes) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    try:
        out = p2_byl_html(text)
    except Exception:
        return data
    out = out.replace(_flag().decode("utf-8"), _P2_FLAG_BYL, 1)
    return _p2_mark(out, "byl").encode("utf-8")


# --- Homepage: one publication ----------------------------------------------------------------------

def _p2_lane(kicker: str, sub: str, cls: str) -> str:
    return '<p class="hp2-lane %s"><b>%s</b><span>%s</span></p>' % (cls, kicker, sub)


def _p2_next(href: str, label: str, sub: str = "") -> str:
    return (
        '<p class="hp2-next"><a href="%s"><span class="hp2-next-k">Next</span><b>%s</b>%s'
        '<i aria-hidden="true">→</i></a></p>'
        % (_esc(href), label, ('<span class="hp2-next-s">%s</span>' % sub) if sub else "")
    )


def _p2_wide_strip(text: str) -> str:
    """Tablet/desktop: serve the existing wide crops of the same credited docks photograph
    (static/night-strip/docks-wide-*, Photo: Ed Cogdell / The Coastal Brief). No new image files."""
    for side in ("l", "r"):
        phone = '<source type="image/avif" srcset="/static/night-strip/docks-phone-%s-390.avif 390w">' % side
        if phone in text and ("docks-wide-%s-768" % side) not in text:
            wide = (
                '<source media="(min-width:768px)" type="image/avif" sizes="50vw" '
                'srcset="/static/night-strip/docks-wide-%(s)s-768.avif 768w, /static/night-strip/docks-wide-%(s)s-1152.avif 1152w">'
                '<source media="(min-width:768px)" type="image/webp" sizes="50vw" '
                'srcset="/static/night-strip/docks-wide-%(s)s-768.webp 768w, /static/night-strip/docks-wide-%(s)s-1152.webp 1152w">'
            ) % {"s": side}
            text = text.replace(phone, wide + phone, 1)
    return text


def p2_home_html(text: str, rid: str) -> str:
    if "hp2-lane" in text:
        return text
    fresh = _is_fresh(rid)
    if not fresh:
        text = _p2_wide_strip(text)
    has = lambda h: ('href="%s"' % h) in text  # noqa: E731
    # Know the Water lane over the tools; Live the Coast lane over the coast chapter.
    qi = text.find('<section class="mwt hp3-quay"')
    if qi >= 0:
        sub = "Lake conditions, tools and viewers" if fresh else "Conditions, marine tools and viewers"
        text = text[:qi] + _p2_lane("Know the Water", sub, "hp2-lane-water") + text[qi:]
    # Natural "next" links between chapters (existing destinations only).
    ow = text.find('<section class="chapter water"')
    sc = text.find('<section class="sc ')
    qi = text.find('<section class="mwt hp3-quay"')
    if qi >= 0:
        qj = _balanced_s(text, qi, "section")
        if qj > 0:
            if sc >= 0:
                nxt = _p2_next("#showcase", "Wind &amp; Radar", "Full-screen viewers for this water")
            elif ow >= 0:
                nxt = _p2_next("#ow-h", "I. On the Water", "Fishing reports and regulations")
            else:
                nxt = ""
            text = text[:qj - len("</section>")] + nxt + text[qj - len("</section>"):]
    sc = text.find('<section class="sc ')
    if sc >= 0:
        scj = _balanced_s(text, sc, "section")
        if scj > 0 and text.find('<section class="chapter water"') >= 0:
            nxt = _p2_next("#ow-h", "I. On the Water", "Fishing reports, regulations and the featured story")
            text = text[:scj - len("</section>")] + nxt + text[scj - len("</section>"):]
    ow = text.find('<section class="chapter water"')
    cl = text.find('<section class="chapter coast"')
    if ow >= 0 and cl >= 0:
        owj = _balanced_s(text, ow, "section")
        if 0 < owj <= cl:
            parts = [n for h, n in (("/catch-wall", "Catch Wall"), ("/photos", "photography"), ("/coastal-life", "Coastal Life")) if has(h)]
            nxt = _p2_next("#cl-h", "II. The Coast", " · ".join(parts))
            text = text[:owj - len("</section>")] + nxt + text[owj - len("</section>"):]
            cl = text.find('<section class="chapter coast"')
            sub = "Catch Wall, photography and Coastal Life"
            text = text[:cl] + _p2_lane("Live the Coast", sub, "hp2-lane-coast") + text[cl:]
    cl = text.find('<section class="chapter coast"')
    if cl >= 0:
        clj = _balanced_s(text, cl, "section")
        links = [(h, n) for h, n in (("/catch-wall", "Catch Wall"), ("/photos", "All Photos"), ("/coastal-life", "Coastal Life")) if has(h)]
        if clj > 0 and links:
            row = '<nav class="hp2-onward" aria-label="More from The Coastal Brief">%s</nav>' % "".join(
                '<a href="%s">%s<i aria-hidden="true">→</i></a>' % (h, n) for h, n in links
            )
            text = text[:clj - len("</section>")] + row + text[clj - len("</section>"):]
    return text


def p2_home(data: bytes, rid: str) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    try:
        out = p2_home_html(text, rid or "")
    except Exception:
        return data
    out = out.replace(_flag(phase="3").decode("utf-8"), _P2_FLAG_HOME, 1)
    return _p2_mark(out, "home").encode("utf-8")
# ===== END Phase 2 block =====


# ===== BEGIN Phase 3 block: Signature Helm Phase 3 (Ed t626u, 30 Nov 2026, preview only) =====
# Presentation only. Never changes readings, station choices, alert content, flags or public routes.
SH3_MARK = "data-helm-p3"
_SH3_FLAG_HOME = ('<p class="hp1-flag sh3-flag"><b>Private preview</b> Signature Helm Phase 3 · Not public.</p>')
_SH3_FLAG_BYL = ('<p class="hp1-flag sh3-flag"><b>Private preview</b> Signature Helm Phase 3 · Not public.</p>')
_SH3_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _sh3_mark(text: str, kind: str) -> str:
    if SH3_MARK in text[:4000]:
        return text
    return re.sub(r"<html\b([^>]*)>", r'<html\1 %s="%s">' % (SH3_MARK, kind), text, count=1)


# --- Before You Launch: genuinely compact recorded access line -------------------------------------

def sh3_recorded_date(src_html: str) -> str:
    """'recorded 2026-11-22' -> 'Nov 22, 2026'. Empty when the record carries no date (never invented)."""
    m = re.search(r"recorded\s+(\d{4})-(\d{2})-(\d{2})", _p2_text(src_html))
    if not m:
        return ""
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not 1 <= mo <= 12:
        return ""
    return "%s %d, %d" % (_SH3_MONTHS[mo - 1], d, y)


def sh3_access_line(aside: str) -> str:
    """Rebuild the Phase 2 summary aside as one short line: recorded status, 'recorded <date> · not a live
    check', and a disclosure that holds the verbatim record (headline + source line) and the link to the
    detailed access card below. The detailed card keeps the full information."""
    if not aside or "sh3-acc" in aside:
        return aside
    hm = re.search(r"<b>([\s\S]*?)</b></p>", aside)
    if not hm:
        return aside
    head_html = hm.group(1)
    head = _p2_text(head_html)
    short = re.sub(r"(?i)\s*\(not a live check\)\s*", "", head).strip() or head
    src = re.search(r'<p class="hp2-acc-src">([\s\S]*?)</p>', aside)
    src_html = src.group(1) if src else ""
    tag = re.search(r'<span class="tag t-rec">[\s\S]*?</span>', aside)
    date = sh3_recorded_date(src_html)
    qual = ("recorded %s · not a live check" % date) if date else "recorded status · not a live check"
    return (
        '<aside class="hp2-acc sh3-acc" aria-label="Recorded access status">'
        '<details class="sh3-acc-d"><summary>'
        '<span class="sh3-acc-k">Access</span><b class="sh3-acc-st">%s</b>'
        '<span class="sh3-acc-q">%s</span><span class="sh3-acc-more">Source</span></summary>'
        '<div class="sh3-acc-body"><p class="hp2-acc-h">%s<b>%s</b></p>%s'
        '<a class="hp2-acc-lk" href="#hp2-access">Ramp access details</a></div></details></aside>'
        % (
            html.escape(short, False),
            html.escape(qual, False),
            tag.group(0) if tag else "",
            head_html,
            ('<p class="hp2-acc-src">%s</p>' % src_html) if src_html else "",
        )
    )


def sh3_byl_html(text: str) -> str:
    i = text.find('<aside class="hp2-acc"')
    if i < 0:
        return text
    j = text.find("</aside>", i)
    if j < 0:
        return text
    j += len("</aside>")
    return text[:i] + sh3_access_line(text[i:j]) + text[j:]


def sh3_byl(data: bytes) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    if 'data-helm-p2="byl"' not in text[:4000]:
        return data
    try:
        out = sh3_byl_html(text)
    except Exception:
        return data
    out = out.replace(_P2_FLAG_BYL, _SH3_FLAG_BYL, 1)
    return _sh3_mark(out, "byl").encode("utf-8")


# --- Homepage: essential tools row (merged with the old tool tiles; no duplication) ----------------

def _sh3_ramps_routes_on() -> bool:
    """Public /ramps is reachable when PUBLIC_RAMPS or PUBLIC_RAMP_MAP is on (launch_flags)."""
    try:
        import launch_flags
        return bool(launch_flags.ramps_routes_public())
    except Exception:
        return False


def _sh3_chip(href: str, label: str, kind: str) -> str:
    return '<a class="hp3-qcard" href="%s">%s<span class="sh3-chip-t">%s</span></a>' % (
        _esc(href), _ico(kind), html.escape(label, False))


def sh3_tools(quay: str, fresh: bool, rid: str = "") -> tuple[str, str]:
    """(tools_row, slim_quay). Destinations come only from the existing tools section.
    Salt: Find a Ramp, Before You Launch, Tide Charts, Forecasts, Wind, Radar.
    Fresh: Find a Ramp, Before You Launch, Lake Level (River Gauges on a river), Forecasts, Wind, Radar.
    A lake never gets a tide chart. Find a Ramp and Before You Launch stay distinct destinations."""
    hrefs = {}
    for h, w in _iter_anchors(quay):
        t = _text_of(w)
        if t.startswith("Find a Ramp") and "ramp" not in hrefs:
            hrefs["ramp"] = h
        elif t.startswith("Before You Launch") and "byl" not in hrefs:
            hrefs["byl"] = h
        elif h == "/wind":
            hrefs["wind"] = h
        elif h == "/radar":
            hrefs["radar"] = h
        elif t.startswith("Tide Charts") and not fresh:
            hrefs["tide"] = h
        elif t.startswith("Forecasts"):
            hrefs.setdefault("forecast", h)
        elif t.startswith("Lake") and "Gauge" in t and fresh:
            hrefs["gauge"] = h
    order = [("ramp", "Find a Ramp", "ramp"), ("byl", "Before You Launch", "byl")]
    gauge_label = "River Gauges" if "river" in (rid or "") else "Lake Level"   # Neuse River is not a lake
    order += [("gauge", gauge_label, "gauge")] if fresh else [("tide", "Tide Charts", "tide")]
    order += [("forecast", "Forecasts", "forecast"), ("wind", "Wind", "wind"), ("radar", "Radar", "radar")]
    if not _sh3_ramps_routes_on():
        hrefs.pop("ramp", None)   # PUBLIC_RAMPS off: never offer a chip to a route that 404s
    chips = [_sh3_chip(hrefs[k], lab, ico) for k, lab, ico in order if hrefs.get(k)]
    if len(chips) < 4:
        return "", quay
    # Release B: keep the public homepage's Find a Ramp coverage note (folio_entry.RAMP_NOTES, e.g. Hatteras:
    # only Rodanthe is listed) beside the chips; the tools rebuild used to drop it.
    note = ""
    if hrefs.get("ramp"):
        try:
            import signature_helm
            note = signature_helm.ramps_entry(rid or None)[1]
        except Exception:
            note = ""
    row = ('<nav class="sh3-tools" aria-label="Essential tools"><div class="sh3-tools-in">%s</div>%s</nav>'
           % ("".join(chips), ('<p class="sh3-note">%s</p>' % _esc(note, False)) if note else ""))
    slim = re.sub(r'<div class="hp3-quay-grid">[\s\S]*?</div>', "", quay, count=1)
    drop = ("Tide Charts", "Forecasts", "Lake &amp; River Gauges")

    def keep_t3(m):
        return "" if any(("<b>%s</b>" % d) in m.group(0) for d in drop) else m.group(0)
    slim = re.sub(r'<a class="hp3-t3" href="[^"]*">[\s\S]*?</span></span></a>', keep_t3, slim)
    slim = re.sub(r'<div class="hp3-tools-pri" aria-label="Charts and forecasts"></div>', "", slim)
    slim = slim.replace('<h2 id="mwt-h" class="mwt-h">Open the instruments</h2>',
                        '<h2 id="mwt-h" class="mwt-h">%s</h2>' % ("More lake tools" if fresh else "Charts, briefs and regulations"), 1)
    slim = slim.replace('<section class="mwt hp3-quay"', '<section class="mwt hp3-quay sh3-quay"', 1)
    return row, slim


SH3_FBROW = ('<p class="fbrow"><button type="button" class="fb-open fb-chip" data-feedback-open aria-haspopup="dialog" '
             'aria-controls="fb-dlg">Feedback</button></p>')


def sh3_restore_feedback_chip(text: str) -> str:
    """Preservation fix: public / ends the viewers block with a Feedback chip (signature_helm gates / _swap_gates).
    The earlier preview tools rebuild dropped it with the gates. Restore it at the same place, once, and only
    when the page carries the feedback dialog it opens."""
    if 'class="fb-open fb-chip"' in text or 'id="fb-dlg"' not in text:   # (".fb-chip" also appears in page CSS)
        return text
    anchor = '<h2 id="gates-h" class="vh">Wind and Radar Viewers</h2>'
    i = text.find(anchor)
    if i < 0:
        return text
    sc = text.find('<section class="sc ', i)
    at = i + len(anchor)
    if sc >= 0:   # showcase on: public puts the chip right after the showcase section
        j = _balanced_s(text, sc, "section")
        if j > sc:
            at = j
    return text[:at] + SH3_FBROW + text[at:]


def sh3_home_html(text: str, rid: str) -> str:
    if 'class="sh3-tools"' in text:
        return text
    fresh = _is_fresh(rid)
    qi = text.find('<section class="mwt hp3-quay"')
    wi = text.find('<article class="hp3-zone hp3-wind')
    if qi < 0 or wi < 0:
        return text
    qj = _balanced_s(text, qi, "section")
    wj = _balanced_s(text, wi, "article")
    if qj <= qi or wj <= wi or wj > qi:
        return text
    row, slim = sh3_tools(text[qi:qj], fresh, rid)
    if not row:
        return text
    text = text[:qi] + slim + text[qj:]
    text = text[:wj] + row + text[wj:]
    text = sh3_restore_feedback_chip(text)
    # Tablet/desktop grid hook only (no visual change below 768 px).
    kind = "sh3-panel-fresh" if fresh else "sh3-panel-salt"
    return text.replace('<div class="hp3-panel"', '<div class="hp3-panel %s"' % kind, 1)


def sh3_home(data: bytes, rid: str) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    if 'data-helm-p2="home"' not in text[:4000]:
        return data
    try:
        out = sh3_home_html(text, rid or "")
    except Exception:
        return data
    out = out.replace(_P2_FLAG_HOME, _SH3_FLAG_HOME, 1)
    return _sh3_mark(out, "home").encode("utf-8")
# ===== END Phase 3 block =====


# ===== Ed t661u (Dec 2, 2026): Signature Helm refinement candidates. PRIVATE PREVIEW ONLY. =====
# server.py applies rf_apply() to the cookie-gated /preview/helm-phase1 route only, and only when the
# query string asks for it. Public "/" never calls it; without the parameters the preview is unchanged.
#   ?seas=a|b|c   A (chosen): numerals + fixed 0-10 ft gauge; B: numerals only (also the fallback under 300 px);
#                  C remains behind ?seas=c and is not recommended.
#   ?refine=1     one heading per section, Feedback in the footer beside the motto
# Every reading, source, station and timestamp comes from the page's own Seas & Swell markup
# (seas_lanes_html); nothing is fetched, computed or invented here. Missing readings read
# "Not reporting" and draw no bar (never a zero bar). Seas and swell are never merged.

RF_SEAS_VARIANTS = ("a", "b", "c")
RF_SCALE_TOP_FT = 10   # Summer: one fixed scale, 0-10 ft offshore (every Helm seas reading is an ocean buoy)
RF_TICK_FT = 2


def rf_opts(q: dict) -> dict:
    def one(k):
        return ((q.get(k) or [""])[0] or "").strip().lower()[:8]
    s = one("seas")
    return {"seas": s if s in RF_SEAS_VARIANTS else "", "refine": one("refine") in ("1", "yes", "on")}


def rf_preview_opts(q: dict) -> dict:
    """Ed t667u Decision B: on the cookie-gated /preview/helm-phase1 route the approved candidate is the default,
    so Ed needs no query parameters: Seas option A (B is its narrow-card fallback) plus the single headings and
    footer Feedback. ?seas=b|c still selects another option; ?seas=off or ?refine=0 shows the earlier preview.
    Public "/" never calls this (Decision D: public defaults on hold)."""
    def one(k):
        return ((q.get(k) or [""])[0] or "").strip().lower()[:8]
    s, r = one("seas"), one("refine")
    seas = s if s in RF_SEAS_VARIANTS else ("" if s in ("off", "0", "none") else "a")
    return {"seas": seas, "refine": r not in ("0", "off", "no")}


# ------------------------------------------------------------------ parsing (existing markup only)

_RF_ART = re.compile(r'<article class="hp3-zone hp3-seas"[\s\S]*?</article>')


def _rf_plain(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def rf_parse_seas(article: str) -> dict:
    kind_m = re.search(r'<span class="hp3-tag (t-\w+)">([^<]*)</span>', article)
    aria_m = re.search(r'<svg class="hp3-seas-viz"[^>]*aria-label="([^"]*)"', article)
    aria = html.unescape(aria_m.group(1)) if aria_m else ""

    def ft(name):
        m = re.search(r"\b%s ([0-9]+(?:\.[0-9]+)?) feet" % name, aria)
        return float(m.group(1)) if m else None

    seas_kv, swell_kv = "", ""
    for m in re.finditer(r'<div class="hp3-kv[^"]*"( id="swell-in-seas")?><span>([\s\S]*?)</span></div>', article):
        if m.group(1):
            swell_kv = m.group(2)
        elif not seas_kv:
            seas_kv = m.group(2)
    note_m = re.search(r'<p class="note">([\s\S]*?)</p>', article)
    src_m = re.search(r'<p class="src">([\s\S]*?)</p>', article)
    seas_read = re.sub(r"^\s*seas\s+", "", seas_kv, flags=re.I)
    swell_read = re.sub(r"^\s*swell\s+", "", swell_kv, flags=re.I)
    swell_note = ""
    k = swell_read.find(" Split from the wave spectrum")
    if k >= 0:
        swell_read, swell_note = swell_read[:k], swell_read[k + 1:]
    return {
        "tag": kind_m.group(1) if kind_m else "t-obs", "kind": kind_m.group(2) if kind_m else "Observed",
        "seas_ft": ft("seas"), "swell_ft": ft("swell"),
        "seas_read": seas_read.strip(), "swell_read": swell_read.strip(), "swell_note": swell_note.strip(),
        "note": note_m.group(1) if note_m else "", "src": src_m.group(1) if src_m else "",
    }


def _rf_split_num(read: str, val):
    """'4.3 ft · 5 s dominant · from ENE' -> ('4.3', '5 s dominant · from ENE'). The numeral is the
    page's own text, never reformatted; if it does not start with the parsed value, nothing is split."""
    m = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)\s*ft\b\s*(?:·\s*)?([\s\S]*)$", read or "")
    if val is None or not m:
        return None, read
    return m.group(1), m.group(2).strip()


def _rf_fmt(v: float) -> str:
    return ("%.1f" % v).rstrip("0").rstrip(".")


# ------------------------------------------------------------------ renderers

def _rf_line(cls: str, label: str, val, read: str, icon: str = "") -> str:
    num, rest = _rf_split_num(read, val)
    if num is None:
        extra = ""
        if read and not re.search(r"unavailable", read, re.I):
            extra = '<span class="rf-d">%s</span>' % read
        return ('<p class="rf-line %s rf-off"><span class="rf-k">%s%s</span><span class="rf-n rf-nr">Not reporting</span>%s</p>'
                % (cls, icon, label, extra))
    return ('<p class="rf-line %s"><span class="rf-k">%s%s</span><span class="rf-n">%s<small>ft</small></span>'
            '<span class="rf-d">%s</span></p>' % (cls, icon, label, num, rest))


def _rf_swell_fn(note: str) -> str:
    """One sans footnote: 'Swell split from the wave spectrum · <time ET>'. The real timestamp
    is kept; nothing is invented."""
    plain = _rf_plain(note)
    if not plain:
        return ""
    m = re.search(r"split from the wave spectrum(?:\s*·\s*(\d{1,2}:\d{2}\s*[AP]M\s*ET))?", plain, re.I)
    if m:
        return "Swell split from the wave spectrum" + ((" · " + m.group(1)) if m.group(1) else "")
    if re.match(r"swell\b", plain, re.I):
        return plain
    return "Swell " + (plain[0].lower() + plain[1:] if plain else "")


def rf_scale_top(vals) -> int:
    """Fixed 0-10 ft. A reading above 10 ft extends the scale to the next 2 ft step (never clipped,
    never zoomed in)."""
    m = max([v for v in vals if v is not None] or [0])
    return RF_SCALE_TOP_FT if m <= RF_SCALE_TOP_FT else int(math.ceil(m / RF_TICK_FT) * RF_TICK_FT)


def rf_gauge_svg(p: dict) -> str:
    top = rf_scale_top([p["seas_ft"], p["swell_ft"]])
    y0, y1, H = 150.0, 12.0, 194
    Y = lambda v: y0 - (v / top) * (y0 - y1)  # noqa: E731
    fc = p["tag"] == "t-fcst"
    ticks = "".join(
        '<line x1="30" x2="118" y1="%.1f" y2="%.1f" class="rf-tick"/><text x="24" y="%.1f" class="rf-tl" text-anchor="end">%d</text>'
        % (Y(v), Y(v), Y(v) + 3.5, v) for v in range(0, top + 1, RF_TICK_FT))
    cols = []
    for x, lab, v, cls in ((46, "Seas", p["seas_ft"], "rf-b-seas"), (86, "Swell", p["swell_ft"], "rf-b-swell")):
        if v is None:
            cols.append('<text x="%d" y="%.1f" class="rf-nrv" text-anchor="middle">Not</text>'
                        '<text x="%d" y="%.1f" class="rf-nrv" text-anchor="middle">reporting</text>' % (x + 8, y0 - 22, x + 8, y0 - 10))
        else:
            y = Y(max(v, 0))
            h = max(y0 - y, 1.5)   # a real reading of 0.1 ft is still drawn, never hidden
            cols.append('<rect x="%d" y="%.1f" width="16" height="%.1f" rx="2" class="rf-bar %s%s"/>'
                        '<text x="%d" y="%.1f" class="rf-bv" text-anchor="middle">%s</text>'
                        % (x, y0 - h, h, cls, " rf-fc" if fc else "", x + 8, y0 - h - 5, "%.1f" % v))   # same one-decimal text as the reading
        cols.append('<text x="%d" y="%d" class="rf-bl" text-anchor="middle">%s</text>' % (x + 8, y0 + 16, lab))
    def says(n, v):
        return "%s %s feet" % (n, _rf_fmt(v)) if v is not None else "%s not reporting" % n
    if top > RF_SCALE_TOP_FT:
        aria = "%s. %s and %s, two separate measurements. Scale extended to 0 to %d feet for this reading (normally 0 to %d)." % (
            p["kind"], says("Seas", p["seas_ft"]), says("swell", p["swell_ft"]), top, RF_SCALE_TOP_FT)
    else:
        aria = "%s. %s and %s, two separate measurements, on one fixed 0 to %d foot scale." % (
            p["kind"], says("Seas", p["seas_ft"]), says("swell", p["swell_ft"]), top)
    return ('<svg class="rf-gauge" viewBox="0 -12 124 %d" width="88" height="%d" preserveAspectRatio="xMidYMax meet" role="img" aria-label="%s">'
            '<text x="24" y="-2" class="rf-tl" text-anchor="end">ft</text>%s'
            '<line x1="30" x2="118" y1="%.0f" y2="%.0f" class="rf-base"/>%s</svg>') % (
        H, H, html.escape(aria), ticks, y0, y0, "".join(cols))


RF_ICON = ('<svg class="rf-ico" viewBox="0 0 28 10" width="28" height="10" aria-hidden="true" focusable="false">'
        '<path d="M1 6 C5 1.5 9 1.5 13 6 S21 10.5 27 6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>')


def rf_seas_variant(p: dict, v: str) -> str:
    icon = RF_ICON if v == "c" else ""
    seas_lab = "Seas"
    note = _rf_plain(p.get("note") or "")
    if note:
        seas_lab = "Seas · combined wave height" if note.lower() == "combined wave height" else ("Seas · " + note)
    lines = (_rf_line("rf-seas", seas_lab, p["seas_ft"], p["seas_read"], icon)
             + _rf_line("rf-swell", "Swell", p["swell_ft"], p["swell_read"], icon).replace('<p class="rf-line rf-swell', '<p id="swell-in-seas" class="rf-line rf-swell', 1))
    body = '<div class="rf-read">%s</div>' % lines
    if v == "a":
        body = '<div class="rf-a">%s%s</div>' % (body, rf_gauge_svg(p))
    foot = []
    if p.get("swell_note"):
        foot.append(_rf_swell_fn(p["swell_note"]))
    elif note and not (p.get("note") and seas_lab.endswith(note)):
        foot.append(note)
    if v == "c":
        foot.append("The wave line is a symbol, not drawn to scale.")
    if v == "a":
        top = rf_scale_top([p["seas_ft"], p["swell_ft"]])
        if top > RF_SCALE_TOP_FT:   # Ed t667u: a reading above 10 ft extends the scale; say so, never clip
            foot.insert(0, "Gauge scale extended to 0–%d ft for this reading (normally 0–%d ft)." % (top, RF_SCALE_TOP_FT))
    ft_html = "".join('<p class="rf-fn">%s</p>' % f for f in foot) + ('<p class="src">%s</p>' % p["src"] if p["src"] else "")
    return ('<article class="hp3-zone hp3-seas rf-seas-%s" role="group" aria-label="Seas and swell">'
            '<div class="hp3-zone-h"><p class="kicker">Seas and swell</p><span class="hp3-tag %s">%s</span></div>%s%s</article>'
            % (v, p["tag"], html.escape(p["kind"], False), body, ft_html))


RF_SEAS_CSS = """
.rf-seas-a{container-type:inline-size}
.rf-read{display:flex;flex-direction:column;gap:8px;min-width:0}
.rf-line{margin:0;display:flex;flex-direction:column;align-items:flex-start;gap:2px}
.rf-k{display:flex;align-items:center;gap:6px;font:600 13px/1.2 "Source Sans 3",sans-serif;color:var(--ink2)}
.rf-n{font:600 44px/1 "Barlow Condensed",sans-serif;font-variant-numeric:tabular-nums;color:var(--ink)}
.rf-n small{font-size:18px;margin-left:3px;color:var(--ink2);letter-spacing:.04em}
.rf-d{font:400 14.5px/1.3 "Source Sans 3",sans-serif;color:var(--ink);white-space:nowrap}
.rf-swell .rf-n{font-size:30px;color:var(--carolina)}.rf-swell .rf-n small{font-size:14px}
.rf-nr{font:italic 500 16px/1.2 "Source Sans 3",sans-serif!important;color:var(--ink2)!important}
.rf-off .rf-d{font-size:13px;color:var(--ink2);white-space:normal}
.rf-seas-a .rf-a{display:grid;grid-template-columns:minmax(0,1fr) 88px;gap:12px;align-items:center}
.rf-gauge{display:block;width:88px;height:auto;overflow:visible}
.rf-tick{stroke:var(--brass-ink);stroke-width:1.25;opacity:1}.rf-base{stroke:var(--brass-ink);stroke-width:1.5}
.rf-tl{font:600 12px "Barlow Condensed",sans-serif;fill:var(--brass-ink)}
.rf-bl{font:600 12px "Source Sans 3",sans-serif;fill:var(--ink2)}
.rf-bv{font:600 12px "Barlow Condensed",sans-serif;fill:var(--ink);font-variant-numeric:tabular-nums;stroke:var(--p1,#FFFDF8);stroke-width:4px;paint-order:stroke}
html[data-theme="dark"] .rf-bv,html.dark .rf-bv{stroke:var(--p1,#0F2F47)}
.rf-nrv{font:italic 10.5px "Source Sans 3",sans-serif;fill:var(--ink2)}
.rf-bar.rf-b-seas{fill:var(--ink)}.rf-bar.rf-b-swell{fill:var(--carolina)}
.rf-bar.rf-fc{fill:none;stroke-width:1.5;stroke-dasharray:4 3}.rf-bar.rf-fc.rf-b-seas{stroke:var(--ink)}.rf-bar.rf-fc.rf-b-swell{stroke:var(--carolina)}
html[data-theme="dark"] .rf-tick,html.dark .rf-tick,html[data-theme="dark"] .rf-base,html.dark .rf-base{stroke:var(--brass);opacity:.9}
html[data-theme="dark"] .rf-tl,html.dark .rf-tl{fill:var(--brass-ink)}
.rf-seas-b .rf-n{font-size:52px}.rf-seas-b .rf-swell .rf-n{font-size:36px}
.rf-ico{color:var(--carolina);flex:0 0 auto}
.rf-fn{margin:8px 0 0;font:400 12.5px/1.35 "Source Sans 3",sans-serif;color:var(--ink2);font-style:normal}
.hp3-seas .src,.hp3-zone .src,.wi-src{font:400 12.5px/1.35 "Source Sans 3",sans-serif;color:var(--ink2)}
@media (min-width:768px){.rf-n{font-size:56px}.rf-seas-b .rf-n{font-size:60px}.rf-swell .rf-n,.rf-seas-b .rf-swell .rf-n{font-size:36px}}
@media (min-width:1024px){
  /* Stretching the card to the row left a large empty lower area; growing the SVG would
     distort the tick labels. align-self:start lets the card size to its content. */
  .hp3-zone.hp3-seas.rf-seas-a{align-self:start;height:auto}
  .rf-seas-a .rf-a{align-items:start}
  .rf-seas-a .rf-gauge{width:88px;height:auto;min-height:0}
  .rf-seas-a .rf-fn,.rf-seas-a .src{margin-top:8px}
}
/* Option B is the fallback when the card is too narrow for the 88 px gauge. */
@container (max-width:300px){.rf-seas-a .rf-gauge{display:none}.rf-seas-a .rf-a{grid-template-columns:1fr}}
"""


# ------------------------------------------------------------------ headings, feedback, spacing

RF_REFINE_CSS = """
/* one heading per section: display serif, a single brass hairline is the only divider */
.chapter.water,.chapter.coast{padding-top:48px}
html[data-helm-phase3] .chapter .chap{font:600 30px/1.15 "Fraunces","Source Serif 4",Georgia,serif;margin:0 0 16px;padding-top:16px;border-top:1px solid var(--brass);border-bottom:0}
html[data-helm-phase3] .chapter.coast .chap{margin-bottom:20px} /* 16–20 px before the photograph */
@media (min-width:768px){.chapter.water,.chapter.coast{padding-top:72px}html[data-helm-phase3] .chapter .chap{font-size:36px}}
/* Feedback: quiet footer text link, 44 px tap target; 12 px margin so the visible gap is ~24 px */
footer.ft p.ft-fb{margin:0 0 12px}
.ft-fb .fb-quiet{all:unset;cursor:pointer;display:inline-flex;align-items:center;min-height:44px;font:600 14px "Source Sans 3",sans-serif;color:inherit;text-decoration:underline;text-decoration-color:var(--brass);text-underline-offset:4px}
.ft-fb .fb-quiet:focus-visible{outline:2px solid var(--brass);outline-offset:2px}
/* Source and time: 12.5 px (12 px floor), muted, 4.5:1. Preview path only (this block is query-gated). */
.hp3-zone .src,.hp3-zone .note,.hp3-kv,.wi-src,.led .ls,.cell .src,.swell em{font-size:12.5px;line-height:1.35;color:var(--ink2);font-style:normal;font-family:"Source Sans 3",sans-serif}
"""


def _rf_drop(text: str, pattern: str) -> str:
    return re.sub(pattern, "", text, flags=re.S)


def rf_refine_html(text: str) -> str:
    # Section introductions: the NEXT jump links, the "Live the Coast" lane and the phrase over The Coast,
    # and the Roman numerals. The headings themselves (ids ow-h / cl-h, the aria-labelledby targets) stay.
    text = _rf_drop(text, r'<p class="hp2-next"><a href="#(?:ow-h|cl-h|showcase)">.*?</a></p>')
    text = _rf_drop(text, r'<p class="hp2-lane hp2-lane-coast">.*?</p>')
    text = _rf_drop(text, r'\s*<p class="phrase">[^<]*</p>')
    text = re.sub(r'(<h2 [^>]*class="chap"[^>]*>|<h2 class="chap"[^>]*>)<span>I{1,3}\.</span>\s*', r"\1", text)
    # Feedback: off the seam between Know the Water and On the Water, into the footer beside the motto.
    if 'id="fb-dlg"' in text:
        text = _rf_drop(text, r'\s*<p class="fbrow"><button[^>]*class="fb-open fb-chip"[^>]*>Feedback</button></p>')
        fi = text.find('<footer class="ft foot">')
        if fi >= 0:
            foot = text[fi:]
            foot = re.sub(r'<button type="button" class="fb-open" data-feedback-open aria-haspopup="dialog" aria-controls="fb-dlg">Feedback</button>',
                          "", foot, count=1)
            motto = "<em>Know the Water. Live the Coast.</em></p>"
            foot = foot.replace(motto, motto + '<p class="ft-fb"><button type="button" class="fb-open fb-quiet" data-feedback-open '
                                'aria-haspopup="dialog" aria-controls="fb-dlg">Send feedback</button></p>', 1)
            text = text[:fi] + foot
    return text


def rf_apply(data: bytes, rid: str, o: dict) -> bytes:
    if not o or not (o.get("seas") or o.get("refine")):
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    css = ""
    if o.get("seas"):
        m = _RF_ART.search(text)
        if m:
            text = text[:m.start()] + rf_seas_variant(rf_parse_seas(m.group(0)), o["seas"]) + text[m.end():]
            css += RF_SEAS_CSS
    if o.get("refine"):
        text = rf_refine_html(text)
        css += RF_REFINE_CSS
    if css:
        text = text.replace("</head>", '<style id="hp-refine">%s</style>\n</head>' % css, 1)
    tag = "Refinement candidate (Ed t661u)%s%s" % (" · Seas option " + o["seas"].upper() if o.get("seas") else "",
                                                   " · headings, feedback, spacing" if o.get("refine") else "")
    text = re.sub(r'(<p class="hp1-flag[^"]*">)', r'\1<b>%s</b> · ' % html.escape(tag), text, count=1)
    return text.encode("utf-8")
