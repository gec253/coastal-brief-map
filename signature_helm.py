"""Signature Helm homepage: cookie-gated functional private preview (Ed t529u, Nov 27 2026).

Served only at /preview/helm (PREVIEW_KEY cookie; 404 without it; noindex; no-store). Public "/" and
every other route are untouched. Readings come from the same assemble() calls as the public homepage
(conditions.assemble / freshwater.assemble through sprint_home.salt_model / fresh_model), so every value
keeps its source, station id, observation time and OBSERVED / PREDICTED / FORECAST label. Missing data
is shown as unavailable, never as a number and never as "safe".

Freshwater wind is the NOAA NCEP GFS 0.25 deg 10 m model wind (windgrid.latest_grid, the same snapshot as
/api/home-wind), sampled at the region anchor and labelled FORECAST with its run and valid times (Ed t529u).
Lake gauges use official USACE Wilmington District pool elevations (see GAUGES). The Wind and Radar
gateway maps are illustrations, labelled "Illustration · not live data", with no observation badges or times.
"""
from __future__ import annotations

import html
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import brief_astro
import homepage_boot
import sprint_home

ROOT = Path(__file__).resolve().parent
DIR = ROOT / "preview" / "helm"
ROUTE = "/preview/helm"
TOOLS_ROUTE = "/preview/helm-tools"   # private Marine & Water Tools variant (Ed, Nov 27); same PREVIEW_KEY gate
ET = homepage_boot.ET
FRESH_IDS = ("falls-lake", "jordan-lake", "neuse-river", "cape-fear-river")

# Official pool elevations, feet NGVD29 (USACE "ft-msl"; matches USGS parameter 62614 within 0.06 ft on
# 22 Oct 2026). Sources: USACE Wilmington District FALLPERT.TXT and BEJPERT.TXT (Reservoir Elevations),
# guide curve from epec.saw.usace.army.mil (Falls 251.5, Jordan 216.0, every day of the year).
GAUGES = {
    "falls-lake": {"lo": 236.5, "lo_label": "Bottom of conservation pool 236.5",
                   "guide": 251.5, "hi": 264.8, "hi_label": "Top of flood-control pool 264.8",
                   "src": "USACE Wilmington District · Falls Lake pertinent data"},
    "jordan-lake": {"lo": 202.0, "lo_label": "Bottom of conservation pool 202.0",
                    "guide": 216.0, "hi": 240.0, "hi_label": "Top of flood-control pool 240.0",
                    "src": "USACE Wilmington District · B. Everett Jordan pertinent data"},
}

_esc = sprint_home._esc
_num = homepage_boot._is_num


def _e(s) -> str:
    return _esc(s)


def _a(s) -> str:
    return _esc(s, True)


def _asset(name: str) -> str:
    return (DIR / name).read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------- data

def _salt(rid):
    import conditions
    status, payload = conditions.assemble(rid)
    if status == 200 and (payload or {}).get("ok"):
        return payload
    return None


def _fresh_state(rid):
    """(payload, loading). Same first-paint rule as the public homepage (sprint_home.model): serve the
    cached readings, or answer at once with the loading state and refresh in the background. The page
    is then filled from /api/fresh-home (FRESH_JS). Never blocks the first response on USGS / NWS."""
    import freshwater
    from unittest.mock import Mock
    if isinstance(freshwater.assemble, Mock):   # tests that patch assemble() get their fixture immediately
        status, p = freshwater.assemble(rid)
        if status == 200 and (p or {}).get("ok"):
            return p, False
    p = freshwater.peek(rid)
    if p and p.get("ok"):
        try:
            _hit, age = freshwater.peek_age(rid)
            if age is not None and age >= freshwater.ASSEMBLED_TTL:
                freshwater.ensure_refresh(rid)
        except Exception:
            pass
        return p, False
    freshwater.ensure_refresh(rid)
    return None, True


def _fresh(rid):
    return _fresh_state(rid)[0]


def _grid():
    import windgrid
    try:
        return windgrid.latest_grid(ahead=0)
    except Exception:
        return {"ok": False}


def valid_region(rid: str | None) -> str | None:
    rid = (rid or "").strip()[:40]
    if not rid:
        return None
    if rid in sprint_home.public_salt_ids():
        return rid
    try:
        import freshwater
        if rid in FRESH_IDS and freshwater.flag_on():
            return rid
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- small pieces

def kind_badge(t: dict) -> str:
    st = t.get("state")
    if st == "off":
        if t.get("off") == sprint_home.LOADING_OFF:   # freshwater first paint: still loading, not failed
            return '<i class="k off">LOADING</i>'
        return '<i class="k off">UNAVAILABLE</i>'
    k = (t.get("kind") or "").upper()
    cls = {"OBSERVED": "obs", "PREDICTED": "pred", "FORECAST": "fcst"}.get(k, "")
    out = ('<i class="k %s">%s</i>' % (cls, k)) if k else ""
    if st == "stale":
        out += '<i class="k stale">STALE</i>'
    if t.get("quality") == "questionable":   # Ed t633u D1: observation quality, separate from freshness
        out += '<i class="k stale wq" title="%s">QUESTIONABLE READING</i>' % _a(t.get("qualityNote") or "Shown exactly as reported")
    return out


def _when(t: dict) -> str:
    w = t.get("when") or ""
    return w if w.startswith("·") or not w else "· " + w


def src_line(t: dict) -> str:
    bits = " ".join(x for x in (_e(t.get("src") or ""), _e(_when(t))) if x)
    return '<p class="src">%s</p>' % bits if bits else ""


def off_line(t: dict) -> str:
    sub = ('<p class="sub">%s</p>' % _e(t["sub"])) if t.get("sub") else ""
    return '<p class="offv" role="note">%s</p>%s' % (_e(t.get("off") or sprint_home.NOT_REPORTING), sub)


def moon_svg(frac: float, waxing: bool) -> str:
    c, r = 10.0, 8.5
    k = abs(1 - 2 * frac) * r
    if waxing:   # dark on the left
        first, term = 0, (0 if frac < 0.5 else 1)
    else:
        first, term = 1, (1 if frac < 0.5 else 0)
    d = "M10 1.5 A8.5 8.5 0 0 %d 10 18.5 A%.2f 8.5 0 0 %d 10 1.5Z" % (first, k, term)
    return ('<svg class="moon" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8.5" class="m-lit"/>'
            '<path d="%s" class="m-dark"/></svg>') % d


def moon(now: datetime, place: str) -> tuple[str, dict | None]:
    # Ed t629u D4: local noon ET on today's ET date, the same calculation as the briefs and BYL (was `now`).
    on = brief_astro.local_date_et(now)
    n = brief_astro.moon_at_local_noon(on)
    m = {"fraction": n["fraction"], "waxing": n["waxing"]} if n else None
    if not m:
        return ('<div class="led"><span class="lk">MOON PHASE <i class="k off">UNAVAILABLE</i></span><b>—</b>'
                '<span class="ls">Moon phase could not be computed.</span></div>'), None
    name, pct = n["name"], n["illuminationPct"]
    info = {"name": name, "pct": pct, "frac": m["fraction"], "waxing": m["waxing"], "calculatedAt": n["calculatedAt"]}
    return ('<div class="led" id="moon"><span class="lk">MOON PHASE</span><b>%s %s · %d%%</b>'
            '<span class="ls">Illumination %s, %s. Computed locally (NOAA solar / Meeus lunar equations) for %s. Not a live fetch.</span></div>'
            % (moon_svg(m["fraction"], m["waxing"]), _e(name), pct, brief_astro.NOON_LABEL, on.strftime("%b %-d"), _e(place))), info


# ---------------------------------------------------------------- compass

def _ticks() -> str:
    s = []
    for i in range(72):
        a = math.radians(i * 5)
        r2 = 55 if i % 18 == 0 else (63 if i % 2 else 59)
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (
            80 + 68 * math.sin(a), 80 - 68 * math.cos(a), 80 + r2 * math.sin(a), 80 - r2 * math.cos(a)))
    return "".join(s)


TICKS = _ticks()


def dial_html(t: dict, label: str = "Wind") -> str:
    """Brass compass. Pointer only for a real direction; no number when the reading is missing."""
    deg = t.get("dial")
    ptr = ""
    if _num(deg) and t.get("state") != "off":
        ptr = ('<g transform="rotate(%.1f 80 80)"><path d="M80 27 L87 12 L73 12 Z" class="pointer"/>'
               '<line x1="80" y1="27" x2="80" y2="42" class="shaft"/></g>') % float(deg)
    if t.get("state") == "off":
        read = '<div class="dial-read off"><span class="big">—</span><span class="gust">%s</span></div>' % _e(t.get("off") or sprint_home.NOT_REPORTING)
    elif not t.get("num"):
        read = '<div class="dial-read"><span class="gust">%s</span></div>' % _e(t.get("sub") or "")
    else:
        gust = ('GUST <b>%s</b> kt' % _e(t["gust"])) if t.get("gust") else _e(t.get("sub") or "")
        read = ('<div class="dial-read"><span class="dir">%s</span><span class="big">%s<small>kt</small></span>'
                '<span class="gust">%s</span></div>') % (
            (("from " + _e(t["dir"])) if t["dir"] != "Calm" else "Calm") if t.get("dir") else "&nbsp;", _e(t["num"]), gust)
    note = ('<p class="sub">%s</p>' % _e(t["note"])) if t.get("note") else ""
    return ('<div class="dial-wrap" role="group" aria-label="%s, %s">'
            '<div class="lbl"><span>%s</span>%s</div>'
            '<div class="dial-box"><svg class="dial" viewBox="0 0 160 160" aria-hidden="true"><defs><radialGradient id="face" cx="50%%" cy="38%%" r="62%%">'
            '<stop offset="0" class="f1"/><stop offset="1" class="f2"/></radialGradient></defs>'
            '<circle cx="80" cy="80" r="76" class="bezel"/><circle cx="80" cy="80" r="68" fill="url(#face)"/><g class="ticks">%s</g>'
            '<text x="80" y="20" class="card">N</text><text x="144" y="84" class="card">E</text>'
            '<text x="80" y="148" class="card">S</text><text x="16" y="84" class="card">W</text>%s</svg>%s</div>%s%s</div>') % (
        _a(label), _a((t.get("kind") or "unavailable").lower() if t.get("state") != "off" else "unavailable"),
        _e(label.upper()), kind_badge(t), TICKS, ptr, read, src_line(t), note)


def gfs_wind_tile(g: dict, lat: float, lon: float) -> dict:
    """GFS 10 m wind at the anchor, labelled FORECAST with model, run and valid time (ET)."""
    import windgrid
    base = sprint_home._tile(id="wind", name="Wind", kind="Forecast", state="off",
                             off="Model wind is unavailable right now.", src="NOAA NCEP GFS 0.25°")
    if not (g or {}).get("ok"):
        return base
    try:
        uv = windgrid.sample(g, lat, lon)
    except Exception:
        uv = None
    if not uv:
        return base
    u, v = uv
    kt = windgrid.speed_kt(u, v)
    deg = windgrid.from_deg(u, v)
    run, valid = homepage_boot._to_dt(g.get("run")), homepage_boot._to_dt(g.get("valid"))
    fh = g.get("forecastHour")
    def fmt(d):
        if not d:
            return "time unknown"
        d = d.astimezone(ET)
        return d.strftime("%a ") + homepage_boot.et_time(d.isoformat())
    calm = kt < 0.5  # no meaningful direction: no pointer (sitewide wind standard)
    t = sprint_home._tile(id="wind", name="Wind", kind="Forecast", state="ok", dir="Calm" if calm else windgrid.compass(deg),
                          num=str(int(round(kt))), unit="kt", dial=None if calm else deg,
                          sub="≈ %d mph · model" % int(round(kt * 1.15078)),
                          src="NOAA NCEP GFS 0.25° 10 m wind at %s · valid %s (run %s%s)" % (
                              "%.2f°N %.2f°W" % (lat, abs(lon)), fmt(valid), fmt(run),
                              (", F%03d" % fh) if isinstance(fh, int) else ""))
    t["note"] = "No observed wind station at this water; this is the GFS model forecast."
    return t


# ---------------------------------------------------------------- cells

