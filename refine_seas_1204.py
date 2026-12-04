"""Ed t724u (Dec 4, 2026): Seas & Swell Concept B, twin graduated tubes. PRIVATE PREVIEW ONLY.
Selected with ?seas=tubes on the cookie-gated /preview/helm-phase1 home route; Concept A (?seas=a, the default)
is the existing helm_phase1 gauge and is not touched. Readings, periods, directions, times, source and the
stale/forecast state are parsed from the page's own Seas & Swell card by helm_phase1.rf_parse_seas; both tubes use
helm_phase1.rf_scale_top, the same 0-10 ft scale as Concept A. Public seas_lanes_html is unchanged."""
from __future__ import annotations

import html
import re
import helm_phase1 as H

E = lambda s: html.escape(str(s), False)  # noqa: E731

# ------------------------------------------------------------------ seas & swell concept B (twin tubes)

_TOP_Y, _BOT_Y = 24.0, 146.0
GAUGE_TOP_FT = 10   # both tubes: one fixed, comparable 0-10 ft gauge; higher readings are marked off scale, never capped


def _tube(v, top: int, cls: str, fc: bool, uid: str) -> str:
    Y = lambda x: _BOT_Y - (x / top) * (_BOT_Y - _TOP_Y)  # noqa: E731
    marks = []
    for f in range(0, top + 1):
        y = Y(f)
        major = f % H.RF_TICK_FT == 0
        marks.append('<line x1="%d" x2="44" y1="%.1f" y2="%.1f" class="sb-t%s"/>' % (34 if major else 38, y, y, "" if major else " sb-t-m"))
        if major:
            marks.append('<text x="29" y="%.1f" class="sb-tl" text-anchor="end">%d</text>' % (y + 4, f))
    body = ""
    if v is None:
        body = '<text x="61" y="%.0f" class="sb-nr" text-anchor="middle" transform="rotate(-90 61 %.0f)">Not reporting</text>' % (
            (_TOP_Y + _BOT_Y) / 2, (_TOP_Y + _BOT_Y) / 2)
    else:
        over = v > top
        y = _TOP_Y if over else min(Y(max(v, 0)), _BOT_Y - 1.5)
        body = '<path d="M46 %.1f q7.5 -3 15 0 t15 0 V%.1f H46Z" class="sb-f %s%s"/>' % (y, _BOT_Y, cls, " sb-fc" if fc else "")
        if over:   # off scale: the tube is full and a brass chevron above it says so; the numeral stays exact
            body += ('<path d="M61 %.1f l-9 9 h18Z" class="sb-over"/><text x="61" y="%.1f" class="sb-ovt" text-anchor="middle">OFF SCALE</text>'
                     % (_TOP_Y - 20, _TOP_Y - 24))
        else:
            body += '<path d="M79 %.1f l7 -5 v10Z" class="sb-ptr"/>' % y
    return ('<svg class="sb-svg" viewBox="0 -24 98 %.0f" role="presentation" aria-hidden="true">'
            '<text x="29" y="%.0f" class="sb-tl sb-u" text-anchor="end">ft</text>'
            '<rect x="45" y="%.0f" width="32" height="%.0f" rx="14" class="sb-glass"/>%s%s'
            '<rect x="45" y="%.0f" width="32" height="%.0f" rx="14" class="sb-bz"/></svg>'
            % (_BOT_Y + 32, _TOP_Y - 10, _TOP_Y - 6, _BOT_Y - _TOP_Y + 12, "".join(marks), body, _TOP_Y - 6, _BOT_Y - _TOP_Y + 12))


def _inst(label: str, sub: str, val, read: str, top: int, cls: str, fc: bool, extra_id: str = "") -> str:
    num, rest = H._rf_split_num(read, val)
    stale = bool(re.search(r"\bSTALE\b", read or ""))
    rest = re.sub(r"\s*\bSTALE\b\s*", " ", rest or "").strip(" ·")
    if num is None:
        big = '<p class="sb-n sb-nrp">Not reporting</p>'
        det = ('<p class="sb-d">%s</p>' % rest) if (read and not re.search(r"unavailable", read, re.I)) else ""
        val = None
    else:
        big = '<p class="sb-n">%s<small>ft</small></p>' % num
        det = '<p class="sb-d">%s</p>' % rest if rest else ""
    st = ' <i class="k stale">STALE</i>' if stale else ""
    over = val is not None and val > top
    return ('<div class="sb-inst %s%s%s"%s><p class="sb-k"><b>%s</b>%s%s</p>%s<div class="sb-col">%s</div>%s</div>'
            % (cls, " sb-stale" if stale else "", " sb-is-over" if over else "", extra_id, label, st, ('<span>%s</span>' % sub) if sub else "",
               big, _tube(val, top, cls, fc, cls), det))


