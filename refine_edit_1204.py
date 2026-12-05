"""Ed t724u (Dec 4, 2026): homepage identity lanes, on top of helm_phase1.rf_refine_html. PRIVATE PREVIEW ONLY.
Applied on the cookie-gated /preview/helm-phase1 home route when the refine candidate is on; ?edit=0 shows
rf_refine_html alone. Public "/" never imports this."""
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
# Cookie-gated /preview/helm-phase1 only. server.py calls tide_heading_apply() on that route
# after the frozen refinements. Public "/" never calls it, so public bytes stay unchanged.
# The heading is taken only from the verified NOAA hi/lo type (H or L). No inference from
# height or time. Missing or unknown type -> NEXT TIDE. No next event -> leave "Tide".

TIDE_HEADING_CSS_ID = "refine-tide-heading"
TIDE_HEADING_CSS = (
    'html[data-helm-p3="home"] .hp3-tide .hp3-zone-h .kicker'
    "{letter-spacing:.08em;line-height:1.25}"
)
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
        if 'id="%s"' % TIDE_HEADING_CSS_ID not in new:
            new = new.replace(
                "</head>",
                '<style id="%s">%s</style>\n</head>' % (TIDE_HEADING_CSS_ID, TIDE_HEADING_CSS),
                1,
            )
        return new.encode("utf-8")
    except Exception:
        return data


def tide_heading_apply(data: bytes, rid: str, now_ms: float | None = None) -> bytes:
    """Look up the region's next predicted event and rewrite the heading if one is present."""
    try:
        if b'class="hp3-zone hp3-tide"' not in data:
            return data
        import signature_helm
        payload = signature_helm._salt(rid) if rid else None
        ev = tide_next_event((payload or {}).get("tides") or {}, now_ms)
        if ev is None:
            return data
        return tide_heading_rewrite(data, ev.get("type"))
    except Exception:
        return data
