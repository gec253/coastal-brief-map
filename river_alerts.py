"""County-level land and river alert coverage with scoped wording. PRIVATE PREVIEW ONLY (Ed t667u, decision A).

Nothing in the public request path imports this module. It is reached only from code that already sits behind
the cookie-gated preview routes (server._preview_ok): helm_phase1.home_page(public=False), the cookie-gated
/preview/before-you-launch routes (byl_page.resolve_request with public=False), and brief_preview.page.
Public "/", /dashboard, /brief, /before-you-launch and every JSON endpoint never call it.

What it adds, using free api.weather.gov only and the existing five-minute alert cache (conditions.nws_json,
conditions.TTL_ALERTS; byl_data FETCH "nws_alerts" source, ttl 300, no last-known-good):
  * the existing marine / coastal / point check, unchanged (same URLs, so the same cache entries);
  * one more request for the region's official county zones (UGC NCC###) and any inland forecast zones;
  * each product labelled Marine, Land or River, with issuing office, issued and expires times in ET,
    and NWS's own WHERE line, so a county-coded river product is never reduced to "this county is flooding".
Three states stay distinct. Active: at least one current product. Clear: every required check succeeded and
returned nothing, and the sentence says exactly what was checked. Unavailable: a required check failed or an
alert record could not be trusted. Missing data is uncertainty, never evidence of safety.
Informational only: no ad logic, no storm mode, no stored Morning Brief record is touched.
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
API = "https://api.weather.gov/alerts/active?status=actual&"

# Official NWS county zone ids (api.weather.gov/zones?type=county&area=NC, read 2 Dec 2026).
NC_COUNTY_ZONE = {
    "Alamance": "NCC001", "Alexander": "NCC003", "Alleghany": "NCC005",
    "Anson": "NCC007", "Ashe": "NCC009", "Avery": "NCC011",
    "Beaufort": "NCC013", "Bertie": "NCC015", "Bladen": "NCC017",
    "Brunswick": "NCC019", "Buncombe": "NCC021", "Burke": "NCC023",
    "Cabarrus": "NCC025", "Caldwell": "NCC027", "Camden": "NCC029",
    "Carteret": "NCC031", "Caswell": "NCC033", "Catawba": "NCC035",
    "Chatham": "NCC037", "Cherokee": "NCC039", "Chowan": "NCC041",
    "Clay": "NCC043", "Cleveland": "NCC045", "Columbus": "NCC047",
    "Craven": "NCC049", "Cumberland": "NCC051", "Currituck": "NCC053",
    "Dare": "NCC055", "Davidson": "NCC057", "Davie": "NCC059",
    "Duplin": "NCC061", "Durham": "NCC063", "Edgecombe": "NCC065",
    "Forsyth": "NCC067", "Franklin": "NCC069", "Gaston": "NCC071",
    "Gates": "NCC073", "Graham": "NCC075", "Granville": "NCC077",
    "Greene": "NCC079", "Guilford": "NCC081", "Halifax": "NCC083",
    "Harnett": "NCC085", "Haywood": "NCC087", "Henderson": "NCC089",
    "Hertford": "NCC091", "Hoke": "NCC093", "Hyde": "NCC095",
    "Iredell": "NCC097", "Jackson": "NCC099", "Johnston": "NCC101",
    "Jones": "NCC103", "Lee": "NCC105", "Lenoir": "NCC107",
    "Lincoln": "NCC109", "McDowell": "NCC111", "Macon": "NCC113",
    "Madison": "NCC115", "Martin": "NCC117", "Mecklenburg": "NCC119",
    "Mitchell": "NCC121", "Montgomery": "NCC123", "Moore": "NCC125",
    "Nash": "NCC127", "New Hanover": "NCC129", "Northampton": "NCC131",
    "Onslow": "NCC133", "Orange": "NCC135", "Pamlico": "NCC137",
    "Pasquotank": "NCC139", "Pender": "NCC141", "Perquimans": "NCC143",
    "Person": "NCC145", "Pitt": "NCC147", "Polk": "NCC149",
    "Randolph": "NCC151", "Richmond": "NCC153", "Robeson": "NCC155",
    "Rockingham": "NCC157", "Rowan": "NCC159", "Rutherford": "NCC161",
    "Sampson": "NCC163", "Scotland": "NCC165", "Stanly": "NCC167",
    "Stokes": "NCC169", "Surry": "NCC171", "Swain": "NCC173",
    "Transylvania": "NCC175", "Tyrrell": "NCC177", "Union": "NCC179",
    "Vance": "NCC181", "Wake": "NCC183", "Warren": "NCC185",
    "Washington": "NCC187", "Watauga": "NCC189", "Wayne": "NCC191",
    "Wilkes": "NCC193", "Wilson": "NCC195", "Yadkin": "NCC197",
    "Yancey": "NCC199",
}

# Counties each preview region actually covers. A product is attached to a page only through these lists.
# Contentnea Creek / Hookerton (Greene NCC079, Lenoir NCC107, Pitt NCC147) is deliberately in none of them:
# it is not on the Neuse reach Falls Dam to Goldsboro. Pender (NCC141) is only on Topsail.
# extra: inland public forecast zones of the same counties (official ids, api.weather.gov/zones?type=forecast).
REGION_SCOPE = {
    "crystal-coast": {"counties": ["Carteret"], "extra": []},
    "hatteras": {"counties": ["Dare"], "extra": []},
    "wilmington": {"counties": ["New Hanover"], "extra": ["NCZ107"]},
    "nags-head": {"counties": ["Dare"], "extra": []},
    "emerald-isle": {"counties": ["Carteret"], "extra": []},
    "topsail": {"counties": ["Pender", "Onslow"], "extra": ["NCZ105", "NCZ198"]},
    "carolina-kure": {"counties": ["New Hanover"], "extra": ["NCZ107"]},
    "corolla-duck": {"counties": ["Currituck", "Dare"], "extra": []},
    "falls-lake": {"counties": ["Wake", "Durham"], "extra": ["NCZ025"]},
    "neuse-river": {"counties": ["Wake", "Johnston", "Wayne"], "extra": []},
    "jordan-lake": {"counties": ["Chatham", "Durham"], "extra": []},
    "cape-fear-river": {"counties": ["Harnett", "Cumberland", "Bladen"], "extra": []},
}
FRESH = {"falls-lake", "neuse-river", "jordan-lake", "cape-fear-river"}

FAMILY_LABEL = {"marine": "Marine", "land": "Land", "river": "River"}
HYDRO_PHEN = {"FL", "FA", "FF"}   # VTEC phenomena: Flood, Areal Flood, Flash Flood (hydrologic). CF (Coastal Flood) is Land.
HYDRO_EVENTS = {
    "flood warning", "flood advisory", "flood watch", "flood statement", "flash flood warning", "flash flood watch",
    "flash flood statement", "areal flood warning", "areal flood advisory", "areal flood watch", "river flood warning",
    "river flood watch", "river flood advisory", "river flood statement",
}
MARINE_EVENT = re.compile(r"small craft|gale|storm warning|hurricane force|special marine|hazardous seas|low water|"
                          r"brisk wind|marine weather statement|\bmarine\b", re.I)
MARINE_UGC = re.compile(r"^(AM|AN|GM|PZ|PH|PK|PM|PS|LC|LE|LH|LM|LO|LS|SL)Z\d{3}$")
WHERE_RE = re.compile(r"\*\s*WHERE\.\.\.(.*?)(?:\n\s*\n|\n\s*\*|\Z)", re.S)


def _e(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def _dt(v):
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else None


def et_stamp(v) -> str:
    """'Sun Dec 6, 1:00 AM ET' from an official ISO time. The weekday is computed from the date, never typed."""
    d = _dt(v)
    if d is None:
        return ""
    return d.astimezone(ET).strftime("%a %b %-d, %-I:%M %p ET")


def county_zone(name: str) -> str | None:
    return NC_COUNTY_ZONE.get((name or "").strip())


def _regions_cfg() -> dict:
    d = json.loads((ROOT / "data" / "regions.json").read_text(encoding="utf-8"))
    return {r["id"]: r for r in d.get("regions") or [] if r.get("id")}


def scope_for_region(rid: str) -> dict | None:
    """The exact requests and wording inputs for one region, or None when the region is not in scope."""
    spec = REGION_SCOPE.get(rid)
    cfg = _regions_cfg().get(rid)
    if not spec or not cfg:
        return None
    counties = [(n, NC_COUNTY_ZONE[n]) for n in spec["counties"]]
    cz = [z for _n, z in counties] + list(spec["extra"])
    if rid in FRESH:
        a = cfg.get("alertPoint") or [(cfg.get("anchor") or {}).get("lat"), (cfg.get("anchor") or {}).get("lon")]
        if not a or None in a:
            return None
        base_url = API + "point=%.4f,%.4f" % (a[0], a[1])
        base_label = "the %s" % ((cfg.get("anchor") or {}).get("label") or "gauge point")
        zones = []
        cz += [z for z in (cfg.get("alertZones") or []) if z not in cz]
    else:
        zones = list(cfg.get("alertZones") or [])
        if not zones:
            return None
        base_url = API + "zone=" + ",".join(zones)
        base_label = None
    return {"rid": rid, "name": cfg.get("name") or rid, "fresh": rid in FRESH, "base_url": base_url, "base_zones": zones,
            "base_label": base_label, "county_url": API + "zone=" + ",".join(cz), "counties": [n for n, _z in counties],
            "county_zones": cz}


# ---------------------------------------------------------------- classify and normalise

def family_of(event: str, ugc: list, vtec: list) -> str:
    phen = {v.get("phen") for v in vtec or []}
    if phen & HYDRO_PHEN or (event or "").strip().lower() in HYDRO_EVENTS:
        return "river"
    if ugc and all(MARINE_UGC.match(z) for z in ugc):
        return "marine"
    if MARINE_EVENT.search(event or "") and any(MARINE_UGC.match(z) for z in ugc):
        return "marine"
    return "land"


def where_line(desc: str, area_desc: str) -> str:
    m = WHERE_RE.search(desc or "")
    if m:
        w = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(".")
        if w:
            return w
    return re.sub(r"\s+", " ", area_desc or "").strip()


def _items_from_body(body, now: datetime) -> tuple[bool, list]:
    """(trusted, items) for one /alerts/active body. Untrusted when the body or any record is unreadable."""
    import alert_status
    import brief_format
    feed = alert_status.read_feed(body)
    if not feed.get("ok"):
        return False, []
    extra = {}
    for f in body.get("features") or []:
        p = (f or {}).get("properties") or {}
        extra[p.get("id") or f.get("id")] = p
    out, by_key = [], {}
    for r in sorted(alert_status.current_records(feed, now), key=lambda x: x.get("sent") or ""):
        p = extra.get(r["id"]) or {}
        fam = family_of(r["event"], r["ugc"], r.get("vtec") or [])
        it = {
            "id": r["id"], "link": item_link(p.get("@id") or r["id"]), "event": r["event"], "family": fam, "kind": brief_format.hazard_kind(r["event"]),
            "office": r.get("sender") or "NWS", "where": where_line(p.get("description"), r.get("areaDesc")),
            "area": r.get("areaDesc") or "", "ugc": r["ugc"],
            "issued": et_stamp(r.get("sent")), "expires": et_stamp(r.get("ends") or r.get("expires")),
            "ends_iso": r.get("ends") or r.get("expires"), "phase": alert_status.phase(r, now),
            "onset": et_stamp(alert_status.start_of(r)),
        }
        k = tuple(r.get("keys") or ()) or ("id", r["id"])
        if k in by_key:                      # a later update of the same official event replaces the earlier one
            out[by_key[k]] = it
        else:
            by_key[k] = len(out)
            out.append(it)
    return bool(feed.get("trusted")), out


_RANK = {"warning": 0, "watch": 1, "advisory": 2, "statement": 3, "other": 4}


def combine(parts: list, now: datetime, checkedAt: str | None = None) -> dict:
    """parts: [(name, label, body_or_None)]. Failure of any part goes toward Unavailable, never Clear."""
    ok, failed, seen, items = [], [], set(), []
    for name, label, body in parts:
        if body is None:
            failed.append(label)
            continue
        trusted, its = _items_from_body(body, now)
        if not trusted:
            failed.append(label)
        else:
            ok.append(label)
        for it in its:
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            items.append(it)
    items.sort(key=lambda i: (0 if i["phase"] == "in_effect" else 1, _RANK.get(i["kind"], 9), i["event"]))
    state = "active" if items else ("clear" if not failed else "unavailable")
    return {"state": state, "items": items, "checked": ok, "failed": failed,
            "checkedAt": checkedAt or now.astimezone(ET).strftime("%-I:%M %p ET")}


def check_region(rid: str, fetch=None, now: datetime | None = None) -> dict | None:
    """fetch(url) -> parsed JSON or None. Default: the existing five-minute alert cache (conditions.nws_json)."""
    sc = scope_for_region(rid)
    if sc is None:
        return None
    if fetch is None:
        import conditions

        def fetch(url):
            try:
                return conditions.nws_json(url, conditions.TTL_ALERTS)
            except Exception:
                return None   # any failure is Unavailable, never Clear
    now = now or datetime.now(timezone.utc)
    base_label = ("alerts at %s" % sc["base_label"]) if sc["fresh"] else "marine and coastal zones"
    res = combine([("base", base_label, fetch(sc["base_url"])),
                   ("county", "%s (land and river-flood products)" % county_phrase(sc["counties"]), fetch(sc["county_url"]))], now)
    res["scope"] = sc
    return res


def county_phrase(names: list) -> str:
    """'New Hanover County', 'Pender and Onslow counties', 'Wake, Johnston and Wayne counties'."""
    if len(names) == 1:
        return "%s County" % names[0]
    return "%s and %s counties" % (", ".join(names[:-1]), names[-1])


# ---------------------------------------------------------------- wording

NOT_CHECKED = ("River flood products for gauges in other counties, including upstream of this area, are not part of this check.")


def zone_names(codes: list) -> str:
    import preview_zones
    return preview_zones.format_alert_areas(codes)


def clear_lead() -> str:
    return "No NWS watches, warnings or advisories for the areas checked"


def clear_detail(res: dict) -> str:
    sc = res["scope"]
    if sc["fresh"]:
        first = "Checked: alerts at %s; and land and river-flood products for %s." % (
            (sc["base_label"] or "the gauge point").replace("the ", "the ", 1), county_phrase(sc["counties"]))
    else:
        first = "Checked: marine and coastal alerts for %s (NWS zones %s); and land and river-flood products for %s." % (
            sc["name"], ", ".join(sc["base_zones"]), county_phrase(sc["counties"]))
    return "%s %s Checked %s." % (first, NOT_CHECKED, res["checkedAt"])


def unavailable_lead() -> str:
    return "NWS alerts could not be fully checked"


def unavailable_detail(res: dict) -> str:
    return ("Could not read: %s. This page cannot say whether any marine, land or river-flood products are in effect. "
            "Check weather.gov before you go." % "; ".join(res["failed"]))


def item_meta(it: dict) -> str:
    bits = []
    if it.get("issued"):
        bits.append("Issued %s" % it["issued"])
    if it.get("expires"):
        bits.append("Expires %s" % it["expires"])
    lead = "In effect" if it.get("phase") == "in_effect" else "Upcoming"
    return " · ".join([lead] + bits)


def item_link(ident) -> str:
    """The product's own NWS link: its @id (https://api.weather.gov/alerts/<id>) when that is what NWS sent, else built
    from the alert id. Anything that is not an api.weather.gov alert URL falls back to the NWS alerts map."""
    v = str(ident or "")
    if v.startswith("https://api.weather.gov/alerts/"):
        return v
    if re.fullmatch(r"urn:oid:[0-9.]+", v):
        return "https://api.weather.gov/alerts/" + v
    return "https://www.weather.gov/alerts"


def item_area(it: dict) -> str:
    area = re.sub(r"\s*;\s*", ", ", it.get("area") or "")
    return "%s · %s%s" % (it["office"], it["where"], (" · NWS area: %s" % area) if area else "")


def partial_note(res: dict) -> str:
    if not res.get("failed"):
        return ""
    return ("Coverage incomplete: could not read %s. Other products may be in effect; check weather.gov." % "; ".join(res["failed"]))


# ---------------------------------------------------------------- Signature Helm (preview only)

_HAZ_RE = re.compile(r'<div class="haz[^"]*" id="hazards".*?</a></div>', re.S)


def helm_block(res: dict | None) -> str:
    import homepage_boot
    import signature_helm
    link = '<a class="haz-link" href="%s" rel="noopener">NWS details</a></div>' % _e(homepage_boot.NWS_DETAILS)
    if res is None or res["state"] == "unavailable":
        det = unavailable_detail(res) if res else "No alert scope is defined for this region."
        return ('<div class="haz unknown" id="hazards" role="alert" data-river-scope="unavailable"><div class="haz-rows"><p><b>%s</b></p><p>%s</p></div>%s'
                % (_e(unavailable_lead()), _e(det), link))
    if res["state"] == "clear":
        return ('<div class="haz clear" id="hazards" role="status" data-river-scope="clear"><div class="haz-rows"><p><b>%s</b></p><p>%s</p></div>%s'
                % (_e(clear_lead()), _e(clear_detail(res)), link))
    a = {"state": "active", "items": [{"event": i["event"], "meta": item_meta(i), "area": item_area(i), "tag": FAMILY_LABEL[i["family"]].upper()}
                                      for i in res["items"]]}
    out = signature_helm.hazards_html(a, None)
    note = partial_note(res)
    scope = "Scope: %s" % ("; ".join(res["checked"]) or "none")
    srcs = "".join('<a class="rv-src" href="%s" rel="noopener" target="_blank">NWS alert text: %s (%s)</a> ' % (
        _e(i["link"]), _e(i["event"]), _e(FAMILY_LABEL[i["family"]])) for i in res["items"])
    extra = ('<p class="rv-src-row">%s</p>' % srcs
             + ('<p class="rv-incomplete" role="alert"><b>%s</b></p>' % _e(note) if note else "")
             + '<p class="rv-scope">%s</p>' % _e(scope))
    # keep the flex row intact: add the lines inside .haz-rows, before it closes
    i = out.rfind('</div><a class="haz-link"')
    if i > 0:
        out = out[:i] + extra + out[i:]
    cov = "incomplete" if res["failed"] else "full"
    return out.replace('id="hazards"', 'id="hazards" data-river-scope="active" data-coverage="%s"' % cov, 1)


# Narrow-phone rules (Ed t674u): the Helm hazards bar nowraps its time span, which pushed "Expires ..." past a 390 px
# viewport. Preview only (injected by apply_helm); public CSS is untouched.
HELM_CSS = ("<style id=\"rv-css\">#hazards,#hazards .haz-rows{min-width:0;max-width:100%}"
            "#hazards .haz-rows p,#hazards .haz-rows span,#hazards .haz-rows b{white-space:normal!important;overflow-wrap:anywhere;word-break:normal;min-width:0;max-width:100%}"
            "#hazards .rv-src-row,#hazards .rv-incomplete,#hazards .rv-scope{font-size:12px;line-height:1.35;margin:6px 0 0;opacity:1}"
            "#hazards .rv-src{display:inline-block;margin:0 12px 4px 0;text-decoration:underline;color:inherit;overflow-wrap:anywhere}"
            "#hazards .rv-incomplete{font-weight:700}</style>")


def apply_helm(data: bytes, rid: str | None, fetch=None) -> bytes:
    """Replace the hazards block of a Signature Helm preview page. Preview routes only (home_page public=False)."""
    try:
        text = data.decode("utf-8")
        import signature_helm
        vr = signature_helm.valid_region(rid) or (json.loads((ROOT / "data" / "regions.json").read_text()).get("default") or "crystal-coast")
        if 'Checking NWS alerts' in text and 'id="hazards"' in text:
            return data   # freshwater first paint: the page re-fetches itself when readings are ready
        res = check_region(vr, fetch)
        block = helm_block(res)
        new, n = _HAZ_RE.subn(lambda m: block, text, count=1)
        if n != 1:
            return data
        if "</head>" in new and 'id="rv-css"' not in new:
            new = new.replace("</head>", HELM_CSS + "</head>", 1)
        return new.encode("utf-8")
    except Exception:
        return data


# ---------------------------------------------------------------- Before You Launch (preview only)

def byl_card(site: dict, rec: dict, f, source_down, marine_event, fresh_classes, fmt_checked, link: str) -> dict:
    """The Weather alerts card for a ramp: the existing point check plus the ramp's county zone."""
    now = datetime.now(timezone.utc)
    county = (site.get("county") or "").strip()
    cz = county_zone(county)
    if rec.get("la") is None:
        return {"unav": "No coordinates, so point alerts cannot be checked."}
    pt_url = "https://api.weather.gov/alerts/active?point=%.4f,%.4f" % (rec["la"], rec["lo"])
    parts = []
    try:
        parts.append(("point", "alerts at this point", f.get("nws_alerts", pt_url)))
    except source_down:
        parts.append(("point", "alerts at this point", None))
    cname = ("%s County land and river-flood products" % county) if cz else "county land and river-flood products"
    if cz:
        try:
            parts.append(("county", cname, f.get("nws_alerts", API + "zone=" + cz)))
        except source_down:
            parts.append(("county", cname, None))
    else:
        parts.append(("county", cname, None))   # an unknown county is not checked, so it can never read as Clear
    res = combine(parts, now, fmt_checked(now))
    fresh = site.get("water_class") in fresh_classes
    if fresh:
        res["items"] = [i for i in res["items"] if i["family"] != "marine" and not marine_event.search(i["event"])]
        if not res["items"] and not res["failed"]:
            res["state"] = "clear"
    res["county"] = county
    res["link"] = link
    return res


