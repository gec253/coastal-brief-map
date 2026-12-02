"""Private Morning Brief consistency preview (Ed t667u, Dec 2).

Cookie-gated /preview/brief-consistency only. Public /brief, brief.py, brief.css, stored
archives and theme_toggle.py are never touched. Presentation only: a site footer with a
quiet Send feedback link, shared navy/Carolina/ivory/brass tokens, theme-control styling
(the segmented Light / Dark / Auto control stays), and a print contrast fix for the
selected region pill. The newspaper nameplate, kickers and glance numerals are unchanged.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

ROUTE = "/preview/brief-consistency"
CSS_HREF = "/preview/brief-consistency/chrome.css"
CSS_FILE = Path(__file__).resolve().parent / "preview" / "brief-consistency" / "chrome.css"
MARKER = b"data-brief-consistency"
FLAG = "Private preview · Morning Brief consistency · Ed t667u"

_HTML_TAG = re.compile(r"<html\b([^>]*)>", re.I)
_ROBOTS = re.compile(r'<meta\s+name="robots"\s+content="[^"]*"\s*/?>', re.I)


def css_bytes() -> bytes:
    return CSS_FILE.read_bytes()


def _footer() -> str:
    import sprint_home
    import feedback
    dialog = (
        feedback.DIALOG
        + '<style id="fb-css">' + feedback.CSS.replace("</", "<\\/") + "</style>\n"
        + "<script>" + feedback.JS + "</script>"
    )
    return (
        '<footer class="bc-foot ft foot" data-brief-consistency-footer>'
        '<div class="ft-in">'
        '<p class="brand"><b>THE COASTAL BRIEF —</b><br>'
        '<em>Know the Water. Live the Coast.</em></p>'
        '<p class="ft-fb"><button type="button" class="fb-open fb-quiet" data-feedback-open '
        'aria-haspopup="dialog" aria-controls="fb-dlg">Send feedback</button></p>'
        + sprint_home.PUBLIC_FOOTER
        + "</div></footer>\n"
        + dialog
    )


def _banner() -> str:
    return (
        '<p class="bc-flag">%s · <a href="/brief">Public brief</a> is unchanged.</p>'
        % html.escape(FLAG)
    )


def apply(data: bytes, rid: str = "") -> bytes:
    """Add consistency chrome to a copy of the public brief HTML. Idempotent."""
    if not data or MARKER in data:
        return data
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    if not _HTML_TAG.search(text) or "</body>" not in text or "</head>" not in text:
        return data

    def html_attr(m):
        attrs = m.group(1)
        if "data-brief-consistency" in attrs:
            return m.group(0)
        return "<html%s data-brief-consistency>" % attrs

    text = _HTML_TAG.sub(html_attr, text, count=1)
    if 'href="%s"' % CSS_HREF not in text:
        text = text.replace("</head>", '  <link rel="stylesheet" href="%s">\n</head>' % CSS_HREF, 1)
    if _ROBOTS.search(text):
        text = _ROBOTS.sub('<meta name="robots" content="noindex, nofollow">', text, count=1)
    else:
        text = text.replace("</head>", '  <meta name="robots" content="noindex, nofollow">\n</head>', 1)
    if 'class="bc-flag"' not in text:
        # After the opening body tag (keep skip links first if present).
        m = re.search(r"<body\b[^>]*>", text, re.I)
        if m:
            text = text[: m.end()] + "\n" + _banner() + text[m.end() :]
    if 'data-brief-consistency-footer' not in text:
        text = text.replace("</body>", _footer() + "\n</body>", 1)
    return text.encode("utf-8")
