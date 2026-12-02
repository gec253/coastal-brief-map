"""Nautical compass rose concepts for the Signature Wind Instrument (Ed t667u item 4, 2 Dec 2026).
CONCEPT + PRIVATE PREVIEW ONLY.

server.py calls apply() on the cookie-gated /preview/helm-phase1 route only, and only when the query
string asks for it (?compass=a or ?compass=b). Public "/" and every other route never import or call
this module, and render_wind_instrument() / wi_dial_svg() in helm_phase1 are not edited, so public HTML
is byte-identical. Without the parameter the preview itself is unchanged.

  ?compass=a   A, Classic Rose: 16-point rose star under the needle
  ?compass=b   B, Mariner's Card: 8-point brass hairline star plus degree numerals (desktop dial only)

Presentation only. Nothing is fetched, computed or invented here: the bearing, kind (observed, forecast,
related, stale, calm, variable, unavailable), speeds, gusts and sources all come from the markup the
existing instrument already rendered. The face is stationary; only the needle is rotated.

Sitewide direction rule (unchanged): graphics point where the air is going. The RED tip marks where the
wind comes FROM (from_deg, meteorological); the WHITE tip is at arrow_deg = (from_deg + 180) % 360.
"""
from __future__ import annotations

import html
import math
import re

import helm_phase1 as _h

VARIANTS = ("a", "b")
TIP_R = 70.0                 # each tip, centre to point (140 tip to tip)
HALF_W = {"a": 9.0, "b": 10.0}   # half the width at the centre (18 and 20 wide)

# Opaque equivalents of the rose facets at 14% / 28% ink (light) and 10% / 20% ivory (dark) over the dial
# face, so overlapping points never darken each other.
ROSE_LIGHT = ("#DDDFDE", "#BBC2C4")
ROSE_DARK = ("#294960", "#405B6F")


def opt(q: dict) -> str:
    v = (((q or {}).get("compass") or [""])[0] or "").strip().lower()[:4]
    return v if v in VARIANTS else ""


def _f(v: float) -> str:
    s = "%.2f" % v
    return s.rstrip("0").rstrip(".") if "." in s else s


def _pt(r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return r * math.sin(a), -r * math.cos(a)


def needle_points(variant: str = "a") -> dict:
    """Native geometry (red tip at the top, before rotate(from_deg))."""
    w = HALF_W.get(variant, 9.0)
    return {"red_tip": (0.0, -TIP_R), "white_tip": (0.0, TIP_R), "left": (-w, 0.0), "right": (w, 0.0)}


def rotate(p: tuple[float, float], deg: float) -> tuple[float, float]:
    """SVG rotate(deg): clockwise on screen (y down)."""
    a = math.radians(deg)
    return p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a)


def bearing_of(p: tuple[float, float]) -> float:
    """Compass bearing (0 = up/north, clockwise) of a point in viewBox coordinates."""
    return math.degrees(math.atan2(p[0], -p[1])) % 360


def needle_svg(from_deg: float, variant: str = "a") -> str:
    g = needle_points(variant)
    (rx, ry), (wx, wy), (lx, ly), (qx, qy) = g["red_tip"], g["white_tip"], g["left"], g["right"]
    arrow = (from_deg + 180.0) % 360.0
    d = _fmt(from_deg)
    return (
        '<g class="cr-needle" data-from-deg="%s" data-arrow-deg="%s" transform="rotate(%s)">'
        '<path class="cr-rl" d="M%s %s L0 0 L%s %s Z"/><path class="cr-rs" d="M%s %s L%s %s L0 0 Z"/>'
        '<path class="cr-wl" d="M%s %s L0 0 L%s %s Z"/><path class="cr-ws" d="M%s %s L%s %s L0 0 Z"/>'
        '<path class="cr-ol cr-ol-r" d="M%s %s L%s %s L%s %s Z"/><path class="cr-ol cr-ol-w" d="M%s %s L%s %s L%s %s Z"/>'
        '</g>'
    ) % (
        d, _fmt(arrow), d,
        _f(rx), _f(ry), _f(lx), _f(ly), _f(rx), _f(ry), _f(qx), _f(qy),
        _f(wx), _f(wy), _f(lx), _f(ly), _f(wx), _f(wy), _f(qx), _f(qy),
        _f(rx), _f(ry), _f(qx), _f(qy), _f(lx), _f(ly),
        _f(wx), _f(wy), _f(lx), _f(ly), _f(qx), _f(qy),
    )


