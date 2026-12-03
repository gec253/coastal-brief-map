"""Nautical compass rose concepts for the Signature Wind Instrument (Ed t667u item 4, 2 Dec 2026;
B finishing touches Ed t671u). CONCEPT + PRIVATE PREVIEW ONLY.

server.py calls apply() on the cookie-gated /preview/helm-phase1 homepage and Before You Launch
shell, and only when the query string asks for it (?compass=a or ?compass=b). The same query rewrites
the BYL wind_obs fragment in upgrade_byl_json() before json.dumps. Public "/" and /before-you-launch
never import or call this module, and render_wind_instrument() / wi_dial_svg() in helm_phase1 are not
edited, so public HTML is byte-identical. Without the parameter the preview itself is unchanged.
On the BYL shell, which has no dial until the JSON arrives, apply() still injects the cr-compass style.

  ?compass=a   A, Classic Rose: 16-point rose star under the needle
  ?compass=b   B, Mariner's Card (refined): 8-point brass rose, cardinal facets, degree numerals (desktop only)

Presentation only. Nothing is fetched, computed or invented here: the bearing, kind (observed, forecast,
related, stale, calm, variable, unavailable), speeds, gusts and sources all come from the markup the
existing instrument already rendered. The face is stationary; only the needle is rotated.

Sitewide direction rule (unchanged): graphics point where the air is going. The RED tip marks where the
wind comes FROM (from_deg, meteorological); the WHITE tip is at arrow_deg = (from_deg + 180) % 360.

A preview-only pointer selector (?pointer=arrowA or ?pointer=arrowB, with ?compass=a|b) swaps that
diamond for a monochrome maritime-red arrow that points where the wind is blowing (rotation
(from_deg + 180) % 360). The numeric FROM reading is unchanged. Without the pointer parameter the
diamond, CSS, labels and markup are byte-identical to the accepted 2 Dec design.
"""
from __future__ import annotations

import html
import math
import re

import helm_phase1 as _h

VARIANTS = ("a", "b")
POINTERS = ("arrowA", "arrowB")
TIP_R = 70.0
HALF_W = {"a": 9.0, "b": 10.0}   # 18 and 20 wide at the centre
CARDINAL_R = 81.5
INTERCARDINAL_R = 83.0
NUMERAL_R = 76.0
# Barlow Condensed cap-height / em (used for clearance tests, not for layout).
CAP_EM = 0.70
# Condensed digit advance / em, plus 0.04 em letter-spacing already in the CSS.
DIGIT_EM = 0.50

# Opaque equivalents of A's rose facets at 14% / 28% ink (light) and 10% / 20% ivory (dark)
# over the dial face, so overlapping points never darken each other.
ROSE_LIGHT = ("#DDDFDE", "#BBC2C4")
ROSE_DARK = ("#294960", "#405B6F")


def opt(q: dict) -> str:
    v = (((q or {}).get("compass") or [""])[0] or "").strip().lower()[:4]
    return v if v in VARIANTS else ""


def pointer_opt(q: dict) -> str:
    """Preview-only pointer selector. Empty means the accepted diamond needle."""
    v = (((q or {}).get("pointer") or [""])[0] or "").strip()
    key = v.replace("-", "").replace("_", "").lower()
    if key == "arrowa":
        return "arrowA"
    if key == "arrowb":
        return "arrowB"
    return ""


def blowing_toward(from_deg: float) -> float:
    """Meteorological TO bearing: where the wind is blowing, (from + 180) % 360."""
    return (from_deg + 180.0) % 360.0


def pointer_rotation(from_deg: float, pointer: str = "") -> float:
    """SVG rotate() for the needle, accounting for native graphic orientation.

    The diamond is drawn with its red (FROM) tip at north, so it is rotated by from_deg.
    The arrows are drawn with the head at north (pointing TO), so they are rotated by
    (from_deg + 180) % 360.
    """
    d = from_deg % 360.0
    if pointer in POINTERS:
        return blowing_toward(d)
    return d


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


