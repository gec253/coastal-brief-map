"""Shared wind STATE for the Signature Wind Instrument (Concept B, Phase 1, private preview; Ed, Nov 30 2026).

Pure logic, no HTML and no network. Callers pass readings that were already fetched by the existing
paths, so this module adds no upstream requests:

* salt regions: conditions.assemble() readings + conditions.select_wind() (primary / coastal backup);
* BYL ramps:   byl_data wind cards (wind_obs / select_preview_wind: KNJM primary, 8656483 reference);
* Falls Lake / freshwater helm: the GFS grid snapshot, rendered through signature_helm.gfs_wind_tile();
* hourly strip: the NWS hourly forecast periods (or byl_data.nws_hourly() rows).

State contract (wind_state):
    kind        observed | forecast | related | stale | calm | variable | unavailable
    basis       observed | related | forecast (what the number is, independent of kind)
    label       OBSERVED | FORECAST (valid <time>) | RELATED STATION | STALE | CALM | VARIABLE | UNAVAILABLE
    speed_kt, speed_mph (whole numbers), gust_kt (None unless the source reported one; never invented),
    gust_same (gust equals sustained), from_deg, from_name, from_short, blowing_name, arrow_deg,
    phrase, calm, variable, station_id, station_name, time (ISO, America/New_York), age_min, source,
    valid_time / run_time (forecast only), stale_after_min, note.

Kind precedence (first match wins), so a label never hides what kind of number it is:
    unavailable > stale > forecast > related > calm > variable > observed.
A calm or variable forecast stays FORECAST and a calm reading at a related station stays RELATED STATION;
the calm / variable booleans and the phrase still say "Calm" / "Variable direction".

Direction naming: the phrase, from_name and blowing_name use the same 16-point sectors as
from_short (conditions.compass), so a fisherman never sees "WSW 240°" beside "From the Southwest".
Examples: 240 is "From the West-Southwest · Blowing East-Northeast"; 180 is "From the South ·
Blowing North"; 22 is "From the North-Northeast · Blowing South-Southwest"; 337 is
"From the North-Northwest · Blowing South-Southeast". Compound points are hyphenated
(West-Southwest). blowing_name is the 16-point name of arrow_deg = (from_deg + 180) % 360.
name8 remains available for 8-point sectors (45 degrees, centred) but is not used in the phrase.

Calm: the source says calm, or the speed rounds to 0 kt (< 0.5 kt; same cut as the GFS tile). Calm has no
direction and no arrow (0 degrees is not treated as North). Variable: a valid speed with no direction (or a
source "variable" flag); the speed is kept, there is no arrow. Missing speed is UNAVAILABLE: missing data is
uncertainty, never evidence of safety.

Freshness reuses existing thresholds only: conditions readings carry status and staleAfterMin from
conditions.stale_after_min (wind 75 min, harborWind 45 min, station staleAfterMin); BYL cards carry their
own fresh/stale/unavailable kind (byl_data.stale_after_s: ASOS 75 min, CO-OPS 45 min). Older than
conditions.MAX_AGE_H is unavailable. Harbor wind is a SEPARATE state and is never blended with the primary.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

import conditions

ET = conditions.ET
KT_TO_MPH = 1.15078
CALM_KT = 0.5

NAMES8 = ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"]
COMPASS16 = conditions.COMPASS16
NAMES16 = {
    "N": "North", "NNE": "North-Northeast", "NE": "Northeast", "ENE": "East-Northeast",
    "E": "East", "ESE": "East-Southeast", "SE": "Southeast", "SSE": "South-Southeast",
    "S": "South", "SSW": "South-Southwest", "SW": "Southwest", "WSW": "West-Southwest",
    "W": "West", "WNW": "West-Northwest", "NW": "Northwest", "NNW": "North-Northwest",
}
BACKUP_LABEL = "COASTAL BACKUP STATION"
LABELS = {"observed": "OBSERVED", "related": "RELATED STATION", "stale": "STALE", "calm": "CALM",
          "variable": "VARIABLE", "unavailable": "UNAVAILABLE", "forecast": "FORECAST"}
MISSING_NOTE = "Wind not reporting. Conditions are unknown; missing data is not a sign of safe conditions."


def name8(deg) -> str | None:
    """8-point compass word for a bearing in degrees true, or None."""
    if deg is None:
        return None
    return NAMES8[int((float(deg) % 360) / 45.0 + 0.5) % 8]


def short16(deg) -> str | None:
    """16-point abbreviation (same as conditions.compass)."""
    return conditions.compass(deg)


def name16(deg) -> str | None:
    """16-point name in words, using the same sectors as short16 / conditions.compass."""
    s = short16(deg)
    return NAMES16.get(s) if s else None


def _dt(t):
    if t is None or t == "":
        return None
    if isinstance(t, datetime):
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _et_iso(d):
    return d.astimezone(ET).isoformat() if d else None


def wind_state(*, basis: str = "observed", speed_kt=None, gust_kt=None, from_deg=None, time=None,
               station_id: str | None = None, station_name: str | None = None, source: str | None = None,
               now: datetime | None = None, stale_after_min: int | None = None, status: str | None = None,
               calm: bool = False, variable: bool = False, valid_time=None, run_time=None,
               note: str | None = None) -> dict:
    """Build one wind state from already-fetched values (see module docstring for the contract).

    basis: "observed" (station at the place), "related" (station elsewhere: BYL related station or a
    coastal backup) or "forecast" (model / NWS forecast; never observed).
    status: optional upstream freshness verdict ("ok" | "stale" | "unavailable"); otherwise freshness is
    judged from time, now and stale_after_min (an existing threshold passed in by the caller).
    """
    if basis not in ("observed", "related", "forecast"):
        raise ValueError("basis must be observed, related or forecast")
    t = _dt(time)
    age = round((now - t).total_seconds() / 60.0) if (now and t) else None
    spd = _num(speed_kt)
    g = _num(gust_kt)
    d = _num(from_deg)
    out = {"basis": basis, "station_id": station_id, "station_name": station_name, "source": source,
           "time": _et_iso(t), "age_min": age, "stale_after_min": stale_after_min,
           "valid_time": _et_iso(_dt(valid_time)) if basis == "forecast" else None,
           "run_time": _et_iso(_dt(run_time)) if basis == "forecast" else None,
           "speed_kt": None, "speed_mph": None, "gust_kt": None, "gust_same": False,
           "from_deg": None, "from_name": None, "from_short": None, "blowing_name": None, "arrow_deg": None,
           "calm": False, "variable": False, "phrase": "", "note": note}

    too_old = age is not None and basis != "forecast" and age > conditions.MAX_AGE_H * 60
    if spd is None or spd < 0 or status == "unavailable" or too_old:
        out.update(kind="unavailable", label=LABELS["unavailable"], phrase="Wind unavailable",
                   note=" ".join(x for x in (note, MISSING_NOTE) if x))
        return out

    is_calm = bool(calm) or spd < CALM_KT
    kt = int(round(spd))
    out["speed_kt"] = 0 if is_calm and kt == 0 else kt
    out["speed_mph"] = int(round(spd * KT_TO_MPH)) if not (is_calm and kt == 0) else 0
    if g is not None and g >= 0:
        out["gust_kt"] = int(round(g))
        out["gust_same"] = out["gust_kt"] == out["speed_kt"]
    if is_calm:
        out.update(calm=True, phrase="Calm")
    elif d is None or variable:
        out.update(variable=True, phrase="Variable direction")
    else:
        d = d % 360
        arrow = (d + 180) % 360
        out.update(from_deg=round(d), from_name=name16(d), from_short=short16(d),
                   blowing_name=name16(arrow), arrow_deg=round(arrow))
        out["phrase"] = "From the %s · Blowing %s" % (out["from_name"], out["blowing_name"])

    stale = status == "stale" or (basis != "forecast" and age is not None and stale_after_min is not None
                                  and age > stale_after_min)
    if stale:
        kind = "stale"
    elif basis in ("forecast", "related"):
        kind = basis
    elif out["calm"]:
        kind = "calm"
    elif out["variable"]:
        kind = "variable"
    else:
        kind = "observed"
    out["kind"] = kind
    if kind == "forecast":
        vt = _dt(valid_time)
        out["label"] = "FORECAST (valid %s)" % conditions.et_clock(vt) if vt else "FORECAST (valid time unknown)"
    else:
        out["label"] = LABELS[kind]
    return out


# ------------------------------------------------------------------ adapters (no fetching)

def from_reading(reading: dict | None, *, basis: str = "observed", now: datetime | None = None) -> dict:
    """State from one conditions.assemble() reading (status, time, values.speedKt/gustKt/dirDeg, station)."""
    r = reading or {}
    v = r.get("values") or {}
    st = r.get("station") or {}
    stale_min = r.get("staleAfterMin")
    t = r.get("time") or r.get("lastReport")
    return wind_state(basis=basis, speed_kt=v.get("speedKt") if r.get("status") != "unavailable" else None,
                      gust_kt=v.get("gustKt"), from_deg=v.get("dirDeg"),
                      time=t, station_id=st.get("id"), station_name=st.get("name"),
                      source=r.get("dataUrl") or st.get("network") or st.get("agency"), now=now,
                      stale_after_min=stale_min, status=r.get("status") or "unavailable",
                      calm=bool(v.get("calm")), variable=bool(v.get("variable")), note=r.get("note"))


def region_wind(rid: str | None, readings: dict | None, now: datetime | None = None) -> dict:
    """Primary wind for a salt region via conditions.select_wind (backup shown as COASTAL BACKUP STATION)."""
    sel = conditions.select_wind(rid, readings or {})
    basis = "related" if sel.get("role") == "backup" else "observed"
    s = from_reading(sel.get("reading"), basis=basis, now=now)
    s["role"] = sel.get("role")
    if sel.get("role") == "backup" and s.get("kind") == "related":
        # Ed t750u item 6: the Hatteras shore station is the declared coastal backup for a down offshore
        # buoy, not a generic "related" station. Same kind (styling, honesty rules) with a clearer label.
        s["label"] = BACKUP_LABEL
    return s


def harbor_wind(readings: dict | None, now: datetime | None = None) -> dict | None:
    """Harbor wind as its own state (never blended); None when the region has no harbor reading."""
    r = (readings or {}).get("harborWind")
    if not r:
        return None
    s = from_reading(r, basis="observed", now=now)
    s["role"] = "harbor"
    return s


def region_states(rid: str | None, readings: dict | None, now: datetime | None = None) -> dict:
    """{"wind": primary/backup state, "harbor": separate harbor state or None}."""
    return {"wind": region_wind(rid, readings, now), "harbor": harbor_wind(readings, now)}


_BYL_STATUS = {"rel": "ok", "ref": "ok", "obs": "ok", "stale": "stale", "unav": "unavailable"}


def from_byl_card(card: dict | None, now: datetime | None = None) -> dict:
    """State from a byl_data wind card (wind_obs / select_preview_wind). BYL wind is always measured
    at a station, not the ramp, so it is RELATED STATION; freshness comes from the card's own kind."""
    c = card or {}
    status = _BYL_STATUS.get(c.get("kind"), "unavailable")
    sid = c.get("station_id")
    m = re.search(r"\b(K[A-Z0-9]{3}|\d{7})\b", c.get("source") or "")
    if not sid and m:
        sid = m.group(1)
    t = c.get("time") or c.get("observed")
    s = wind_state(basis="related", speed_kt=c.get("kt") if status != "unavailable" else None,
                   gust_kt=c.get("gust_kt"), from_deg=c.get("deg"), time=t, station_id=sid,
                   station_name=c.get("station_name") or c.get("source"), source=c.get("source"), now=now,
                   status=status, calm=bool(c.get("calm")), note=c.get("note") or None)
    if s["time"] is None and c.get("when"):
        s["when_text"] = c.get("when")
    s["role"] = c.get("role")
    return s


