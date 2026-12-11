"""Live 'Conditions at a glance' data for the Coastal Brief dashboard.

Reads data/regions.json, fetches each reading from its own station (NDBC,
NOAA CO-OPS, NWS), converts units, and reports the station, source, and
observation time with every value. Nothing is filled in or estimated: a
missing or old report comes back as unavailable or stale with its time.

Standard library only. Uses the server's disk cache helpers.
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent
REGIONS_PATH = ROOT / "data" / "regions.json"
APP = "CoastalBrief"

# Upstream cache lifetimes, seconds.
TTL_OBS = 6 * 60
TTL_NDBC = 8 * 60
TTL_FORECAST = 30 * 60
TTL_MARINE = 30 * 60
TTL_ALERTS = 5 * 60
TTL_TIDES = 6 * 60 * 60
ASSEMBLED_TTL = 90

# When a reading counts as stale (shown dimmed, with its time) and when it is
# too old to show at all (shown as unavailable, with the last report time).
STALE_MIN = {
    "wind": 75, "harborWind": 45, "seas": 120, "swell": 120,
    "waterTemp": 90, "waterTempOffshore": 180, "airTemp": 90, "pressure": 90,
}
MAX_AGE_H = 12


def stale_after_min(kind: str, sid: str | None, stations: dict | None) -> int:
    """Minutes after which a reading is stale.

    Kind defaults stay in place for frequent stations. A station may set
    staleAfterMin in data/regions.json when it reports more slowly (for
    example an hourly buoy). That setting only lengthens the window; it
    never shortens a longer kind default such as offshore water temperature.
    """
    base = STALE_MIN.get(kind, 90)
    if not sid or not stations:
        return base
    raw = (stations.get(sid) or {}).get("staleAfterMin")
    try:
        extra = int(raw) if raw is not None else None
    except (TypeError, ValueError):
        extra = None
    if extra is not None and extra > base:
        return extra
    return base

COMPASS16 = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]

MS_TO_KT = 1.0 / 0.514444
M_TO_FT = 3.28084
HPA_TO_INHG = 0.0295300
MPH_TO_KT = 0.868976

_ASM_LOCK = threading.Lock()
_ASSEMBLED: dict[str, tuple[float, dict]] = {}
_POOL = ThreadPoolExecutor(max_workers=8)

# Hooks set by server.py so this module shares its cache and fetcher.
_hooks = {"cache_get": None, "cache_get_any": None, "cache_put_ttl": None, "fetch": None}


def install(cache_get, cache_get_any, cache_put_ttl, fetch):
    _hooks.update(cache_get=cache_get, cache_get_any=cache_get_any, cache_put_ttl=cache_put_ttl, fetch=fetch)


# ---------- helpers ----------

def compass(deg):
    if deg is None:
        return None
    return COMPASS16[int((float(deg) % 360) / 22.5 + 0.5) % 16]


def c_to_f(c):
    return c * 9.0 / 5.0 + 32.0


def r1(v):
    return None if v is None else round(v + 0.0, 1)


def iso(dt):
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z") if dt else None


def miles_bearing(lat1, lon1, lat2, lon2):
    R = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    dist = 2 * R * math.asin(math.sqrt(a))
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    brg = (math.degrees(math.atan2(y, x)) + 360) % 360
    return dist, brg


def load_regions() -> dict:
    try:
        return json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"regions": [], "stations": {}}


def _is_salt(r: dict) -> bool:
    return (r.get("waterType") or "saltwater") == "saltwater"


def _servable(r: dict, preview: bool = False) -> bool:
    """Saltwater regions for the coastal dashboard and /api/conditions.

    Public regions are enabled and not draft. A region that is not yet public
    can be served to a preview-cookie browser when previewReady is true.
    Freshwater regions are served on /lake and /api/freshwater, not here.
    The default (preview=False) is unchanged, so the Morning Brief keeps
    iterating only the public saltwater regions.
    """
    if not _is_salt(r) or r.get("draft"):
        return False
    if r.get("enabled"):
        return True
    return bool(preview) and bool(r.get("previewReady"))


def is_preview_salt_region(region_id: str | None) -> bool:
    """True if this id is a built, not-yet-public saltwater region."""
    if not region_id:
        return False
    for r in (load_regions().get("regions") or []):
        if r.get("id") == region_id:
            return _servable(r, preview=True) and not r.get("enabled")
    return False


def public_regions() -> dict:
    """Regions the public homepage and /api/regions may list."""
    return listed_regions(preview=False)


def listed_regions(preview: bool = False) -> dict:
    cfg = load_regions()
    out = []
    for r in cfg.get("regions") or []:
        if not _servable(r, preview=preview):
            continue
        item = {"id": r["id"], "name": r["name"], "area": r.get("area"), "map": r.get("map"),
                "waterType": r.get("waterType") or "saltwater"}
        if r.get("short"):
            item["short"] = r["short"]
        if preview and not r.get("enabled"):
            item["preview"] = True
        out.append(item)
    return {"ok": True, "default": cfg.get("default"), "regions": out}


def get_json(url: str, ttl: int, accept: str = "application/json"):
    """Cached GET. Falls back to the last cached copy if the upstream fails,
    which is safe because every reading keeps its own observation time."""
    body = None
    cached = _hooks["cache_get"](url)
    if cached and cached[0] == 200:
        body = cached[2]
    else:
        status, _ct, raw = _hooks["fetch"](url)
        if status == 200 and raw:
            _hooks["cache_put_ttl"](url, ttl, raw)
            body = raw
        else:
            old = _hooks["cache_get_any"](url)
            if old:
                body = old[2]
    return body


# ---------- NDBC ----------

def ndbc_rows(station_id: str, ext: str = "txt"):
    url = "https://www.ndbc.noaa.gov/data/realtime2/%s.%s" % (station_id.upper(), ext)
    body = get_json(url, TTL_NDBC)
    if not body:
        return None, url
    try:
        text = body.decode("utf-8", "replace")
    except Exception:
        return None, url
    lines = text.splitlines()
    if not lines or not lines[0].startswith("#"):
        return None, url
    head = lines[0].lstrip("#").split()
    rows = []
    for ln in lines[2:200]:
        parts = ln.split()
        if len(parts) != len(head):
            continue
        rec = dict(zip(head, parts))
        try:
            dt = datetime(int(rec["YY"]), int(rec["MM"]), int(rec["DD"]), int(rec["hh"]), int(rec["mm"]), tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        rec["_dt"] = dt
        rows.append(rec)
    return rows, url


def num(rec, key):
    v = rec.get(key)
    if v is None or v == "MM":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def whole_ms_wind(rows, n: int = 6) -> bool:
    """True when the station's recent wind rows (speed and gust) are all whole m/s, as some
    NDBC buoys report (41064). Needs at least 3 rows with a speed to decide."""
    vals = []
    for rec in rows or []:
        w = num(rec, "WSPD")
        if w is None:
            continue
        vals.append(w)
        g = num(rec, "GST")
        if g is not None:
            vals.append(g)
        if len(vals) >= 2 * n:
            break
    return len(vals) >= 3 and all(abs(v - round(v)) < 1e-9 for v in vals)


def first_row(rows, key):
    for rec in rows or []:
        if num(rec, key) is not None:
            return rec
    return None

def ndbc_latest_obs(station_id: str):
    """Parse NDBC latest_obs text when realtime2 is not published.

    Some CORMP C-MAN stations (for example MBIN7) appear in latest_obs but
    return 404 on realtime2. Units in latest_obs are already English (kt, °F, inHg),
    unlike realtime2 (m/s, °C, hPa).
    """
    url = "https://www.ndbc.noaa.gov/data/latest_obs/%s.txt" % station_id.lower()
    body = get_json(url, TTL_NDBC)
    if not body:
        return None, url
    try:
        text = body.decode("utf-8", "replace")
    except Exception:
        return None, url
    parsed = parse_ndbc_latest_obs(text)
    if not parsed:
        return None, url
    parsed["url"] = url
    return parsed, url


def parse_ndbc_latest_obs(text: str):
    """Return a dict with time (UTC) and English-unit fields, or None."""
    if not text or "Station" not in text:
        return None
    tm = re.search(r"(\d{3,4})\s+GMT\s+(\d{1,2})/(\d{1,2})/(\d{2,4})", text)
    if not tm:
        return None
    hhmm, mon, day, year = tm.group(1), int(tm.group(2)), int(tm.group(3)), int(tm.group(4))
    if year < 100:
        year += 2000
    hhmm = hhmm.zfill(4)
    try:
        dt = datetime(year, mon, day, int(hhmm[:2]), int(hhmm[2:]), tzinfo=timezone.utc)
    except ValueError:
        return None
    out = {"_dt": dt}
    wm = re.search(r"Wind:\s+[A-Z]{1,3}\s*\((\d+(?:\.\d+)?)\s*°\)\s*,\s*(\d+(?:\.\d+)?)\s*kt", text)
    if wm:
        out["WDIR"] = float(wm.group(1))
        out["WSPD_kt"] = float(wm.group(2))
    gm = re.search(r"Gust:\s*(\d+(?:\.\d+)?)\s*kt", text)
    if gm:
        out["GST_kt"] = float(gm.group(1))
    pm = re.search(r"Pres:\s*(\d+(?:\.\d+)?)", text)
    if pm:
        out["PRES_inHg"] = float(pm.group(1))
        if re.search(r"Pres:\s*\d+(?:\.\d+)?\s+rising", text, re.I):
            out["PRES_trend"] = "rising"
        elif re.search(r"Pres:\s*\d+(?:\.\d+)?\s+falling", text, re.I):
            out["PRES_trend"] = "falling"
        elif re.search(r"Pres:\s*\d+(?:\.\d+)?\s+steady", text, re.I):
            out["PRES_trend"] = "steady"
    am = re.search(r"Air Temp:\s*(-?\d+(?:\.\d+)?)\s*°\s*F", text)
    if am:
        out["ATMP_F"] = float(am.group(1))
    wtm = re.search(r"Water Temp:\s*(-?\d+(?:\.\d+)?)\s*°\s*F", text)
    if wtm:
        out["WTMP_F"] = float(wtm.group(1))
    return out


def ndbc_reading_from_latest_obs(kind: str, parsed: dict, url: str):
    """Map parse_ndbc_latest_obs fields (English units) into a reading."""
    dt = parsed.get("_dt")
    if not dt:
        return None
    if kind == "wind":
        w = parsed.get("WSPD_kt")
        if w is None:
            return None
        g, d = parsed.get("GST_kt"), parsed.get("WDIR")
        return {
            "time": dt, "url": url,
            "values": {"speedKt": r1(w), "gustKt": r1(g) if g is not None else None,
                       "dirDeg": d, "dirCompass": compass(d)},
            "raw": {"WSPD_kt": w, "GST_kt": g, "WDIR_degT": d},
            "rawUnits": "knots, degrees true (NDBC latest_obs English units)",
        }
    if kind in ("waterTemp", "waterTempOffshore"):
        f = parsed.get("WTMP_F")
        if f is None:
            return None
        return {"time": dt, "url": url, "values": {"f": r1(f), "c": r1((f - 32) * 5 / 9)},
                "raw": {"WTMP_F": f}, "rawUnits": "degrees Fahrenheit (NDBC latest_obs English units)"}
    if kind == "airTemp":
        f = parsed.get("ATMP_F")
        if f is None:
            return None
        return {"time": dt, "url": url, "values": {"f": r1(f), "c": r1((f - 32) * 5 / 9)},
                "raw": {"ATMP_F": f}, "rawUnits": "degrees Fahrenheit (NDBC latest_obs English units)"}
    if kind == "pressure":
        inches = parsed.get("PRES_inHg")
        if inches is None:
            return None
        hpa = inches / HPA_TO_INHG
        trend = parsed.get("PRES_trend")
        return {"time": dt, "url": url,
                "values": {"inHg": round(inches, 2), "hPa": r1(hpa),
                           "change3hHPa": None, "change3hInHg": None,
                           "trend": trend, "trendBasis": "NDBC latest_obs pressure word" if trend else None},
                "raw": {"PRES_inHg": inches}, "rawUnits": "inches of mercury (NDBC latest_obs English units)"}
    return None


def ndbc_reading(kind: str, sid: str):
    if kind == "swell":
        rows, url = ndbc_rows(sid, "spec")
        rec = None
        for r in rows or []:
            if num(r, "SwH") is not None:
                rec = r
                break
        if not rec:
            return None
        swh, swp = num(rec, "SwH"), num(rec, "SwP")
        wwh, wwp = num(rec, "WWH"), num(rec, "WWP")
        swd = rec.get("SwD") if rec.get("SwD") not in (None, "MM", "N/A") else None
        wwd = rec.get("WWD") if rec.get("WWD") not in (None, "MM", "N/A") else None
        return {
            "time": rec["_dt"], "url": url,
            "values": {
                "heightFt": r1(swh * M_TO_FT) if swh is not None else None,
                "periodS": r1(swp), "dirCompass": swd,
                "windWaveFt": r1(wwh * M_TO_FT) if wwh is not None else None,
                "windWavePeriodS": r1(wwp), "windWaveDirCompass": wwd,
                "steepness": rec.get("STEEPNESS") if rec.get("STEEPNESS") not in ("MM", "N/A") else None,
            },
            "raw": {"SwH_m": swh, "SwP_s": swp, "SwD": swd, "WWH_m": wwh, "WWP_s": wwp, "WWD": wwd},
            "rawUnits": "meters, seconds; direction is NDBC's 16-point compass",
        }
    rows, url = ndbc_rows(sid, "txt")
    if not rows:
        parsed, lurl = ndbc_latest_obs(sid)
        if parsed:
            return ndbc_reading_from_latest_obs(kind, parsed, lurl)
        return None
    if kind == "wind":
        rec = first_row(rows, "WSPD")
        if not rec:
            return None
        w, g, d = num(rec, "WSPD"), num(rec, "GST"), num(rec, "WDIR")
        if whole_ms_wind(rows):
            # The buoy reports whole m/s (about +/-1 kt), so a tenth of a knot would overstate it.
            kt = lambda x: float(round(x * MS_TO_KT))
            vals = {"speedKt": kt(w), "gustKt": kt(g) if g is not None else None,
                    "dirDeg": d, "dirCompass": compass(d), "decimals": 0,
                    "precisionNote": "Source reports whole m/s; shown to the nearest knot."}
        else:
            vals = {"speedKt": r1(w * MS_TO_KT), "gustKt": r1(g * MS_TO_KT) if g is not None else None,
                    "dirDeg": d, "dirCompass": compass(d)}
        return {
            "time": rec["_dt"], "url": url,
            "values": vals,
            "raw": {"WSPD_ms": w, "GST_ms": g, "WDIR_degT": d},
            "rawUnits": "m/s, degrees true (direction the wind comes from)",
        }
    if kind == "seas":
        rec = first_row(rows, "WVHT")
        if not rec:
            return None
        h, dpd, apd, mwd = num(rec, "WVHT"), num(rec, "DPD"), num(rec, "APD"), num(rec, "MWD")
        return {
            "time": rec["_dt"], "url": url,
            "values": {"heightFt": r1(h * M_TO_FT), "dominantPeriodS": dpd, "averagePeriodS": apd,
                       "meanDirDeg": mwd, "meanDirCompass": compass(mwd)},
            "raw": {"WVHT_m": h, "DPD_s": dpd, "APD_s": apd, "MWD_degT": mwd},
            "rawUnits": "meters, seconds, degrees true (direction waves come from)",
        }
    if kind in ("waterTemp", "waterTempOffshore"):
        rec = first_row(rows, "WTMP")
        if not rec:
            return None
        c = num(rec, "WTMP")
        return {"time": rec["_dt"], "url": url, "values": {"f": r1(c_to_f(c)), "c": c},
                "raw": {"WTMP_C": c}, "rawUnits": "degrees Celsius"}
    if kind == "airTemp":
        rec = first_row(rows, "ATMP")
        if not rec:
            return None
        c = num(rec, "ATMP")
        return {"time": rec["_dt"], "url": url, "values": {"f": r1(c_to_f(c)), "c": c},
                "raw": {"ATMP_C": c}, "rawUnits": "degrees Celsius"}
    if kind == "pressure":
        rec = first_row(rows, "PRES")
        if not rec:
            return None
        p = num(rec, "PRES")
        # PTDY is NDBC's own 3-hour tendency. Use it only if reported within an hour of the reading.
        ptdy = None
        for r in rows:
            if num(r, "PTDY") is not None and abs((rec["_dt"] - r["_dt"]).total_seconds()) <= 3600:
                ptdy = num(r, "PTDY")
                break
        return {"time": rec["_dt"], "url": url,
                "values": pressure_values(p, ptdy, "NDBC 3-hour tendency (PTDY)"),
                "raw": {"PRES_hPa": p, "PTDY_hPa": ptdy}, "rawUnits": "hPa"}
    return None


def pressure_values(hpa, change3h, basis):
    trend = None
    if change3h is not None:
        if change3h >= 1.0:
            trend = "rising"
        elif change3h <= -1.0:
            trend = "falling"
        else:
            trend = "steady"
    return {"inHg": round(hpa * HPA_TO_INHG, 2), "hPa": hpa,
            "change3hHPa": change3h, "change3hInHg": round(change3h * HPA_TO_INHG, 2) if change3h is not None else None,
            "trend": trend, "trendBasis": basis if change3h is not None else None}


# ---------- CO-OPS ----------

def coops_url(station, product, extra):
    return ("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=%s&application=%s"
            "&station=%s&time_zone=gmt&units=english&format=json&%s" % (product, APP, station, extra))


def coops_data(station, product, extra="date=latest"):
    url = coops_url(station, product, extra)
    body = get_json(url, TTL_OBS)
    if not body:
        return None, url
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, url
    return payload.get("data") or None, url


def coops_time(t):
    try:
        return datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def coops_reading(kind, sid):
    page = "https://tidesandcurrents.noaa.gov/stationhome.html?id=%s" % sid
    if kind in ("wind", "harborWind"):
        data, url = coops_data(sid, "wind")
        if not data:
            return None
        row = data[-1]
        s, g, d = fnum(row.get("s")), fnum(row.get("g")), fnum(row.get("d"))
        if s is None:
            return None
        return {"time": coops_time(row.get("t")), "url": url, "page": page,
                "values": {"speedKt": r1(s), "gustKt": r1(g), "dirDeg": d, "dirCompass": compass(d) if d is not None else None},
                "raw": {"s_kt": s, "g_kt": g, "d_degT": d}, "rawUnits": "knots, degrees true (CO-OPS English units)"}
    if kind in ("waterTemp", "waterTempOffshore", "airTemp"):
        prod = "air_temperature" if kind == "airTemp" else "water_temperature"
        data, url = coops_data(sid, prod)
        if not data:
            return None
        row = data[-1]
        f = fnum(row.get("v"))
        if f is None:
            return None
        return {"time": coops_time(row.get("t")), "url": url, "page": page,
                "values": {"f": r1(f), "c": r1((f - 32) * 5 / 9)}, "raw": {"v_F": f},
                "rawUnits": "degrees Fahrenheit (CO-OPS English units)"}
    if kind == "pressure":
        data, url = coops_data(sid, "air_pressure", "range=4")
        if not data:
            return None
        pts = [(coops_time(r.get("t")), fnum(r.get("v"))) for r in data]
        pts = [p for p in pts if p[0] and p[1] is not None]
        if not pts:
            return None
        t_last, p_last = pts[-1]
        change = None
        target = t_last - timedelta(hours=3)
        best = None
        for t, v in pts:
            if abs((t - target).total_seconds()) <= 15 * 60:
                if best is None or abs((t - target).total_seconds()) < abs((best[0] - target).total_seconds()):
                    best = (t, v)
        if best:
            change = round(p_last - best[1], 1)
        return {"time": t_last, "url": url, "page": page,
                "values": pressure_values(p_last, change, "Change over the last 3 hours at this station"),
                "raw": {"v_mb": p_last, "v_mb_3h_ago": best[1] if best else None}, "rawUnits": "millibars (hPa)"}
    return None


# ---------- NWS observations ----------

def nws_reading(kind, sid):
    if kind != "airTemp":
        return None
    url = "https://api.weather.gov/stations/%s/observations/latest" % sid
    body = get_json(url, TTL_OBS)
    if not body:
        return None
    try:
        p = json.loads(body.decode("utf-8")).get("properties") or {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    c = (p.get("temperature") or {}).get("value")
    t = p.get("timestamp")
    if c is None or not t:
        return None
    try:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        return None
    return {"time": dt, "url": url, "values": {"f": r1(c_to_f(c)), "c": c},
            "raw": {"temperature_C": c}, "rawUnits": "degrees Celsius"}


def fetch_one(kind, sid, stations):
    meta = stations.get(sid) or {}
    typ = meta.get("type")
    try:
        if typ == "ndbc":
            return ndbc_reading(kind, sid)
        if typ == "coops":
            return coops_reading(kind, sid)
        if typ == "nws":
            return nws_reading(kind, sid)
    except Exception:  # never let one bad feed break the page
        return None
    return None


def station_info(sid, meta, anchor):
    info = {"id": sid, "name": meta.get("name"), "network": meta.get("network"), "agency": meta.get("agency"),
            "lat": meta.get("lat"), "lon": meta.get("lon"), "setting": meta.get("setting"), "url": meta.get("url")}
    if anchor and meta.get("lat") is not None:
        d, b = miles_bearing(anchor["lat"], anchor["lon"], meta["lat"], meta["lon"])
        info["distanceMi"] = round(d) if d >= 2 else round(d, 1)
        info["bearingFromAnchor"] = compass(b)
        info["anchor"] = anchor.get("label")
    return info


def resolve_reading(kind, spec, stations, anchor, now):
    tried = []
    candidates = []
    sources = spec.get("sources") or []
    for sid in sources:
        stale_min = stale_after_min(kind, sid, stations)
        res = fetch_one(kind, sid, stations)
        if not res or not res.get("time"):
            tried.append({"id": sid, "result": "no report"})
            continue
        age_min = (now - res["time"]).total_seconds() / 60.0
        res["_sid"] = sid
        res["_age"] = age_min
        res["_stale_min"] = stale_min
        if age_min <= stale_min:
            return build(kind, spec, res, stations, anchor, "ok", tried)
        tried.append({"id": sid, "result": "last report " + (("%d min" % round(age_min)) if age_min < 180 else ("%d h" % round(age_min / 60)) if age_min < 2880 else ("%d days" % round(age_min / 1440))) + " old"})
        candidates.append(res)
    usable = [c for c in candidates if c["_age"] <= MAX_AGE_H * 60]
    # Some readings (Emerald Isle air temp) would rather go unavailable than
    # sit in the dimmed "stale" state once they miss the window.
    if spec.get("unavailableWhenStale"):
        usable = []
    if usable:
        return build(kind, spec, usable[0], stations, anchor, "stale", tried)
    out = {"kind": spec.get("kind", "observed"), "role": spec.get("role"), "status": "unavailable",
           "tried": tried, "staleAfterMin": stale_after_min(kind, sources[0] if sources else None, stations)}
    if spec.get("note"):
        out["note"] = spec["note"]
    if candidates:
        c = max(candidates, key=lambda x: x["time"])
        out["lastReport"] = iso(c["time"])
        out["station"] = station_info(c["_sid"], stations.get(c["_sid"]) or {}, anchor)
        # All sources older than MAX_AGE_H: the source block names the station whose last report is cited, so a
        # configured role such as "Air at Duck Pier" must not keep naming the preferred station (optional P3-B fix).
        name = out["station"].get("name")
        if (isinstance(out.get("role"), str) and name and sources and sources[0] != c["_sid"]
                and re.search(r"\sat\s", out["role"])):
            out["role"] = re.sub(r"\sat\s.*$", lambda _m: " at " + name, out["role"])
    elif sources:
        sid = sources[0]
        out["station"] = station_info(sid, stations.get(sid) or {}, anchor)
    return out


def build(kind, spec, res, stations, anchor, status, tried):
    sid = res["_sid"]
    meta = stations.get(sid) or {}
    out = {
        "kind": spec.get("kind", "observed"), "role": spec.get("role"), "status": status,
        "time": iso(res["time"]), "ageMin": round(res["_age"]),
        "staleAfterMin": res.get("_stale_min", stale_after_min(kind, sid, stations)),
        "station": station_info(sid, meta, anchor),
        "values": res["values"], "raw": res.get("raw"), "rawUnits": res.get("rawUnits"),
        "dataUrl": res.get("url"), "tried": tried,
    }
    if spec.get("stationLabel"):
        out["station"] = dict(out["station"])
        out["station"]["name"] = spec["stationLabel"]
    if spec.get("note"):
        out["note"] = spec["note"]
    # Duck Pier review 1209: a configured role such as "Air at Duck Pier" names the preferred
    # (first) source. When a later source in the list supplied the reading, name that station.
    sources = spec.get("sources") or []
    role = out.get("role")
    name = (out.get("station") or {}).get("name")
    if (isinstance(role, str) and name and sources and sources[0] != sid
            and re.search(r"\sat\s", role)):
        out["role"] = re.sub(r"\sat\s.*$", " at " + name, role)
    return out


# ---------- Tides ----------

def et_ymd(d):
    return d.strftime("%Y%m%d")


def tide_preds(station, begin, end, interval):
    url = ("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=predictions&application=%s"
           "&begin_date=%s&end_date=%s&datum=MLLW&station=%s&time_zone=lst_ldt&units=english&interval=%s&format=json"
           % (APP, begin, end, station, interval))
    body = get_json(url, TTL_TIDES)
    if not body:
        return None
    try:
        return json.loads(body.decode("utf-8")).get("predictions")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def local_epoch_ms(t):
    dt = datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=ET)
    return int(dt.timestamp() * 1000)


OBS_WL_STALE_MIN = 30      # CO-OPS posts 6-minute water levels, usually 6-15 min behind
OBS_WL_MAX_MIN = 6 * 60    # older than this: not shown at all


def observed_water_level(sid, curve_pts, now):
    """CO-OPS observed (preliminary) water level, MLLW feet, last ~10 hours.
    Returns the trace plus the latest value and the prediction at that same minute."""
    url = coops_url(sid, "water_level", "range=10&datum=MLLW")
    body = get_json(url, TTL_OBS)
    base = {"kind": "observed", "dataUrl": url, "staleAfterMin": OBS_WL_STALE_MIN,
            "sourceUrl": "https://tidesandcurrents.noaa.gov/waterlevels.html?id=%s" % sid}
    if not body:
        base["status"] = "unavailable"
        return base
    try:
        data = json.loads(body.decode("utf-8")).get("data") or []
    except (UnicodeDecodeError, json.JSONDecodeError):
        data = []
    pts = []
    for r in data:
        t = coops_time(r.get("t"))
        v = fnum(r.get("v"))
        if t is None or v is None:
            continue
        pts.append([int(t.timestamp() * 1000), round(v, 3)])
    if not pts:
        base["status"] = "unavailable"
        return base
    last_t, last_v = pts[-1]
    age = (now.timestamp() * 1000 - last_t) / 60000.0
    base.update(lastReport=iso(datetime.fromtimestamp(last_t / 1000, timezone.utc)), ageMin=round(age))
    if age > OBS_WL_MAX_MIN:
        base["status"] = "unavailable"
        return base
    pred = None
    for i in range(1, len(curve_pts)):
        a0, a1 = curve_pts[i - 1], curve_pts[i]
        if a0[0] <= last_t <= a1[0]:
            pred = a0[1] + (a1[1] - a0[1]) * (last_t - a0[0]) / float(a1[0] - a0[0] or 1)
            break
    base.update(
        status="ok" if age <= OBS_WL_STALE_MIN else "stale",
        time=base["lastReport"], points=pts,
        latest={"t": last_t, "v": round(last_v, 2),
                "predicted": round(pred, 2) if pred is not None else None,
                "diff": round(last_v - pred, 2) if pred is not None else None},
        quality="preliminary",
    )
    return base


def tides_block(tcfg, stations, anchor, now):
    sid = tcfg["station"]
    # curve/observed default on, so existing regions keep a 6-minute graph and
    # an observed level. A region may set either to false (Emerald Isle: official
    # highs and lows only, no Swansboro curve, no Beaufort gauge).
    want_curve = tcfg.get("curve", True)
    want_obs = tcfg.get("observed", True)
    obs_sid = tcfg.get("observedStation") or sid
    today = now.astimezone(ET).date()
    b = et_ymd(today - timedelta(days=1))
    e = et_ymd(today + timedelta(days=2))
    hilo = tide_preds(sid, b, e, "hilo")
    # Yesterday through tomorrow so the graph window (about 9 h back to 21 h ahead) is always covered.
    curve_end = et_ymd(today + timedelta(days=1))
    curve = None
    curve_sid = sid
    if want_curve:
        curve = tide_preds(sid, b, curve_end, "6")
        # Subordinate stations (e.g. Jennette's Pier 8652226) publish official
        # high/low predictions only, not a 6-minute curve. Use the observed
        # reference station's 6-minute predictions for the graph, and say so.
        if not curve and obs_sid != sid:
            curve = tide_preds(obs_sid, b, curve_end, "6")
            curve_sid = obs_sid
    meta = stations.get(sid) or {}
    info = station_info(sid, meta, anchor)
    if not hilo or (want_curve and not curve):
        return {"status": "unavailable", "kind": "predicted", "station": info}
    try:
        events = [{"t": local_epoch_ms(p["t"]), "v": round(float(p["v"]), 2), "type": p.get("type")} for p in hilo]
        pts = [[local_epoch_ms(p["t"]), round(float(p["v"]), 3)] for p in (curve or [])]
    except (KeyError, ValueError, TypeError):
        return {"status": "unavailable", "kind": "predicted", "station": info}
    now_ms = now.timestamp() * 1000
    full = pts
    pts = [p for p in pts if now_ms - 9.5 * 3600e3 <= p[0] <= now_ms + 21.5 * 3600e3]
    observed = None
    if want_obs:
        try:
            observed = observed_water_level(obs_sid, full, now)
        except Exception:
            observed = {"kind": "observed", "status": "unavailable"}
        if obs_sid != sid:
            observed["station"] = station_info(obs_sid, stations.get(obs_sid) or {}, anchor)
            if tcfg.get("observedNote"):
                observed["note"] = tcfg["observedNote"]
    out = {"status": "ok", "kind": "predicted", "station": info, "datum": "MLLW", "units": "ft",
           "events": events, "curve": pts, "interval": "6 min" if curve else "highs and lows only",
           "sourceUrl": "https://tidesandcurrents.noaa.gov/noaatidepredictions.html?id=%s" % sid}
    if want_obs:
        out["observed"] = observed
    if tcfg.get("note"):
        out["note"] = tcfg["note"]
    if curve and curve_sid != sid:
        out["curveStation"] = station_info(curve_sid, stations.get(curve_sid) or {}, anchor)
        out["curveNote"] = (
            "NOAA publishes high and low tide predictions at %s, but not a 6-minute curve. "
            "The graph and 'predicted now' values use 6-minute predictions from %s."
            % (info.get("name") or sid, (stations.get(curve_sid) or {}).get("name") or curve_sid)
        )
        out["interval"] = "6 min, from %s" % ((stations.get(curve_sid) or {}).get("name") or curve_sid)
    return out


# ---------- NWS forecast, marine, alerts ----------

def nws_json(url, ttl):
    body = get_json(url, ttl)
    if not body:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def mph_to_kt_text(s):
    import re
    if not s:
        return None
    nums = [int(x) for x in re.findall(r"\d+", s)]
    if not nums:
        return None
    kts = [int(round(n * MPH_TO_KT)) for n in nums]
    return ("%d–%d kt" % (kts[0], kts[1])) if len(kts) >= 2 else ("%d kt" % kts[0])


def forecast_block(fcfg):
    url = "https://api.weather.gov/gridpoints/%s/%d,%d/forecast" % (fcfg["gridId"], fcfg["gridX"], fcfg["gridY"])
    d = nws_json(url, TTL_FORECAST)
    props = (d or {}).get("properties") or {}
    periods = props.get("periods") or []
    if not periods:
        return {"status": "unavailable", "kind": "forecast", "label": fcfg.get("label"), "office": fcfg.get("office")}
    out = []
    for p in periods[:14]:
        out.append({
            "name": p.get("name"), "start": p.get("startTime"), "isDaytime": p.get("isDaytime"),
            "tempF": p.get("temperature") if p.get("temperatureUnit") == "F" else None,
            "windMph": p.get("windSpeed"), "windKt": mph_to_kt_text(p.get("windSpeed")),
            "windDir": p.get("windDirection"), "short": p.get("shortForecast"),
            "pop": ((p.get("probabilityOfPrecipitation") or {}).get("value")),
            "detail": p.get("detailedForecast"),
        })
    return {"status": "ok", "kind": "forecast", "label": fcfg.get("label"), "office": fcfg.get("office"),
            "updated": props.get("updateTime") or props.get("generatedAt"), "periods": out,
            "sourceUrl": "https://forecast.weather.gov/MapClick.php?lat=%s&lon=%s" % (fcfg["lat"], fcfg["lon"])}


def _marine_one(zone, zone_name, office, area=None):
    url = "https://api.weather.gov/zones/coastal/%s/forecast" % zone
    d = nws_json(url, TTL_MARINE)
    props = (d or {}).get("properties") or {}
    periods = props.get("periods") or []
    base = {"kind": "forecast", "zone": zone, "zoneName": zone_name, "office": office,
            "sourceUrl": "https://forecast.weather.gov/shmrn.php?mz=%s" % zone.lower()}
    if area:
        base["area"] = area
    if not periods:
        base["status"] = "unavailable"
        return base
    base.update(status="ok", updated=props.get("updated"),
                periods=[{"name": p.get("name"), "text": p.get("detailedForecast")} for p in periods[:14]])
    return base


def marine_block(mcfg):
    """Fetch the primary marine zone, plus any additional zones in mcfg['also'].

    Additional zones are returned on the primary payload as `also` and are not
    merged into one forecast. Crystal Coast has no `also` list, so its payload
    shape is unchanged.
    """
    office = mcfg.get("office")
    primary = _marine_one(mcfg["zone"], mcfg.get("zoneName"), office, mcfg.get("area"))
    if mcfg.get("zoneNote"):
        primary["zoneNote"] = mcfg["zoneNote"]
    also = []
    for z in mcfg.get("also") or []:
        if not z or not z.get("zone"):
            continue
        item = _marine_one(z["zone"], z.get("zoneName"), z.get("office") or office, z.get("area"))
        if z.get("zoneNote"):
            item["zoneNote"] = z["zoneNote"]
        also.append(item)
    if also:
        primary["also"] = also
    return primary


_NWS_REPLACED_RE = re.compile(r"^\s*The .{0,80}? has been (replaced|cancelled|canceled)\b", re.I)


def _nws_replaced(p):
    """True when NWS itself marks the alert cancelled or replaced (same rule as brief_format, t448u)."""
    if p.get("messageType") == "Cancel" or p.get("replacedBy"):
        return True
    return bool(_NWS_REPLACED_RE.search(p.get("headline") or "") or _NWS_REPLACED_RE.search(p.get("description") or ""))


def _union_areas(a, b):
    """areaDesc union, NWS order kept, no area repeated."""
    parts = []
    for s in (a, b):
        for x in (s or "").split(";"):
            x = x.strip()
            if x and x not in parts:
                parts.append(x)
    return "; ".join(parts) or a


def _in_region_areas(p, zones):
    """t487u/t488u: NWS zone names for the in-region zones only, taken from areaDesc when it lines
    up 1:1 with geocode.UGC (NWS order). None when it does not line up (then areaDesc is kept as is)."""
    ugc = (p.get("geocode") or {}).get("UGC") or []
    parts = [x.strip() for x in (p.get("areaDesc") or "").split(";") if x.strip()]
    if not ugc or len(parts) != len(ugc):
        return None
    local = [parts[i] for i, z in enumerate(ugc) if z in zones]
    return "; ".join(local) or None


def alerts_block(zones, in_region_areas=False):
    url = "https://api.weather.gov/alerts/active?status=actual&zone=" + ",".join(zones)
    d = nws_json(url, TTL_ALERTS)
    if d is None:
        return {"status": "unavailable", "items": []}
    items = []
    seen = {}
    for f in d.get("features") or []:
        p = f.get("properties") or {}
        if (p.get("status") or "Actual") != "Actual":
            continue  # skip NWS test/exercise messages
        if _nws_replaced(p):
            continue  # NWS marked this one replaced/cancelled; its replacement is in the feed
        # t449u: (event, onset, ends). Two NWS products with the same event and end time but
        # different areas (Nov 24, 2026: Pamlico Sound SCA, West Carteret Coastal Flood Watch)
        # are no longer dropped; same event+onset+end share one row listing every area.
        key = (p.get("event"), p.get("onset"), p.get("ends") or p.get("expires"))
        # t488u: Nags Head (regions.json alertAreasInRegion) names only its own NC waters, using the
        # official NWS zone names from areaDesc; every other field is unchanged.
        areas = (in_region_areas and _in_region_areas(p, zones)) or p.get("areaDesc")
        if key in seen:
            seen[key]["areas"] = _union_areas(seen[key]["areas"], areas)
            continue
        it = {"event": p.get("event"), "headline": p.get("headline"), "severity": p.get("severity"),
              "areas": areas, "onset": p.get("onset"), "ends": p.get("ends") or p.get("expires"),
              "sender": p.get("senderName")}
        seen[key] = it
        items.append(it)
    return {"status": "ok", "items": items, "zones": zones,
            "sourceUrl": "https://www.weather.gov/alerts"}



def alert_ended(it, now) -> bool:
    """Ed t782u Q2: True when an alert item's end time (ends, else expires) has passed."""
    try:
        dt = datetime.fromisoformat(str((it or {}).get("ends")).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    return dt.tzinfo is not None and dt <= now


def current_alerts(block, now=None):
    """An alert block without products that have ended. A cached NWS answer (5-minute fetch cache, 90 s assembled
    cache) can outlive a product's end time; such a product is never shown as active. Other fields unchanged."""
    if not isinstance(block, dict) or not block.get("items"):
        return block
    now = now or datetime.now(timezone.utc)
    keep = [it for it in block["items"] if not alert_ended(it, now)]
    return block if len(keep) == len(block["items"]) else dict(block, items=keep)


def _with_current_alerts(payload):
    al = payload.get("alerts") if isinstance(payload, dict) else None
    cur = current_alerts(al)
    return payload if cur is al else dict(payload, alerts=cur)


# ---------- assemble ----------

# Shared with the Morning Brief. The region's configured wind reading stays the
# primary (Hatteras: Diamond Shoals buoy 41025, offshore). Only when that primary
# is not "ok" under STALE_MIN / staleAfterMin does the coastal backup
# (harborWind, USCG Station Hatteras 8654467) get used, and only if it is itself
# "ok" under its own 45-minute rule. The two are never blended. Regions without
# an entry keep their primary reading as-is, including a stale one.
WIND_BACKUP = {
    "hatteras": {"reading": "harborWind", "station": "8654467", "name": "USCG Station Hatteras",
                 "setting": "shore station at Hatteras Inlet", "short": "USCG Hatteras (shore)",
                 "primaryName": "offshore buoy 41025"},
}
SHORE_WIND_NOTE = "Shore wind usually reads lighter than offshore."


def et_clock(iso_or_dt) -> str:
    """Observation clock in America/New_York, e.g. '3:10 AM ET' (weekday if not today)."""
    if not iso_or_dt:
        return ""
    if isinstance(iso_or_dt, datetime):
        d = iso_or_dt
    else:
        try:
            d = datetime.fromisoformat(str(iso_or_dt).replace("Z", "+00:00"))
        except ValueError:
            return ""
    e = d.astimezone(ET)
    s = e.strftime("%-I:%M %p") + " ET"
    if e.date() != datetime.now(ET).date():
        s = e.strftime("%a ") + s
    return s


def unused_primary_state(r: dict | None) -> str:
    """'stale since 12:30 AM ET' or 'not reporting' for an unusable primary wind reading."""
    if r and r.get("status") == "stale" and r.get("time"):
        return "stale since %s" % et_clock(r["time"])
    if r and r.get("lastReport"):
        return "stale since %s" % et_clock(r["lastReport"])
    return "not reporting"


def wind_backup_ok(rid: str | None, readings: dict | None):
    """Configured coastal backup when that reading is fresh, else (cfg or None, None)."""
    cfg = WIND_BACKUP.get(rid) if rid else None
    if not cfg:
        return cfg, None
    r = (readings or {}).get(cfg["reading"]) or {}
    if (r.get("status") == "ok" and r.get("time") and (r.get("station") or {}).get("id") == cfg["station"]
            and (r.get("values") or {}).get("speedKt") is not None and (r.get("values") or {}).get("dirCompass")):
        return cfg, r
    return cfg, None


def select_wind(rid: str | None, readings: dict | None) -> dict:
    """Choose the wind reading public conditions surfaces should display.

    Same rule as the Morning Brief: use the configured primary when its status
    is "ok"; otherwise use the coastal backup only if it is itself "ok". When a
    backup is configured and both sources are unusable, return an unavailable
    state and never invent values. Regions without a backup keep the primary
    reading unchanged (including stale).

    The original readings are not mutated. A display copy may carry labeling
    fields (sourceRole, partial, displayName, note).
    """
    readings = readings or {}
    prim = readings.get("wind") or {}
    cfg, bk = wind_backup_ok(rid, readings)
    if prim.get("status") == "ok":
        return {
            "role": "primary",
            "type": "offshore" if cfg else None,
            "reading": prim,
            "partial": False,
        }
    if bk:
        state = unused_primary_state(prim)
        disp = dict(bk)
        prim_name = cfg["primaryName"]
        note = ("Coastal backup, %s (%s), observed %s. %s %s, not used. %s"
                % (cfg["name"], cfg["setting"], et_clock(bk.get("time")),
                   prim_name[0].upper() + prim_name[1:], state, SHORE_WIND_NOTE))
        if disp.get("note"):
            disp["note"] = str(disp["note"]) + " " + note
        else:
            disp["note"] = note
        disp["sourceRole"] = "backup"
        disp["sourceType"] = "coastal"
        disp["partial"] = True
        disp["displayName"] = "Wind · coastal backup"
        unused_time = prim.get("time") or prim.get("lastReport")
        disp["primaryUnused"] = {
            "station": ((prim.get("station") or {}).get("id")
                        or (cfg["primaryName"].split()[-1] if cfg else None)),
            "name": (prim.get("station") or {}).get("name") or "Diamond Shoals",
            "status": prim.get("status") or "unavailable",
            "time": unused_time,
            "state": state,
        }
        return {
            "role": "backup",
            "type": "coastal",
            "reading": disp,
            "partial": True,
            "primaryUnused": disp["primaryUnused"],
        }
    if not cfg:
        return {
            "role": "primary",
            "type": None,
            "reading": prim,
            "partial": False,
        }
    b_r = readings.get(cfg["reading"]) or {}
    b_state = unused_primary_state(b_r)
    p_state = unused_primary_state(prim)
    note = ("Wind unavailable (%s %s; coastal backup %s %s; neither used)."
            % (cfg["primaryName"], p_state.replace("stale since", "stale: last report"),
               cfg["name"], b_state.replace("stale since", "stale: last report")))
    stub = {
        "kind": "observed",
        "status": "unavailable",
        "sourceRole": "none",
        "note": note,
        "lastReport": prim.get("time") or prim.get("lastReport") or b_r.get("time") or b_r.get("lastReport"),
        "station": (prim.get("station") or b_r.get("station") or {}),
        "displayName": "Wind",
    }
    return {
        "role": "none",
        "type": None,
        "reading": stub,
        "partial": False,
        "note": note,
    }


def chosen_wind(payload: dict | None) -> dict:
    """windSelection for a conditions payload, computing it if the field is absent."""
    payload = payload or {}
    sel = payload.get("windSelection")
    if isinstance(sel, dict) and sel.get("role"):
        return sel
    rid = ((payload.get("region") or {}).get("id"))
    return select_wind(rid, payload.get("readings") or {})


def assemble(region_id: str | None, preview: bool = False) -> tuple[int, dict]:
    cfg = load_regions()
    regions = {r["id"]: r for r in cfg.get("regions") or [] if _servable(r, preview=preview)}
    if region_id:
        if region_id in regions:
            rid = region_id
        else:
            # Unknown, disabled, or a private preview requested without the cookie: 404.
            # Never silently fall back to the public default (Nov 19 audit item 7), and never
            # say which of those it was, so private region ids are not confirmed.
            return 404, {"ok": False, "error": "Unknown region."}
    else:
        rid = cfg.get("default")
    if rid not in regions:
        return 404, {"ok": False, "error": "Unknown region."}
    with _ASM_LOCK:
        hit = _ASSEMBLED.get(rid)
        if hit and time.time() - hit[0] < ASSEMBLED_TTL:
            return 200, _with_current_alerts(hit[1])
    region = regions[rid]
    stations = cfg.get("stations") or {}
    anchor = region.get("anchor")
    now = datetime.now(timezone.utc)
    futures = {}
    for kind, spec in (region.get("readings") or {}).items():
        futures[kind] = _POOL.submit(resolve_reading, kind, spec, stations, anchor, now)
    f_tide = _POOL.submit(tides_block, region["tide"], stations, anchor, now)
    f_fc = _POOL.submit(forecast_block, region["forecast"])
    f_mar = _POOL.submit(marine_block, region["marine"])
    f_al = _POOL.submit(alerts_block, region.get("alertZones") or [region["marine"]["zone"]],
                        bool(region.get("alertAreasInRegion")))
    readings = {}
    for kind, fut in futures.items():
        try:
            readings[kind] = fut.result(timeout=60)
        except Exception:
            readings[kind] = {"status": "unavailable", "kind": "observed"}

    def safe(fut, fallback):
        try:
            return fut.result(timeout=60)
        except Exception:
            return fallback

    payload = {
        "ok": True,
        "region": {"id": rid, "name": region["name"], "area": region.get("area"),
                   "anchor": anchor, "map": region.get("map")},
        "generatedAt": iso(now),
        "readings": readings,
        "tides": safe(f_tide, {"status": "unavailable", "kind": "predicted"}),
        "forecast": safe(f_fc, {"status": "unavailable", "kind": "forecast"}),
        "marine": safe(f_mar, {"status": "unavailable", "kind": "forecast"}),
        "alerts": safe(f_al, {"status": "unavailable", "items": []}),
        "staleRule": "A reading is marked stale when it is older than its station's normal reporting gap (shown per reading). Readings older than %d hours are not shown." % MAX_AGE_H,
        "windSelection": select_wind(rid, readings),
    }
    with _ASM_LOCK:
        _ASSEMBLED[rid] = (time.time(), payload)
    return 200, _with_current_alerts(payload)