def needle_svg(from_deg: float, variant: str = "a", pointer: str = "") -> str:
    if pointer in POINTERS:
        return arrow_needle_svg(from_deg, pointer)
    g = needle_points(variant)
    (rx, ry), (wx, wy), (lx, ly), (qx, qy) = g["red_tip"], g["white_tip"], g["left"], g["right"]
    arrow = (from_deg + 180.0) % 360.0
    d = _fmt(from_deg)
    spine = ('<line class="cr-spine" x1="0" y1="0" x2="%s" y2="%s"/>' % (_f(wx), _f(wy))) if variant == "b" else ""
    return (
        '<g class="cr-needle" data-from-deg="%s" data-arrow-deg="%s" transform="rotate(%s)">'
        '<path class="cr-rl" d="M%s %s L0 0 L%s %s Z"/><path class="cr-rs" d="M%s %s L%s %s L0 0 Z"/>'
        '<path class="cr-wl" d="M%s %s L0 0 L%s %s Z"/><path class="cr-ws" d="M%s %s L%s %s L0 0 Z"/>'
        '<path class="cr-ol cr-ol-r" d="M%s %s L%s %s L%s %s Z"/><path class="cr-ol cr-ol-w" d="M%s %s L%s %s L%s %s Z"/>'
        '%s</g>'
    ) % (
        d, _fmt(arrow), d,
        _f(rx), _f(ry), _f(lx), _f(ly), _f(rx), _f(ry), _f(qx), _f(qy),
        _f(wx), _f(wy), _f(lx), _f(ly), _f(wx), _f(wy), _f(qx), _f(qy),
        _f(rx), _f(ry), _f(qx), _f(qy), _f(lx), _f(ly),
        _f(wx), _f(wy), _f(lx), _f(ly), _f(qx), _f(qy),
        spine,
    )


def _poly_d(pts: list[tuple[float, float]]) -> str:
    return "M" + " L".join("%s %s" % (_f(x), _f(y)) for x, y in pts) + " Z"


def arrow_poly(pointer: str) -> list[tuple[float, float]]:
    """Native arrow outline, head at north (0, -70), before rotate(blowing_toward)."""
    if pointer == "arrowB":
        # Slightly bolder tapered arrow, no fletching.
        return [
            (0.0, -70.0), (8.8, -43.0), (2.6, -43.0), (2.1, 64.0),
            (0.0, 68.0), (-2.1, 64.0), (-2.6, -43.0), (-8.8, -43.0),
        ]
    # A: slim classic, narrow shaft, sharp head, small swallow-tail fletching.
    return [
        (0.0, -70.0), (6.2, -46.0), (1.55, -46.0), (1.55, 44.0),
        (7.2, 61.0), (1.55, 55.0), (0.0, 67.0), (-1.55, 55.0),
        (-7.2, 61.0), (-1.55, 44.0), (-1.55, -46.0), (-6.2, -46.0),
    ]


def _arrow_halves(pts: list[tuple[float, float]]) -> tuple[list, list]:
    """Split a symmetric arrow on the y-axis into lit (left) and shaded (right) fills."""
    left = [(0.0, y) if x > 0 else (x, y) for x, y in pts]
    right = [(0.0, y) if x < 0 else (x, y) for x, y in pts]
    def dedupe(seq):
        out = []
        for p in seq:
            if not out or out[-1] != p:
                out.append(p)
        if len(out) > 1 and out[0] == out[-1]:
            out.pop()
        return out
    return dedupe(left), dedupe(right)


def _inset_closed(pts: list[tuple[float, float]], amt: float) -> list[tuple[float, float]]:
    """Inset a closed polyline by amt (positive = inward)."""
    n = len(pts)
    area = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    out = []
    for i in range(n):
        p0, p1, p2 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        e0 = (p1[0] - p0[0], p1[1] - p0[1])
        e1 = (p2[0] - p1[0], p2[1] - p1[1])

        def left_n(e):
            length = math.hypot(e[0], e[1]) or 1.0
            return (-e[1] / length, e[0] / length)

        n0, n1 = left_n(e0), left_n(e1)
        nx, ny = n0[0] + n1[0], n0[1] + n1[1]
        length = math.hypot(nx, ny) or 1.0
        nx, ny = nx / length, ny / length
        # CCW (area > 0): left normal is inward. Clockwise: reverse.
        if area < 0:
            nx, ny = -nx, -ny
        out.append((p1[0] + amt * nx, p1[1] + amt * ny))
    return out


