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

A preview-only pointer selector (?pointer=arrowA|arrow1 or ?pointer=arrowB|arrow2, with ?compass=b)
swaps that diamond for Summer's V1 Classic or V2 Fletched maritime-red arrow, which points where
the wind is blowing (rotation (from_deg + 180) % 360). The numeric FROM reading is unchanged.
Without the pointer parameter the diamond, CSS, labels and markup are byte-identical to the
accepted 2 Dec design.
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
import threading
import time

import helm_phase1 as _h

VARIANTS = ("a", "b")
# Canonical names are Summer's V1/V2 (arrow1/arrow2). arrowA/arrowB are aliases from Ed t685u.
POINTERS = ("arrow1", "arrow2")
ARROW_TIP = 69.5            # tip; with the 1.5 round-joined outline the farthest paint is r70.25
ARROW_STROKE = 1.5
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
    """Preview-only pointer selector. Empty means the accepted diamond needle.

    Canonical values are arrow1 (V1 Classic) and arrow2 (V2 Fletched), from the
    approved homepage-concept prototype. arrowA / arrowB are accepted aliases.
    """
    v = (((q or {}).get("pointer") or [""])[0] or "").strip()
    key = v.replace("-", "").replace("_", "").lower()
    if key in ("arrow1", "arrowa"):
        return "arrow1"
    if key in ("arrow2", "arrowb"):
        return "arrow2"
    return ""


def instrument_opt(q: dict) -> str:
    """Ed t690u: ?instrument=v1 selects the approved standard instrument (Mariner's Card B with the
    V1 Classic arrow) on the cookie-gated preview surfaces. Anything else is ignored."""
    v = (((q or {}).get("instrument") or [""])[0] or "").strip().lower()
    return "v1" if v == "v1" else ""


def wants(q: dict) -> bool:
    """True when a preview query asks for any compass rewrite (compass, pointer or instrument)."""
    return bool(q) and ("compass" in q or "pointer" in q or "instrument" in q)


def resolve(q: dict) -> tuple[str, str]:
    """(variant, pointer) for a preview query. An arrow pointer implies B and is ignored by A.

    ?instrument=v1 means B + V1 Classic; ?instrument=v1&pointer=needle keeps the private diamond fallback."""
    variant, pointer = opt(q), pointer_opt(q)
    if instrument_opt(q):
        raw = (((q or {}).get("pointer") or [""])[0] or "").strip().lower()
        return "b", ("" if raw == "needle" else (pointer or "arrow1"))
    if pointer and not variant:
        variant = "b"
    if variant != "b":
        pointer = ""
    return variant, pointer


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


def needle_svg(from_deg: float, variant: str = "a") -> str:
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


def arrow_paths(pointer: str, compact: bool = False) -> dict:
    """Native path data (head toward -y). Summer V1 Classic / V2 Fletched, adopted unchanged.

    `out` is the whole silhouette; arrow2 adds a shaded right half and the two vane/shaft
    separators. Compact (52 px harbor inset) is a bolder, vane-less version.
    """
    t = _f(-ARROW_TIP)
    if compact:
        out = "M0 %s L10 -30 L4 -35 L4 52 L0 46 L-4 52 L-4 -35 L-10 -30 Z" % t
        shade = "M0 %s L10 -30 L4 -35 L4 52 L0 46 Z" % t
        return {"out": out, "shade": shade if pointer == "arrow2" else "", "vanes": ""}
    if pointer == "arrow2":
        out = ("M0 %s L7.5 -31.5 L2.5 -36 L2.5 30 L6.5 40 L6.5 57 L0 48.5 L-6.5 57 L-6.5 40 L-2.5 30 "
               "L-2.5 -36 L-7.5 -31.5 Z" % t)
        shade = "M0 %s L7.5 -31.5 L2.5 -36 L2.5 30 L6.5 40 L6.5 57 L0 48.5 Z" % t
        vanes = "M2.5 31 L2.5 51.8 M-2.5 31 L-2.5 51.8"
        return {"out": out, "shade": shade, "vanes": vanes}
    out = "M0 %s L7.5 -31.5 L2.75 -36 L2.75 56 L0 50.5 L-2.75 56 L-2.75 -36 L-7.5 -31.5 Z" % t
    return {"out": out, "shade": "", "vanes": ""}


