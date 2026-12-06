"""Ed t724u (Dec 4, 2026): homepage identity lanes, on top of helm_phase1.rf_refine_html. PRIVATE PREVIEW ONLY.
Applied on the cookie-gated /preview/helm-phase1 home route when the refine candidate is on; ?edit=0 shows
rf_refine_html alone. Release 2 (Ed t762u/t765u, Dec 6 2026): public "/" also calls the two tide helpers
below (tide_heading_apply, tide_ribbon_hilo_apply) through server._refine_step; apply() stays preview-only."""
from __future__ import annotations

import html
import re

E = lambda s: html.escape(str(s), False)  # noqa: E731

# ------------------------------------------------------------------ editorial (on top of rf_refine_html)

EDIT_CSS = """
html[data-helm-p3="home"] .hp2-lane.hp2-lane-coast{margin-top:40px;margin-bottom:0}
.chapter.coast{padding-top:12px}
"""


def edit_apply(text: str) -> str:
    """Each identity once, as a short lane label: 'Know the Water' keeps its lane without the descriptive
    line (the Tools heading below already says it); 'Live the Coast' is restored above The Coast heading
    (rf_refine_html removed it with the redundant introductions)."""
    text = re.sub(r'(<p class="hp2-lane hp2-lane-water"><b>Know the Water</b>)<span>[^<]*</span>', r"\1", text, count=1)
    if "hp2-lane-coast" not in text:
        text = text.replace('<section class="chapter coast"',
                            '<p class="hp2-lane hp2-lane-coast"><b>Live the Coast</b></p><section class="chapter coast"', 1)
    return text




def _inject(text: str, css: str, tag: str, sid: str) -> str:
    text = text.replace("</head>", '<style id="%s">%s</style>\n</head>' % (sid, css), 1)
    return re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>Ed t724u: %s</b> · " % E(tag), text, count=1)


def _one(q, k):
    return ((q.get(k) or [""])[0] or "").strip().lower()


def apply(data: bytes, q: dict, refine_on: bool) -> bytes:
    try:
        if not refine_on or _one(q, "edit") in ("0", "off", "no"):
            return data
        text = data.decode("utf-8")
        t2 = edit_apply(text)
        if t2 == text:
            return data
        return _inject(t2, EDIT_CSS, "identity lanes", "refine-edit").encode("utf-8")
    except Exception:
        return data


# ------------------------------------------------------------------ Tide instrument heading (Ed t744u, Dec 5 2026)
# server.py calls tide_heading_apply() on the cookie-gated /preview/helm-phase1 route after the frozen
# refinements and, since Release 2 (Ed t762u/t765u), on public "/" through server._refine_step.
# The heading is taken only from the verified NOAA hi/lo type (H or L). No inference from
# height or time. Missing or unknown type -> NEXT TIDE. No next event -> leave "Tide".

# No extra CSS: the existing .hp3-zone-h .kicker typography stays unchanged.
_TIDE_ZONE_HEAD = re.compile(
    r'(<article class="hp3-zone hp3-tide" role="group" aria-label=")Tide(, predicted">'
    r'<div class="hp3-zone-h"><p class="kicker">)Tide(</p>)'
)


def tide_heading_for_type(event_type) -> str:
    """Map a verified NOAA hi/lo type to the instrument heading. Only exact 'H' or 'L'."""
    if event_type == "H":
        return "NEXT HIGH TIDE"
    if event_type == "L":
        return "NEXT LOW TIDE"
    return "NEXT TIDE"


def tide_next_event(tides: dict | None, now_ms: float | None = None):
    """The next future hi/lo event, using the same filter as sprint_home._tide_tile.

    Returns the event dict, or None when predictions are off or there is no future event.
    The type is not interpreted here.
    """
    import sprint_home
    tides = tides or {}
    now = sprint_home._now_ms() if now_ms is None else now_ms
    evs = [e for e in (tides.get("events") or []) if sprint_home._num(e.get("t")) and e["t"] > now]
    if tides.get("status") != "ok" or not evs:
        return None
    return evs[0]