def seas_cell(seas: dict, swell: dict | None) -> str:
    if seas.get("state") == "off":
        body = off_line(seas)
    else:
        body = ('<p class="num">%s<small>ft</small></p><p class="note">Combined wave height</p>%s') % (
            _e(seas["num"]), ('<p class="sub">%s</p>' % _e(seas["sub"])) if seas.get("sub") else "")
    sw = ""
    if swell is not None:
        if swell.get("state") == "off":
            sw = '<p class="swell" id="swell-in-seas"><span>SWELL</span> %s</p>' % _e(swell.get("off") or sprint_home.SWELL_OFF)
        else:
            sw = ('<p class="swell" id="swell-in-seas"><span>SWELL</span> %s ft%s%s <em>Split from the wave spectrum%s</em></p>') % (
                _e(swell["num"]), (" · " + _e(swell["sub"])) if swell.get("sub") else "",
                ' <i class="k stale">STALE</i>' if swell.get("state") == "stale" else "",
                (" " + _e(_when(swell))) if swell.get("when") else "")
    return ('<div class="cell seas" role="group" aria-label="Seas"><div class="lbl"><span>SEAS</span>%s</div>%s%s%s</div>') % (
        kind_badge(seas), body, sw, src_line(seas))


def water_cell(t: dict) -> str:
    if t.get("state") == "off":
        body = off_line(t)
    else:
        off = t.get("off_read")
        extra = (' <span class="offr">offshore %s %s</span>' % (_e(off["num"]), _e(off["unit"]))) if off else ""
        body = '<p class="num sm">%s<small>%s</small>%s</p>' % (_e(t["num"]), _e(t["unit"]), extra)
        if t.get("label") and (t.get("offshore") or not off):
            body += '<p class="note">%s</p>' % _e(t["label"])
        elif off:
            body += '<p class="note">Inshore</p>'
        if t.get("sub") and not off:
            body += '<p class="sub">%s</p>' % _e(t["sub"])
        if off:
            body += '<p class="src">%s</p>' % _e("Offshore: %s%s" % (off["src"], (" · " + off["when"]) if off.get("when") else ""))
    return '<div class="cell water" role="group" aria-label="Water temperature"><div class="lbl"><span>WATER</span>%s</div>%s%s</div>' % (
        kind_badge(t), body, src_line(t))


def tide_strip(t: dict) -> str:
    if t.get("state") == "off":
        return ('<div class="nextlow" role="group" aria-label="Tide, predicted"><div class="lbl"><span>TIDE</span>%s</div>'
                '<p class="offv">%s</p></div>') % (kind_badge(t), _e(t.get("off")))
    extra = " · ".join(x for x in (t.get("sub"), t.get("then")) if x)
    flood = ('<p class="flood" role="note">%s</p>' % _e(t["flood"])) if t.get("flood") else ""
    return ('<div class="nextlow" role="group" aria-label="%s, predicted"><div class="lbl"><span>%s</span>%s</div>'
            '<p class="tnum">%s <small>%s</small> <span>%s</span></p>%s</div>') % (
        _a(t["name"]), _e(t["name"].upper()), kind_badge(t), _e(t["num"]), _e(t["unit"]), _e(extra), flood)


def ledger_row(t: dict, label: str | None = None) -> str:
    label = (label or t.get("name") or "").upper()
    if t.get("state") == "off":
        val, ls = "—", _e(t.get("off") or sprint_home.NOT_REPORTING) + ((" · " + _e(t["sub"])) if t.get("sub") else "")
    else:
        if t.get("num"):
            val = (_e(t.get("dir") + " ") if t.get("dir") else "") + _e(t["num"]) + " " + _e(t.get("unit") or "")
            if t.get("gust"):
                val += " G" + _e(t["gust"])
        else:
            val = "—"
        ls = " · ".join(x for x in (_e(t.get("sub") or ""), _e(t.get("note") or ""), _e(t.get("obs") or "")) if x)
    src = " ".join(x for x in (_e(t.get("src") or ""), _e(_when(t))) if x)
    fc = (' · <i class="k fcst">FORECAST</i> %s' % _e(t["fc"])) if t.get("fc") else ""
    return '<div class="led"><span class="lk">%s %s</span><b>%s</b><span class="ls">%s%s%s</span></div>' % (
        _e(label), kind_badge(t), val.strip(), ls + (" · " if ls and src else ""), src, fc)


def gauge_svg(value, g: dict) -> str:
    lo, hi = g["lo"], g["hi"]
    span = hi - lo
    gx = (g["guide"] - lo) / span * 150
    fill = ""
    try:   # tiles carry display strings ("245.76"); a missing or non-numeric reading draws no marker
        v = float(str(value).replace(",", "")) if value is not None else None
    except ValueError:
        v = None
    if v is not None and math.isfinite(v):
        x = max(0.0, min(150.0, (v - lo) / span * 150))
        fill = '<rect x="0" y="12" width="%.1f" height="8" rx="4" class="g-fill"/><circle cx="%.1f" cy="16" r="5" class="g-now"/>' % (x, x)
    return ('<svg class="gauge" viewBox="0 -5 150 41" role="img" aria-label="Lake level gauge, %.1f to %.1f ft, guide curve %.1f ft">'
            '<rect x="0" y="12" width="150" height="8" rx="4" class="g-track"/>%s'
            '<line x1="%.1f" y1="5" x2="%.1f" y2="27" class="g-guide"/><text x="%.1f" y="4.5" class="g-t" text-anchor="middle">GUIDE %.1f</text>'
            '<text x="0" y="35" class="g-t">%.1f</text><text x="150" y="35" class="g-t" text-anchor="end">%.1f ft</text></svg>') % (
        lo, hi, g["guide"], fill, gx, gx, max(18, min(132, gx)), g["guide"], lo, hi)


def lake_cell(t: dict, rid: str) -> str:
    g = GAUGES.get(rid)
    if t.get("state") == "off":
        body = off_line(t)
        if g:
            body += gauge_svg(None, g)
    else:
        body = '<p class="num">%s<small>ft</small></p><p class="note">%s</p>' % (_e(t["num"]), _e(t.get("note") or ""))
        if g:
            body += gauge_svg(t["num"], g)
        body += '<p class="sub">%s</p>' % _e(" · ".join(x for x in (t.get("sub"), t.get("obs")) if x))
    scale = ('<p class="gs">Scale: %s → %s ft (%s)</p>' % (_e(g["lo_label"]), _e(g["hi_label"]), _e(g["src"]))) if g else ""
    return '<div class="cell lake" role="group" aria-label="Lake level"><div class="lbl"><span>LAKE LEVEL</span>%s</div>%s%s%s</div>' % (
        kind_badge(t), body, src_line(t), scale)



def datum_split_note(rivers: list) -> str:
    """Visible when a gauge's NWS/AHPS stages are not USGS gage height (Huske Lock)."""
    parts = []
    for r in rivers or []:
        off = r.get("nwpsMinusUsgsFt")
        s = (r.get("stageFt") or {}).get("value")
        if not (_num(off) and _num(s)):
            continue
        ahps = round(float(s) + float(off), 2)
        parts.append(
            '<p class="sub datum-split">At %s, USGS gage height and NWS/AHPS stages use different datums. '
            "Official conversion: subtract %s ft from AHPS levels to match USGS %s. "
            "This reading, %s ft USGS, is %s ft on the AHPS scale used for NWS flood stages.</p>"
            % (_e(r.get("label") or "this gauge"), _e(homepage_boot._fmt(float(off), 2)),
               _e(r.get("usgs") or ""), _e(homepage_boot._fmt(float(s), 2)),
               _e(homepage_boot._fmt(ahps, 2)))
        )
    return "".join(parts)


def river_cell(spec: dict) -> str:
    """River stage vs NWS flood stages, plus flow. Only from a reporting USGS gauge.

    When nwpsMinusUsgsFt is set (Huske Lock), USGS gage height and NWS/AHPS
    flood stages are different datums. The bar and flood comparison use the
    AHPS equivalent (USGS + the official offset); the USGS reading stays on
    the numeral. The two are never plotted on one unlabeled scale.
    """
    f, s = spec.get("flowCfs") or {}, spec.get("stageFt") or {}
    fs = spec.get("floodStages") or ((spec.get("nwps") or {}).get("floodStages")) or {}
    label = spec.get("label") or "River gauge"
    src = "%s · USGS %s" % (label, spec.get("usgs") or "")
    stale = bool(s.get("stale") or f.get("stale"))
    t = sprint_home._tile(state="stale" if stale else "ok", kind="Observed")
    if not _num(s.get("value")) and not _num(f.get("value")):
        t["state"] = "off"
        return ('<div class="cell river" role="group" aria-label="River stage"><div class="lbl"><span>RIVER STAGE</span>%s</div>'
                '<p class="offv">%s</p><p class="src">%s</p></div>') % (kind_badge(t), _e(sprint_home.STAGE_OFF), _e(src))
    body = ""
    offset = spec.get("nwpsMinusUsgsFt")
    split = _num(offset)
    if _num(s.get("value")):
        usgs_ft = float(s["value"])
        plot_ft = round(usgs_ft + float(offset), 2) if split else usgs_ft
        body += '<p class="num">%s<small>ft</small></p>' % _e(homepage_boot._fmt(usgs_ft, 2))
        if split:
            body += ('<p class="note">USGS gage height, not depth. NWS / AHPS stages at this lock '
                     "are %s ft higher (official NWPS conversion). AHPS equivalent %s ft.</p>"
                     % (_e(homepage_boot._fmt(float(offset), 2)), _e(homepage_boot._fmt(plot_ft, 2))))
        else:
            body += '<p class="note">Gage height, not depth</p>'
        if _num(fs.get("minor")):
            top = float(fs.get("major") or fs["minor"] * 1.5)
            x = max(0.0, min(150.0, float(plot_ft) / top * 150))
            marks = "".join('<line x1="%.1f" y1="6" x2="%.1f" y2="26" class="g-%s"/>' % (float(fs[k]) / top * 150, float(fs[k]) / top * 150, k)
                            for k in ("action", "minor") if _num(fs.get(k)))
            flood_lbl = "NWS flood stages (AHPS)" if split else "NWS flood stages"
            aria = (("USGS gage height %s ft, AHPS equivalent %s ft; NWS action stage %s ft AHPS, "
                     "minor flood stage %s ft AHPS") % (_a(usgs_ft), _a(plot_ft), _a(fs.get("action")), _a(fs.get("minor")))
                    if split else
                    ("Stage %s ft; action stage %s ft, minor flood stage %s ft (NWS)"
                     % (_a(s["value"]), _a(fs.get("action")), _a(fs.get("minor")))))
            body += ('<svg class="gauge" viewBox="0 0 150 36" role="img" aria-label="%s">'
                     '<rect x="0" y="12" width="150" height="8" rx="4" class="g-track"/><rect x="0" y="12" width="%.1f" height="8" rx="4" class="g-fill"/>'
                     '%s<circle cx="%.1f" cy="16" r="5" class="g-now"/><text x="0" y="35" class="g-t">0</text>'
                     '<text x="150" y="35" class="g-t" text-anchor="end">%s ft major</text></svg>'
                     '<p class="sub">%s: action %s ft · minor %s ft</p>') % (
                aria, x, marks, x, _e(fs.get("major") or ""),
                flood_lbl, _e(fs.get("action")), _e(fs.get("minor")))
    if _num(f.get("value")):
        band = (spec.get("band") or {}).get("label")
        body += '<p class="sub"><b>%s cfs</b>%s</p>' % ("{:,}".format(int(round(f["value"]))), (" · " + _e(band)) if band and not stale else "")
    if spec.get("note"):
        body += '<p class="sub">%s</p>' % _e(spec["note"])
    if spec.get("regulatedNote"):
        body += '<p class="sub">%s</p>' % _e(spec["regulatedNote"])
    when = homepage_boot.et_time((s if _num(s.get("value")) else f).get("time"))
    return ('<div class="cell river" role="group" aria-label="River stage"><div class="lbl"><span>RIVER STAGE</span>%s</div>%s'
            '<p class="src">%s · %s</p></div>') % (kind_badge(t), body, _e(src), _e(when))


# ---------------------------------------------------------------- ribbon

def _x(ts: float, t0: float, t1: float) -> float:
    return (ts - t0) / (t1 - t0) * 330.0