def seas_b(p: dict) -> str:
    top = GAUGE_TOP_FT
    fc = p["tag"] == "t-fcst"
    note = H._rf_plain(p.get("note") or "")
    sub = "combined wave height" if note.lower() == "combined wave height" else note
    def says(n, v):
        return "%s %s feet" % (n, H._rf_fmt(v)) if v is not None else "%s not reporting" % n
    over = [n for n, v in (("Seas", p["seas_ft"]), ("Swell", p["swell_ft"])) if v is not None and v > top]
    aria = "%s. %s and %s: two separate readings, each on the same 0 to %d foot gauge%s. Do not add them." % (
        p["kind"], says("Seas", p["seas_ft"]), says("swell", p["swell_ft"]), top,
        (", %s above the gauge" % " and ".join(over).lower()) if over else "")
    foot = []
    for n, v in (("Seas", p["seas_ft"]), ("Swell", p["swell_ft"])):
        if v is not None and v > top:
            foot.append("%s %s ft is above the 0–%d ft gauge; the tube is marked off scale and the number is exact." % (n, H._rf_fmt(v), top))
    foot.append("Two separate readings on the same 0–%d ft scale. Do not add them." % top)
    if p.get("swell_note"):
        foot.append(H._rf_swell_fn(p["swell_note"]))
    ft = "".join('<p class="rf-fn">%s</p>' % E(f) for f in foot) + ('<p class="src">%s</p>' % p["src"] if p["src"] else "")
    return ('<article class="hp3-zone hp3-seas sb-seas" role="group" aria-label="Seas and swell">'
            '<div class="hp3-zone-h"><p class="kicker">Seas and swell</p><span class="hp3-tag %s">%s</span></div>'
            '<div class="sb-pair" role="img" aria-label="%s">%s%s</div>%s</article>'
            % (p["tag"], E(p["kind"]), E(aria),
               _inst("Seas", sub, p["seas_ft"], p["seas_read"], top, "sb-seas-i", fc),
               _inst("Swell", "", p["swell_ft"], p["swell_read"], top, "sb-swell-i", fc, ' id="swell-in-seas"'), ft))


SEAS_B_CSS = """
.sb-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(300px,100%),1fr));gap:16px}.sb-sheet{max-width:1180px;margin:0 auto;padding:16px;box-sizing:border-box;overflow-x:clip}
.sb-sheet-k{margin:0 0 6px;font:700 12px "Barlow Condensed",sans-serif;letter-spacing:.12em;color:var(--brass-ink)}
.sb-sheet-c .hp3-seas{border:1px solid var(--hair);border-radius:8px;padding:12px}
.mi-sheet-h{font:600 26px/1.2 "Fraunces",Georgia,serif;margin:8px 0 4px}.mi-sheet-d{margin:0 0 16px;color:var(--ink2);font:400 14px/1.4 "Source Sans 3",sans-serif}
.sb-pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:6px}
.sb-inst{border:1px solid var(--hair);border-top:3px solid var(--brass);border-radius:6px;padding:10px 10px 8px;min-width:0;background:color-mix(in srgb,var(--p1,#FFFDF8) 70%,transparent)}
.sb-inst{display:flex;flex-direction:column}
.sb-k{margin:0;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 6px;min-height:2.6em;align-content:flex-start}
.sb-k span{flex-basis:100%}
.rf-fn{margin:8px 0 0;font:400 12.5px/1.35 "Source Sans 3",sans-serif;color:var(--ink2);font-style:normal}
.hp3-seas .src{font:400 12.5px/1.35 "Source Sans 3",sans-serif;color:var(--ink2)}
.sb-u{font-size:10.5px}
.sb-k b{font:600 13px "Barlow Condensed",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--brass-ink)}
.sb-k span{font:400 12px "Source Sans 3",sans-serif;color:var(--ink2)}
.sb-n{margin:2px 0 4px;font:600 48px/1 "Barlow Condensed",sans-serif;font-variant-numeric:tabular-nums;color:var(--ink)}
.sb-swell-i .sb-n{color:var(--carolina)}
.sb-n small{font-size:18px;margin-left:3px;color:var(--ink2);letter-spacing:.04em}
.sb-nrp{font:italic 500 16px/1.2 "Source Sans 3",sans-serif;color:var(--ink2);margin:10px 0}
.sb-col{display:flex;justify-content:center}
.sb-svg{display:block;width:98px;height:auto;overflow:visible}
.sb-glass{fill:var(--bg2,#EEE8DA);stroke:none}
.sb-bz{fill:none;stroke:var(--brass);stroke-width:2.5}
.sb-t{stroke:var(--brass-ink);stroke-width:1.25}.sb-t-m{stroke-width:.8;opacity:.7}
.sb-tl{font:600 12px "Barlow Condensed",sans-serif;fill:var(--brass-ink)}
.sb-f.sb-seas-i{fill:var(--ink)}.sb-f.sb-swell-i{fill:var(--carolina)}
.sb-f.sb-fc{fill-opacity:0;stroke-width:1.5;stroke-dasharray:4 3}.sb-f.sb-fc.sb-seas-i{stroke:var(--ink)}.sb-f.sb-fc.sb-swell-i{stroke:var(--carolina)}
.sb-ptr{fill:var(--brass)}.sb-over{fill:var(--brass)}
.sb-ovt{font:700 9.5px "Barlow Condensed",sans-serif;letter-spacing:.1em;fill:var(--brass-ink)}
.sb-is-over .sb-bz{stroke-width:3.5}
.sb-nr{font:italic 11px "Source Sans 3",sans-serif;fill:var(--ink2)}
.sb-d{margin:6px 0 0;font:600 14px/1.3 "Source Sans 3",sans-serif;color:var(--ink);text-align:center}
.sb-stale .sb-f,.sb-stale .sb-n{opacity:.55}.sb-stale .sb-bz{stroke-dasharray:5 4}
html[data-theme="dark"] .sb-inst,html.dark .sb-inst{background:transparent}
html[data-theme="dark"] .sb-glass,html.dark .sb-glass{fill:#0A2232}
html[data-theme="dark"] .sb-t,html.dark .sb-t{stroke:var(--brass)}
@media (min-width:768px){.sb-n{font-size:56px}}
@container (max-width:280px){.sb-pair{gap:8px}.sb-n{font-size:40px}}
.sb-inst .sb-n.sb-nrp{font-size:20px;line-height:1.2;margin:10px 0 14px;overflow-wrap:anywhere}
"""