def _fmt(v: float) -> str:
    return _h._fmt_deg(v)


# ------------------------------------------------------------------------------------------- rose A / B

def _point_facets(deg: float, length: float, hw: float) -> str:
    tip = _pt(length, deg)
    l, r = _pt(hw, deg - 90), _pt(hw, deg + 90)
    return ('<path class="cr-pl" d="M%s %s L0 0 L%s %s Z"/><path class="cr-ps" d="M%s %s L%s %s L0 0 Z"/>' % (
        _f(tip[0]), _f(tip[1]), _f(l[0]), _f(l[1]), _f(tip[0]), _f(tip[1]), _f(r[0]), _f(r[1])))


def rose_a() -> str:
    """16-point rose star: cardinals r64 (hw 9), intercardinals r52 (hw 7), by-points r40 (hw 5)."""
    out = []
    for i in range(16):
        if i % 4 == 0:
            continue
        if i % 2 == 1:
            out.append(_point_facets(i * 22.5, 40.0, 5.0))
    for i in range(16):
        if i % 4 != 0 and i % 2 == 0:
            out.append(_point_facets(i * 22.5, 52.0, 7.0))
    for i in range(0, 16, 4):
        out.append(_point_facets(i * 22.5, 64.0, 9.0))
    return '<g class="cr-rose cr-rose-a">%s<circle class="cr-ring30" r="30"/></g>' % "".join(out)


def rose_b() -> str:
    """8-point hairline brass star (no fills): cardinals r60, intercardinals r44."""
    verts = []
    for i in range(8):
        tip = _pt(60.0 if i % 2 == 0 else 44.0, i * 45.0)
        notch = _pt(13.0, i * 45.0 + 22.5)
        verts += [tip, notch]
    d = "M" + " L".join("%s %s" % (_f(x), _f(y)) for x, y in verts) + " Z"
    spokes = "".join("M0 0 L%s %s" % tuple(_f(c) for c in _pt(60.0 if i % 2 == 0 else 44.0, i * 45.0)) for i in range(8))
    nums = "".join('<text x="%s" y="%s">%03d</text>' % (_f(_pt(66.0, a)[0]), _f(_pt(66.0, a)[1]), a)
                   for a in range(30, 360, 30) if a % 90)
    return ('<g class="cr-rose cr-rose-b"><path class="cr-star" d="%s"/><path class="cr-spokes" d="%s"/></g>'
            '<g class="cr-deg" aria-hidden="true">%s</g>' % (d, spokes, nums))


_ROSES = {"a": rose_a(), "b": rose_b()}
_HUB = '<circle class="cr-hub" r="8"/><circle class="cr-pin" r="2.5"/>'

# ------------------------------------------------------------------------------------------- rewriting

_SVG = re.compile(r'<svg class="wi-dial"[^>]*>.*?</svg>', re.S)
_ARROW_G = re.compile(r'<g class="wi-arrow"[^>]*>.*?</g>', re.S)
_FROM_G = re.compile(r'<g class="wi-from-g"[^>]*>.*?</g>', re.S)
_HUB_OLD = re.compile(r'<circle class="wi-hub" r="7"/>')
_MID_OLD = re.compile(r'<circle class="wi-(?:calm|vrb)-ring" r="\d+"/><text class="wi-mid"[^>]*>(?:CALM|VRB)</text>')
_FROM_DEG = re.compile(r'data-from-deg="([-\d.]+)"')
_KEY = re.compile(r'<p class="wi-key"[^>]*>.*?</p>', re.S)
_ARIA = re.compile(r'aria-label="([^"]*)"')
_HERO = re.compile(
    r'(<div class="wi wi--(?P<size>hero|compact) wi--(?P<k1>\w+)[^"]*" data-wi-kind="(?P<kind>\w+)">.*?'
    r'<div class="wi-dialbox">)(?P<svg><svg class="wi-dial".*?</svg>)(?P<key><p class="wi-key"[^>]*>.*?</p>)?', re.S)
_HARBOR = re.compile(
    r'(<div class="wi-hb-dial">)(?P<svg><svg class="wi-dial".*?</svg>)(</div><div class="wi-hb-read"><p class="wi-hb-h">Harbor wind '
    r'<span class="wi-tag wi-t-(?P<kind>\w+)")', re.S)