def byl_scope_texts(res: dict) -> dict:
    county = res.get("county") or "this county"
    if res["state"] == "clear":
        return {"lead": "No NWS watches, warnings or advisories listed for this point or for %s County." % county,
                "note": ("Checked: alerts at this ramp's coordinates, and %s County land and river-flood products. River flood products "
                         "for gauges in other counties, including upstream, are not part of this check." % county)}
    return {}


# ---------------------------------------------------------------- Morning Brief preview (preview only)

# Exact over-broad sentences the brief code writes into an issued record. The stored record is never edited;
# these are replaced only in the HTML and meta tags of /preview/brief/<region>.
BRIEF_REWORD = (
    ("No NWS marine advisories for this area.", "No NWS marine advisories for these marine and coastal zones."),
    ("No NWS alerts at the dam.", "No NWS alerts at the dam point."),
    ("No NWS marine advisories at issue time.", "No NWS marine advisories for the marine and coastal zones at issue time."),
    ("No NWS marine advisories at issue.", "No NWS marine advisories for the marine and coastal zones at issue."),
    ("No advisories and no big overnight changes in the readings.", "No marine advisories and no big overnight changes in the readings."),
)


def brief_reword(fresh: bool) -> tuple:
    """The fixed rewrites plus the one whose scope depends on the region type."""
    scope = "at the dam point" if fresh else "for the marine and coastal zones"
    return BRIEF_REWORD + (("No NWS alerts at issue.", "No NWS alerts %s at issue." % scope),)