def tide_heading_rewrite(data: bytes, event_type) -> bytes:
    """Replace the Tide zone kicker and aria-label only. All other markup is left as-is."""
    try:
        text = data.decode("utf-8")
        label = E(tide_heading_for_type(event_type))
        new, n = _TIDE_ZONE_HEAD.subn(r"\1%s\2%s\3" % (label, label), text, count=1)
        if n != 1:
            return data
        return new.encode("utf-8")
    except Exception:
        return data


_SELECTED_REGION = re.compile(rb'<option value="([a-z0-9-]{1,40})" selected>')


def _effective_rid(data: bytes, rid: str) -> str:
    """Bare "/" and a bare preview pass no region id, but the page names the region it is showing (the selected
    option, the same anchor the Daylight instrument uses). Use it so bare and ?region= render the same
    instruments for the same location. An explicit id always wins."""
    if rid:
        return rid
    m = _SELECTED_REGION.search(data)
    return m.group(1).decode("ascii") if m else ""


def tide_heading_apply(data: bytes, rid: str, now_ms: float | None = None) -> bytes:
    """Look up the region's next predicted event and rewrite the heading if one is present."""
    try:
        if b'class="hp3-zone hp3-tide"' not in data:
            return data
        import signature_helm
        rid = _effective_rid(data, rid)
        payload = signature_helm._salt(rid) if rid else None
        ev = tide_next_event((payload or {}).get("tides") or {}, now_ms)
        if ev is None:
            return data
        return tide_heading_rewrite(data, ev.get("type"))
    except Exception:
        return data


# ------------------------------------------------------------------ Tide & Light, hi/lo only (Ed t748u, Dec 5 2026)
# Gated preview route and, since Release 2 (Ed t762u/t765u), public "/" through server._refine_step.
# When official high/low events exist but the 6-minute curve is missing, the
# shared ribbon() still prints TIDE_OFF. This preview path replaces that wording
# and, when it can be done cleanly, adds time-axis markers. Markers sit on the
# existing time axis only: no connecting path, fill, or y-scale from height.

HILO_ONLY_LEGEND = "High and low predictions only."
_RB_LEG_OFF = re.compile(
    r'(<p class="rb-leg"><span>)'
    + re.escape("Tide predictions are unavailable right now.")
    + r'(</span>)'
)
_RIBBON = re.compile(r'(<figure class="ribbon" id="ribbon"[^>]*>)(.*?)(</figure>)', re.S)
_RB_HILO_CSS_ID = "refine-tide-hilo"
_RB_HILO_CSS = (
    ".hp3-ribbon .rb-hilo{position:relative;margin:2px 0 0;overflow:visible;"
    'font:600 10px "Barlow Condensed",sans-serif;letter-spacing:.05em;'
    "color:var(--on2);line-height:1.15}"
    ".hp3-ribbon .rb-axis{position:absolute;left:0;right:0;top:-8px;height:10px;"
    "pointer-events:none;overflow:visible}"
    ".hp3-ribbon .rb-axis .rb-ev-tick{position:absolute;top:0;width:2px;height:10px;"
    "margin:0;padding:0;background:var(--tline,currentColor);transform:translateX(-50%);"
    "border-radius:1px}"
    ".hp3-ribbon .rb-axis .rb-ev-tick.rb-ev-tick-l{transform:none}"
    ".hp3-ribbon .rb-axis .rb-ev-tick.rb-ev-tick-r{transform:translateX(-100%)}"
    ".hp3-ribbon .rb-hilo .rb-ev{position:absolute;top:0;text-align:center;"
    "white-space:nowrap;transform:translateX(-50%)}"
    ".hp3-ribbon .rb-hilo .rb-ev.rb-ev-edge-l{transform:none;text-align:left}"
    ".hp3-ribbon .rb-hilo .rb-ev.rb-ev-edge-r{transform:none;text-align:right}"
    ".hp3-ribbon .rb-hilo .rb-r1{top:30px}.hp3-ribbon .rb-hilo .rb-r2{top:60px}"
    ".hp3-ribbon .rb-hilo .rb-r3{top:90px}.hp3-ribbon .rb-hilo .rb-r4{top:120px}"
    '.hp3-ribbon .rb-hilo .rb-ev b{display:block;font:600 11px "Barlow Condensed",sans-serif;color:var(--on)}'
)

