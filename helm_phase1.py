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
FRESH = ("falls-lake", "jordan-lake", "neuse-river")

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
    return (
        '<div class="hp1-theme-sm">%s</div>'
        '<div class="hp1-theme-lg">%s</div>'
        % (theme_toggle.control_html(compact=True), theme_toggle.control_html(compact=False))
    )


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


def upgrade_byl_json(data: bytes) -> bytes:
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
    if not isinstance(fr, dict) or not hourly:
        return data
    changed = False
    for k, val in list(fr.items()):
        if not isinstance(val, str):
            continue
        new = replace_hourly_wind(val, hourly)
        if new != val:
            fr[k] = new
            changed = True
    if not changed:
        return data
    d["fragments"] = fr
    return json.dumps(d, default=str).encode("utf-8")


def apply_home(data: bytes, rid: str) -> bytes:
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
    data = _ensure_skip(data, b"#helm")
    data = apply_phase3(data, rid)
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
    return data


def home_page(rid: str | None) -> bytes:
    """Public Signature Helm homepage with Phase 1 chrome, for the preview route only."""
    import signature_helm
    data = signature_helm.page(rid, public=True)
    return apply_home(data, rid or "")


def byl_response(sub: str) -> tuple[int, str, bytes]:
    """Public Before You Launch page or asset, with Phase 1 chrome on HTML only."""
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
        data = upgrade_byl_json(data)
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


def _build_panel(cluster: str, fresh: bool) -> str:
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
    if dial[0] >= 0:
        kind = _kind_from(dial[2], "Forecast" if fresh else "Observed")
        title = "Wind"
        zones.append(
            _wrap_zone(_strip_lbl(dial[2]), kind, title, "hp3-wind", "Wind, %s" % kind.lower())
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


def _apply_phase3_html(text: str, rid: str) -> str:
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
    panel = _build_panel(cluster, fresh)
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


def apply_phase3(data: bytes, rid: str) -> bytes:
    """Preview-only homepage transform: one instrument panel, two-lane seas, tiles, credited strip."""
    if not data or b'class="cluster' not in data:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    try:
        out = _apply_phase3_html(text, rid or "")
    except Exception:
        return data
    return out.encode("utf-8")