def arrow_svg(from_deg: float, pointer: str, compact: bool = False) -> str:
    """Red arrow that points DOWNWIND: the group is rotated by arrow_deg = (from_deg + 180) % 360."""
    g = arrow_paths(pointer, compact)
    arrow = (from_deg + 180.0) % 360.0
    shade = '<path class="cr-ar-shade" d="%s"/>' % g["shade"] if g["shade"] else ""
    vanes = '<path class="cr-ar-vane" d="%s"/>' % g["vanes"] if g["vanes"] else ""
    return (
        '<g class="cr-needle cr-arrow cr-%s" data-from-deg="%s" data-arrow-deg="%s" data-pointer="%s" transform="rotate(%s)">'
        '<path class="cr-ar-fill" d="%s"/>%s%s<path class="cr-ar-out" d="%s"/></g>'
    ) % (pointer, _fmt(from_deg), _fmt(arrow), pointer, _fmt(arrow), g["out"], shade, vanes, g["out"])


def arrow_hub(compact: bool = False) -> str:
    return '<circle class="cr-hub cr-hub-ar" r="%s"/><circle class="cr-pin" r="%s"/>' % (
        ("4.5", "1.75") if compact else ("6", "2"))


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


_SW_ARROW = ('<svg class="cr-sw cr-sw-ar" viewBox="0 0 16 6" width="16" height="6" aria-hidden="true" focusable="false">'
             '<path d="M16 3 L10 0.5 L10.8 2.2 L0 2.2 L0 3.8 L10.8 3.8 L10 5.5 Z"/></svg>')
ARROW_KEY_TEXT = "Arrow shows where the wind is blowing"
ARROW_KEY_HTML = '<p class="cr-key cr-key-ar" aria-hidden="true">%s<span>%s</span></p>' % (_SW_ARROW, ARROW_KEY_TEXT)


def _aria(old: str, frm: float | None, pointer: str = "") -> str:
    if frm is None:
        return old
    to = (frm + 180.0) % 360.0
    head = re.match(r"(Wind compass, [^.]*\.)", old)
    kt = re.search(r"(\d+ knots[^.]*\.)", old)
    return " ".join(b for b in (
        head.group(1) if head else "Wind compass.",
        ("Wind from %s %s degrees, blowing toward %s. Arrow points where the wind is blowing." if pointer else
         "Wind from %s %s degrees, blowing toward %s. Red needle tip marks where wind comes from.") % (
            _h.wi_point(frm), int(round(frm)), _h.wi_point(to)),
        kt.group(1) if kt else "") if b)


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
        if pointer:
            extra += arrow_svg(frm, pointer, compact) + arrow_hub(compact)
        else:
            extra += needle_svg(frm, variant) + _HUB
    elif calm:
        extra += '<circle class="cr-mid-ring cr-calm-ring" r="26"/><text class="cr-mid" y="1">CALM</text>'
    elif vrb:
        extra += '<circle class="cr-mid-ring cr-vrb-ring" r="30"/><text class="cr-mid" y="1">VRB</text>'
    else:
        extra += '<text class="cr-mid cr-mid-off" y="1">\u2014</text>'
    label = _aria(aria_old, frm, pointer)
    title = '<title>%s</title>' % html.escape(label, False) if frm is not None else ""
    cls = "wi-dial cr-dial cr-%s cr-k-%s%s%s" % (variant, kind, " cr-compact" if compact else "",
                                                 " cr-p-%s" % pointer if pointer else "")
    return '<svg class="%s" viewBox="-100 -100 200 200" role="img" aria-label="%s" focusable="false">%s%s%s</svg>' % (
        cls, html.escape(label, True), title, inner, extra)


def rewrite(text: str, variant: str, pointer: str = "") -> str:
    if pointer not in POINTERS:
        pointer = ""

    def hero(m: re.Match) -> str:
        compact = m.group("size") == "compact"
        svg = _dial(m.group("svg"), m.group("kind"), variant, compact, pointer)
        has_dir = 'data-from-deg="' in m.group("svg")
        key = "" if (compact or not has_dir) else (ARROW_KEY_HTML if pointer else KEY_HTML)
        if pointer and key:
            # The arrow legend is one 13 px line (about 215 px), wider than the 160 px dial column
            # on a phone, so it moves out of the dial box to a full-width row above the source line.
            if '<p class="wi-src"' in text[m.end():m.end() + 900]:
                return m.group(1) + svg + "\x00KEY\x00"
        return m.group(1) + svg + key

    text = _HERO.sub(hero, text)
    if pointer:
        text = re.sub(r'\x00KEY\x00(.*?)(<p class="wi-src")', lambda m: m.group(1) + ARROW_KEY_HTML + m.group(2), text, flags=re.S)
        text = text.replace("\x00KEY\x00", "")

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

