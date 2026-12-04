"""Ed t724u (Dec 4, 2026): Moon Phase instrument. PRIVATE PREVIEW ONLY.
server.py calls apply() on the cookie-gated /preview/helm-phase1 home route only; public "/" never imports this.
  default              the new instrument (today's reading)
  ?moon=off            the earlier Moon Phase line
  ?moon_sample=<slug>  SAMPLE for review (new, waxing-crescent, first-quarter, waxing-gibbous, full,
                       waning-gibbous, last-quarter, waning-crescent); labelled SAMPLE, never today's data
  ?moon_sheet=1        review sheet: today's instrument plus the 8 SAMPLE phases
Name, percentage, fraction and waxing come from brief_astro.moon_at_local_noon, the same call signature_helm.moon
makes; if it disagrees with the page's own line the page is left unchanged. No data logic changes."""
from __future__ import annotations

import html
import random
import re
from datetime import datetime

import brief_astro
import helm_phase1 as H

E = lambda s: html.escape(str(s), False)  # noqa: E731

# ------------------------------------------------------------------ moon

SAMPLES = (  # (slug, fraction, waxing) for the 8 primary phases. Review samples only.
    ("new", 0.0, True), ("waxing-crescent", 0.25, True), ("first-quarter", 0.5, True),
    ("waxing-gibbous", 0.75, True), ("full", 1.0, True), ("waning-gibbous", 0.75, False),
    ("last-quarter", 0.5, False), ("waning-crescent", 0.25, False),
)
_C, _R = 100.0, 78.0


def lit_path(frac: float, waxing: bool) -> str:
    """Illuminated region as seen from the Northern Hemisphere: limb on the right when waxing, on the left
    when waning; the terminator is a half-ellipse with semi-axis r*|1-2k|."""
    k = min(max(float(frac), 0.0), 1.0)
    rx = _R * abs(1 - 2 * k)
    top, bot = "%.0f %.0f" % (_C, _C - _R), "%.0f %.0f" % (_C, _C + _R)
    if waxing:
        limb, back = 1, (0 if k < 0.5 else 1)
    else:
        limb, back = 0, (1 if k < 0.5 else 0)
    return "M%s A%.0f %.0f 0 0 %d %s A%.2f %.0f 0 0 %d %sZ" % (top, _R, _R, limb, bot, rx, _R, back, top)


# Near-side maria, approximately placed (north up). Shapes are an artistic map, not data.
_MARIA = ((72, 62, 24, 18, -12), (50, 98, 19, 34, -8), (112, 66, 13, 12, 0), (129, 88, 17, 13, 15),
          (158, 72, 9, 7.5, 0), (148, 110, 9, 14, 10), (130, 117, 7, 7, 0), (86, 126, 15, 10, 0),
          (62, 124, 8, 8, 0), (100, 40, 34, 5.5, 4), (98, 83, 7, 5, 0), (40, 80, 6, 10, 0))
_BRIGHT = ((92, 152, 4.2), (76, 93, 4.6), (55, 92, 2.6), (40, 77, 2.3))       # Tycho, Copernicus, Kepler, Aristarchus
_DARK = ((88, 44, 3.2), (30, 110, 4.2))                                       # Plato, Grimaldi


def _craters() -> str:
    rnd, out = random.Random(1204), []
    while len(out) < 34:
        x, y, r = rnd.uniform(28, 172), rnd.uniform(28, 172), rnd.uniform(1.2, 3.6)
        if (x - _C) ** 2 + (y - _C) ** 2 > (_R - 6) ** 2:
            continue
        out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" class="mi-cr"/><path d="M%.1f %.1f a%.1f %.1f 0 0 1 %.1f %.1f" class="mi-rim"/>'
                   % (x, y, r, x - r, y, r, r, 2 * r, 0))
    return "".join(out)


_CRATERS = _craters()
_RAYS = "".join('<line x1="92" y1="152" x2="%.1f" y2="%.1f"/>' % (92 + 40 * c, 152 + 40 * s)
                for c, s in ((-.9, -.4), (-.3, -.95), (.5, -.85), (.95, -.3), (.7, .5), (-.6, .6), (.1, -1)))