_ART = re.compile(r'<article class="hp3-zone hp3-seas"[\s\S]*?</article>')

SHEET_CASES = (  # (label, seas_ft, swell_ft, stale_swell) SAMPLE readings for design review only
    ("0 ft seas", 0.0, 0.3, False), ("Fractional 0.3 ft swell", 2.3, 0.3, False), ("Swell missing", 3.1, None, False),
    ("Swell stale", 2.6, 1.1, True), ("Extreme 14.2 ft seas", 14.2, 4.0, False),
)


def _sample_card(label, seas, swell, stale):
    art = H.seas_lanes_html(
        seas_ft=seas, seas_detail="Seas %s ft · 7 s dominant · from E" % H._rf_fmt(seas),
        swell_ft=swell, swell_detail=("SWELL %s ft · 11 s · from ESE Split from the wave spectrum · 4:56 AM ET"
                                      % H._rf_fmt(swell)) if swell is not None else "",
        src="SAMPLE reading for design review, not a real buoy", kind="Observed", note="Combined wave height")
    p = H.rf_parse_seas(art)
    if stale:
        p["swell_read"] = (p.get("swell_read") or "") + " STALE"
    card = seas_b(p)
    return ('<div class="sb-sheet-c"><p class="sb-sheet-k">SAMPLE · %s</p>%s</div>' % (E(label), card.replace(' id="swell-in-seas"', "")))


def seas_sheet(text: str) -> str:
    m = _ART.search(text)
    cards = ['<div class="sb-sheet-c"><p class="sb-sheet-k">Today (real reading)</p>%s</div>' % seas_b(H.rf_parse_seas(m.group(0)))] if m else []
    cards += [_sample_card(*c) for c in SHEET_CASES]
    body = ('<main id="helm" class="sb-sheet"><h1 class="mi-sheet-h">Seas &amp; Swell Concept B · edge cases</h1>'
            '<p class="mi-sheet-d">First card: today’s real reading. The others are labelled SAMPLE for design review only.</p>'
            '<div class="sb-grid">%s</div></main>' % "".join(cards))
    return re.sub(r"<main[\s\S]*?</main>", lambda _m: body, text, count=1)



def seas_apply(text: str) -> str:
    m = _ART.search(text)
    if not m:
        return text
    return text[:m.start()] + seas_b(H.rf_parse_seas(m.group(0))) + text[m.end():]




def _inject(text: str, css: str, tag: str, sid: str) -> str:
    text = text.replace("</head>", '<style id="%s">%s</style>\n</head>' % (sid, css), 1)
    return re.sub(r'(<p class="hp1-flag[^"]*">)', lambda m: m.group(1) + "<b>Ed t724u: %s</b> · " % E(tag), text, count=1)


def _one(q, k):
    return ((q.get(k) or [""])[0] or "").strip().lower()


def wants(q: dict) -> bool:
    """Ed t728u: Concept B (tubes) is the default on the cookie-gated refinement preview. Concept A stays one switch away:
    ?seas=a (the existing switch) or ?seas=gauge; ?seas=b|c|off|0|none keep their existing helm_phase1 meanings.
    ?seas=tubes still works. Public pages never reach this module."""
    v = _one(q, "seas")
    return v in ("", "tubes")


def apply(data: bytes, q: dict) -> bytes:
    try:
        sheet = _one(q, "seas_sheet") in ("1", "yes", "on")
        if not (wants(q) or sheet):
            return data
        text = data.decode("utf-8")
        t2 = seas_sheet(text) if sheet else seas_apply(text)
        if t2 == text:
            return data
        return _inject(t2, SEAS_B_CSS, "Seas Concept B (twin tubes)", "refine-seas-b").encode("utf-8")
    except Exception:
        return data