# Injected only when an arrow pointer is set. C.CSS stays byte-identical for the diamond fallback.
ARROW_CSS = """
.wi .cr-dial.cr-p-arrow1,.wi .cr-dial.cr-p-arrow2{--cr-ar-edge:#0B2A3D}
html[data-theme="dark"] .wi .cr-dial.cr-p-arrow1,html[data-theme="dark"] .wi .cr-dial.cr-p-arrow2,html.dark .wi .cr-dial.cr-p-arrow1,html.dark .wi .cr-dial.cr-p-arrow2{--cr-ar-edge:#F6F1E7}
html[data-theme="dark"] .wi .cr-dial.cr-p-arrow2,html.dark .wi .cr-dial.cr-p-arrow2{--cr-ar-lit:#F0645B;--cr-ar-shade:#D84F46}
.cr-ar-fill{fill:var(--cr-ar-lit,var(--wi-red))}
.cr-ar-shade{fill:var(--cr-ar-shade,var(--wi-red-shade))}
.cr-ar-out{fill:none;stroke:var(--cr-ar-edge);stroke-width:1.5;stroke-linejoin:round;stroke-linecap:round}
.cr-ar-vane{fill:none;stroke:var(--cr-ar-edge);stroke-width:.75;stroke-linecap:round}
.cr-compact .cr-ar-out{stroke-width:2.5}
.cr-hub-ar{fill:var(--brass);stroke:var(--cr-ar-edge);stroke-width:1}
.cr-k-forecast .cr-ar-fill,.cr-k-forecast .cr-ar-shade{fill-opacity:.25}
.cr-k-forecast .cr-ar-out{stroke:var(--wi-red);stroke-width:2;stroke-dasharray:14 6}
.cr-k-forecast .cr-ar-vane{opacity:.25}
.cr-key-ar{white-space:nowrap;margin:8px 0 2px}
.cr-key-ar > span:first-of-type{margin-right:0}
.cr-sw-ar{width:16px;height:6px;margin-right:7px}
.cr-sw-ar path{fill:var(--wi-red);stroke:var(--ink);stroke-width:.75;stroke-linejoin:round}
html[data-theme="dark"] .cr-sw-ar path,html.dark .cr-sw-ar path{stroke:#F6F1E7}
"""


_PICK_NAV = '?region="+encodeURIComponent(s.value)'
_FRESH_SWAP = 'fetch(location.pathname+"?region="+encodeURIComponent(rid),'


def _swap_params(variant: str, pointer: str) -> str:
    """Fixed query suffix for the freshwater swap re-fetch; both values are validated constants."""
    return "&compass=%s" % variant + ("&pointer=%s" % pointer if pointer else "")


def apply(data: bytes, variant: str, pointer: str = "", carry: bool = True) -> bytes:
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
    # Freshwater homes fill in after load: FRESH_JS re-fetches the page with only ?region= and swaps #helm,
    # which dropped the preview query and put the old instrument back. Carry the resolved (fixed, not
    # user-supplied) compass/pointer on that re-fetch so the swapped card is rewritten the same way.
    sfx = _swap_params(variant, pointer)
    if not carry:   # public pages ignore the query and decide from the flag on every request, so nothing to carry
        pass
    elif _FRESH_SWAP in text:
        text = text.replace(_FRESH_SWAP, _FRESH_SWAP.replace('(rid)', '(rid)+"%s"' % sfx, 1), 1)
        changed = True
    # The region picker (select change handlers and the no-script form) also navigated with ?region= only.
    if carry and _PICK_NAV in text and (_PICK_NAV + '+"&compass=') not in text:
        text = text.replace(_PICK_NAV, _PICK_NAV + '+"%s"' % sfx)
        changed = True
    if carry and '<form class="picker"' in text and 'name="compass"' not in text:
        hidden = '<input type="hidden" name="compass" value="%s">' % variant + (
            '<input type="hidden" name="pointer" value="%s">' % pointer if pointer else "")
        text = re.sub(r'(<form class="picker"[^>]*>)', lambda m: m.group(1) + hidden, text)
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
    if pointer:
        tag += " · red arrow pointer %s (Ed t685u)" % ("V1 Classic" if pointer == "arrow1" else "V2 Fletched")
    if "Compass rose concept" not in text:
        text = re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>%s</b> · " % html.escape(tag), text, count=1)
    return text.encode("utf-8")