def moon_svg(frac: float, waxing: bool, uid: str, label: str) -> str:
    u = re.sub(r"[^a-z0-9]", "", uid.lower()) or "m"
    maria = "".join('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" transform="rotate(%s %s %s)"/>' % (x, y, a, b, t, x, y)
                    for x, y, a, b, t in _MARIA)
    bright = "".join('<circle cx="%s" cy="%s" r="%s" class="mi-br"/>' % c for c in _BRIGHT)
    dark = "".join('<circle cx="%s" cy="%s" r="%s" class="mi-dk"/>' % c for c in _DARK)
    ticks = "".join('<line x1="100" y1="5" x2="100" y2="%d" transform="rotate(%d 100 100)" class="mi-tk%s"/>'
                    % (14 if d % 90 == 0 else 11, d, "" if d % 90 else " mi-tk-s") for d in range(0, 360, 45))
    return (
        '<svg class="mi-svg" viewBox="0 0 200 200" role="img" aria-label="%(label)s">'
        '<defs><radialGradient id="mg-%(u)s" cx="42%%" cy="38%%" r="70%%"><stop offset="0" stop-color="#F4F1E8"/>'
        '<stop offset=".62" stop-color="#D8D3C6"/><stop offset="1" stop-color="#9F998B"/></radialGradient>'
        '<filter id="gr-%(u)s" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="3" seed="7"/>'
        '<feColorMatrix values="0 0 0 0 .22 0 0 0 0 .21 0 0 0 0 .19 0 0 0 .5 0"/><feComposite in2="SourceGraphic" operator="in"/></filter>'
        '<filter id="bl-%(u)s"><feGaussianBlur stdDeviation="2.2"/></filter>'
        '<filter id="tm-%(u)s"><feGaussianBlur stdDeviation="1.6"/></filter>'
        '<clipPath id="cl-%(u)s"><circle cx="100" cy="100" r="78"/></clipPath>'
        '<mask id="sh-%(u)s"><circle cx="100" cy="100" r="79" fill="#fff"/><path d="%(lit)s" fill="#000" filter="url(#tm-%(u)s)"/></mask></defs>'
        '<circle cx="100" cy="100" r="96" class="mi-bz"/><circle cx="100" cy="100" r="88" class="mi-sky"/>%(ticks)s'
        '<circle cx="100" cy="100" r="88" class="mi-ring"/>'
        '<g clip-path="url(#cl-%(u)s)"><circle cx="100" cy="100" r="78" fill="url(#mg-%(u)s)"/>'
        '<g class="mi-ma" filter="url(#bl-%(u)s)">%(maria)s</g><g class="mi-ray">%(rays)s</g>%(cr)s%(bright)s%(dark)s'
        '<circle cx="100" cy="100" r="78" fill="#fff" filter="url(#gr-%(u)s)"/>'
        '<rect x="0" y="0" width="200" height="200" class="mi-shade" mask="url(#sh-%(u)s)"/></g>'
        '<circle cx="100" cy="100" r="78" class="mi-limb"/></svg>'
    ) % {"u": u, "lit": lit_path(frac, waxing), "ticks": ticks, "maria": maria, "rays": _RAYS, "cr": _CRATERS,
         "bright": bright, "dark": dark, "label": E(label)}


_LED = re.compile(r'<div class="led" id="moon">[\s\S]*?</span></div>')
_B = re.compile(r'<b>(?:<svg[\s\S]*?</svg>)?\s*([^<·]+?)\s*·\s*(\d{1,3})%</b>')
_LS = re.compile(r'<span class="ls">([\s\S]*?)</span>')