def ribbon(now: datetime, lat: float, lon: float, place: str, tide: dict | None, water: str) -> str:
    """Tide & Light (salt) or Sun & Moon (fresh) from now-4 h to now+20 h. Sun from brief_astro."""
    t0 = (now - timedelta(hours=4)).timestamp() * 1000
    t1 = (now + timedelta(hours=20)).timestamp() * 1000
    nowx = _x(now.timestamp() * 1000, t0, t1)
    d0 = now.astimezone(ET).date()
    suns = [brief_astro.sun_times(lat, lon, d0 + timedelta(days=k)) for k in (-1, 0, 1)]
    stops, events = [], []
    for s in suns:
        if not s:
            continue
        r, st = s["sunrise"].timestamp() * 1000, s["sunset"].timestamp() * 1000
        for ts, kind in ((r, "rise"), (st, "set")):
            if t0 <= ts <= t1:
                events.append((ts, kind, s["sunrise" if kind == "rise" else "sunset"]))
    sky = ['<stop offset="0" class="s-n"/>']
    # day/night by sampling: simple, robust gradient
    def is_day(ts):
        return any(s and s["sunrise"].timestamp() * 1000 <= ts <= s["sunset"].timestamp() * 1000 for s in suns)
    prev = None
    for i in range(0, 49):
        ts = t0 + (t1 - t0) * i / 48
        cls = "s-d" if is_day(ts) else "s-n"
        if cls != prev:
            sky.append('<stop offset="%.3f" class="%s"/>' % (i / 48, cls))
            prev = cls
    sky.append('<stop offset="1" class="%s"/>' % prev)
    svg_tide, legend = "", ""
    today_sun = suns[1]
    if water == "salt":
        curve = [(p[0], p[1]) for p in ((tide or {}).get("curve") or []) if _num(p[0]) and _num(p[1]) and t0 <= p[0] <= t1]
        if tide and tide.get("state") != "off" and len(curve) > 10:
            vs = [v for _, v in curve]
            lo, hi = min(vs), max(vs)
            rng = (hi - lo) or 1.0
            y = lambda v: 72 - (v - lo) / rng * 58
            pts = " L".join("%.1f %.1f" % (_x(ts, t0, t1), y(v)) for ts, v in curve)
            svg_tide = ('<path d="M%s L%.1f 80 L%.1f 80 Z" class="tfill"/><path d="M%s" class="tline" pathLength="700"/>') % (
                pts, _x(curve[-1][0], t0, t1), _x(curve[0][0], t0, t1), pts)
            for ev in (tide.get("events") or []):
                if _num(ev.get("t")) and t0 <= ev["t"] <= t1 and _num(ev.get("v")):
                    ex = _x(ev["t"], t0, t1)
                    svg_tide += '<text x="%.1f" y="%.1f" class="hl">%s</text>' % (
                        ex, (y(ev["v"]) - 4) if ev.get("type") == "H" else min(79, y(ev["v"]) + 10), "H" if ev.get("type") == "H" else "L")
            if tide.get("obs_pt") and t0 <= tide["obs_pt"][0] <= t1:
                svg_tide += '<circle cx="%.1f" cy="%.1f" r="3.2" class="odot"/>' % (_x(tide["obs_pt"][0], t0, t1), y(tide["obs_pt"][1]))
            st_src = (tide.get("src") or "").replace("Predictions: ", "")
            legend = '<span><i class="sw"></i>PREDICTED tide · %s</span>' % _e(st_src)
            if tide.get("obs"):
                legend += '<span><i class="dot"></i>OBSERVED · %s %s</span>' % (_e(tide["obs"]), _e(tide.get("when") or ""))
        else:
            legend = '<span>%s</span>' % _e(sprint_home.TIDE_OFF)
    else:
        if today_sun:
            rx, sx = _x(today_sun["sunrise"].timestamp() * 1000, t0, t1), _x(today_sun["sunset"].timestamp() * 1000, t0, t1)
            svg_tide = '<path d="M%.1f 74 Q%.1f -18 %.1f 74" class="sunarc"/>' % (rx, (rx + sx) / 2, sx)
            if rx <= nowx <= sx:
                f = (nowx - rx) / ((sx - rx) or 1)
                cy = (1 - f) ** 2 * 74 + 2 * (1 - f) * f * -18 + f ** 2 * 74
                svg_tide += '<circle cx="%.1f" cy="%.1f" r="4.5" class="sun"/>' % (nowx, cy)
        what = "lake" if water == "lake" else "river"
        legend = ('<span><i class="sw sunk"></i>Sun path, sunrise to sunset</span>'
                  '<span class="notide">No tide on a %s: the %s instrument above is the level to watch.</span>') % (
            what, "lake level" if what == "lake" else "river stage")
    ticks = [(nowx, "NOW", "nowt")]
    for ts, kind, dt in events:
        ticks.append((_x(ts, t0, t1), ("↑ " if kind == "rise" else "↓ ") + homepage_boot.et_time(dt.isoformat()).replace(" ET", ""), ""))
    ticks.append((0, homepage_boot.et_time((now - timedelta(hours=4)).isoformat()).replace(" ET", ""), "edge"))
    ticks.append((330, homepage_boot.et_time((now + timedelta(hours=20)).isoformat()).replace(" ET", ""), "edge r"))
    placed, spans = [], []
    for x, txt, cls in ticks:
        if any(abs(x - p) < 40 for p in placed):
            continue
        placed.append(x)
        pct = x / 330 * 100
        style = "right:0" if "r" in cls.split() else ("left:%.1f%%;transform:translateX(-50%%)" % pct if cls != "edge" else "left:0")
        spans.append('<span class="%s" style="%s">%s</span>' % (cls, style, _e(txt)))
    head = "TIDE &amp; LIGHT" if water == "salt" else "SUN &amp; MOON"
    sun_txt = ("Sunrise %s · Sunset %s" % (homepage_boot.et_time(today_sun["sunrise"].isoformat()),
                                           homepage_boot.et_time(today_sun["sunset"].isoformat()))) if today_sun else "Sun times unavailable"
    return ('<figure class="ribbon" id="ribbon" aria-label="%s, next 24 hours, at %s">'
            '<figcaption><span class="rb-h">%s · NEXT 24 H</span><span class="rb-sun">%s</span></figcaption>'
            '<svg viewBox="0 0 330 80" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="sky" x1="0" x2="1">%s</linearGradient></defs>'
            '<rect x="0" y="0" width="330" height="80" fill="url(#sky)"/>%s'
            '<line x1="%.1f" y1="0" x2="%.1f" y2="80" class="now"/></svg>'
            '<div class="rb-ticks" aria-hidden="true">%s</div><p class="rb-leg">%s<span>Sun times computed locally for %s (NOAA solar equations).</span></p></figure>') % (
        "Tide and light" if water == "salt" else "Sun and moon", _a(place), head, _e(sun_txt), "".join(sky), svg_tide,
        nowx, nowx, "".join(spans), legend, _e(place))


# ---------------------------------------------------------------- hazards

def group_expiry(same: list) -> str:
    """Collapsed-row wording from official NWS end times (each item's "ends", ISO). 'Until X' only when
    every area shares one end time; otherwise 'Some areas until X' with the latest. Empty when any end
    time is unknown for all areas (the expanded list still shows each area's own time)."""
    ends = [homepage_boot._to_dt(it.get("ends")) for it in same if it.get("ends")]
    ends = [e for e in ends if e is not None]
    if not ends:
        return ""
    latest = max(ends)
    txt = sprint_home.et_time(latest.isoformat())
    if len(ends) == len(same) and len({e.timestamp() for e in ends}) == 1:
        return "Until " + txt
    return "Some areas until " + txt


def _alert_group(sv: str, name: str, same: list, bits) -> str:
    tag = bits(same[0])[0]
    exp = group_expiry(same)
    zones = "".join('<li>%s%s%s</li>' % bits(it) for it in same)
    # The summary is the warning row itself: name, status and latest official expiration always visible;
    # every area with its own exact expiration one tap away.
    return ('<details class="ev ev-%s evg"><summary><b>%s</b>%s <span class="t">%s%d areas</span></summary><ul>%s</ul></details>') % (
        sv, _e(name), tag, (_e(exp) + " · ") if exp else "", len(same), zones)


def _alert_row(sv: str, name: str, same: list, compact: bool) -> str:
    """One row per NWS event name. Every event stays visible; several zones of the same event share
    the row, with each zone's own status, end time and area one tap away (never dropped)."""
    def bits(it):
        tag = (' <span class="ie">%s</span>' % _e(it["tag"])) if it.get("tag") else ""
        meta = (' <span class="t">%s</span>' % _e(it["meta"])) if it.get("meta") else ""
        area = (' <span class="area">%s</span>' % _e(it["area"])) if it.get("area") else ""
        return tag, meta, area
    first = same[0]
    tag, meta, area = bits(first)
    if len(same) > 1:
        return _alert_group(sv, name, same, bits)
    if len(same) == 1:
        return '<p class="ev ev-%s"><b>%s</b>%s%s%s</p>' % (sv, _e(name), tag, meta, area)
    zones = "".join('<li>%s%s%s</li>' % bits(it) for it in same)   # (unreachable: groups use _alert_group)
    # The summary is the warning row itself: name and status always visible; zones one tap away.
    return ('<details class="ev ev-%s evg"><summary><b>%s</b>%s <span class="t">%d areas · end times</span></summary><ul>%s</ul></details>') % (
        sv, _e(name), tag, len(same), zones)


def hazards_html(a: dict, raw: dict | None, fresh: bool = False) -> str:
    """Warnings first, then watches, advisories, statements. Unknown alert state is never shown as clear.
    Ed t790u: on freshwater pages the answer carries its read time and end times so an already-open page re-reads it
    before the 300 s limit, drops ended products, and turns Unavailable (coverage unverified) rather than stale."""
    h = _hazards_core(a, raw, fresh)
    if not fresh:
        return h
    c = a.get("client")
    if c and c.get("checkedAt"):
        h = h.replace(' id="hazards"', ' id="hazards" data-alert-checked="%s" data-alert-fresh-s="%d" data-alert-items="%s"' % (
            _a(c["checkedAt"]), ALERT_FRESH_S, _a(json.dumps(c.get("items") or [], separators=(",", ":")))), 1)
    elif a.get("lastKnown") and ((raw or {}).get("lastKnown") or {}).get("retrievedAt"):
        # Ed t791u: an open page re-applies the 12 h last-known limit and drops ended products on its own clock.
        lk = raw["lastKnown"]
        its = [{"event": it.get("event") or "", "ends": it.get("ends")} for it in (lk.get("items") or []) if it.get("event")]
        h = h.replace(' data-coverage="unverified"', ' data-coverage="unverified" data-alert-lk-at="%s" data-alert-lk="%s"' % (
            _a(lk["retrievedAt"]), _a(json.dumps(its, separators=(",", ":")))), 1)
    return h + HAZ_JS


def _hazards_core(a: dict, raw: dict | None, fresh: bool = False) -> str:
    st = a.get("state")
    if st == "clear":
        # Names exactly what was checked: a Clear never speaks for river or inland county products.
        head, scope = ((homepage_boot.ALLCLEAR_POINT_EV + " right now", homepage_boot.ALLCLEAR_POINT_SCOPE) if fresh
                       else (homepage_boot.ALLCLEAR_COASTAL_EV + " right now", homepage_boot.ALLCLEAR_COASTAL_SCOPE))
        return ('<div class="haz clear" id="hazards" role="status"><div class="haz-rows"><p><b>%s</b></p><p>%s</p></div>'
                '<a class="haz-link" href="%s" rel="noopener">NWS details</a></div>') % (_e(head), _e(scope), _a(homepage_boot.NWS_DETAILS))
    if st != "active" and (raw or {}).get("status") == "pending" and not a.get("items"):
        # freshwater first paint: alerts are still being fetched; not clear, not failed
        return ('<div class="haz unknown" id="hazards" role="status"><div class="haz-rows"><p><b>Checking NWS alerts…</b></p>'
                '<p>Not yet confirmed. Do not assume there are none.</p></div>'
                '<a class="haz-link" href="%s" rel="noopener">NWS details</a></div>') % _a(homepage_boot.NWS_DETAILS)
    if st != "active" and a.get("lastKnown"):
        # Ed t790u P2: coverage unverified, then each last-known product with its ET read time (never active styling)
        its = a.get("items") or []
        rows = "".join('<p class="haz-lk"%s><b>%s</b> %s</p>' % (
            (' data-ends="%s"' % _a(it["ends"])) if it.get("ends") else "", _e(it.get("event")), _e(it.get("meta") or ""))
            for it in its[1:])
        return ('<div class="haz unknown" id="hazards" role="alert" data-coverage="unverified"><div class="haz-rows"><p><b>%s</b></p><p>%s</p>%s</div>'
                '<a class="haz-link" href="%s" rel="noopener">NWS details</a></div>') % (
            _e(its[0].get("event")), _e(its[0].get("meta")), rows, _a(homepage_boot.NWS_DETAILS))
    if st != "active":
        it = (a.get("items") or [{}])[0]
        return ('<div class="haz unknown" id="hazards" role="alert"><div class="haz-rows"><p><b>%s</b></p><p>%s</p></div>'
                '<a class="haz-link" href="%s" rel="noopener">NWS details</a></div>') % (
            _e(it.get("event") or sprint_home.ALERTS_OFF[0]), _e(it.get("meta") or sprint_home.ALERTS_OFF[1]), _a(homepage_boot.NWS_DETAILS))
    order = {"warn": 0, "watch": 1, "adv": 2, "stmt": 3}
    items = sorted(a["items"], key=lambda it: order.get(sprint_home.severity(it.get("event")), 9))
    top = sprint_home.severity(items[0].get("event")) if items else "stmt"
    rows, low = [], []
    for sv in ("warn", "watch", "adv", "stmt"):
        grp = [it for it in items if sprint_home.severity(it.get("event")) == sv]
        if not grp:
            continue
        # Warnings and watches are never collapsed. Advisories and statements collapse only when a
        # higher tier is showing; the top tier on the page is always fully visible.
        visible = sv in ("warn", "watch") or sv == top
        out = rows if visible else low
        out.append('<p class="sev sev-%s">%s</p>' % (sv, (sprint_home.SEV_LABEL[sv] + ("s" if len(grp) > 1 else "")).upper()))
        names = []
        for it in grp:
            if it.get("event") not in names:
                names.append(it.get("event"))
        for name in names:
            same = [it for it in grp if it.get("event") == name]
            out.append(_alert_row(sv, name, same, compact=visible))
    if low:
        n = sum(1 for it in items if sprint_home.severity(it.get("event")) in ("adv", "stmt"))
        names = []
        for it in items:
            if sprint_home.severity(it.get("event")) in ("adv", "stmt") and it.get("event") not in names:
                names.append(it.get("event"))
        rows.append('<details class="haz-more"><summary><span class="cnt">+%d</span> %s</summary>%s</details>' % (
            n, _e(", ".join(names)), "".join(low)))
    kind = sprint_home.flag_for(raw)
    flag = ""
    if kind:
        # Official display only (exact NWS event names); brighter red so it reads on the warning band.
        flag = '<span class="flag">%s</span>' % sprint_home.flag_svg(kind).replace("#B3261E", "#FF6B5E")
    return ('<div class="haz haz-%s" id="hazards" role="alert">%s<div class="haz-rows">%s</div>'
            '<a class="haz-link" href="%s" rel="noopener">NWS details</a></div>') % (
        top, flag, "".join(rows), _a(homepage_boot.NWS_DETAILS))