# Collision-proof label layout (deterministic, no JS). Label widths are modelled
# conservatively (wider than the rendered text) and the axis is modelled at the
# narrowest supported phone (320 px viewport, about 270 px of axis). On wider
# phones labels only get relatively smaller, so a layout that clears at 270 px
# clears everywhere from 320 to 430 px and up. Rows are label rows below the
# axis; they carry no height meaning.
_RB_AXIS_PX_MIN = 270.0
_RB_CHAR_PX = 5.0      # rendered Barlow Condensed 11 px runs about 3.8 px/char
_RB_LABEL_PAD_PX = 6.0
_RB_ROW_PX = 30
# Horizontal inset so edge labels stay fully inside the figure (px on the 270 px axis).
_RB_LABEL_INSET_PX = 4.0


def _ribbon_window(now_ms: float) -> tuple[float, float]:
    """Same window as signature_helm.ribbon: now-4 h to now+20 h."""
    return now_ms - 4 * 3600 * 1000, now_ms + 20 * 3600 * 1000


def _hilo_events_in_window(tides: dict | None, now_ms: float) -> list[dict]:
    import sprint_home
    t0, t1 = _ribbon_window(now_ms)
    out = []
    for ev in ((tides or {}).get("events") or []):
        if sprint_home._num(ev.get("t")) and t0 <= ev["t"] <= t1:
            out.append(ev)
    out.sort(key=lambda e: e["t"])
    return out


def _hilo_marker_label(ev: dict) -> str:
    import homepage_boot
    import sprint_home
    kind = ev.get("type")
    letter = "H" if kind == "H" else ("L" if kind == "L" else "")
    clock = homepage_boot.et_time(ev.get("t"), with_zone=False) if ev.get("t") else ""
    if clock == "—":
        clock = ""
    ht = ("%.1f ft" % float(ev["v"])) if sprint_home._num(ev.get("v")) else ""
    sub = " · ".join(x for x in (clock, ht) if x)
    if letter and sub:
        return "<b>%s</b>%s" % (E(letter), E(sub))
    if letter:
        return "<b>%s</b>" % E(letter)
    return E(sub) if sub else ""


def _label_text_len(ev: dict) -> int:
    import homepage_boot
    import sprint_home
    clock = homepage_boot.et_time(ev.get("t"), with_zone=False) if ev.get("t") else ""
    if clock == "—":
        clock = ""
    ht = ("%.1f ft" % float(ev["v"])) if sprint_home._num(ev.get("v")) else ""
    return max(len(" · ".join(x for x in (clock, ht) if x)), 1)


def _label_span_px(x_units: float, width_px: float) -> tuple[float, float, str]:
    """Modelled [left, right] of a label on the narrowest axis, plus its edge mode.

    Labels are clamped so they stay fully inside the figure (a small inset from
    each end). The tick is positioned separately at the true event time.
    """
    axis = _RB_AXIS_PX_MIN
    inset = _RB_LABEL_INSET_PX
    centre = x_units / 330.0 * axis
    if centre - width_px / 2 < inset:
        return inset, inset + width_px, "l"
    if centre + width_px / 2 > axis - inset:
        return axis - inset - width_px, axis - inset, "r"
    return centre - width_px / 2, centre + width_px / 2, ""