def instrument(name: str, pct: int, frac: float, waxing: bool, ls_html: str, uid: str, sample: bool = False) -> str:
    side = "lit on the right" if waxing else "lit on the left"
    trend = ("" if name in ("New Moon", "Full Moon") else ("Waxing · " if waxing else "Waning · ")) + side
    if name in ("New Moon",):
        trend = "Dark side faces Earth"
    if name in ("Full Moon",):
        trend = "Fully lit"
    tag = '<i class="k mi-sample">SAMPLE · not today’s moon</i>' if sample else ""
    label = "%s%s, %d%% illuminated, %s." % ("Sample: " if sample else "", name, pct, trend.lower())
    return ('<div class="led mi%s" id="moon"><div class="mi-txt"><span class="lk">MOON PHASE%s</span>'
            '<b class="mi-name">%s</b><span class="mi-pct"><span class="mi-num">%d<small>%%</small></span>'
            '<span class="mi-pl">illuminated</span></span><span class="mi-dir">%s</span>'
            '<span class="ls">%s</span></div><div class="mi-art">%s</div></div>'
            % (" mi-is-sample" if sample else "", tag, E(name), pct, E(trend), ls_html,
               moon_svg(frac, waxing, uid, label)))


def _today(now=None):
    n = brief_astro.moon_at_local_noon(brief_astro.local_date_et(now or datetime.now(brief_astro.ET)))
    return n


def sample(slug: str):
    for s, f, w in SAMPLES:
        if s == slug:
            return {"name": brief_astro.phase_name(f, w), "illuminationPct": int(round(f * 100)), "fraction": f, "waxing": w}
    return None


def moon_apply(text: str, q: dict, now=None) -> str:
    m = _LED.search(text)
    if not m:
        return text
    old = m.group(0)
    bm, lm = _B.search(old), _LS.search(old)
    if not (bm and lm):
        return text   # unavailable state: the established line stays
    n = _today(now)
    if not n or n["name"] != bm.group(1).strip() or n["illuminationPct"] != int(bm.group(2)):
        return text   # never show a moon that disagrees with the page's own reading
    slug = ((q.get("moon_sample") or [""])[0] or "").strip().lower()[:20]
    s = sample(slug)
    if s:
        new = instrument(s["name"], s["illuminationPct"], s["fraction"], s["waxing"],
                         "SAMPLE for design review. Today’s reading is %s, %d%%. " % (E(n["name"]), n["illuminationPct"]) + lm.group(1),
                         "s" + slug, sample=True)
    else:
        new = instrument(n["name"], n["illuminationPct"], n["fraction"], n["waxing"], lm.group(1), "today")
    return text[:m.start()] + new + text[m.end():]


def moon_sheet(text: str, now=None) -> str:
    """Review sheet inside the real page chrome: today's instrument, then the 8 SAMPLE phases."""
    m = _LED.search(text)
    n = _today(now)
    if not m or not n:
        return text
    lm = _LS.search(m.group(0))
    cards = [instrument(n["name"], n["illuminationPct"], n["fraction"], n["waxing"], lm.group(1) if lm else "", "today")]
    for slug, f, w in SAMPLES:
        s = sample(slug)
        cards.append(instrument(s["name"], s["illuminationPct"], f, w, "SAMPLE for design review only.", "s" + slug, sample=True))
    body = ('<main id="helm" class="mi-sheet"><h1 class="mi-sheet-h">Moon Phase instrument · review sheet</h1>'
            '<p class="mi-sheet-d">First card: today’s reading (local noon ET). The other eight are labelled SAMPLE '
            'and draw the primary phases for review only.</p><div class="mi-grid">%s</div></main>'
            % "".join('<div class="hp3-panel mi-card"><div class="ledger">%s</div></div>' % c for c in cards))
    return re.sub(r"<main[\s\S]*?</main>", lambda _m: body, text, count=1)