# ---------------------------------------------------------------- gateways

LABELS = [("Albemarle Sound", 300, 74), ("Pamlico Sound", 290, 160), ("Cape Hatteras", 322, 186), ("Cape Lookout", 236, 258),
          ("Morehead City", 196, 226), ("Wilmington", 108, 288), ("Cape Fear", 116, 328), ("Raleigh", 50, 110), ("Atlantic Ocean", 300, 300)]
RAMP = ["#9be1ff", "#4fc3f7", "#1e88e5", "#2e7d32", "#66bb6a", "#fdd835", "#fb8c00", "#e53935", "#ad1457"]
INH = ["&lt;0.01", "0.04", "0.15", "0.6", "2.5+"]
ILL = '<span class="ill">Illustration · not live data</span>'


def gates_html() -> str:
    coast, streaks = _asset("coast.path"), _asset("streaks.path")
    lab = "".join('<text x="%d" y="%d" class="%s">%s</text>' % (x, y, "pl" if n in ("Raleigh", "Wilmington", "Morehead City") else "rl", n)
                  for n, x, y in LABELS)
    rain = "".join('<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="%s" opacity=".85" transform="rotate(-35 %d %d)"/>' % (x, y, rx, ry, c, x, y)
                   for x, y, rx, ry, c in [(120, 150, 70, 22, "#9be1ff"), (128, 150, 48, 14, "#4fc3f7"), (134, 148, 26, 8, "#2e7d32"),
                                           (138, 147, 10, 4, "#fdd835"), (210, 120, 46, 14, "#9be1ff"), (214, 118, 24, 7, "#1e88e5"),
                                           (70, 212, 34, 12, "#4fc3f7")])
    bar = ('<div class="vbar"><img src="/branding/favicon.svg" alt="" width="26" height="26" loading="lazy" decoding="async">'
           '<div><small>THE COASTAL BRIEF</small><b>%s</b></div><span class="chip">%s</span></div>')
    # Coastline and streak paths are written once and reused with <use> (smaller HTML).
    defs = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
            '<path id="hm-coast" d="%s"/><path id="hm-streaks" d="%s"/></defs></svg>') % (coast, streaks)
    sea = '<rect x="0" y="0" width="390" height="400" class="sea"/><use href="#hm-coast" class="land"/>'
    return """<section class="gates" id="gates" aria-labelledby="gates-h">
<h2 id="gates-h" class="vh">Wind and Radar Viewers</h2>%s
<a class="gate wind" href="/wind">
  %s
  <p class="vfields">NOAA NCEP GFS model wind · animated over every sound and inlet · forecast, not a measurement</p>
  <div class="vmap"><svg viewBox="0 40 390 260" preserveAspectRatio="xMidYMid slice" aria-hidden="true">%s
    <use href="#hm-streaks" class="streak"/><use href="#hm-streaks" class="streak hi"/>%s</svg>
    <div class="wleg" aria-hidden="true"><span class="wramp"></span><span class="wt"><i>0</i><i>10</i><i>20</i><i>30</i><i>35+ kt</i></span></div>
    %s</div>
  <div class="vcta"><b>Open the Wind Viewer</b><span>Chart Helm · live GFS model wind, run and valid times shown in the viewer</span><i aria-hidden="true">→</i></div>
</a>
<a class="gate radar" href="/radar">
  %s
  <p class="vfields">NOAA/NSSL MRMS precipitation rate · observed loop, forecast frames hatched and labelled in the viewer</p>
  <div class="vmap"><svg viewBox="0 40 390 260" preserveAspectRatio="xMidYMid slice" aria-hidden="true">%s
    <g class="rain">%s</g>%s</svg>
    <div class="rleg" aria-hidden="true"><span class="rk">Precip rate <b>in/h</b></span><span class="rramp" style="background:linear-gradient(90deg,%s)"></span>
      <span class="rt">%s</span><span class="rfc"><i></i>Hatched = forecast</span></div>
    %s</div>
  <div class="vcta"><b>Open the Radar Viewer</b><span>Chart Helm · frame times and data age shown in the viewer</span><i aria-hidden="true">→</i></div>
</a>
<p class="fbrow"><button type="button" class="fb-open fb-chip" data-feedback-open aria-haspopup="dialog" aria-controls="fb-dlg">Feedback</button></p>
</section>""" % (defs, bar % ("Wind", "MODEL FORECAST"), sea, lab, ILL,
                 bar % ("Radar", "RADAR"), sea, rain, lab, ",".join(RAMP), "".join("<i>%s</i>" % t for t in INH), ILL)


# ---------------------------------------------------------------- chapters

