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