def arrow_needle_svg(from_deg: float, pointer: str) -> str:
    pts = arrow_poly(pointer)
    left, right = _arrow_halves(pts)
    inset = _inset_closed(pts, 1.15)
    arrow = blowing_toward(from_deg)
    rot = pointer_rotation(from_deg, pointer)
    return (
        '<g class="cr-needle" data-from-deg="%s" data-arrow-deg="%s" data-pointer="%s" transform="rotate(%s)">'
        '<path class="cr-al" d="%s"/><path class="cr-ar" d="%s"/>'
        '<path class="cr-ao" d="%s"/><path class="cr-ai" d="%s"/>'
        '</g>'
    ) % (_fmt(from_deg), _fmt(arrow), pointer, _fmt(rot),
         _poly_d(left), _poly_d(right), _poly_d(pts), _poly_d(inset))


def _fmt(v: float) -> str:
    return _h._fmt_deg(v)


# ------------------------------------------------------------------------------------------- rose A / B

def _point_facets(deg: float, length: float, hw: float, lit="cr-pl", shade="cr-ps") -> str:
    tip = _pt(length, deg)
    l, r = _pt(hw, deg - 90), _pt(hw, deg + 90)
    return ('<path class="%s" d="M%s %s L0 0 L%s %s Z"/><path class="%s" d="M%s %s L%s %s L0 0 Z"/>' % (
        lit, _f(tip[0]), _f(tip[1]), _f(l[0]), _f(l[1]),
        shade, _f(tip[0]), _f(tip[1]), _f(r[0]), _f(r[1])))


def _lozenge(deg: float, length: float, hw: float, cls: str) -> str:
    tip = _pt(length, deg)
    l, r = _pt(hw, deg - 90), _pt(hw, deg + 90)
    return '<path class="%s" d="M%s %s L%s %s L%s %s Z"/>' % (
        cls, _f(tip[0]), _f(tip[1]), _f(l[0]), _f(l[1]), _f(r[0]), _f(r[1]))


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
    """8-point brass rose: cardinals r64 (hw 8) with lit/shaded facets; intercardinals r44 (hw 6) outline only;
    1 px brass circle at r30. Stroke 1.5. Nothing reaches r70."""
    out = []
    for i in range(1, 8, 2):
        out.append(_lozenge(i * 45.0, 44.0, 6.0, "cr-b-out cr-b-inter"))
    for i in range(0, 8, 2):
        a = i * 45.0
        out.append(_point_facets(a, 64.0, 8.0, "cr-b-pl", "cr-b-ps"))
        out.append(_lozenge(a, 64.0, 8.0, "cr-b-out cr-b-card"))
    out.append('<circle class="cr-ring30" r="30"/>')
    nums = []
    for a in range(30, 360, 30):
        if a % 90 == 0:
            continue
        x, y = _pt(NUMERAL_R, a)
        # Tangential, flipped on the lower half so the figures stay upright enough to read.
        rot = a if not (90 < a < 270) else a + 180
        nums.append('<text data-deg="%d" data-r="%s" transform="rotate(%d %s %s)" x="%s" y="%s">%03d</text>' % (
            a, _f(NUMERAL_R), rot, _f(x), _f(y), _f(x), _f(y), a))
    return ('<g class="cr-rose cr-rose-b">%s</g><g class="cr-deg" aria-hidden="true">%s</g>' % (
        "".join(out), "".join(nums)))


def rose_b_reach() -> float:
    """Farthest radius of B's rose, including half of the 1.5 px stroke."""
    return 64.0 + 0.75


def numeral_degrees() -> tuple[int, ...]:
    return tuple(a for a in range(30, 360, 30) if a % 90)