_SW_RED = ('<svg class="cr-sw" viewBox="0 0 16 28" width="16" height="28" aria-hidden="true" focusable="false">'
           '<path class="cr-sw-r" d="M8 1 L15 14 L1 14 Z"/></svg>')
_SW_WHITE = ('<svg class="cr-sw" viewBox="0 0 16 28" width="16" height="28" aria-hidden="true" focusable="false">'
             '<path class="cr-sw-w" d="M8 27 L15 14 L1 14 Z"/></svg>')
KEY_HTML = ('<ul class="cr-key"><li>%s<span>From (red tip)</span></li>'
            '<li>%s<span>Blowing to (white tip)</span></li></ul>') % (_SW_RED, _SW_WHITE)


def _aria(old: str, frm: float | None) -> str:
    if frm is None:
        return old
    to = (frm + 180.0) % 360.0
    head = re.match(r"(Wind compass, [^.]*\.)", old)
    kt = re.search(r"(\d+ knots[^.]*\.)", old)
    return " ".join(b for b in (
        head.group(1) if head else "Wind compass.",
        "Wind from %s %s degrees, blowing toward %s. Red needle tip marks where wind comes from." % (
            _h.wi_point(frm), int(round(frm)), _h.wi_point(to)),
        kt.group(1) if kt else "") if b)


def _dial(svg: str, kind: str, variant: str, compact: bool) -> str:
    """Rebuild one wi-dial svg: same bezel, face, ticks and letters; new needle, rose and hub."""
    m = _FROM_DEG.search(svg)
    frm = float(m.group(1)) % 360 if m else None
    aria_m = _ARIA.search(svg)
    aria_old = html.unescape(aria_m.group(1)) if aria_m else ""
    calm, vrb = "wi-calm-ring" in svg, "wi-vrb-ring" in svg
    base = _MID_OLD.sub("", _HUB_OLD.sub("", _FROM_G.sub("", _ARROW_G.sub("", svg))))
    base = re.sub(r'<text class="wi-mid wi-mid-off"[^>]*>[^<]*</text>', "", base)
    inner = base[base.index(">") + 1: base.rindex("</svg>")]
    unavailable = kind == "unavailable" and frm is None and not (calm or vrb)
    extra = ""
    if not compact and not unavailable:
        extra += _ROSES[variant]
    if frm is not None:
        extra += needle_svg(frm, variant) + _HUB
    elif calm:
        extra += '<circle class="cr-mid-ring cr-calm-ring" r="26"/><text class="cr-mid" y="1">CALM</text>'
    elif vrb:
        extra += '<circle class="cr-mid-ring cr-vrb-ring" r="30"/><text class="cr-mid" y="1">VRB</text>'
    else:
        extra += '<text class="cr-mid cr-mid-off" y="1">\u2014</text>'
    label = _aria(aria_old, frm)
    title = '<title>%s</title>' % html.escape(label, False) if frm is not None else ""
    cls = "wi-dial cr-dial cr-%s cr-k-%s%s" % (variant, kind, " cr-compact" if compact else "")
    return '<svg class="%s" viewBox="-100 -100 200 200" role="img" aria-label="%s" focusable="false">%s%s%s</svg>' % (
        cls, html.escape(label, True), title, inner, extra)


def rewrite(text: str, variant: str) -> str:
    def hero(m: re.Match) -> str:
        compact = m.group("size") == "compact"
        svg = _dial(m.group("svg"), m.group("kind"), variant, compact)
        has_dir = 'data-from-deg="' in m.group("svg")
        key = "" if (compact or not has_dir) else KEY_HTML
        return m.group(1) + svg + key

    text = _HERO.sub(hero, text)

    def harbor(m: re.Match) -> str:
        return m.group(1) + _dial(m.group("svg"), m.group("kind"), variant, True) + m.group(3)

    return _HARBOR.sub(harbor, text)