MOON_CSS = """
.ledger>.led.mi{grid-column:1/-1}
.led.mi{display:grid;grid-template-columns:minmax(0,1fr) clamp(128px,38vw,184px);gap:14px;align-items:center;padding:6px 14px 6px 0}   /* Ed t728u: 14px right clearance so the brass bezel never sits on the card edge */
.mi-txt{min-width:0;display:flex;flex-direction:column;align-items:flex-start;gap:4px;text-align:left}
.mi .lk{font:600 12px "Barlow Condensed",sans-serif!important;letter-spacing:.14em!important;color:var(--brass-ink)!important}
.mi .mi-name{display:block;text-align:left;justify-content:flex-start;font:600 26px/1.1 "Fraunces","Source Serif 4",Georgia,serif!important;color:var(--ink);letter-spacing:0}
.mi-pct{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 8px}
.mi-num{font:600 46px/1 "Barlow Condensed",sans-serif;font-variant-numeric:tabular-nums;color:var(--ink)}
.mi-num small{font-size:22px;margin-left:1px;color:var(--ink2)}
.mi-pl{font:600 12px "Barlow Condensed",sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--ink2)}
.mi-dir{font:600 14px/1.3 "Source Sans 3",sans-serif;color:var(--ink)}
.mi .ls{margin-top:4px;font-size:12.5px!important;line-height:1.4!important;color:var(--ink2)}
.mi-art{display:flex;justify-content:center}
.mi-svg{display:block;width:100%;height:auto;max-width:184px}
.mi-bz{fill:none;stroke:var(--brass);stroke-width:5}
.mi-sky{fill:#0B2A3D}.mi-ring{fill:none;stroke:var(--brass);stroke-width:1;opacity:.7}
.mi-tk{stroke:var(--brass);stroke-width:2.2;stroke-linecap:round}.mi-tk-s{stroke-width:1.4;opacity:.8}
.mi-ma{fill:#7F7A6E;opacity:.62}.mi-ray{stroke:#F6F3EA;stroke-width:1.1;opacity:.22}
.mi-cr{fill:#A8A294;opacity:.55}.mi-rim{fill:none;stroke:#FBF8F0;stroke-width:.6;opacity:.55}
.mi-br{fill:#FBF9F2;opacity:.9}.mi-dk{fill:#6E695E;opacity:.8}
.mi-shade{fill:#0A1C28;opacity:.86}
.mi-limb{fill:none;stroke:#F6F1E7;stroke-width:.9;opacity:.35}
html[data-theme="dark"] .mi-sky,html.dark .mi-sky{fill:#06141E}
html[data-theme="dark"] .mi-shade,html.dark .mi-shade{fill:#141E26;opacity:.8}
html[data-theme="dark"] .mi-limb,html.dark .mi-limb{stroke:#C9C2B2;stroke-width:1.1;opacity:.55}
.mi-sample{display:inline-block;white-space:nowrap;margin-left:8px;padding:1px 6px;border:1px solid var(--brass);border-radius:3px;font:600 10.5px "Barlow Condensed",sans-serif;letter-spacing:.1em;color:var(--brass-ink);font-style:normal}
@media (min-width:768px){.ledger>.led.mi{grid-column:span 2;max-width:520px}.led.mi{grid-template-columns:minmax(0,1fr) 168px;gap:20px}.mi .mi-name{font-size:28px!important}.mi-num{font-size:52px}}
.mi-card .ledger>.led.mi{max-width:none}
.mi-sheet{max-width:1180px;margin:0 auto;padding:16px}
.mi-sheet-h{font:600 26px/1.2 "Fraunces",Georgia,serif;margin:8px 0 4px}.mi-sheet-d{margin:0 0 16px;color:var(--ink2);font:400 14px/1.4 "Source Sans 3",sans-serif}
.mi-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:14px}
.mi-card{padding:12px 14px;border:1px solid var(--hair);border-radius:8px;background:var(--p1,transparent)}
.mi-card .ledger{display:block}
"""



def _inject(text: str, css: str, tag: str, sid: str) -> str:
    text = text.replace("</head>", '<style id="%s">%s</style>\n</head>' % (sid, css), 1)
    return re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>Ed t724u: %s</b> · " % E(tag), text, count=1)


def _one(q, k):
    return ((q.get(k) or [""])[0] or "").strip().lower()


def apply(data: bytes, q: dict, now=None) -> bytes:
    """Never raises: on any failure the page is returned unchanged."""
    try:
        text = data.decode("utf-8")
        if _one(q, "moon_sheet") in ("1", "yes", "on"):
            t2, tag = moon_sheet(text, now), "Moon review sheet (8 SAMPLE phases)"
        elif _one(q, "moon") in ("off", "0", "no"):
            return data
        else:
            t2, tag = moon_apply(text, q, now), "Moon instrument" + (" · SAMPLE phase" if _one(q, "moon_sample") else "")
        if t2 == text:
            return data
        return _inject(t2, MOON_CSS, tag, "refine-moon").encode("utf-8")
    except Exception:
        return data