def numeral_inner_r(deg: float, font_px: float = 9.0) -> float:
    """Radius of the closest point of a tangential numeral box (cap-height) to the origin."""
    half_h = font_px * CAP_EM / 2.0
    return NUMERAL_R - half_h


def numeral_box(deg: float, font_px: float = 9.0) -> list[tuple[float, float]]:
    """Four corners of a 3-digit Barlow Condensed numeral, rotated to match the SVG."""
    cx, cy = _pt(NUMERAL_R, deg)
    hw = font_px * (3 * DIGIT_EM + 2 * 0.04) / 2.0
    hh = font_px * CAP_EM / 2.0
    rot = deg if not (90 < deg < 270) else deg + 180
    return [rotate_about((cx, cy), (cx + dx, cy + dy), rot) for dx in (-hw, hw) for dy in (-hh, hh)]


def letter_box(name: str) -> list[tuple[float, float]]:
    """Axis-aligned cap-height box of a cardinal or intercardinal letter."""
    i = ("N", "NE", "E", "SE", "S", "SW", "W", "NW").index(name)
    major = i % 2 == 0
    r = CARDINAL_R if major else INTERCARDINAL_R
    px = 22.0 if major else 13.0
    cx, cy = _pt(r, i * 45)
    # Condensed single letters ~0.62 em; two-letter intercardinals ~1.15 em.
    hw = px * (0.62 if major else 1.15) / 2.0
    hh = px * CAP_EM / 2.0
    return [(cx + dx, cy + dy) for dx in (-hw, hw) for dy in (-hh, hh)]


def rotate_about(c: tuple[float, float], p: tuple[float, float], deg: float) -> tuple[float, float]:
    return (c[0] + rotate((p[0] - c[0], p[1] - c[1]), deg)[0],
            c[1] + rotate((p[0] - c[0], p[1] - c[1]), deg)[1])


