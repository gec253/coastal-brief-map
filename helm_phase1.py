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
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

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


def _flag() -> bytes:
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
    data = data[:i] + _flag() + mh + data[j:]
    data = _inject_head(data)
    data = _mark_html(data)
    data = _rewrite_home_links(data)
    data = _ensure_skip(data, b"#helm")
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
    return status, ctype, data