# ============================================================================================
# Ed t690u: V1 Classic as the standard instrument on the two client-rendered surfaces
# (Regional Dashboard dial + its Harbor mini-compass, and the compact Wind Viewer compass).
# Injected ONLY into cookie-gated /preview/helm-phase1/dashboard and /preview/helm-phase1/wind
# copies of the production pages. Public /dashboard, /wind, dashboard.js and wind-viewer.js are
# not touched. Rotation stays in the page scripts (spring and reduced-motion rules unchanged);
# only the drawn pointer changes, oriented so its head always points where the wind is blowing.
# ============================================================================================

V1_PATH = arrow_paths("arrow1")["out"]
V1_COMPACT = arrow_paths("arrow1", compact=True)["out"]
V1_COLOURS = {  # same tokens as ARROW_CSS / the adopted V1 (both themes)
    "light": {"fill": "#A3202B", "edge": "#0B2A3D"},
    "dark": {"fill": "#E5524A", "edge": "#F6F1E7"},
    "hub": "#C4A36A", "pin": "#0B2A3D",
}
# Dashboard dial: viewBox 300, centre 150. The diamond-era head tip sat at r88 (R-52); keep it there.
DASH_SCALE = 88.0 / ARROW_TIP
# Wind Viewer compact rose: viewBox 64, centre 32, ring r28. The N/E/S/W letters (7px, baselines
# 12/58/35, x 8/56) have their inner ink edge at r20, so a tip at r24 painted over them whenever
# the wind was within about 15 degrees of a cardinal (Ed t694u). Tip at r18.8 paints to r19.2 and keeps
# at least 0.8 unit clear of the letters at every bearing (measured 0-359 in 1-degree steps).
WV_TIP = 18.8
WV_SCALE = WV_TIP / ARROW_TIP
# Dashboard harbor mini-compass: viewBox 60, centre 30, ring r26. Tip at r23.
MC_SCALE = 23.0 / ARROW_TIP

_V1_CLIENT_CSS = """
.v1-fill{fill:#A3202B}.v1-out{fill:none;stroke:#0B2A3D;stroke-linejoin:round;stroke-linecap:round}
.v1-hub{fill:#C4A36A;stroke:#0B2A3D}.v1-pin{fill:#0B2A3D}
html[data-theme="dark"] .v1-fill{fill:#E5524A}
html[data-theme="dark"] .v1-out,html[data-theme="dark"] .v1-hub{stroke:#F6F1E7}
.v1-fc .v1-fill{fill-opacity:.25}.v1-fc .v1-out{stroke:#A3202B;stroke-dasharray:14 6}
html[data-theme="dark"] .v1-fc .v1-out{stroke:#E5524A}
.v1-key{display:flex;align-items:center;gap:7px;margin:8px 0 2px;font:600 13px/1.3 "Source Sans 3",system-ui,sans-serif;color:var(--ink-2,#3E5868);white-space:nowrap}
.v1-key svg{width:16px;height:6px;flex:none}.v1-key path{fill:#A3202B;stroke:#0B2A3D;stroke-width:.75;stroke-linejoin:round}
html[data-theme="dark"] .v1-key path{fill:#E5524A;stroke:#F6F1E7}
html[data-theme="dark"] .v1-key{color:#DCE6EC}
.v1-dial .dial-center{z-index:1}
.v1-dial .wind-speed,.v1-dial .wind-unit,.v1-dial .wind-gust{text-shadow:0 0 3px #FFFFFF,0 0 6px #FFFFFF,0 0 10px #FFFFFF}
html[data-theme="dark"] .v1-dial .wind-speed,html[data-theme="dark"] .v1-dial .wind-unit,html[data-theme="dark"] .v1-dial .wind-gust{text-shadow:0 0 3px #143A52,0 0 6px #143A52,0 0 10px #143A52}
.v1-to{display:block;font-size:.82em;font-weight:600;opacity:.9}
.v1-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
"""

