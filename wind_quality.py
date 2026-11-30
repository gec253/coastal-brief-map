"""Wind observation quality (Ed t629u D3, authorized t630u).

Kept in its own module so the protected conditions.py is unchanged. Imports conditions read-only.
"""
from __future__ import annotations

import math
import re
import threading
from datetime import datetime, timezone

from conditions import et_clock, iso


# ---------------------------------------------------------------------------
# Observation quality (Ed t629u D3 / t630u). A separate field, never mixed with
# freshness (reading["status"]: ok / stale / unavailable) or source type
# (sourceRole / sourceType). The original reading, station, time and units are
# never changed or replaced; this only adds a "quality" record beside them.
#
# Conservative rule (thresholds documented in docs/WIND_QUALITY.md):
#   * Only a near-zero report is examined: sustained <= 2 kt and gust <= 2 kt
#     (or no gust reported).
#   * Comparable stations only: within 40 km, observed within 60 min of the
#     report, fresh, and of the same or a more sheltered exposure class
#     (an exposed buoy blowing 20 kt says little about a sheltered harbour).
#   * Any comparable station reporting <= 5 kt corroborates the calm: no flag.
#   * "Questionable" needs two independent pieces of evidence: at least two
#     comparable stations at >= 15 kt sustained, or one such station plus this
#     station's own report of >= 15 kt in the previous 90 min. A single nearby
#     stronger reading, or a recent drop in speed, is never enough alone.
#   * No comparable station available: no flag, only a neutral note.
#   * The NWS forecast is context in the note only, never part of the decision.
# ---------------------------------------------------------------------------
WQ_NEAR_ZERO_KT = 2.0
WQ_STRONG_KT = 15.0
WQ_CALM_CORROBORATES_KT = 5.0
WQ_RADIUS_KM = 40.0
WQ_TIME_WINDOW_MIN = 60
WQ_HISTORY_MIN = 90
WQ_RULE = ("Near-zero report (sustained and gust <= 2 kt) checked against comparable stations within 40 km "
           "observed within 60 min (same or more sheltered exposure). Questionable only with two independent "
           "signs: two such stations at >= 15 kt, or one plus this station's own >= 15 kt in the previous 90 min. "
           "Any comparable station at <= 5 kt corroborates the calm. The forecast is context only.")
# Exposure classes, most exposed first. Rank: offshore 3, coastal 2, land/harbour 1.
WIND_EXPOSURE = {
    "41025": "offshore", "41064": "offshore", "41038": "offshore", "41013": "offshore",
    "CLKN7": "coastal", "MBNN7": "coastal", "MBIN7": "coastal",
    "8651370": "coastal", "8658163": "coastal", "8661070": "coastal",
    "8652587": "harbor", "8654467": "harbor", "8656483": "harbor",
}
_EXPOSURE_RANK = {"offshore": 3, "coastal": 2, "airfield": 1, "harbor": 1}
EXPOSURE_TEXT = {"offshore": "offshore buoy", "coastal": "exposed coastal station",
                 "airfield": "airfield anemometer over land", "harbor": "sheltered harbor station"}
_WQ_HIST: dict = {}
_WQ_HIST_LOCK = threading.Lock()
# Test / injection hook: callable returning wind_stations-style rows. None = use wind_stations.assemble().
WIND_CORROBORATOR_SOURCE = None


def wind_exposure(sid: str | None) -> str:
    sid = str(sid or "")
    if sid in WIND_EXPOSURE:
        return WIND_EXPOSURE[sid]
    return "airfield" if sid[:1] == "K" and len(sid) == 4 else "coastal"


def _km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(1.0, a)))


def _wq_dt(v):
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def wind_history_note(sid: str | None, when, speed) -> None:
    """Remember one sustained-speed report per station time (3 h, in memory only)."""
    dt = _wq_dt(when)
    if not sid or dt is None or speed is None:
        return
    with _WQ_HIST_LOCK:
        rows = _WQ_HIST.setdefault(str(sid), {})
        rows[dt] = float(speed)
        for k in [k for k in rows if (dt - k).total_seconds() > 3 * 3600]:
            rows.pop(k, None)


def _history_strong(sid, dt) -> dict | None:
    with _WQ_HIST_LOCK:
        rows = dict(_WQ_HIST.get(str(sid)) or {})
    best = None
    for k, s in rows.items():
        age = (dt - k).total_seconds() / 60.0
        if 0 < age <= WQ_HISTORY_MIN and s >= WQ_STRONG_KT and (best is None or s > best["speedKt"]):
            best = {"speedKt": s, "time": iso(k)}
    return best


def _station_coords(sid, station: dict | None):
    st = station or {}
    if st.get("lat") is not None and st.get("lon") is not None:
        return float(st["lat"]), float(st["lon"])
    try:
        import wind_stations  # lazy: wind_stations imports this module
        for s in wind_stations.catalog_stations():
            if s["id"] == str(sid):
                return float(s["lat"]), float(s["lon"])
    except Exception:
        pass
    return None


def wind_corroborator_rows() -> list:
    """Observed-station rows (the Wind Viewer bundle). Never raises; [] when unavailable."""
    try:
        if WIND_CORROBORATOR_SOURCE is not None:
            return list(WIND_CORROBORATOR_SOURCE() or [])
        import wind_stations
        return list((wind_stations.assemble(budget_s=2.0) or {}).get("stations") or [])
    except Exception:
        return []


