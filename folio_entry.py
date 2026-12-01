"""Folio body entry links for What’s Biting? and Find a Ramp.

These are injected only on the public Hybrid homepage (including region
views). They are 44px text links in the page body, never in the masthead
beside the Map control.
"""
from __future__ import annotations

import html
from xml.sax.saxutils import escape as esc

import launch_flags

# What’s Biting? has pages for these five regions only.
WB_REGIONS = {
    "crystal-coast",
    "hatteras",
    "falls-lake",
    "jordan-lake",
    "neuse-river",
}
# Emerald Isle shares the Crystal Coast reports scope (Bogue Inlet / Emerald Isle).
WB_ALIASES = {
    "emerald-isle": "crystal-coast",
}
# Areas with verified ramps in the statewide directory (t552u). Emerald Isle
# shares the Crystal Coast list via the existing /ramps?region=emerald-isle
# filter. Hatteras keeps an honest limited-coverage note.
RAMP_REGIONS = (
    "crystal-coast",
    "wilmington",
    "topsail",
    "nags-head",
    "hatteras",
    "falls-lake",
    "jordan-lake",
    "neuse-river",
    "cape-fear-river",  # Ed t655u: Cape Fear private preview, Lillington to Lock 1 only
    "emerald-isle",
)
RAMP_NOTES = {
    "hatteras": "Hatteras Island coverage is limited. Only Rodanthe is listed.",
    "emerald-isle": "Emerald Isle ramps are in the Crystal Coast list.",
}


def _rid(region_id: str | None) -> str:
    return (region_id or "").strip() or "crystal-coast"


def whats_biting_entry(region_id: str | None) -> tuple[str, str, str]:
    """Return (href, label, optional note)."""
    rid = _rid(region_id)
    if rid in WB_REGIONS:
        return f"/reports/{rid}", "What’s Biting?", ""
    if rid in WB_ALIASES:
        dest = WB_ALIASES[rid]
        note = "Crystal Coast reports" if dest == "crystal-coast" else ""
        return f"/reports/{dest}", "What’s Biting?", note
    if rid == "nags-head":
        return "/reports/hatteras", "What’s Biting?", "Hatteras Island reports"
    return "/reports", "What’s Biting?", "Regional reports index"


def ramps_entry(region_id: str | None) -> tuple[str, str, str]:
    """Return (href, label, coverage note).

    Covered inventory areas, including Emerald Isle's Crystal Coast listing,
    link to that area's /ramps?region= filter. Hatteras keeps an honest note
    that only Rodanthe is listed. Other homepage regions still link to the
    full finder and say ramps are not yet listed for that area.
    """
    rid = _rid(region_id)
    if rid in RAMP_REGIONS:
        return f"/ramps?region={rid}", "Find a Ramp", RAMP_NOTES.get(rid, "")
    return "/ramps", "Find a Ramp", "Ramps are not yet listed for this area"


def guides_html(region_id: str | None, *, public_page: bool) -> str:
    """Empty unless this is a public homepage view and at least one stage flag is on."""
    if not public_page:
        return ""
    links = []
    if launch_flags.whats_biting_public():
        href, label, note = whats_biting_entry(region_id)
        note_html = f'<span class="folio-guides-note">{esc(note)}</span>' if note else ""
        links.append(
            f'<a href="{html.escape(href, quote=True)}">{esc(label)}{note_html}</a>'
        )
    if launch_flags.ramps_public():
        href, label, note = ramps_entry(region_id)
        note_html = f'<span class="folio-guides-note">{esc(note)}</span>' if note else ""
        links.append(
            f'<a href="{html.escape(href, quote=True)}">{esc(label)}{note_html}</a>'
        )
    if not links:
        return ""
    return (
        '<nav class="folio-guides" aria-label="Fishing reports and boat ramps">'
        '<p class="folio-guides-k">Guides</p>'
        f'<div class="folio-guides-l">{"".join(links)}</div>'
        "</nav>"
    )