def from_gfs(g: dict | None, lat: float, lon: float) -> dict:
    """Falls Lake / freshwater model wind via signature_helm.gfs_wind_tile: always FORECAST, with valid and run times."""
    import homepage_boot
    import signature_helm
    tile = signature_helm.gfs_wind_tile(g or {}, lat, lon)
    ok = tile.get("state") == "ok"
    calm = ok and tile.get("dial") is None
    return wind_state(basis="forecast", speed_kt=tile.get("num") if ok else None,
                      from_deg=None if calm else tile.get("dial"), calm=calm,
                      valid_time=homepage_boot._to_dt((g or {}).get("valid")),
                      run_time=homepage_boot._to_dt((g or {}).get("run")),
                      station_name="NOAA NCEP GFS 0.25° 10 m wind (model)", source=tile.get("src"),
                      status="ok" if ok else "unavailable", note=tile.get("note") or tile.get("off"))


# ------------------------------------------------------------------ hourly strip

_DIR16 = {n: i * 22.5 for i, n in enumerate(COMPASS16)}


def hourly_strip(periods, *, now: datetime | None = None, hours: int = 12, source: str = "nws_hourly") -> list:
    """[{time, speed_kt, from_deg, from_short}] from the NWS hourly forecast only.

    Accepts NWS /forecast/hourly properties.periods (startTime, windSpeed "5 to 10 mph", windDirection
    "SW") or byl_data.nws_hourly rows ({t, mph, dir}). Uses the upper value of a range (same as
    byl_data.nws_hourly). Any other source, or no data, returns []. Calm or unknown direction: from_deg
    None. These are FORECAST values, never observations.
    """
    if source != "nws_hourly" or not isinstance(periods, (list, tuple)):
        return []
    out = []
    for p in periods:
        if not isinstance(p, dict):
            continue
        t = _dt(p.get("startTime") or p.get("t"))
        if t is None or (now and (now - t).total_seconds() > 3600):
            continue
        if p.get("mph") is not None:
            mph = _num(p.get("mph"))
        else:
            m = re.findall(r"\d+(?:\.\d+)?", str(p.get("windSpeed") or ""))
            mph = float(m[-1]) if m else None
        if mph is None:
            continue
        kt = int(round(mph * conditions.MPH_TO_KT))
        d = (p.get("windDirection") if "windDirection" in p else p.get("dir")) or ""
        deg = _DIR16.get(str(d).strip().upper()) if kt > 0 else None
        out.append({"time": _et_iso(t), "speed_kt": kt, "from_deg": deg,
                    "from_short": COMPASS16[int(deg / 22.5)] if deg is not None else None})
        if len(out) >= hours:
            break
    return out