def _forecast_kt(text: str | None) -> str | None:
    m = re.search(r"\b(\d{1,2}) to (\d{1,2}) kt\b", text or "")
    if m and int(m.group(2)) >= WQ_STRONG_KT:
        return "%s to %s kt" % (m.group(1), m.group(2))
    return None


def wind_quality(sid, name, speed, gust, when, station: dict | None = None, rows: list | None = None,
                 forecast_text: str | None = None, exposure: str | None = None) -> dict:
    """Observation-quality record for one wind report. Pure apart from the in-memory history."""
    q = {"status": "ok", "rule": WQ_RULE}
    dt = _wq_dt(when)
    if speed is None or dt is None:
        return q
    near_zero = float(speed) <= WQ_NEAR_ZERO_KT and (gust is None or float(gust) <= WQ_NEAR_ZERO_KT)
    hist = _history_strong(sid, dt) if near_zero else None
    wind_history_note(sid, dt, speed)
    if not near_zero:
        return q
    exp = exposure or wind_exposure(sid)
    rank = _EXPOSURE_RANK.get(exp, 2)
    here = _station_coords(sid, station)
    if rows is None:
        rows = wind_corroborator_rows()
    strong, calm, comparable = [], [], 0
    if here:
        for r in rows or []:
            if str(r.get("id")) == str(sid) or r.get("status") != "fresh":
                continue
            w = r.get("wind") or {}
            rs, rt = w.get("speedKt"), _wq_dt(r.get("observedAt"))
            if rs is None or rt is None or r.get("lat") is None:
                continue
            if abs((rt - dt).total_seconds()) > WQ_TIME_WINDOW_MIN * 60:
                continue
            km = _km(here[0], here[1], float(r["lat"]), float(r["lon"]))
            rexp = wind_exposure(r.get("id"))
            if km > WQ_RADIUS_KM or _EXPOSURE_RANK.get(rexp, 2) > rank:
                continue
            comparable += 1
            item = {"id": r.get("id"), "name": r.get("name"), "speedKt": rs, "gustKt": w.get("gustKt"),
                    "time": iso(rt), "distanceKm": round(km, 1), "exposure": rexp}
            if rs <= WQ_CALM_CORROBORATES_KT:
                calm.append(item)
            elif rs >= WQ_STRONG_KT:
                strong.append(item)
    fc = _forecast_kt(forecast_text)
    q["exposure"] = exp
    q["forecastContext"] = fc
    if calm:
        q["corroboratedBy"] = calm[:3]
        return q
    if len(strong) >= 2 or (strong and hist):
        strong.sort(key=lambda x: -x["speedKt"])
        q.update({"status": "questionable", "label": "Questionable · uncorroborated",
                  "evidence": strong[:3], "ownHistory": hist})
        bits = ["%s %d kt at %s (%.0f km)" % (x["name"], round(x["speedKt"]), et_clock(x["time"]), x["distanceKm"])
                for x in strong[:2]]
        if hist:
            bits.append("this station %d kt at %s" % (round(hist["speedKt"]), et_clock(hist["time"])))
        q["note"] = ("Questionable, uncorroborated reading: %s reports %d kt at %s, but %s. Shown exactly as reported; "
                     "nothing has been substituted.%s" % (name or sid, round(float(speed)), et_clock(dt), "; ".join(bits),
                                                          (" NWS forecast context: %s." % fc) if fc else ""))
        return q
    q["comparableStations"] = comparable
    if comparable == 0:
        q["status"] = "unchecked"
        q["note"] = "Calm report not cross-checked: no comparable station within 40 km reported in the same hour."
    return q


def attach_wind_quality(rid, sel: dict, payload: dict | None = None, rows: list | None = None) -> dict:
    """windSelection copy whose display reading carries a separate 'quality' record.
    readings["wind"] itself is never mutated; values, station, time and units are unchanged."""
    if not isinstance(sel, dict):
        return sel
    r = sel.get("reading") or {}
    if r.get("status") != "ok" or not isinstance(r.get("values"), dict):
        return sel
    v, st = r["values"], r.get("station") or {}
    fc = (((payload or {}).get("marine") or {}).get("periods") or [{}])[0].get("text") if payload else None
    q = wind_quality(st.get("id"), st.get("name"), v.get("speedKt"), v.get("gustKt"), r.get("time"),
                     station=None, rows=rows, forecast_text=fc)
    out = dict(sel)
    disp = dict(r, quality=q)
    if q.get("status") == "questionable":
        # The explanation rides in the display copy's note; values, station, time and units are untouched.
        disp["note"] = ((str(r["note"]) + " ") if r.get("note") else "") + q["note"]
    out["reading"] = disp
    out["quality"] = q
    return out


def annotate_station_quality(rows: list) -> list:
    """Wind Viewer rows: the same quality record per fresh station, checked against the other rows."""
    out = []
    for r in rows or []:
        w = r.get("wind") or {}
        if r.get("status") == "fresh" and w.get("speedKt") is not None:
            r = dict(r)
            r["quality"] = wind_quality(r.get("id"), r.get("name"), w.get("speedKt"), w.get("gustKt"),
                                        r.get("observedAt"), station={"lat": r.get("lat"), "lon": r.get("lon")}, rows=rows)
        out.append(r)
    return out



def attach_from_payload(payload: dict | None, rows: list | None = None) -> dict:
    """windSelection for a conditions payload with the quality record attached (payload not mutated)."""
    import conditions
    payload = payload or {}
    rid = (payload.get("region") or {}).get("id")
    return attach_wind_quality(rid, conditions.chosen_wind(payload), payload, rows=rows)