def boxes_overlap(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> bool:
    """Separating-axis test for two convex quads."""
    def axes(box):
        return [(box[1][0] - box[0][0], box[1][1] - box[0][1]),
                (box[2][0] - box[0][0], box[2][1] - box[0][1])]
    def proj(box, ax):
        xs = [p[0] * ax[0] + p[1] * ax[1] for p in box]
        return min(xs), max(xs)
    for ax in axes(a) + axes(b):
        n = math.hypot(*ax) or 1.0
        ax = (ax[0] / n, ax[1] / n)
        a0, a1 = proj(a, ax)
        b0, b1 = proj(b, ax)
        if a1 < b0 or b1 < a0:
            return False
    return True


def _cards() -> str:
    """Cardinals at r81.5, intercardinals at r83. Shared by A and B."""
    out = []
    for i, n in enumerate(("N", "NE", "E", "SE", "S", "SW", "W", "NW")):
        major = i % 2 == 0
        x, y = _pt(CARDINAL_R if major else INTERCARDINAL_R, i * 45)
        out.append('<text class="wi-cd%s" x="%s" y="%s">%s</text>' % (
            "" if major else " wi-cd-i", _f(x), _f(y), n))
    return '<g class="wi-cards">%s</g>' % "".join(out)


_ROSES = {"a": rose_a(), "b": rose_b()}
_CARDS = _cards()
_HUB = '<circle class="cr-hub" r="8"/><circle class="cr-pin" r="2.5"/>'

# ------------------------------------------------------------------------------------------- rewriting

_SVG = re.compile(r'<svg class="wi-dial"[^>]*>.*?</svg>', re.S)
_ARROW_G = re.compile(r'<g class="wi-arrow"[^>]*>.*?</g>', re.S)
_FROM_G = re.compile(r'<g class="wi-from-g"[^>]*>.*?</g>', re.S)
_HUB_OLD = re.compile(r'<circle class="wi-hub" r="7"/>')
_MID_OLD = re.compile(r'<circle class="wi-(?:calm|vrb)-ring" r="\d+"/><text class="wi-mid"[^>]*>(?:CALM|VRB)</text>')
_CARDS_G = re.compile(r'<g class="wi-cards">.*?</g>', re.S)
_FROM_DEG = re.compile(r'data-from-deg="([-\d.]+)"')
_KEY = re.compile(r'<p class="wi-key"[^>]*>.*?</p>', re.S)
_ARIA = re.compile(r'aria-label="([^"]*)"')
_HERO = re.compile(
    r'(<div class="wi wi--(?P<size>hero|compact) wi--(?P<k1>\w+)[^"]*" data-wi-kind="(?P<kind>\w+)">.*?'
    r'<div class="wi-dialbox">)(?P<svg><svg class="wi-dial".*?</svg>)(?P<key><p class="wi-key"[^>]*>.*?</p>)?', re.S)
_HARBOR = re.compile(
    r'(<div class="wi-hb-dial">)(?P<svg><svg class="wi-dial".*?</svg>)(</div><div class="wi-hb-read"><p class="wi-hb-h">Harbor wind '
    r'<span class="wi-tag wi-t-(?P<kind>\w+)")', re.S)

_SW_RED = ('<svg class="cr-sw cr-sw-r" viewBox="0 0 10 4" width="10" height="4" aria-hidden="true" focusable="false">'
           '<path d="M5 0 L10 2 L5 4 L0 2 Z"/></svg>')
_SW_WHITE = ('<svg class="cr-sw cr-sw-w" viewBox="0 0 10 4" width="10" height="4" aria-hidden="true" focusable="false">'
             '<path d="M5 0 L10 2 L5 4 L0 2 Z"/></svg>')
KEY_HTML = ('<p class="cr-key" aria-hidden="true">%s<span>From</span>'
            '%s<span>Blowing to</span></p>') % (_SW_RED, _SW_WHITE)


def _aria(old: str, frm: float | None, pointer: str = "") -> str:
    if frm is None:
        return old
    to = (frm + 180.0) % 360.0
    head = re.match(r"(Wind compass, [^.]*\.)", old)
    kt = re.search(r"(\d+ knots[^.]*\.)", old)
    if pointer in POINTERS:
        mid = "Wind from %s %s degrees, blowing toward %s. Arrow shows where the wind is blowing." % (
            _h.wi_point(frm), int(round(frm)), _h.wi_point(to))
    else:
        mid = "Wind from %s %s degrees, blowing toward %s. Red needle tip marks where wind comes from." % (
            _h.wi_point(frm), int(round(frm)), _h.wi_point(to))
    return " ".join(b for b in (
        head.group(1) if head else "Wind compass.",
        mid,
        kt.group(1) if kt else "") if b)


def arrow_key_html(from_deg: float) -> str:
    """Visible convention label under the dial, in the site phrase style."""
    frm = from_deg % 360.0
    to = blowing_toward(frm)
    phrase = "From the %s · Blowing %s" % (_h.wi_name16(frm), _h.wi_name16(to))
    return (
        '<p class="cr-key cr-key-arrow" aria-hidden="true">%s</p>'
        '<p class="cr-conv" aria-hidden="true">Arrow shows where the wind is blowing</p>'
    ) % html.escape(phrase, False)


def _dial(svg: str, kind: str, variant: str, compact: bool, pointer: str = "") -> str:
    """Rebuild one wi-dial svg: same bezel, face and ticks; preview letters, needle, rose and hub."""
    m = _FROM_DEG.search(svg)
    frm = float(m.group(1)) % 360 if m else None
    aria_m = _ARIA.search(svg)
    aria_old = html.unescape(aria_m.group(1)) if aria_m else ""
    calm, vrb = "wi-calm-ring" in svg, "wi-vrb-ring" in svg
    base = _MID_OLD.sub("", _HUB_OLD.sub("", _FROM_G.sub("", _ARROW_G.sub("", svg))))
    base = re.sub(r'<text class="wi-mid wi-mid-off"[^>]*>[^<]*</text>', "", base)
    if not compact:
        base = _CARDS_G.sub(_CARDS, base, count=1)
    inner = base[base.index(">") + 1: base.rindex("</svg>")]
    unavailable = kind == "unavailable" and frm is None and not (calm or vrb)
    extra = ""
    if not compact and not unavailable:
        extra += _ROSES[variant]
    if frm is not None:
        extra += needle_svg(frm, variant, pointer) + _HUB
    elif calm:
        extra += '<circle class="cr-mid-ring cr-calm-ring" r="26"/><text class="cr-mid" y="1">CALM</text>'
    elif vrb:
        extra += '<circle class="cr-mid-ring cr-vrb-ring" r="30"/><text class="cr-mid" y="1">VRB</text>'
    else:
        extra += '<text class="cr-mid cr-mid-off" y="1">\u2014</text>'
    label = _aria(aria_old, frm, pointer)
    title = '<title>%s</title>' % html.escape(label, False) if frm is not None else ""
    cls = "wi-dial cr-dial cr-%s cr-k-%s%s" % (variant, kind, " cr-compact" if compact else "")
    return '<svg class="%s" viewBox="-100 -100 200 200" role="img" aria-label="%s" focusable="false">%s%s%s</svg>' % (
        cls, html.escape(label, True), title, inner, extra)


def rewrite(text: str, variant: str, pointer: str = "") -> str:
    if pointer not in POINTERS:
        pointer = ""

    def hero(m: re.Match) -> str:
        compact = m.group("size") == "compact"
        svg = _dial(m.group("svg"), m.group("kind"), variant, compact, pointer)
        has_dir = 'data-from-deg="' in m.group("svg")
        if compact or not has_dir:
            key = ""
        elif pointer:
            md = _FROM_DEG.search(m.group("svg"))
            key = arrow_key_html(float(md.group(1))) if md else ""
        else:
            key = KEY_HTML
        return m.group(1) + svg + key

    text = _HERO.sub(hero, text)

    def harbor(m: re.Match) -> str:
        return m.group(1) + _dial(m.group("svg"), m.group("kind"), variant, True, pointer) + m.group(3)

    return _HARBOR.sub(harbor, text)


CSS = """
.wi .cr-dial{--wi-red:#A3202B;--wi-red-shade:#7E1820;--cr-rl:var(--wi-red);--cr-rs:var(--wi-red-shade);--cr-wl:#FFFFFF;--cr-ws:#E9E4D8;--cr-edge:#0B2A3D;--cr-pl:%(l0)s;--cr-ps:%(l1)s}
html[data-theme="dark"] .wi .cr-dial,html.dark .wi .cr-dial{--wi-red:#E5524A;--wi-red-shade:#BC3E37;--cr-wl:#F6F1E7;--cr-ws:#D9D2C2;--cr-edge:#C4A36A;--cr-pl:%(d0)s;--cr-ps:%(d1)s}
.wi{--wi-red:#A3202B;--wi-red-shade:#7E1820}
html[data-theme="dark"] .wi,html.dark .wi{--wi-red:#E5524A;--wi-red-shade:#BC3E37}
.wi .cr-dial.cr-b{--cr-ws:#DCD5C6}
html[data-theme="dark"] .wi .cr-dial.cr-b,html.dark .wi .cr-dial.cr-b{--cr-ws:#D9D2C2}
.wi--hero .wi-dialbox{container-type:inline-size;max-width:300px}
.wi--hero .cr-dial{max-width:240px;margin:0 auto}
.cr-rl{fill:var(--cr-rl)}.cr-rs{fill:var(--cr-rs)}.cr-wl{fill:var(--cr-wl)}.cr-ws{fill:var(--cr-ws)}
.cr-ol{fill:none;stroke:var(--cr-edge);stroke-width:1.5;stroke-linejoin:round}
.cr-b .cr-ol{stroke-width:2}
html[data-theme="dark"] .cr-b .cr-ol,html.dark .cr-b .cr-ol{stroke-width:1.5}
.cr-compact .cr-ol,.cr-b.cr-compact .cr-ol{stroke-width:1}
.cr-spine{stroke:var(--cr-edge);stroke-width:.75;fill:none}
html[data-theme="dark"] .cr-spine,html.dark .cr-spine{display:none}
.cr-hub{fill:var(--brass)}.cr-pin{fill:var(--navy)}
.cr-pl{fill:var(--cr-pl)}.cr-ps{fill:var(--cr-ps)}
.cr-ring30{fill:none;stroke:var(--brass);stroke-width:1}
.cr-b-pl{fill:color-mix(in srgb,var(--brass) 16%%,var(--wi-face1))}
.cr-b-ps{fill:color-mix(in srgb,#7A5C24 30%%,var(--wi-face1))}
html[data-theme="dark"] .cr-b-ps,html.dark .cr-b-ps{fill:color-mix(in srgb,#E0C48A 16%%,var(--wi-face1))}
.cr-b-out{fill:none;stroke:var(--brass-ink);stroke-width:1.5;stroke-linejoin:miter}
html[data-theme="dark"] .cr-b-out,html.dark .cr-b-out{stroke-width:1.25;opacity:.8}
.cr-star{fill:none;stroke:var(--brass-ink);stroke-width:1.5;stroke-linejoin:miter}
.cr-deg text{font:600 9px/1 "Barlow Condensed",sans-serif;fill:var(--ink2);text-anchor:middle;dominant-baseline:central;letter-spacing:.04em}
@container (max-width:199px){.cr-deg{display:none}}
.cr-dial .wi-cd,.cr-dial .wi-cards text,.cr-dial .wi-cards text:first-child{font:700 22px/1 "Barlow Condensed",sans-serif;fill:var(--ink)}
.cr-dial .wi-cd-i{font-size:13px;font-weight:600;fill:var(--ink2)}
.cr-compact .wi-cd{font-size:20px}
.wi-hb-dial .cr-compact .wi-cd,.wi-harbor .cr-compact .wi-cd,.wi-harbor .wi-cd-n{font-size:30px}
.cr-mid-ring{fill:var(--wi-face1)}
.cr-calm-ring{stroke:var(--obs);stroke-width:3}
.cr-vrb-ring{stroke:var(--ink);stroke-width:3;stroke-dasharray:6 6}
.cr-mid{font:700 22px/1 "Barlow Condensed",sans-serif;letter-spacing:.1em;fill:var(--ink);text-anchor:middle;dominant-baseline:central}
.cr-mid-off{fill:var(--ink2);font-size:34px}
.cr-k-calm .cr-rose,.cr-k-variable .cr-rose{opacity:.5}
.cr-k-forecast .cr-rl,.cr-k-forecast .cr-rs,.cr-k-forecast .cr-wl,.cr-k-forecast .cr-ws{fill-opacity:.25}
.cr-k-forecast .cr-ol{stroke-width:2;stroke-dasharray:28 9;stroke-linecap:butt}
.cr-k-forecast .cr-ol-r{stroke:var(--cr-rl)}
.cr-k-forecast .cr-spine{opacity:.25}
.cr-k-stale .cr-needle{opacity:.5}
.cr-k-stale .wi-bezel{stroke:var(--stale);stroke-dasharray:8 6}
.cr-k-unavailable .wi-bezel{stroke:var(--hair);stroke-dasharray:4 5}
.cr-k-unavailable .wi-face{fill:var(--bg2)}
.cr-k-unavailable .wi-tk,.cr-k-unavailable .wi-cd{opacity:.45}
.wi-hb-dial .cr-dial{width:52px;max-width:none}
.cr-key{display:flex;justify-content:center;align-items:center;height:20px;margin:6px 0 0;padding:0;font:600 13px/1 "Source Sans 3",sans-serif;color:var(--ink2)}
.cr-sw{flex:none;width:10px;height:4px;margin:0 6px 0 0;overflow:visible}
.cr-key > span:first-of-type{margin-right:14px}
.cr-sw-r path{fill:var(--wi-red,#A3202B);stroke:var(--ink);stroke-width:1;stroke-linejoin:round}
.cr-sw-w path{fill:#FFFFFF;stroke:var(--ink);stroke-width:1;stroke-linejoin:round}
html[data-theme="dark"] .cr-sw-r path,html.dark .cr-sw-r path{fill:var(--wi-red,#E5524A);stroke:var(--brass)}
html[data-theme="dark"] .cr-sw-w path,html.dark .cr-sw-w path{fill:#F6F1E7;stroke:var(--brass)}
""" % {"l0": ROSE_LIGHT[0], "l1": ROSE_LIGHT[1], "d0": ROSE_DARK[0], "d1": ROSE_DARK[1]}

# Injected only when ?pointer=arrowA|arrowB is set. C.CSS stays byte-identical for the diamond fallback.
ARROW_CSS = """
.cr-al{fill:var(--cr-af,#A3202B)}.cr-ar{fill:var(--cr-as,#7E1820)}
.cr-ao{fill:none;stroke:var(--cr-ao);stroke-width:1.5;stroke-linejoin:miter;stroke-miterlimit:8}
.cr-ai{fill:none;stroke:var(--cr-ai,#F6F1E7);stroke-width:.7;stroke-linejoin:miter;stroke-miterlimit:8}
.cr-needle[data-pointer="arrowA"]{--cr-ao:#7A5C24;--cr-ai:#F6F1E7;--cr-af:#A3202B;--cr-as:#7E1820}
.cr-needle[data-pointer="arrowB"]{--cr-ao:#0B2A3D;--cr-ai:#F6F1E7;--cr-af:#A3202B;--cr-as:#7E1820}
.cr-needle[data-pointer="arrowB"] .cr-ao{stroke-width:1.15}
html[data-theme="dark"] .cr-needle[data-pointer="arrowA"],html.dark .cr-needle[data-pointer="arrowA"]{--cr-ao:#E0C48A;--cr-af:#A3202B;--cr-as:#7E1820}
html[data-theme="dark"] .cr-needle[data-pointer="arrowB"],html.dark .cr-needle[data-pointer="arrowB"]{--cr-ao:#F6F1E7;--cr-af:#E5524A;--cr-as:#BC3E37}
html[data-theme="dark"] .cr-needle[data-pointer="arrowA"] .cr-ao,html.dark .cr-needle[data-pointer="arrowA"] .cr-ao{stroke-width:1.75}
.cr-k-forecast .cr-al,.cr-k-forecast .cr-ar{fill-opacity:.25}
.cr-k-forecast .cr-ao{stroke-dasharray:22 8;stroke-linecap:butt}
.cr-key-arrow,.cr-conv{display:block;text-align:center;margin:6px 0 0;padding:0;font:600 13px/1.25 "Source Sans 3",sans-serif;color:var(--ink2)}
.cr-conv{margin-top:2px;font-size:12px}
@media (prefers-reduced-motion:reduce){.cr-needle,.cr-needle *{transition:none;animation:none}}
"""


def apply(data: bytes, variant: str, pointer: str = "") -> bytes:
    """Rewrite any wi-dial already in the page, and inject the preview CSS into <head>
    even when the shell has no dial yet (Helm Before You Launch loads the card from JSON)."""
    if variant not in VARIANTS:
        return data
    if pointer not in POINTERS:
        pointer = ""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    changed = False
    if 'class="wi-dial"' in text:
        new = rewrite(text, variant, pointer)
        if new != text:
            text = new
        changed = True
    if "</head>" in text and 'id="cr-compass"' not in text:
        text = text.replace("</head>", '<style id="cr-compass">%s</style>\n</head>' % CSS, 1)
        changed = True
    if pointer and "</head>" in text and 'id="cr-compass-arrow"' not in text:
        text = text.replace("</head>", '<style id="cr-compass-arrow">%s</style>\n</head>' % ARROW_CSS, 1)
        changed = True
    if not changed:
        return data
    tag = "Compass rose concept %s (Ed t667u%s)" % (
        "A, Classic Rose" if variant == "a" else "B, Mariner's Card",
        "" if variant == "a" else ", refined t671u")
    if "Compass rose concept" not in text:
        text = re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>%s</b> · " % html.escape(tag), text, count=1)
    return text.encode("utf-8")
