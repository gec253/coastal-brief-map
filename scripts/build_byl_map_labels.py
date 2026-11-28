#!/usr/bin/env python3
"""Build stations/byl_map_labels.json: official place and water names for the BYL station maps.

Names and coordinates come only from the USGS National Map Gazetteer (GNIS), the federal standard for geographic
names (carto.nationalmap.gov geonames MapServer: layer 1 incorporated places, 2 census-designated places, 7 other
hydrographic features). Each label keeps its GNIS id and point exactly as published; nothing is moved or guessed.
Only features inside a station-map frame of the 79 pilot pages are kept. Water labels also need the GNIS point to
fall on drawn water, which byl_page checks at render time. Run: python3 scripts/build_byl_map_labels.py
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import byl_data as B  # noqa: E402
import byl_page as P  # noqa: E402

BASE = "https://carto.nationalmap.gov/arcgis/rest/services/geonames/MapServer/%d/query"
LAYERS = {1: "inc", 2: "cdp", 7: "wat"}
WATER = {"Lake", "Reservoir", "Bay", "Channel", "Sound", "Lagoon", "Harbor", "Inlet", "Gut", "Estuary", "Bend", "Basin"}


def q(layer, box):
    prm = {"where": "state_alpha='NC'", "geometry": "%f,%f,%f,%f" % box, "geometryType": "esriGeometryEnvelope", "inSR": 4326,
           "outFields": "gaz_id,gaz_name,gaz_featureclass,county_name", "returnGeometry": "true", "outSR": 4326, "f": "json"}
    url = BASE % layer + "?" + urllib.parse.urlencode(prm)
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(url, timeout=40)).get("features", [])
        except Exception:
            time.sleep(2)
    raise SystemExit("GNIS query failed")


TIGER = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Hydro/MapServer/1/query"


def tiger_areas(box):
    prm = {"where": "AREAWATER>=400000 AND MTFCC IN ('H2030','H2040','H3010') AND NAME IS NOT NULL", "geometry": "%f,%f,%f,%f" % box,
           "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects", "outFields": "NAME,MTFCC,OID",
           "returnGeometry": "true", "outSR": 4326, "maxAllowableOffset": 0.0004, "f": "json"}
    url = TIGER + "?" + urllib.parse.urlencode(prm)
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(url, timeout=60)).get("features", [])
        except Exception:
            time.sleep(2)
    raise SystemExit("TIGERweb query failed")


def interior(rings, box, k, avoid=()):
    """Point inside the official polygon (and the map frame) farthest from every edge: a computed anchor, never an eyeball."""
    import math
    x0, y0, x1, y1 = box
    segs = [(a, b) for r in rings for a, b in zip(r, r[1:] + r[:1])]

    def inside(lo, la):
        c = False
        for a, b in segs:
            if (a[1] > la) != (b[1] > la) and lo < (b[0] - a[0]) * (la - a[1]) / (b[1] - a[1]) + a[0]:
                c = not c
        return c

    def dist(lo, la):
        d = 9e9
        for a, b in segs:
            ax, ay, bx, by = a[0] * k, a[1], b[0] * k, b[1]
            px, py = lo * k, la
            dx, dy = bx - ax, by - ay
            t = 0 if dx == dy == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
            d = min(d, math.hypot(px - ax - t * dx, py - ay - t * dy))
        return d
    best = None
    for i in range(9, 81):
        for j in range(6, 50):
            lo, la = x0 + (x1 - x0) * i / 90, y0 + (y1 - y0) * j / 56
            if any(math.hypot((lo - a) * k, la - b) < 0.02 * (y1 - y0) / 0.1 + 0.012 for a, b in avoid):
                continue
            if inside(lo, la):
                d = dist(lo, la)
                if best is None or d > best[0]:
                    best = (d, lo, la)
    return best


def main():
    sites, recs, cz = B.load_sites(), B.load_records(), B.load_coastal()
    out = {}
    for sid, site in sites.items():
        rec = recs[sid]
        if rec.get("la") is None:
            continue
        pts = P.locator_points(site, rec, cz.get(sid) or {})
        if not pts:
            continue
        x0, y0, x1, y1 = P.locator_frame(rec, pts)[:4]
        for layer, kind in LAYERS.items():
            for f in q(layer, (x0, y0, x1, y1)):
                a, g = f["attributes"], f.get("geometry") or {}
                pt = (g.get("points") or [None])[0] if "points" in g else ([g["x"], g["y"]] if "x" in g and "y" in g else None)
                if not pt or a.get("gaz_id") is None:
                    continue
                cls = a.get("gaz_featureclass") or ""
                if kind == "wat" and cls not in WATER:
                    continue
                out[a["gaz_id"]] = {"id": a["gaz_id"], "n": a["gaz_name"], "c": cls, "k": kind, "la": round(pt[1], 6), "lo": round(pt[0], 6)}
    labels = sorted(out.values(), key=lambda x: x["id"])
    areas = []
    import math
    for sid, site in sites.items():
        rec = recs[sid]
        pts = P.locator_points(site, rec, cz.get(sid) or {}) if rec.get("la") is not None else []
        if not pts or cz.get(sid):
            continue
        fr = P.locator_frame(rec, pts)
        box, k = fr[:4], fr[4]
        for f in tiger_areas(box):
            a = f["attributes"]
            rings = [[tuple(p) for p in r] for r in (f.get("geometry") or {}).get("rings", [])]
            b = interior(rings, box, k, [(rec["lo"], rec["la"])] + [(q[4], q[3]) for q in pts]) if rings else None
            if b and b[0] > 0.0012:
                areas.append({"page": sid, "n": a["NAME"], "src": "TIGERweb Hydro/MapServer/1 OID %s %s" % (a["OID"], a["MTFCC"]),
                              "la": round(b[2], 5), "lo": round(b[1], 5), "r": round(b[0], 4)})
    doc = {"source": "USGS National Map Gazetteer (GNIS), https://carto.nationalmap.gov/arcgis/rest/services/geonames/MapServer; "
                     "layers 1, 2 and 7; points as published (NAD83/WGS84 degrees). U.S. Geological Survey, public domain.",
           "areas_note": "areas: names from U.S. Census TIGER/Line areal hydrography (TIGERweb Hydro layer 1, public domain); the point is the "
                        "interior point of that official polygon inside the page's map frame, farthest from its edges (computed, not placed by eye).",
           "retrieved": time.strftime("%Y-%m-%d"), "labels": labels, "areas": areas}
    (ROOT / "stations/byl_map_labels.json").write_text(json.dumps(doc, indent=0, separators=(",", ":")) + "\n")
    print(len(labels), "labels", len(areas), "areas")


if __name__ == "__main__":
    main()