def _hilo_markers(events: list, now_ms: float) -> tuple[str, str, int]:
    """Return (unused svg fragment, label row, rows used).

    Ticks sit in a row under the chart, not inside the rounded SVG (whose
    6 px corner radius would clip a mark at the window edge). Each tick is
    placed at the true event time (data-x is the 330-unit axis position).
    Labels are clamped horizontally so they stay fully inside the figure.
    When a label would touch a neighbour it drops to the next row down.
    Rows carry no height meaning, and no curve is drawn.
    """
    t0, t1 = _ribbon_window(now_ms)
    span = (t1 - t0) or 1.0
    ticks, labels, rows = [], [], []
    inset_pct = _RB_LABEL_INSET_PX / _RB_AXIS_PX_MIN * 100.0
    for ev in events:
        x = (ev["t"] - t0) / span * 330.0
        if x < 0 or x > 330:
            continue
        label = _hilo_marker_label(ev)
        if not label:
            continue
        pct = x / 330.0 * 100.0
        tcls = "rb-ev-tick"
        tstyle = "left:%.2f%%" % pct
        if pct <= 0:
            tcls += " rb-ev-tick-l"
            tstyle = "left:0"
        elif pct >= 100:
            tcls += " rb-ev-tick-r"
            tstyle = "left:100%"
        ticks.append(
            '<i class="%s" data-x="%.1f" style="%s"></i>' % (tcls, x, tstyle)
        )
        w = _label_text_len(ev) * _RB_CHAR_PX
        left, right, edge = _label_span_px(x, w)
        r = 0
        while True:
            if r == len(rows):
                rows.append([])
            if all(right + _RB_LABEL_PAD_PX <= a or b + _RB_LABEL_PAD_PX <= left for a, b in rows[r]):
                rows[r].append((left, right))
                break
            r += 1
        cls = "rb-ev"
        style = "left:%.2f%%" % pct
        if edge == "l":
            cls += " rb-ev-edge-l"
            style = "left:%.2f%%" % inset_pct
        elif edge == "r":
            cls += " rb-ev-edge-r"
            style = "right:%.2f%%;left:auto" % inset_pct
        if r:
            cls += " rb-r%d" % r
        labels.append('<span class="%s" style="%s">%s</span>' % (cls, style, label))
    svg = ""  # ticks are not drawn inside the rounded, clipping SVG
    row = ""
    if labels or ticks:
        height = max(_RB_ROW_PX * max(len(rows), 1) - 2, 28)
        axis = '<div class="rb-axis">%s</div>' % "".join(ticks)
        row = (
            '<div class="rb-hilo" role="list" aria-label="%s" style="height:%dpx">%s%s</div>'
            % (E("High and low tide times"), height, axis, "".join(labels))
        )
    return svg, row, len(rows)


def tide_ribbon_hilo_rewrite(data: bytes, tides: dict, now_ms: float | None = None) -> bytes:
    """Replace TIDE_OFF with the hi/lo-only legend when official events exist. Preview only."""
    try:
        import sprint_home
        text = data.decode("utf-8")
        if "Tide predictions are unavailable right now." not in text:
            return data
        if 'id="ribbon"' not in text or "TIDE &amp; LIGHT" not in text:
            return data
        now = sprint_home._now_ms() if now_ms is None else now_ms
        if tide_next_event(tides, now) is None:
            return data
        new, n = _RB_LEG_OFF.subn(r"\1%s\2" % E(HILO_ONLY_LEGEND), text, count=1)
        if n != 1:
            return data
        evs = _hilo_events_in_window(tides, now)
        svg, row, _rows = _hilo_markers(evs, now)
        m = _RIBBON.search(new)
        if m and (svg or row):
            body = m.group(2)
            if svg and "</svg>" in body:
                body = body.replace("</svg>", svg + "</svg>", 1)
            if row and '<div class="rb-ticks"' in body:
                body = body.replace('<div class="rb-ticks"', row + '<div class="rb-ticks"', 1)
            new = new[: m.start()] + m.group(1) + body + m.group(3) + new[m.end() :]
        if 'id="%s"' % _RB_HILO_CSS_ID not in new:
            new = new.replace(
                "</head>",
                '<style id="%s">%s</style>\n</head>' % (_RB_HILO_CSS_ID, _RB_HILO_CSS),
                1,
            )
        return new.encode("utf-8")
    except Exception:
        return data


def tide_ribbon_hilo_apply(data: bytes, rid: str, now_ms: float | None = None) -> bytes:
    """Preview-only Tide & Light wording (and time-axis markers) for hi/lo-only stations."""
    try:
        if b"Tide predictions are unavailable right now." not in data:
            return data
        import signature_helm
        rid = _effective_rid(data, rid)
        payload = signature_helm._salt(rid) if rid else None
        tides = (payload or {}).get("tides") or {}
        return tide_ribbon_hilo_rewrite(data, tides, now_ms)
    except Exception:
        return data