_V1_KEY_SVG = '<svg viewBox="0 0 16 6" aria-hidden="true"><path d="M15.5 3 L11 0.5 L11 2.2 L0.5 2.2 L0.5 3.8 L11 3.8 L11 5.5 Z"/></svg>'

# 16-point names, same sectors as conditions.compass.
_C16 = "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split()


def _client_js(kind: str) -> str:
    """kind = 'dash' or 'wind'. Plain ES5, no network, no timers beyond a MutationObserver."""
    return ("""(function(){
var P=%(p)s,PC=%(pc)s,C16=%(c16)s,KEY=%(key)s,TXT="Arrow shows where the wind is blowing";
function to16(d){return C16[Math.round(((d+180)%%360)/22.5)%%16];}
function arrow(path,scale,cx,flip,sw,hubR,pinR){
 return '<g class="v1-arrow" transform="translate('+cx+' '+cx+') scale('+scale.toFixed(4)+')'+(flip?' rotate(180)':'')+'">'+
 '<path class="v1-fill" d="'+path+'"/><path class="v1-out" stroke-width="'+sw+'" d="'+path+'"/>'+
 (hubR?'<circle class="v1-hub" r="'+hubR+'" stroke-width="1"/><circle class="v1-pin" r="'+pinR+'"/>':'')+'</g>';}
""" % {"p": _js(V1_PATH), "pc": _js(V1_COMPACT), "c16": _js(_C16), "key": _js(_V1_KEY_SVG)}) + (
    _DASH_JS if kind == "dash" else _WIND_JS) + "})();"


def _js(v) -> str:
    import json as _json
    return _json.dumps(v).replace("</", "<\\/")


# Dashboard: dashboard.js draws a copper head at north and rotates #wind-needle by FROM (the old
# "pointer sits on the side the wind is blowing from" convention). V1 is drawn head-up and given a
# fixed inner rotate(180), so outer rotate(from) + 180 = blowing TOWARD. Hub r6 in arrow units.
_DASH_JS = r"""
function dash(){
 var n=document.getElementById("wind-needle");
 if(n&&!n.getAttribute("data-v1")){n.setAttribute("data-v1","arrow1");n.innerHTML=arrow(P,%(ds)s,150,true,1.5,6,2);}
 if(n){var dw=n.closest(".dial-wrap");if(dw&&!dw.classList.contains("v1-dial"))dw.classList.add("v1-dial");}
 var w=document.getElementById("i-wind");if(!w)return;
 var dial=w.querySelector(".dial");
 if(dial){var a=dial.getAttribute("aria-label")||"",m=a.match(/^Wind from ([A-Z]+), (\d+) degrees, (.*)$/);
  if(m){dial.setAttribute("aria-label","Wind from "+m[1]+" "+m[2]+" degrees, blowing toward "+to16(+m[2])+". Arrow points where the wind is blowing. "+m[3].charAt(0).toUpperCase()+m[3].slice(1)+".");}}
 var f=document.getElementById("wind-from");
 if(f&&!f.querySelector(".v1-to")){var d=f.querySelector(".from-d");var deg=d?parseFloat(d.textContent):NaN;
  if(!isNaN(deg)){var s=document.createElement("span");s.className="v1-to";s.textContent="Blowing toward "+to16(deg);f.appendChild(s);}}
 var src=document.getElementById("wind-src");
 if(src&&src.innerHTML.indexOf("The pointer sits on the side the wind is blowing from. ")>=0)
  src.innerHTML=src.innerHTML.replace("The pointer sits on the side the wind is blowing from. ","");
 var body=w.querySelector(".wind-body");
 if(body&&!w.querySelector(".v1-key")){var k=document.createElement("p");k.className="v1-key";k.setAttribute("aria-hidden","true");k.innerHTML=KEY+"<span>"+TXT+"</span>";body.parentNode.insertBefore(k,body.nextSibling);}
 var hs=w.querySelectorAll(".mini-compass > g");
 for(var i=0;i<hs.length;i++){if(!hs[i].getAttribute("data-v1")){hs[i].setAttribute("data-v1","arrow1");hs[i].innerHTML=arrow(PC,%(ms)s,30,false,2.5,4.5,1.75);}}
}
dash();
new MutationObserver(function(){dash();}).observe(document.body,{childList:true,subtree:true,characterData:true});
""".replace("%(ds)s", "%.4f" % DASH_SCALE).replace("%(ms)s", "%.4f" % MC_SCALE)