def brief_section(res: dict | None) -> str:
    if res is None:
        return ""
    head = ('<div class="mb-hz-head"><h2 class="mb-hz-h" id="mb-river-h">Alerts now · marine, land and river</h2>'
            '<p class="mb-hz-note">Current NWS products · checked %s</p></div>' % _e(res["checkedAt"]))
    src = '<p class="mb-hz-src"><a href="https://www.weather.gov/alerts" target="_blank" rel="noopener">NWS active alerts</a> · live</p>'
    if res["state"] == "unavailable":
        return ('<section class="mb-now is-unknown" id="mb-river" aria-labelledby="mb-river-h">%s<p class="mb-now-warn">%s. %s</p>%s</section>'
                % (head, _e(unavailable_lead()), _e(unavailable_detail(res)), src))
    if res["state"] == "clear":
        return ('<section class="mb-now" id="mb-river" aria-labelledby="mb-river-h">%s<p class="mb-now-clear">%s.</p>'
                '<p class="mb-hz-src">%s</p>%s</section>' % (head, _e(clear_lead()), _e(clear_detail(res)), src))
    lis = []
    for i in res["items"]:
        lis.append('<li class="mb-now-row k-%s p-%s"><span class="mb-now-l1"><span class="mb-now-tag">%s</span> '
                   '<span class="mb-hz-kind">%s</span> <span class="mb-now-ev">%s</span></span><span class="mb-now-when">%s</span>'
                   '<span class="mb-now-area">%s</span><span class="mb-now-upd">%s · issued %s · <a href="%s" target="_blank" rel="noopener">NWS alert text</a></span></li>'
                   % (_e(i["kind"]), _e(i["phase"].replace("_", "-")), _e(FAMILY_LABEL[i["family"]].upper()),
                      _e(i["kind"].capitalize()), _e(i["event"]), _e(item_meta(i)), _e(i["where"]), _e(i["office"]), _e(i["issued"]), _e(i["link"])))
    warn = ('<p class="mb-now-warn">%s</p>' % _e(partial_note(res))) if res["failed"] else ""
    return ('<section class="mb-now" id="mb-river" aria-labelledby="mb-river-h" data-coverage="%s">%s%s<ul class="mb-now-list">%s</ul>%s</section>'
            % ("incomplete" if res["failed"] else "full", head, warn, "".join(lis), src))