CSS = """
.wi .cr-dial{--cr-rl:#9E2A2B;--cr-rs:#7A1F21;--cr-wl:#FFFFFF;--cr-ws:#E9E4D8;--cr-edge:#0B2A3D;--cr-pl:%(l0)s;--cr-ps:%(l1)s}
html[data-theme="dark"] .wi .cr-dial,html.dark .wi .cr-dial{--cr-rl:#E0574C;--cr-rs:#B8443B;--cr-wl:#F6F1E7;--cr-ws:#D9D2C2;--cr-edge:#C4A36A;--cr-pl:%(d0)s;--cr-ps:%(d1)s}
.wi--hero .wi-dialbox{container-type:inline-size;max-width:300px}
.wi--hero .cr-dial{max-width:240px;margin:0 auto}
.cr-rl{fill:var(--cr-rl)}.cr-rs{fill:var(--cr-rs)}.cr-wl{fill:var(--cr-wl)}.cr-ws{fill:var(--cr-ws)}
.cr-ol{fill:none;stroke:var(--cr-edge);stroke-width:1.5;stroke-linejoin:round}
.cr-compact .cr-ol{stroke-width:1}
.cr-hub{fill:var(--brass)}.cr-pin{fill:var(--navy)}
.cr-pl{fill:var(--cr-pl)}.cr-ps{fill:var(--cr-ps)}
.cr-ring30{fill:none;stroke:var(--brass);stroke-width:1}
.cr-star{fill:none;stroke:var(--brass-ink);stroke-width:1;stroke-linejoin:miter}
.cr-spokes{fill:none;stroke:var(--brass-ink);stroke-width:1;opacity:.7}
.cr-deg text{font:600 9px/1 "Barlow Condensed",sans-serif;fill:var(--ink2);text-anchor:middle;dominant-baseline:central;letter-spacing:.04em}
@container (max-width:199px){.cr-deg{display:none}}
.cr-mid-ring{fill:var(--wi-face1)}
.cr-calm-ring{stroke:var(--obs);stroke-width:3}
.cr-vrb-ring{stroke:var(--ink);stroke-width:3;stroke-dasharray:6 6}
.cr-mid{font:700 22px/1 "Barlow Condensed",sans-serif;letter-spacing:.1em;fill:var(--ink);text-anchor:middle;dominant-baseline:central}
.cr-mid-off{fill:var(--ink2);font-size:34px}
.cr-k-calm .cr-rose,.cr-k-variable .cr-rose{opacity:.5}
.cr-k-forecast .cr-rl,.cr-k-forecast .cr-rs,.cr-k-forecast .cr-wl,.cr-k-forecast .cr-ws{fill-opacity:.25}
.cr-k-forecast .cr-ol{stroke-width:2;stroke-dasharray:28 9;stroke-linecap:butt}
.cr-k-forecast .cr-ol-r{stroke:var(--cr-rl)}
.cr-k-stale .cr-needle{opacity:.5}
.cr-k-stale .wi-bezel{stroke:var(--stale);stroke-dasharray:8 6}
.cr-k-unavailable .wi-bezel{stroke:var(--hair);stroke-dasharray:4 5}
.cr-k-unavailable .wi-face{fill:var(--bg2)}
.cr-k-unavailable .wi-tk,.cr-k-unavailable .wi-cd{opacity:.45}
.wi-hb-dial .cr-dial{width:52px;max-width:none}
.cr-key{list-style:none;margin:6px 0 0;padding:0;display:flex;flex-direction:column;align-items:flex-start;gap:0}
.cr-key li{display:flex;align-items:center;gap:8px;min-height:44px;font:600 14px/1.2 "Source Sans 3",sans-serif;color:var(--ink)}
.cr-sw{flex:none;overflow:visible}
.cr-sw-r{fill:#9E2A2B;stroke:#0B2A3D;stroke-width:1.5;stroke-linejoin:round}
.cr-sw-w{fill:#FFFFFF;stroke:#0B2A3D;stroke-width:1.5;stroke-linejoin:round}
html[data-theme="dark"] .cr-sw-r,html.dark .cr-sw-r{fill:#E0574C;stroke:#C4A36A}
html[data-theme="dark"] .cr-sw-w,html.dark .cr-sw-w{fill:#F6F1E7;stroke:#C4A36A}
""" % {"l0": ROSE_LIGHT[0], "l1": ROSE_LIGHT[1], "d0": ROSE_DARK[0], "d1": ROSE_DARK[1]}


def apply(data: bytes, variant: str) -> bytes:
    if variant not in VARIANTS:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    if 'class="wi-dial"' not in text:
        return data
    text = rewrite(text, variant)
    text = text.replace("</head>", '<style id="cr-compass">%s</style>\n</head>' % CSS, 1)
    tag = "Compass rose concept %s (Ed t667u)" % ("A, Classic Rose" if variant == "a" else "B, Mariner's Card")
    text = re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>%s</b> · " % html.escape(tag), text, count=1)
    return text.encode("utf-8")