# Wind Viewer: wind-viewer.js already rotates #w-cmp-needle by (from + 180) % 360 around (32,32),
# so V1 compact is drawn head-up with no extra flip. Model wind is FORECAST: dashed outline, 25% fill.
_WIND_JS = r"""
function wv(){
 var n=document.getElementById("w-cmp-needle");
 if(n&&!n.getAttribute("data-v1")){n.setAttribute("data-v1","arrow1");n.innerHTML=arrow(PC,%(ws)s,32,false,2.5,4.5,1.75);}
 var k=document.getElementById("w-cmp-k");
 if(n&&k){var fc=/FORECAST/i.test(k.textContent||"");if(n.classList.contains("v1-fc")!==fc)n.classList.toggle("v1-fc",fc);}
 var c=document.getElementById("w-cmp");
 if(c&&!c.querySelector(".v1-sr")){c.setAttribute("title",TXT);var s=document.createElement("span");s.className="v1-sr";s.textContent=TXT+". Direction readings are where the wind comes from.";c.appendChild(s);}
}
wv();
new MutationObserver(function(){wv();}).observe(document.body,{childList:true,subtree:true,characterData:true});
""".replace("%(ws)s", "%.4f" % WV_SCALE)


def client_v1(data: bytes, kind: str) -> bytes:
    """Inject the V1 style + overlay script before </body>. kind is 'dash' or 'wind'. Idempotent."""
    if kind not in ("dash", "wind") or b"</body>" not in data or b'id="cr-v1-' in data:
        return data
    block = ('<style id="cr-v1-css">%s</style><script id="cr-v1-js">%s</script>' % (
        _V1_CLIENT_CSS, _client_js(kind))).encode("utf-8")
    i = data.rfind(b"</body>")
    return data[:i] + block + data[i:]



# ============================================================================================
# CBS-107 / Ed t704u-t705u: public V1 release candidate, behind ONE environment setting.
#
#   PUBLIC_V1_INSTRUMENT   on = 1, true, on or yes (any letter case, surrounding spaces ignored).
#                          Absent, empty, 0, false, off, or any other value = OFF = today's instrument.
#
# Read from the environment on every request (launch_flags.flag_on), never cached at import, so the
# value in force is always the one the running process was started with, and a unit test can flip it.
# OFF is byte-identical to the previous release. ON renders exactly what ?instrument=v1 renders in the
# private preview (Mariner's Card B + the V1 Classic arrow), on the public surfaces below. Nothing else
# is touched: no ads, no alert or ad-pause logic, no data, no routes. Cape Fear is not a public region,
# so no public path can reach it with the flag on or off.
# ============================================================================================

V1_PUBLIC_FLAG = "PUBLIC_V1_INSTRUMENT"


def v1_public_on() -> bool:
    try:
        import launch_flags
        return launch_flags.flag_on(V1_PUBLIC_FLAG)
    except Exception:
        return False


# V1 failure handling (Ed t707u). Every public entry point wraps ONLY its V1 transform: on any exception the
# established (flag-off) bytes are served untouched, and one concise line goes to stderr, e.g.
#   V1_FALLBACK surface=home err=RuntimeError
# Fixed prefix, surface, exception CLASS NAME only (never the message, request, URL, headers or traceback), so
# nothing sensitive can reach the logs. At most one line per surface per FALLBACK_LOG_WINDOW_S seconds; the
# failures held back are counted and reported on the next line as " suppressed=N". Standard library only.
FALLBACK_LOG_WINDOW_S = 300.0
_FB_LOCK = threading.Lock()
_FB_STATE: dict = {}          # surface -> [monotonic time of the last line written, failures suppressed since]


def _fb_clock() -> float:
    return time.monotonic()


def log_fallback(surface: str, exc: BaseException) -> bool:
    """Record a V1 failure. Returns True when a line was written, False when it was rate-limited. Never raises."""
    try:
        now = _fb_clock()
        with _FB_LOCK:
            st = _FB_STATE.get(surface)
            if st is not None and now - st[0] < FALLBACK_LOG_WINDOW_S:
                st[1] += 1
                return False
            held = st[1] if st else 0
            _FB_STATE[surface] = [now, 0]
        name = re.sub(r"[^A-Za-z0-9_]", "", type(exc).__name__)[:60] or "Error"
        line = "V1_FALLBACK surface=%s err=%s%s\n" % (surface, name, (" suppressed=%d" % held) if held else "")
        sys.stderr.write(line)
        return True
    except Exception:
        return False