def share_prefix(res: dict | None) -> str:
    """Live active products go first in the share text: 'NWS now: Flood Advisory (River); Wind Advisory (Land).'"""
    if not res or res["state"] != "active":
        return ""
    names = []
    for i in res["items"]:
        n = "%s (%s)" % (i["event"], FAMILY_LABEL[i["family"]])
        if n not in names:
            names.append(n)
    return "NWS now: %s.%s" % ("; ".join(names), " Coverage incomplete." if res.get("failed") else "")


_META = re.compile(r'(<meta (?:name="description"|property="og:description"|name="twitter:description") content=")([^"]*)(")')


def apply_brief(out: str, rid: str, fetch=None) -> str:
    """Scoped wording plus a live 'Alerts now' section on a /preview/brief page. Never raises; never edits a stored brief."""
    try:
        res = check_region(rid, fetch)
        if res is None:
            return out
        rw = brief_reword(rid in FRESH)
        for a, b in rw:
            out = out.replace(a, b)
        sec = brief_section(res)
        for anchor in ('<section class="mb-adv', '<details class="mb-details"'):
            if anchor in out:
                out = out.replace(anchor, sec + "\n  " + anchor, 1)
                break
        pre = share_prefix(res)

        def meta(m):
            body = html.unescape(m.group(2))
            for a, b in rw:
                body = body.replace(a, b)
            if pre:
                body = pre + " " + body
            import brief
            return m.group(1) + html.escape(brief._clip_share(body)) + m.group(3)
        return _META.sub(meta, out)
    except Exception:
        return out