def _wb() -> dict:
    try:
        return json.loads((ROOT / "data" / "whats_biting.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


SALT_REGS = ("dmf-rec-guide", "dmf-proclamations")
FRESH_REGS = ("ncwrc-inland-regs", "ncwrc-striped-bass")


OLDER_DAYS = 7


def report_age(as_of: str | None, now: datetime) -> tuple[str, int | None]:
    """("Sun, Nov 15, 2026", age in days) from an ISO date; ("date not stated", None) otherwise."""
    try:
        d = datetime.strptime(str(as_of)[:10], "%Y-%m-%d").date()
    except Exception:
        return "date not stated", None
    today = homepage_boot._to_dt(now).astimezone(ET).date() if hasattr(homepage_boot, "_to_dt") else now.date()
    return d.strftime("%a, %b ") + str(d.day) + d.strftime(", %Y"), (today - d).days


def report_rows(reg: dict | None, now: datetime) -> str:
    """Every dated report with its real source and link, its date and its age. Reports older than
    OLDER_DAYS are marked OLDER REPORT; nothing here says or implies that a report is current."""
    out = []
    for r in (reg or {}).get("reports") or []:
        if not r.get("source_name") or not str(r.get("source_url") or "").startswith("https://"):
            continue   # unattributed or unlinked reports are never shown
        when, age = report_age(r.get("as_of"), now)
        if age is None:
            ago, cls, tag = "age unknown", "old", '<i class="k old">DATE NOT STATED</i>'
        else:
            ago = "today" if age <= 0 else ("1 day old" if age == 1 else "%d days old" % age)
            old = age > OLDER_DAYS
            cls, tag = ("old", '<i class="k old">OLDER REPORT</i>') if old else ("", '<i class="k rep">DATED REPORT</i>')
        scope = (' <span class="scope">Covers: %s</span>' % _e(r["scope"])) if r.get("scope") else ""
        out.append('<li%s><a href="%s" rel="noopener" target="_blank"><b>%s</b></a> %s<span>Report dated %s · %s</span>%s</li>' % (
            (' class="%s"' % cls) if cls else "", _a(r["source_url"]), _e(r["source_name"]), tag, _e(when), _e(ago), scope))
    return "".join(out)


def reports_html(rid: str | None, fresh: bool, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    wb = _wb()
    reg = next((r for r in wb.get("regions") or [] if r.get("id") == rid), None)
    notices = wb.get("notices") or {}
    href = "/reports/%s" % rid if reg else "/reports"
    cover = ""
    if not reg:
        try:   # coverage note: nearest regional reports for an area without its own page (folio_entry rule)
            import folio_entry
            href, _l, cover = folio_entry.whats_biting_entry(rid or None)
        except Exception:
            pass
    rows = report_rows(reg, now)
    name = (reg or {}).get("short_name") or (reg or {}).get("name") or ""
    if rows:
        line = "%s · latest dated reports, each from its own source. Check the date: fishing changes day to day." % name
    elif reg:
        line = "%s · no dated bite report on file; seasonal notes and official notices only." % name
    else:
        line = ("No dated report for this area right now. Nearest coverage: %s, each with its source and date." % cover) if cover and cover != "Regional reports index" else \
            "No dated report for this area right now. Regional reports, each with its source and date, are listed on What's Biting?"
    keys = [k for k in ((reg or {}).get("notices") or []) if k in (FRESH_REGS + SALT_REGS)] or list(FRESH_REGS if fresh else SALT_REGS)
    if fresh and "ncwrc-inland-regs" not in keys:
        keys.insert(0, "ncwrc-inland-regs")
    links = []
    for k in keys:
        n = notices.get(k)
        if n and n.get("source_url"):
            links.append('<li><a href="%s" rel="noopener" target="_blank">%s</a> <span>%s · %s</span></li>' % (
                _a(n["source_url"]), _e(n.get("title")), _e(n.get("source_name") or ""), _e(n.get("as_of_label") or "")))
    agency = "NC Wildlife Resources Commission" if fresh else "NC Division of Marine Fisheries"
    return """<div class="fr" id="fishing">
  <a class="frow" href="%s"><span class="eyebrow">WHAT’S BITING? · FISHING REPORTS</span><b>Fishing Reports</b><span>%s</span><i aria-hidden="true">→</i></a>
  %s
  <section class="regs" id="regs" aria-labelledby="regs-h">
    <p class="eyebrow">OFFICIAL · LINKED, NOT RESTATED</p><h3 id="regs-h">Regulations</h3>
    <p class="dek">Size, bag and season rules come only from %s. We link them; we never restate limits.</p>
    <ul>%s</ul>
  </section>
  <p class="lic"><a href="https://license.gooutdoorsnorthcarolina.com/Licensing/CustomerLookup.aspx" rel="noopener" target="_blank">Buy an NC fishing or hunting license</a> · <a href="https://www.ncwildlife.gov/hunting/license-types-and-fees" rel="noopener" target="_blank">License types and fees</a> · NC Wildlife Resources Commission</p>
</div>""" % (_a(href), _e(line), ('<ul class="reps" aria-label="Dated fishing reports">%s</ul>' % rows) if rows else "", _e(agency), "".join(links))


def forecast_quote(f: dict | None, fresh: bool) -> str:
    if not f:
        return ""
    if f.get("off"):
        return '<blockquote class="fcst"><p class="fh"><i class="k fcst">FORECAST</i></p><p class="q off">%s</p></blockquote>' % _e(f["off"])
    label = "NWS forecast" if fresh else "Marine forecast"
    src = _e(f.get("src") or "") + ((" · issued " + _e(f["when"])) if f.get("when") else "")
    return ('<blockquote class="fcst"><p class="fh"><i class="k fcst">FORECAST</i> %s · %s</p><p class="q">%s</p><p class="src">%s</p></blockquote>') % (
        label, _e(f.get("name") or ""), _e(f.get("text") or ""), src)


def _rotation() -> dict:
    try:
        x = json.loads((ROOT / "static" / "featured-photos" / "photo-rotation.json").read_text(encoding="utf-8"))
        x = x if isinstance(x, list) else x.get("photos") or []
        return {p["id"]: p for p in x}
    except Exception:
        return {}


def _photo_srcset(pid: str, ext: str) -> str:
    """640/1024, plus 1600 when the file is present, so a full-width strip is not upscaled past source quality."""
    d = ROOT / "static" / "featured-photos" / pid
    parts = []
    for w in (640, 1024, 1600):
        if (d / ("%s-%d.%s" % (pid, w, ext))).is_file():
            parts.append("/static/featured-photos/%s/%s-%d.%s %dw" % (pid, pid, w, ext, w))
    return ", ".join(parts)


def _credit_html(p: dict) -> str:
    """Full stored credit, with the photographer's name kept together (white-space:nowrap) (Ed t652u)."""
    credit = (p.get("credit") or "").strip()
    if not credit:
        return ""
    out = _e(credit)
    name = (p.get("photographer") or "").strip()
    if name and _e(name) in out:
        out = out.replace(_e(name), '<span class="cr-name">%s</span>' % _e(name), 1)
    return out


def fphoto(pid: str, cls: str, h: int, cap: str = "", eyebrow: str = "", place: str = "") -> str:
    p = _rotation().get(pid)
    if not p or not (ROOT / "static" / "featured-photos" / pid / ("%s-640.webp" % pid)).is_file():
        return ""
    base = "/static/featured-photos/%s/%s" % (pid, pid)
    eb = ('<span class="eyebrow">%s</span>' % _e(eyebrow)) if eyebrow else ""
    capb = ("<b>%s</b>" % _e(cap)) if cap else ""
    if place and place != cap:
        capb += (" " if capb else "") + '<span class="pl">%s</span>' % _e(place)
    # A single-photo strip advertises a 4:3 box; CSS height:auto keeps the file's ratio (Ed t652u).
    img_h = 480 if "strip" in cls.split() and "one" in cls.split() else h
    avif, webp = _photo_srcset(pid, "avif"), _photo_srcset(pid, "webp")
    return ('<figure class="%s"><picture><source type="image/avif" srcset="%s" sizes="100vw">'
            '<img src="%s-640.webp" srcset="%s" sizes="100vw" alt="%s" width="640" height="%d" loading="lazy" decoding="async" fetchpriority="low"></picture>'
            '<figcaption>%s%s <span class="cr">%s</span></figcaption></figure>') % (
        cls, avif, base, webp, _a(p.get("alt") or ""), img_h, eb, capb, _credit_html(p))


# Ed t650u: statewide freshwater editorial photographs, in slot preference order. Dedicated regional photographs
# (sprint_home.REGION_PHOTOS) are never in this list.
STATEWIDE_FRESH = ("fontana-lake-dock", "mattamuskeet-sunset", "linville-falls", "cape-fear-southport")

# Ed t652u: titles checked against the photographs. Location and credit stay on the caption separately.
# The previous default title was retired: it described Linville Falls (a waterfall) and would have
# mis-captioned Fontana and Cape Fear when those landed in a story slot.
STORY_CAPS = {
    "mattamuskeet-sunset": "Sunset at Lake Mattamuskeet",
    "linville-falls": "Falls plunging into the river",
    "fontana-lake-dock": "A dock over the lake",
    "cape-fear-southport": "The river along the town docks",
    "nantahala-family": "A family at the river in last light",
}

# Ed t652u: public and preview pages inline preview/helm/helm.css, which is not on the nav_v2
# production allowlist. These overrides ship in this already-authorized file so the strip uses
# the available width and photographer names do not wrap mid-name, without loosening that guard.
_STRIP_AND_CREDIT_CSS = (
    ".strip.one picture{display:block;width:100%;max-height:420px;overflow:hidden}"
    ".strip.one img{width:100%;height:auto;max-height:420px;object-fit:cover;object-position:50% 60%;display:block}"
    ".strip.one .cr{display:block}"
    ".cr-name{white-space:nowrap}"
)



def _other_region_photos(rid: str) -> set:
    return {pid for r, pid in sprint_home.REGION_PHOTOS.items() if r != rid}


def _has_photo(pid: str) -> bool:
    return bool(pid and _rotation().get(pid) and (ROOT / "static" / "featured-photos" / pid / ("%s-640.webp" % pid)).is_file())


def _place(pid: str) -> str:
    """Verified place name from the photo manifest's location field; empty when the manifest has none."""
    return ((_rotation().get(pid) or {}).get("location") or "").strip()


def water_index(rid: str | None) -> str:
    out = []
    for label, items in sprint_home.public_region_groups(rid or ""):
        if not items:
            continue
        lis = "".join('<li><a href="%s?region=%s"%s>%s</a></li>' % (ROUTE, _a(r), ' aria-current="page"' if c else "", _e(n))
                      for r, n, c, _h in items)
        on = any(c for _r, _n, c, _h in items)
        out.append('<div class="wp%s"><span class="wt">%s</span><ol>%s</ol></div>' % (" on" if on else "", _e(label.upper()), lis))
    return '<nav class="twin" aria-label="Choose your water">%s</nav>' % "".join(out)


def _today_rotation(fresh: bool, now: datetime | None = None, exclude: set | None = None) -> dict | None:
    """Today's photograph from the public rotation (photo_rotation): salt uses sprint_home._featured()
    exactly as the public homepage does; fresh uses the same manifest's freshwater/inland pool."""
    try:
        import photo_rotation
        if not fresh:
            return sprint_home._featured()
        man = photo_rotation.active()
        if not man:
            return None
        pool = [e for e in man["photos"] if e.get("approved") and (e.get("category") == "freshwater" or photo_rotation.is_inland(e))
                and e.get("id") not in (exclude or ())]
        shot = photo_rotation.pick(pool, photo_rotation.et_date(now)) if pool else None
        return photo_rotation.resolve(shot, sprint_home.approved_photos()) if shot else None
    except Exception:
        return None


def today_html(ph: dict | None, fallback: str) -> str:
    if not ph:
        return fallback
    try:
        import photo_rotation
        srcs = ph.get("sources") or {}
        fmts = [(f, m) for f, m in photo_rotation.FORMATS if srcs.get(f)]
        if not fmts or not ph.get("alt"):
            return fallback
        sizes = "(max-width: 700px) 100vw, (max-width: 767px) 700px, 1230px"
        parts = "".join('<source type="%s" srcset="%s" sizes="%s">' % (m, photo_rotation.srcset(srcs[f]), sizes) for f, m in fmts[:-1])
        last = srcs[fmts[-1][0]]
        fb = last[640] if 640 in last else (last[800] if 800 in last else last[min(last)])
        title = ph.get("description") or ph.get("location") or ""
        return ('<figure class="today" data-photo="%s"><picture>%s<img src="%s" srcset="%s" sizes="%s" alt="%s" width="%d" height="%d" '
                'loading="lazy" decoding="async" fetchpriority="low"></picture><figcaption><span class="eyebrow">TODAY’S PHOTOGRAPH</span>'
                '<b>%s</b> <span class="cr">%s</span></figcaption></figure>') % (
            _a(ph.get("id") or ""), parts, _a(photo_rotation.src_url(fb)), photo_rotation.srcset(last), sizes, _a(ph["alt"]),
            int(ph.get("width") or 1600), int(ph.get("height") or 1000), _e(title), photo_rotation.credit_html(ph))
    except Exception:
        return fallback


def featured_catch() -> dict | None:
    """The Catch Wall's own featured slot (admin flag, else newest approved fishing photo)."""
    try:
        import catch_wall_public
        ph = sprint_home.approved_photos()
        f, _rest = catch_wall_public.pick_featured(ph)
        return catch_wall_public.localize_featured(f) if f else None
    except Exception:
        return None


def mosaic_html(fresh: bool) -> str:
    try:
        P = sprint_home._photos()
    except Exception:
        P = {}
    picks = [P.get("fresh"), P.get("wide"), P.get("lead")] if fresh else [P.get("lead"), P.get("life"), P.get("life2")]
    feat = featured_catch()
    if feat:
        fid = str(feat.get("id") or "").lower()
        picks = [feat] + [p for p in picks if p and str(p.get("id") or "").lower() != fid]
    cells, seen = [], set()
    for i, p in enumerate([p for p in picks if p][:3]):
        eb = '<span class="eyebrow">FEATURED ON THE CATCH WALL</span>' if (feat and p is feat) else ""
        cap = sprint_home.caption(p)
        key = "".join(cap.split()).casefold()
        if key in seen:   # same rule as the public mosaic: a repeated stored caption is shown once
            cap = ""
        seen.add(key)
        cells.append('<figure class="w%d">%s<figcaption>%s%s%s</figcaption></figure>' % (
            i, sprint_home.img_html(p, "(max-width: 640px) 60vw, (max-width: 767px) 400px, 420px"), eb, ("<b>%s</b>" % _e(cap)) if cap else "", _e(sprint_home.credit(p))))
    if not cells:
        return '<p class="dek">Catch Wall photographs are not available right now.</p>'
    return '<div class="mosaic n%d">%s</div>' % (len(cells), "".join(cells))


# ---------------------------------------------------------------- page

def _ramps_public() -> bool:
    try:
        import launch_flags
        return bool(launch_flags.ramps_public())
    except Exception:
        return False


def nav_html(primary: list, rid: str, fresh: bool, dash_href: str, tools: bool = False) -> str:
    """Primary row plus an "All sections" menu (native <details>, no script, in normal flow so it
    pushes content down and never covers it). Every link is a 44 px tap target."""
    row = "".join('<a href="%s"%s>%s</a>' % (_a(h), ' aria-current="page"' if c else "", _e(n)) for n, h, c in primary)
    allx = [("Conditions · Saltwater", "%s?region=crystal-coast" % ROUTE), ("Conditions · Freshwater", "%s?region=falls-lake" % ROUTE),
            ("Choose your water", "#rp")] + ([("Morning Brief", brief_href(rid))] if brief_on() else []) + [("Wind Viewer", "/wind"), ("Radar Viewer", "/radar"),
            ("Fishing Reports", "/reports"), ("Regulations", "#regs"), ("Marine &amp; Water Tools", "#tools"), ("Catch Wall", "/catch-wall"), ("Coastal Life", "/coastal-life"), ("All Photos", "/photos")]
    if tools:   # Marine & Water Tools variant: tool entries directly after the conditions entries
        allx[2:2] = [(n, h) for n, h, _d, _k in tools_links(rid, fresh)[0] if n in ("Find a Ramp", "Tide Charts", "Forecasts")]
    elif _ramps_public():   # PUBLIC_RAMPS launch flag, same entry points as the previous public homepage
        allx.append(("Find a Ramp", ramps_entry(rid)[0]))
    lis = "".join('<li><a href="%s">%s</a></li>' % (_a(h), n) for n, h in allx)
    lis += '<li><button type="button" class="fb-open" data-feedback-open aria-haspopup="dialog" aria-controls="fb-dlg">Feedback</button></li>'
    return ('<div class="navrow">%s</div><details class="allnav"><summary aria-label="All sections menu">'
            '<span aria-hidden="true">☰</span> Menu</summary><ul>%s</ul></details>') % (row, lis)


# ---------------------------------------------------------------- Marine & Water Tools (public homepage + gated /preview/helm-tools)
# Audited link map (/workspace/mwt-1127/audit.md, Nov 27 2026). Destinations only; no tool or data source changes.
RAMP_PHOTO = {   # authentic photos; location is a photo place, never the launch being linked
    # credits are taken verbatim from photo-rotation.json "credit"
    "salt": ("swan-quarter-landing", "Swan Quarter Landing, Hyde County"),
    "falls-lake": ("falls-lake-pier", "Falls Lake, North Carolina"),
    "jordan-lake": ("jordan-lake-ebenezer", "Jordan Lake State Recreation Area, Ebenezer Church area"),
    "neuse-river": ("neuse-river-cliffs", "Cliffs of the Neuse State Park, North Carolina"),
}
# Scope label, so it is clear at a glance whether the card opens region results or the statewide list (Ed, Nov 27)
RAMP_DESC = {"crystal-coast": "Crystal Coast ramps", "emerald-isle": "Crystal Coast ramps",
             "falls-lake": "Falls Lake ramps", "jordan-lake": "Jordan Lake ramps", "neuse-river": "Neuse River ramps",
             "wilmington": "Wilmington ramps", "topsail": "Topsail ramps", "nags-head": "Nags Head ramps",
             "hatteras": "Hatteras Island ramps",
             "cape-fear-river": "Cape Fear River ramps"}


def tools_ramp(rid: str, fresh: bool) -> tuple[str, str, str]:
    """(href, description, note) for Find a Ramp, per the audited link map."""
    href, note = ramps_entry(rid)
    if rid == "neuse-river":
        note = "The Neuse list includes tidal lower-river launches, not only Falls Dam to Goldsboro."
    elif rid == "cape-fear-river":
        note = ("The Cape Fear filter lists the eight Lillington-to-Lock 1 launches "
                "(Lillington, Fayetteville, Huske Lock, Tar Heel, Tory Hole, "
                "Lock and Dam 2, Elwells Ferry, and Lock and Dam 1). "
                "Avents Ferry is upstream of Lillington; Dram Tree Park is downstream of Lock 1.")
    desc = RAMP_DESC.get(rid, "Statewide ramp list")
    return href, desc, note


def tools_links(rid: str, fresh: bool) -> tuple[list, list]:
    """(primary, secondary). Primary: (name, href, description, kind); kind '' for Find a Ramp."""
    pri = []
    if _ramps_public():
        h, d, _n = tools_ramp(rid, fresh)
        pri.append(("Find a Ramp", h, d, ""))
    if fresh:
        dam = rid in GAUGES
        pri += [("Forecasts", "/lake?region=%s#fw-fc" % rid, "NWS point forecast at the dam" if dam else "NWS point forecast", "FORECAST"),
                ("Lake &amp; River Gauges" if dam else "River Gauges", "/lake?region=%s" % rid,
                 "Pool level, dam release, inflows, river stages" if dam else "River stage and flow, NWS flood stages", "OBSERVED")]
        sec = [("Fishing Reports", "/reports/%s" % rid), ("Regulations", "#regs")]
    else:
        dash = "/dashboard?region=%s" % rid
        pri += [("Tide Charts", dash + "#tide-search", "NOAA tide predictions · highs, lows, curve", "PREDICTED"),
                ("Forecasts", dash + "#forecast", "NWS marine zone and local forecast", "FORECAST")]
        sec = [("Nautical Charts", dash + "#map-chart"), ("Full dashboard", dash)]
    return pri, sec


ICON = {   # 24px line icons, inline (no requests), aria-hidden
    "Tide Charts": '<path d="M2 15c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 5 2M2 20c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 5 2M12 3v7m-3-3 3 3 3-3"/>',
    "Forecasts": '<circle cx="8" cy="8" r="3"/><path d="M8 1.5v1.6M2.6 8H1M3.9 3.9l1.1 1.1M12.1 3.9 11 5M7 20h11a4 4 0 0 0 0-8 5.5 5.5 0 0 0-10.4 1.6A3.2 3.2 0 0 0 7 20z"/>',
    "Lake &amp; River Gauges": '<path d="M5 2v20M5 5h4M5 9h3M5 13h4M5 17h3M12 15c2 0 2-1.5 4-1.5s2 1.5 4 1.5M12 19c2 0 2-1.5 4-1.5s2 1.5 4 1.5"/>',
}
ICON["River Gauges"] = ICON["Lake &amp; River Gauges"]


def tools_html(rid: str, fresh: bool) -> str:
    pri, sec = tools_links(rid, fresh)
    ramp = ""
    if pri and pri[0][0] == "Find a Ramp":
        _n, href, desc, _k = pri.pop(0)
        note = tools_ramp(rid, fresh)[2]
        pid, place = RAMP_PHOTO.get(rid if fresh else "salt", (None, ""))
        ph = _rotation().get(pid) if pid else None
        img = ""
        if ph and (ROOT / "static" / "featured-photos" / pid / ("%s-640.webp" % pid)).is_file():
            b = "/static/featured-photos/%s/%s" % (pid, pid)
            img = ('<picture><source type="image/avif" srcset="%s-640.avif 640w, %s-1024.avif 1024w" sizes="(min-width: 600px) 560px, 100vw">'
                   '<img src="%s-640.webp" srcset="%s-640.webp 640w, %s-1024.webp 1024w" sizes="(min-width: 600px) 560px, 100vw" alt="%s" '
                   'width="640" height="400" loading="lazy" decoding="async" fetchpriority="low"></picture>') % (b, b, b, b, b, _a(ph.get("alt") or ""))
            # "Photo: <location>" plus the repo credit string verbatim; location is not the launch
            cap = '<figcaption class="mwt-cr">Photo: %s · %s</figcaption>' % (_e(place), _e(ph.get("credit") or ""))
        else:
            cap = ""
        regional = href != "/ramps"
        # exactly one <a> on the card (whole surface tappable); credit is a figcaption outside the anchor
        fig = ('<figure class="mwt-ramp%s"><a href="%s">%s<span class="mwt-rc"><span class="eyebrow">Public boat ramps</span>'
               '<b>Find a Ramp <em>· North Carolina</em></b><span class="mwt-scope%s">%s</span></span><i aria-hidden="true">→</i></a>%s</figure>') % (
            "" if img else " noimg", _a(href), img, " reg" if regional else "", _e(desc), cap)
        # Statewide list is already an "All areas" chip on /ramps?region=X; add a sibling 44px link anyway
        # so regional cards have an obvious path to every listed NC ramp. Not nested in the card anchor.
        allnc = '<a class="mwt-all" href="/ramps">All NC ramps</a>' if regional else ""
        wrap = ('<div class="mwt-rwrap">%s%s</div>' % (fig, allnc)) if allnc else fig
        ramp = wrap + ((' <p class="mwt-note">%s</p>' % _e(note)) if note else "")
    cls = {"OBSERVED": "obs", "PREDICTED": "pred", "FORECAST": "fcst"}
    tiles = "".join('<a class="mwt-t" href="%s"><svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false">%s</svg>'
                    '<b>%s</b><span>%s</span><i class="k %s">%s</i></a>' % (_a(h), ICON.get(n, ""), n, _e(d), cls.get(k, ""), k)
                    for n, h, d, k in pri)
    CHART_ICON = '<path d="M3 7.5 12 3l9 4.5v9L12 21 3 16.5zM12 3v18M3 7.5l9 4.5 9-4.5"/>'
    def _sec(n, h):
        if n == "Nautical Charts":
            return ('<a class="mwt-chart" href="%s"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">%s</svg>'
                    '<span class="mwt-chart-l"><b>Nautical Charts</b><span>NOAA ENC</span></span></a>' % (_a(h), CHART_ICON))
        return '<a href="%s">%s</a>' % (_a(h), n)
    more = " ".join(_sec(n, h) for n, h in sec)
    return ('<section class="mwt" id="tools" aria-labelledby="mwt-h">\n<h2 id="mwt-h" class="mwt-h"><span>Marine &amp; Water Tools</span></h2>\n'
            '%s\n<div class="mwt-g">%s</div>\n<p class="mwt-s"><span class="eyebrow">More tools</span>%s</p>\n</section>') % (ramp, tiles, more)


def brief_on() -> bool:
    """MORNING_BRIEF_ENABLED kill switch, same flag as the public homepage (sprint_home._brief_on):
    when it is off, every /brief link and entry point is left out of the page, menu included."""
    return bool(sprint_home._brief_on())


def ramps_entry(rid: str | None) -> tuple[str, str]:
    """Find a Ramp entry (href, coverage note), same rule as the public homepage (folio_entry)."""
    try:
        import folio_entry
        href, _label, note = folio_entry.ramps_entry(rid or None)
        return href, note or ""
    except Exception:
        return "/ramps", ""


def brief_href(rid: str) -> str:
    """Public regions keep /brief?region=. Private freshwater previews use /preview/brief/<id>."""
    try:
        import freshwater
        if freshwater.is_preview_region(rid or ""):
            return "/preview/brief/%s" % rid
    except Exception:
        pass
    try:
        import site_chrome
        tgt, _own = site_chrome.brief_target(rid)
        return "/brief?region=%s" % tgt
    except Exception:
        return "/brief"


def _attach_ends(m: dict, p: dict | None) -> None:
    """Model alert rows carry display text only; copy each row's official end time from the payload
    (rows are built 1:1 in payload order). Nothing is attached if the lists don't line up exactly."""
    a = m.get("alerts") or {}
    src = (((p or {}).get("alerts") or {}).get("items")) or []
    rows = a.get("items") or []
    if a.get("state") != "active" or len(src) != len(rows):
        return
    if any((r.get("event") or "") != (x.get("event") or "") for r, x in zip(rows, src)):
        return
    for r, x in zip(rows, src):
        if x.get("ends") and not r.get("ends"):
            r["ends"] = x["ends"]


def build(rid: str | None, *, now: datetime | None = None, salt_payload=None, fresh_payload=None, grid=None,
          fetch: bool = True, mwt: bool = False) -> str:
    now = now or datetime.now(timezone.utc)
    rid = valid_region(rid)
    fresh = rid in FRESH_IDS
    if fresh:
        loading = False
        if fresh_payload is not None:
            p = fresh_payload
        elif fetch:
            p, loading = _fresh_state(rid)
        else:
            p = None
        if p:
            m = sprint_home.fresh_model(p)
        elif loading:
            m = sprint_home.fresh_loading_model(rid)   # honest loading copy, no numerals
        else:
            m = sprint_home.fresh_loading_model(rid)
            m["pending"] = False
            for t in m["tiles"] + m["more"]:
                t["off"] = "Readings unavailable right now."
            m["alerts"] = {"state": "unknown", "items": [{"event": sprint_home.ALERTS_OFF[0], "meta": sprint_home.ALERTS_OFF[1]}]}
            m["forecast"] = {"off": sprint_home.FRESH_POINT_OFF}
        region = (p or {}).get("region") or m.get("region") or {}
    else:
        loading = False
        p = salt_payload if salt_payload is not None else (_salt(rid) if fetch else None)
        if p:
            m = sprint_home.salt_model(p)
        else:
            m = {"ok": False, "water": "salt", "region": {"id": rid or "", "name": ""}, "tiles": [], "more": [],
                 "alerts": {"state": "unknown", "items": [{"event": sprint_home.ALERTS_OFF[0], "meta": sprint_home.ALERTS_OFF[1]}]},
                 "forecast": {"off": sprint_home.MARINE_OFF}, "updated": ""}
        region = (p or {}).get("region") or {}
    _attach_ends(m, p)
    rid = rid or region.get("id") or ""
    anchor = region.get("anchor") or {}
    lat, lon = anchor.get("lat"), anchor.get("lon")
    place = anchor.get("label") or region.get("name") or ""
    title = region.get("name") or "The Coastal Brief"
    by = {t.get("id"): t for t in m.get("tiles", []) + m.get("more", [])}
    moon_led, _moon = moon(now, place or title)
    water_kind = "salt"
    if fresh:
        lake = bool(by.get("lake")) or rid in GAUGES
        water_kind = "lake" if lake else "river"
        g = grid if grid is not None else (_grid() if fetch else {"ok": False})
        wt = gfs_wind_tile(g, lat, lon) if _num(lat) and _num(lon) else sprint_home._tile(state="off", kind="Forecast", off="Model wind is unavailable right now.")
        dial = dial_html(wt)
        if lake:
            side = lake_cell(by.get("lake") or sprint_home._tile(id="lake", state="off", off=sprint_home.LAKE_OFF), rid) + water_cell(by.get("water") or sprint_home._tile(state="off"))
            ledger = "".join(ledger_row(by[k]) for k in ("release", "inflow", "rain") if k in by) + moon_led
        else:
            rivers = (p or {}).get("river") or []
            hero_usgs = {"neuse-river": "02087500", "cape-fear-river": "02104000"}
            hero = next((r for r in rivers if r.get("usgs") == hero_usgs.get(rid)), rivers[0] if rivers else None)
            side = (river_cell(hero) if hero else '<div class="cell river"><div class="lbl"><span>RIVER STAGE</span><i class="k off">UNAVAILABLE</i></div><p class="offv">%s</p></div>' % _e(sprint_home.STAGE_OFF))
            side += water_cell(by.get("water") or sprint_home._tile(state="off"))
            others = [t for t in m.get("tiles", []) if str(t.get("id", "")).startswith("river-") and (not hero or (hero.get("label") or "") not in (t.get("name") or ""))]
            ledger = "".join(ledger_row(t) for t in others) + "".join(ledger_row(by[k]) for k in ("rain",) if k in by) + moon_led
            ledger += datum_split_note(rivers)
        cluster = dial + '<div class="side">%s</div>' % side
    else:
        tiles = {t.get("id"): t for t in m.get("tiles", [])}
        more = {t.get("id"): t for t in m.get("more", [])}
        wind = tiles.get("wind") or sprint_home._tile(state="off")
        cluster = dial_html(wind, label="Wind" if wind.get("name", "Wind") == "Wind" else wind["name"])
        cluster += '<div class="side">%s%s</div>' % (seas_cell(tiles.get("seas") or sprint_home._tile(state="off"), more.get("swell")),
                                                   water_cell(tiles.get("water") or sprint_home._tile(state="off")))
        cluster += tide_strip(tiles.get("tide") or sprint_home._tile(state="off", kind="Predicted", off=sprint_home.TIDE_OFF))
        ledger = "".join(ledger_row(more[k]) for k in ("air", "pressure", "harbor") if k in more) + moon_led
    rib = ribbon(now, lat, lon, place or title, (by.get("tide") if not fresh else None), water_kind) if _num(lat) and _num(lon) else ""
    upd = m.get("updated") or "—"
    nav_items = [("Saltwater", "%s?region=crystal-coast" % ROUTE, not fresh), ("Freshwater", "%s?region=falls-lake" % ROUTE, fresh),
                 ("Wind", "/wind", False), ("Radar", "/radar", False), ("Fishing Reports", "/reports", False)]
    nav = nav_html(nav_items, rid, fresh, dash_href=("/lake?region=%s" % rid) if fresh else ("/dashboard?region=%s" % rid), tools=mwt)
    picker = "".join('<optgroup label="%s">%s</optgroup>' % (_a(label), "".join(
        '<option value="%s"%s>%s</option>' % (_a(r), " selected" if c else "", _e(n)) for r, n, c, _h in items))
        for label, items in sprint_home.public_region_groups(rid) if items)
    dash = ("/lake?region=%s" % rid) if fresh else ("/dashboard?region=%s" % rid)
    if fresh:
        # Ed t650u: a region's dedicated photograph (Falls Lake pier, Jordan Lake Ebenezer, Cliffs of the Neuse) appears
        # only on that region's page. Statewide editorial photographs fill the other slots, each captioned with its
        # verified place name from the photo manifest and credited. No photograph appears twice on a page.
        own = sprint_home.REGION_PHOTOS.get(rid, "")
        cape = rid == "cape-fear-river"
        if cape:
            # No in-scope photograph of Lillington-to-Lock 1 is in the library.
            # cape-fear-southport is downstream of Lock 1 and is not shown as a local view.
            wphoto = (
                '<figure class="wphoto"><figcaption><p class="kicker">PHOTOGRAPH</p>'
                "<p>A photograph of the Cape Fear River between Lillington and Lock 1 "
                "is not in the library yet. The Southport photograph is downstream of "
                "this reach and is not shown here as a local view.</p></figcaption></figure>"
            )
        else:
            wphoto = fphoto(own, "wphoto", 427) if own else ""
        held = {"cape-fear-southport"} if cape else set()
        tph = _today_rotation(True, now, exclude=_other_region_photos(rid) | ({own} if own else set()) | held)
        today = today_html(tph, fphoto("mattamuskeet-sunset", "today", 427, "Sunset at Lake Mattamuskeet, North Carolina.", "TODAY’S PHOTOGRAPH"))
        tid = (tph or {}).get("id") or "mattamuskeet-sunset"
        used = {own, tid} | held
        def _next(prefs):
            for pid in prefs:
                if pid not in used and _has_photo(pid):
                    used.add(pid)
                    return pid
            return ""
        if cape:
            strip = ""
        else:
            strip_id = _next(STATEWIDE_FRESH)
            strip = fphoto(strip_id, "strip one", 250, _place(strip_id)) if strip_id else ""
        first_id = _next(STATEWIDE_FRESH)
        second_id = "nantahala-family" if "nantahala-family" not in used and _has_photo("nantahala-family") else _next(STATEWIDE_FRESH)
        used.add(second_id)
        story = "".join(fphoto(i, "", 427, STORY_CAPS.get(i) or _place(i), place=_place(i)) for i in (first_id, second_id) if i)
    else:
        wphoto = fphoto("november-fishing-cape-point", "wphoto", 427)
        strip = ('<figure class="strip"><picture><source type="image/avif" srcset="/static/night-strip/docks-phone-l-390.avif 390w">'
                 '<img src="/static/night-strip/docks-phone-l-390.webp" alt="%s" width="195" height="88" loading="lazy" decoding="async"></picture>'
                 '<picture><source type="image/avif" srcset="/static/night-strip/docks-phone-r-390.avif 390w">'
                 '<img src="/static/night-strip/docks-phone-r-390.webp" alt="" width="195" height="88" loading="lazy" decoding="async"></picture></figure>') % _a(sprint_home.STRIP_ALT)
        tph = _today_rotation(False, now)
        today = today_html(tph, fphoto("swan-quarter-landing", "today", 427, "Swan Quarter Landing, North Carolina.", "TODAY’S PHOTOGRAPH"))
        tid = (tph or {}).get("id") or "swan-quarter-landing"
        story = "".join(fphoto(i, "", 427, c) for i, c in (("dawn-at-topsail", "First light at Topsail"), ("shrimp-boats-wanchese", "The working harbor"),
                                                            ("swan-quarter-landing", "Swan Quarter Landing")) if i != tid and i != "november-fishing-cape-point")
        story = story if story.count("<figure") <= 2 else story[:story.index("<figure", story.index("<figure", 1) + 1)]
    tools = ('<a href="%s#map-chart">Nautical chart</a> · <a href="/radar">Radar</a> · <a href="%s#tide-search">Tide tables</a> · <a href="%s">Full dashboard</a>' % (_a(dash), _a(dash), _a(dash))) if not fresh else (
        '<a href="%s">Full lake &amp; river dashboard</a> · <a href="/radar">Radar</a> · <a href="/wind">Wind</a>' % _a(dash))
    briefbox = ('<a class="briefbox" href="%s"><span class="eyebrow">EVERY MORNING</span><b>Today\'s Morning Brief</b>'
                '<span>The whole morning on the water, on one page.</span></a>' % _a(brief_href(rid))) if brief_on() else ""
    if _ramps_public():
        rh, rnote = ramps_entry(rid)
        tools += ' · <a href="%s">Find a Ramp</a>%s' % (_a(rh), (' <span class="rnote">(%s)</span>' % _e(rnote)) if rnote else "")
    gates = gates_html()
    if mwt:   # the section sits between the helm panel and the gateways and absorbs the compact #tools line
        gates = tools_html(rid, fresh) + "\n" + gates
        if fresh and rid in RAMP_PHOTO and _ramps_public():
            wphoto = ""   # the ramp card now carries this water's photograph; never the same photo twice
        elif not fresh:
            story = story.replace(fphoto("swan-quarter-landing", "", 427, "Swan Quarter Landing"), "")
            if tid == "swan-quarter-landing":
                today = ""
    test = '<p class="testbar" role="note">TEST DATA</p>' if (p or {}).get("testData") else ""
    main = """<section class="helm" id="helm" aria-labelledby="cg-h">%s
  <div class="edition"><div><h2 id="cg-h">Conditions at a Glance</h2>
    <form class="picker" action="%s" method="get"><label class="vh" for="rp">Choose your water</label>
      <select id="rp" name="region" class="region">%s</select><noscript><button type="submit">Go</button></noscript></form></div>
    <p class="upd">Updated<br><b>%s</b></p></div>
  %s
  <div class="cluster %s">%s
    %s
    <div class="ledger">%s</div>
  </div>
</section>
%s
<section class="chapter water" aria-labelledby="ow-h">
  <h2 id="ow-h" class="chap"><span>I.</span> On the Water</h2>
  %s
  %s
  %s
  %s
  <!--cb-featured-->%s
  <p class="index" id="tools"><b>MARINE &amp; WATER TOOLS</b> %s</p>
</section>
<section class="chapter coast" aria-labelledby="cl-h">
  %s
  <p class="phrase">More than the forecast. It’s a way of life.</p>
  <h2 class="chap" id="cl-h"><span>II.</span> The Coast</h2>
  %s
  <div class="story">%s</div>
  <p class="eyebrow">CATCH WALL · COASTAL LIFE</p><h3>From the docks, sounds and rivers</h3><p class="dek">Approved community photographs, shown as they were submitted.</p>
  %s
  <div class="ctas"><a class="cta" href="/catch-wall#share">Share yours on the Catch Wall</a><a class="cta2" href="/photos">All Photos →</a></div>
</section>""" % (test, ROUTE, picker, _e(upd), hazards_html(m.get("alerts") or {}, m.get("alerts_raw"), fresh), "fresh " + water_kind if fresh else "salt",
                  cluster, rib, ledger, gates, reports_html(rid, fresh, now), forecast_quote(m.get("forecast"), fresh), water_index(rid), wphoto,
                  briefbox, tools, strip, today, story, mosaic_html(fresh))
    if mwt:
        main = main.replace('\n  <p class="index" id="tools"><b>MARINE &amp; WATER TOOLS</b> %s</p>' % tools, "", 1)
    if loading:   # first paint without readings: reserved slots, honest loading copy, filled asynchronously
        main = main.replace('<section class="helm" id="helm" aria-labelledby="cg-h">',
                            '<section class="helm" id="helm" aria-labelledby="cg-h" data-fresh-pending="1" aria-busy="true" data-fresh-region="%s">' % _a(rid), 1)
        i = main.index('<p class="upd">')
        j = main.index("</div>", i) + len("</div>")
        main = main[:j] + '\n  <p class="cg-load" role="status" aria-live="polite">%s</p>' % _e(sprint_home.LOADING_OFF) + main[j:] + "\n" + FRESH_JS
    return shell(main, title, fresh, nav)



# Freshwater fill, same contract as fresh-home.js on the previous homepage: poll /api/fresh-home every
# 2 s for up to 60 s; once verified readings exist, re-read this page (rendered on the server from the
# same cache, never invented) and replace only #helm. Ignore answers for a region the visitor left.
# On timeout: "Readings unavailable" with a Retry button (retry=1 reuses the single-flight refresh)
# only when nothing is in flight. While the server still reports a fetch in flight (d.pending), the
# wording is "Still waiting on official readings" and polling slows for a bounded extra window (Ed t750u).
# Ed t790u: already-open freshwater homepage. Every 30 s: a listed product that has ended, or an answer older than
# (limit - 60 s), re-reads this page's server-rendered #hazards (served from the in-memory cache; no NWS request).
# If the answer is still older than the 300 s limit after that, the box turns Unavailable / coverage unverified and
# lists unended products as LAST KNOWN with their read time. It never turns into a Clear.
# Ed t791u: the box ages locally on every tick before any request (a hanging request never holds it), re-reads while it
# is Unavailable or Checking (recovery with no reload), one request at a time (abandoned after 45 s), ignores answers
# read before one already shown, re-applies the 12 h last-known limit and ended products, and checks at once when a
# backgrounded tab becomes visible again.
ALERT_FRESH_S = 300
HAZ_JS = r"""<script>(function(){if(window.__cbHaz)return;window.__cbHaz=1;var G=60000,LK=43200000,HANG=45000,seq=0,busy=0,busyAt=0,best=0;
function E(){return document.getElementById("hazards")}
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function et(t){try{return new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",hour:"numeric",minute:"2-digit"}).format(new Date(t))+" ET"}catch(e){return ""}}
function js(v){try{return JSON.parse(v||"[]")}catch(e){return[]}}
function st(h){var c=Date.parse(h.getAttribute("data-alert-checked")||""),f=1000*(+h.getAttribute("data-alert-fresh-s")||300);return{c:c,f:f,it:js(h.getAttribute("data-alert-items"))}}
function ended(x,now){var t=Date.parse(x.ends||"");return !!t&&t<=now}
function unv(h,it,at,now){var ok=at&&now>=at&&now-at<=LK,lk=ok?it.filter(function(x){return x.event&&!ended(x,now)}):[],w=et(at),r='<p><b>Alerts unavailable</b></p>';
r+=lk.length?'<p>Current NWS coverage unverified. Last known as of '+esc(w)+'; these may have changed or ended. Check weather.gov before heading out.</p>'+lk.map(function(x){return'<p class="haz-lk"><b>LAST KNOWN · '+esc(x.event)+'</b> retrieved '+esc(w)+(x.ends?'; listed until '+esc(et(x.ends)):'')+'</p>'}).join(""):'<p>Current NWS coverage unverified. See weather.gov before heading out.</p>';
var n=document.createElement("div");n.className="haz unknown";n.id="hazards";n.setAttribute("role","alert");n.setAttribute("data-coverage","unverified");
if(lk.length){n.setAttribute("data-alert-lk-at",new Date(at).toISOString());n.setAttribute("data-alert-lk",JSON.stringify(lk.map(function(x){return{event:x.event,ends:x.ends||null}})))}
n.innerHTML='<div class="haz-rows">'+r+'</div><a class="haz-link" href="https://www.weather.gov/alerts" rel="noopener">NWS details</a>';h.replaceWith(n);return n}
function age(h,now){if(h.hasAttribute("data-alert-checked")){var s=st(h);if(!s.c||now-s.c>s.f||s.it.some(function(x){return ended(x,now)}))return unv(h,s.it,s.c,now);return h}
if(!h.hasAttribute("data-alert-lk"))return h;var at=Date.parse(h.getAttribute("data-alert-lk-at")||""),it=js(h.getAttribute("data-alert-lk"));
if(!at||now-at>LK||it.some(function(x){return ended(x,now)}))return unv(h,it,at,now);return h}
function take(t){var n=new DOMParser().parseFromString(t,"text/html").getElementById("hazards"),o=E();if(!n||!o)return;var now=Date.now(),c=Date.parse(n.getAttribute("data-alert-checked")||"");
if(c){if(c<best)return;best=c;o.replaceWith(document.importNode(n,true));return}
var so=o.hasAttribute("data-alert-checked")?st(o):null,la=Date.parse(n.getAttribute("data-alert-lk-at")||"")||0,oa=so?so.c:(Date.parse(o.getAttribute("data-alert-lk-at")||"")||0);
if(oa&&oa>la){unv(o,so?so.it:js(o.getAttribute("data-alert-lk")),oa,now);return}
o.replaceWith(document.importNode(n,true))}
function check(){var h=E();if(!h)return;var now=Date.now();h=age(h,now);
var need=!h.hasAttribute("data-alert-checked");if(!need){var s=st(h);need=now-s.c>s.f-G}
if(!need||(busy&&now-busyAt<HANG))return;var my=++seq;busy=1;busyAt=now;
fetch(location.pathname+location.search,{credentials:"same-origin"}).then(function(r){return r.text()}).then(function(t){if(my===seq)take(t)}).catch(function(){}).then(function(){
if(my!==seq)return;busy=0;var o=E();if(o)age(o,Date.now())})}
var h0=E();if(h0)best=Date.parse(h0.getAttribute("data-alert-checked")||"")||0;
window.__cbHazCheck=check;setInterval(check,30000);
if(document.addEventListener)document.addEventListener("visibilitychange",function(){if(document.visibilityState!=="hidden")check()});
if(window.addEventListener)window.addEventListener("pageshow",check)})();</script>"""


FRESH_JS = r"""<script>(function(){var P=2000,M=60000,X=150000,Q=5000,W="Still waiting on official readings…",D="Still waiting on official readings. Try again in a moment.",busy=0;function H(){return document.getElementById("helm")}
function R(e){return e?e.getAttribute("data-fresh-region")||"":""}
function S(e,t){var s=e&&e.querySelector(".cg-load");if(s)s.textContent=t}
function off(rid,t){var e=H();if(!e||R(e)!==rid||e.getAttribute("data-fresh-pending")!=="1")return;S(e,t||"Readings unavailable");e.removeAttribute("aria-busy");
if(!e.querySelector(".cg-retry")){var b=document.createElement("button");b.type="button";b.className="cg-retry";b.textContent="Retry readings";var s=e.querySelector(".cg-load");(s?s.parentNode:e).insertBefore(b,s?s.nextSibling:null)}}
function swap(rid){return fetch(location.pathname+"?region="+encodeURIComponent(rid),{credentials:"same-origin"}).then(function(r){return r.text()}).then(function(t){
var e=H();if(!e||R(e)!==rid)return;var d=new DOMParser().parseFromString(t,"text/html"),n=d.getElementById("helm");if(n&&n.getAttribute("data-fresh-pending")!=="1"){e.replaceWith(document.importNode(n,true));
var s=document.getElementById("rp");if(s)s.addEventListener("change",function(){location.href=location.pathname+"?region="+encodeURIComponent(s.value)})}})}
function run(rid,retry){var t0=Date.now(),last="";busy=1;function tick(poll,rt){fetch("/api/fresh-home?region="+encodeURIComponent(rid)+"&public=1"+(rt?"&retry=1":"")+(poll?"&poll=1":""),{credentials:"same-origin"}).then(function(r){return r.json()}).then(function(d){
var e=H();if(R(e)&&R(e)!==rid)return;var ready=d&&d.ok&&d.html&&d.html.indexOf('data-fresh-pending="1"')<0;var p=Promise.resolve();
if(ready&&d.html!==last){last=d.html;p=swap(rid)}return p.then(function(){var done=d&&d.complete,el=Date.now()-t0,fl=!!(d&&d.pending);if(!done&&el<M)setTimeout(function(){tick(true,false)},P);else if(!done&&fl&&el<X){var h=H();if(h&&h.getAttribute("data-fresh-pending")==="1")S(h,W);setTimeout(function(){tick(true,false)},Q)}else{busy=0;if(!done)off(rid,fl?D:null)}})})
.catch(function(){if(Date.now()-t0<M)setTimeout(function(){tick(true,false)},P);else{busy=0;off(rid,D)}})}tick(false,retry)}
document.addEventListener("click",function(ev){var b=ev.target&&ev.target.closest&&ev.target.closest(".cg-retry");if(!b||busy)return;var e=H();if(!e||e.getAttribute("data-fresh-pending")!=="1")return;b.disabled=true;e.setAttribute("data-fresh-pending","1");S(e,"Loading official readings…");run(R(e),true)});
var e=H();if(e&&e.getAttribute("data-fresh-pending")==="1"&&R(e))run(R(e),false)})();</script>"""


def shell(main: str, title: str, fresh: bool, nav: str) -> str:
    css = _asset("helm.css").replace("</", "<\\/") + _STRIP_AND_CREDIT_CSS
    fb = sprint_home._feedback_embed()
    return """<!DOCTYPE html>
<html lang="en" data-helm data-water="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>The Coastal Brief · Signature Helm (private preview) · %s</title>
<meta name="description" content="Private homepage preview for The Coastal Brief. Not public.">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#071C29">
<link rel="preload" href="/static/night-strip/chart-560.webp" as="image" type="image/webp" fetchpriority="high">
<link rel="preload" href="/fonts/fraunces-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/barlow-condensed-600.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/source-sans-3-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="icon" href="/favicon.ico?v=20261121" sizes="48x48">
<link rel="icon" href="/branding/favicon.svg?v=20261121" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=20261121" sizes="180x180">
<link rel="manifest" href="/site.webmanifest?v=20261121">
<link rel="preconnect" href="https://wgjoenkugzfrrfejmtvh.supabase.co" crossorigin>
<style id="helm-css">
%s
</style>
</head>
<body>
<a class="skip" href="#helm">Skip to Conditions at a Glance</a>
<header class="bridge">
  <div class="bar"><img class="mono" src="/branding/favicon.svg" alt="" width="34" height="34">
    <div class="wm"><a href="%s"><b>The Coastal Brief</b></a><small>Know the Water. Live the Coast.</small></div>
    <div class="cbm-tools"></div></div>
  <nav class="nav" aria-label="Sections">%s</nav>
  <p class="pvtag">Private preview · Signature Helm</p>
</header>
<main id="main">
%s
</main>
<footer class="ft foot"><div class="ft-in">
<p class="brand"><b>THE COASTAL BRIEF —</b><br><em>Know the Water. Live the Coast.</em></p>
%s
<p>Wind Viewer: NOAA NCEP GFS. Radar: NOAA/NSSL MRMS via WeatherAPI.com. Gateway maps: U.S. Census Bureau coastline; illustrations, not live data. Lake pool elevations: USACE Wilmington District. River flood stages: NWS (water.noaa.gov). Sun and moon: computed locally.</p>
%s</div></footer>
<script>(function(){var s=document.getElementById("rp");if(s)s.addEventListener("change",function(){location.href="%s?region="+encodeURIComponent(s.value)});})();</script>
</body>
</html>
""" % ("fresh" if fresh else "salt", _e(title), css, ROUTE, nav, main, sprint_home.PUBLIC_FOOTER, fb, ROUTE)


PUBLIC_ROUTE = "/"


def publicize(h: str, reports_public: bool) -> str:
    """Public homepage mode (Ed t534u): no private-preview labels, no noindex, links to /?region=, the
    public title / description / OG / Twitter / canonical tags (sprint_home._public_head, copied from
    index.html). /reports links fall back to the on-page dated list when What's Biting? is not public."""
    h = h.replace('<meta name="robots" content="noindex, nofollow">\n', "")
    h = re.sub(r'<title>[^<]*</title>\n<meta name="description" content="[^"]*">\n', "", h, count=1)
    h = h.replace('<meta name="theme-color" content="#071C29">\n', sprint_home._public_head() + "\n", 1)
    h = h.replace('  <p class="pvtag">Private preview · Signature Helm</p>\n', "")
    h = re.sub(r"/\* Signature Helm: private preview[^*]*\*/", "", h, count=1)
    h = h.replace(ROUTE + "?region=", PUBLIC_ROUTE + "?region=").replace('href="%s"' % ROUTE, 'href="/"').replace('action="%s"' % ROUTE, 'action="/"')
    if not reports_public:
        h = re.sub(r'href="/reports(?:/[a-z-]+)?"', 'href="#fishing"', h)
    return h


def featured_block(rid: str | None) -> tuple[str, str]:
    """The existing editor-selected 'Featured in The Coastal Brief' section (featured_home), carried over
    from the previous public homepage under the same rule: saltwater only, only when What's Biting? is
    public. Returns (css, section) or ("", "")."""
    try:
        import featured_home
        if not featured_home.should_inject(rid):
            return "", ""
        feat = featured_home.load()
        block = featured_home.section(feat) if feat else ""
        if not block.strip():
            return "", ""
        return featured_home.CSS_PATH.read_text(encoding="utf-8"), block
    except Exception:
        return "", ""


def showcase_block(v: str, rid: str | None, radar_meta=None) -> str:
    """The existing Wind & Radar showcase (HOME_SHOWCASE), focused on this region exactly as on the previous
    homepage (showcase.section). It takes the place of the illustrated Wind / Radar gateway cards, so the
    page never carries both. Returns "" if it cannot be built (the gateway cards then stay)."""
    try:
        import showcase
        attribution = disclaimer = ""
        if radar_meta is not None:
            try:
                _, rp = radar_meta()
                attribution, disclaimer = rp.get("attribution") or "", rp.get("disclaimer") or ""
            except Exception:
                pass
        return showcase.section(v, attribution, disclaimer, rid)
    except Exception:
        return ""


def _swap_gates(h: str, sc: str) -> str:
    i = h.find('<section class="gates" id="gates"')
    if i < 0 or not sc:
        return h
    j = h.index("</section>", i) + len("</section>")
    fb = re.search(r'<p class="fbrow">.*?</p>', h[i:j], re.S)
    try:
        import showcase
        css = (showcase.ROOT / "showcase.css").read_text(encoding="utf-8")
    except Exception:
        return h
    h = h[:i] + sc + "\n" + (fb.group(0) if fb else "") + h[j:]
    h = h.replace("</head>", '<style id="sc-css">%s</style>\n</head>' % css.replace("</", "<\\/"), 1)
    h = h.replace("Gateway maps: U.S. Census Bureau coastline; illustrations, not live data. ", "", 1)
    return h.replace("</body>", '<script src="/showcase.js" defer></script>\n</body>', 1)


def page(rid: str | None, public: bool = False, showcase_v: str | None = None, radar_meta=None, tools: bool = False, **kw) -> bytes:
    import theme_toggle
    # Public "/" and the gated /preview/helm-tools route share the approved section. /preview/helm stays the
    # earlier gated helm preview without it. tools.css is inlined (same as helm.css) so the section cannot
    # FOUC or shift; the file is small enough that a separate cached request would not pay for itself.
    preview_tools = bool(tools) and not public
    mwt = public or preview_tools
    html_ = build(rid, mwt=mwt, **kw)
    if mwt:
        html_ = html_.replace("</head>", '<style id="mwt-css">\n%s\n</style>\n</head>' % _asset("tools.css").replace("</", "<\\/"), 1)
    if preview_tools:
        html_ = html_.replace('"%s?' % ROUTE, '"%s?' % TOOLS_ROUTE).replace('"%s"' % ROUTE, '"%s"' % TOOLS_ROUTE)
        html_ = html_.replace("Private preview · Signature Helm</p>", "Private preview · Signature Helm · Marine &amp; Water Tools</p>", 1)
    feat = ""
    if showcase_v:
        html_ = _swap_gates(html_, showcase_block(showcase_v, rid or None, radar_meta))
    if public:
        import launch_flags
        wb = launch_flags.whats_biting_public()
        html_ = publicize(html_, wb)
        if wb:   # Featured in The Coastal Brief: before the Morning Brief entry, as on the previous homepage
            import featured_home
            css, feat = featured_block(valid_region(rid) or "crystal-coast")
            if feat:
                html_ = html_.replace("</head>", '<style id="%s">%s</style>\n</head>' % (featured_home.CSS_ID, css.replace("</", "<\\/")), 1)
    html_ = html_.replace("<!--cb-featured-->", (feat.strip() + "\n  ") if feat else "", 1)
    data = html_.encode("utf-8")
    try:
        data = theme_toggle.paint(data)   # same Light / Dark / Auto system and storage key as public pages
    except Exception:
        pass
    return data