def public_home(data: bytes) -> bytes:
    """Public Helm home (saltwater and freshwater). Public URLs are not given preview query params.
    Only the V1 transform is guarded; the page was already rendered by the established path."""
    surface = "freshwater" if b'data-water="fresh"' in data[:4000] else "home"
    try:
        out = apply(data, "b", "arrow1", carry=False)
        if not isinstance(out, (bytes, bytearray)) or not out:
            raise TypeError("empty V1 result")
        return bytes(out)
    except Exception as exc:
        log_fallback(surface, exc)
        return data


def public_view(data: bytes, kind: str) -> bytes:
    """Public /dashboard ("dash") and /wind ("wind"): the same client-side V1 overlay the preview uses."""
    try:
        out = client_v1(data, kind)
        if not isinstance(out, (bytes, bytearray)) or not out:
            raise TypeError("empty V1 result")
        return bytes(out)
    except Exception as exc:
        log_fallback("dashboard" if kind == "dash" else "wind", exc)
        return data


_WI_SEL = re.compile(r"\.wi(?![A-Za-z0-9_])|\.wi-")
_BYL_WI_CSS: list = []


def _css_blocks(s: str) -> list:
    out, i = [], 0
    while i < len(s):
        j = s.find("{", i)
        if j < 0:
            break
        depth, k = 1, j + 1
        while depth and k < len(s):
            depth += (s[k] == "{") - (s[k] == "}")
            k += 1
        out.append((s[i:j].strip(), s[j + 1:k - 1], s[i:k]))
        i = k
    return out


def byl_wi_css() -> str:
    """The Concept B wind-instrument rules, taken verbatim from the approved Helm chrome stylesheet (the
    public BYL page does not load that file). Only rules whose selector names the .wi instrument."""
    if not _BYL_WI_CSS:
        keep = []
        try:
            for head, body, raw in _css_blocks(_h.css_bytes().decode("utf-8")):
                if head.startswith(("@media", "@container", "@supports")):
                    inner = [r for hh, _bb, r in _css_blocks(body) if _WI_SEL.search(hh)]
                    if inner:
                        keep.append(head + "{" + "".join(inner) + "}")
                elif head.startswith("@"):
                    if "keyframes" in head and "wi" in head:
                        keep.append(raw)
                elif _WI_SEL.search(head):
                    keep.append(raw)
        except Exception as exc:
            log_fallback("byl", exc)
            keep = []
        css = "".join(keep)
        if not css:
            return ""   # never cache a failed or empty extraction; the caller serves the established page
        _BYL_WI_CSS.append(css)
    return _BYL_WI_CSS[0]


def public_byl(path: str, ctype: str, data: bytes) -> bytes:
    """Public Before You Launch ramp pages. HTML shell: the V1 and instrument styles in the head. JSON: only the
    wind_obs fragment is replaced, with the shared Concept B card plus V1 (same builder as the preview). The
    server-side public cache keeps the untouched response, so turning the flag off needs no cache flush."""
    try:
        if str(ctype).startswith("text/html"):
            if path.rstrip("/").count("/") < 2:   # the index has no wind card
                return data
            out = apply(data, "b", "arrow1", carry=False)
            css = byl_wi_css()
            if not css:
                raise RuntimeError("V1 stylesheet unavailable")   # V1 markup without its CSS is never served
            if b'id="cr-byl-wi"' not in out and b"</head>" in out:
                out = out.replace(b"</head>", b'<style id="cr-byl-wi">' + css.encode("utf-8") + b"</style>\n</head>", 1)
            return out
        if str(ctype).startswith("application/json") and path.endswith(".json"):
            d = json.loads(data)
            cards, fr = d.get("cards") or {}, d.get("fragments")
            if not (isinstance(fr, dict) and isinstance(fr.get("wind_obs"), str) and isinstance(cards.get("wind_obs"), dict)):
                return data
            hourly = ((cards.get("forecast") or {}).get("hourly")) or None
            new = rewrite(_h.wi_byl_wind_fragment(cards["wind_obs"], hourly), "b", "arrow1")
            if new == fr["wind_obs"]:
                return data
            fr["wind_obs"] = new
            return json.dumps(d, default=str).encode("utf-8")
    except Exception as exc:
        log_fallback("byl", exc)
        return data
    return data
