#!/usr/bin/env python3
"""Build stations/byl_access_facts.json: verified, sourced access details for the 79 BYL pilot ramps.

Two kinds of block, each with its source link and the date it was checked:
  1. NCWRC Boating Access Areas feature service attributes for the 61 NCWRC ramps (lanes, restroom, lighting, parking
     surface, caution notes, closure reason, contact). Only fields the service actually fills are written; a blank is
     omitted, never turned into "none".
  2. Hand-verified facts read on an official agency page (N.C. State Parks, USACE, City of New Bern, Town of Atlantic Beach,
     City of Morehead City). Every line is quoted or closely paraphrased from that page; schedules are labelled as
     published schedules. Nothing here states whether a ramp is open or closed right now.
Run: python3 scripts/build_byl_access_facts.py
"""
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import byl_data as B  # noqa: E402
from build_ramps_statewide import slugify  # noqa: E402

LAYER = "https://services1.arcgis.com/YfqBAUM5nWR3yhGP/arcgis/rest/services/NCWRC_Boating_Access_Areas_view/FeatureServer/0/query"
PAGE = "https://www.ncwildlife.gov/boating/boating-access-areas"
TODAY = time.strftime("%Y-%m-%d")

FALLS = "https://www.ncparks.gov/state-parks/falls-lake-state-recreation-area"
FALLS_PLAN = FALLS + "/plan-your-visit"
JORDAN = "https://www.ncparks.gov/state-parks/jordan-lake-state-recreation-area"
FALLS_HOURS = "N.C. State Parks day-use hours: 8 a.m. to 6 p.m. in winter (winter hours through Feb. 28, 2027). The park is closed Christmas Day."
MANUAL = {
    "parks-falls-rolling-view": [("N.C. State Parks, Falls Lake SRA operating season", FALLS, [
        ["Published season", "Rolling View day-use area, including the boat ramp: Open year-round (2026 operating season schedule). A schedule, not a live status."],
        ["Day-use hours", FALLS_HOURS]])],
    "parks-falls-highway-50": [("N.C. State Parks, Falls Lake SRA operating season", FALLS, [
        ["Published season", "Highway 50 day-use area boat ramp: Open year-round (2026 operating season schedule). A schedule, not a live status."],
        ["Day-use hours", FALLS_HOURS]])],
    "parks-falls-beaverdam": [("N.C. State Parks, Falls Lake SRA operating season", FALLS, [
        ["Published season", "Beaverdam day-use area, including the boat ramp (non-gas only): Open year-round (2026 operating season schedule). A schedule, not a live status."],
        ["Motors", "Gas-motored boats are prohibited on Beaverdam Lake (N.C. State Parks, Plan Your Visit)."]])],
    "parks-falls-bw-wells-campers": [("N.C. State Parks, Falls Lake SRA Plan Your Visit", FALLS_PLAN, [
        ["Who may use it", "B.W. Wells boat ramp is marked for campers only in the park's amenities table."]])],
    "parks-falls-holly-point-campers": [("N.C. State Parks, Falls Lake SRA Plan Your Visit", FALLS_PLAN, [
        ["Who may use it", "Holly Point boat ramp is marked for campers only in the park's amenities table."]])],
    "parks-jordan-ebenezer": [("N.C. State Parks, Jordan Lake SRA", JORDAN, [
        ["Published season", "Ebenezer Church day-use area: Open year-round (2026 and 2027 operating season schedules). A schedule, not a live status."],
        ["State Parks says", "Highlights at this access: 24-hour boat ramp (Ebenezer Church Access page)."]])],
    "parks-jordan-new-hope": [("N.C. State Parks, Jordan Lake SRA", JORDAN, [
        ["Published season", "New Hope Overlook trail and boat ramp: Open year-round (2026 and 2027 operating season schedules). A schedule, not a live status."]])],
    "parks-jordan-seaforth": [("N.C. State Parks, Jordan Lake SRA", JORDAN, [
        ["Published season", "Seaforth boat ramp: March 2 to Nov. 30, 2026 (2026 operating season schedule). A schedule, not a live status."]])],
    "usace-jordan-poes-ridge": [("U.S. Army Corps of Engineers, Wilmington District, B. Everett Jordan Lake recreation",
                                 "https://www.saw.usace.army.mil/Locations/District-Lakes-and-Dams/B-Everett-Jordan/Recreation/", [
        ["USACE hours", "Poe's Ridge Boat Ramp: open 24 hours, 7 days a week. The same page says: except for periods of high or low water, the ramp is open 24 hours per day every day."]])],
    "local-newbern-union-point": [("City of New Bern, Union Point Park Complex (RecDesk)", "https://newbern.recdesk.com/Community/Facility/Detail?facilityId=50", [
        ["City hours", "Union Point Park Complex, which includes the boat launch: 8:00 AM to 8:00 PM, every day. Hours listed for the park complex, not for the ramp alone."]])],
    "local-atlantic-beach-moonlight-drive": [("Town of Atlantic Beach, public beach accesses", "https://atlanticbeach-nc.com/play/beach-access/", [
        ["Parking", "Moonlight Drive Ramp: parking for 3 vehicles with trailers (town page: parking is limited)."]])],
    "local-atlantic-beach-west-bogue-sound": [("Town of Atlantic Beach, public beach accesses", "https://atlanticbeach-nc.com/play/beach-access/", [
        ["Parking", "West Bogue Sound Drive Ramp: no parking (town page)."]])],
    "local-morehead-south-10th": [("City of Morehead City, South 10th Street Beach Access & Boat Ramp",
                                   "https://www.moreheadcitync.gov/Facilities/Facility/Details/South-10th-Street-Beach-Access-Boat-Ramp-24", [
        ["City page", "Boat launch (1) for boats 16 feet or less; floating day dock with a 90-minute limit; parking; pier; kayak launch."]])],
}


def mi(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(x))


def yn(v):
    return None if v is None else ("Yes" if v == 1 else "No")


def ncwrc_rows(a):
    rows = []
    if a.get("Launch_Lane_No"):
        rows.append(["Launch lanes", str(a["Launch_Lane_No"])])
    for lab, k in (("Restroom", "Restroom"), ("Lighting", "Lighting")):
        if yn(a.get(k)):
            rows.append([lab, yn(a[k])])
    if a.get("Parking_Surface"):
        rows.append(["Parking surface", a["Parking_Surface"].title()])
    if a.get("Motorboats_Restricted") == 1:
        rows.append(["Motorboats", "Restricted (NCWRC data)"])
    cn = (a.get("Caution_Notes") or "").strip()
    if cn and cn != "<Null>":
        rows.append(["NCWRC caution", cn.capitalize() if cn.isupper() else cn])
    cr = (a.get("Closure_Reason") or "").strip()
    if cr:
        rows.append(["NCWRC closure reason", cr.capitalize() if cr.isupper() else cr])
    if a.get("Phone"):
        rows.append(["NCWRC phone", a["Phone"]])
    return rows


def main():
    recs = {k: v for k, v in B.load_records().items() if k in B.load_sites()}   # the 79 pilot ramps only
    prm = {"where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json"}
    feats = json.load(urllib.request.urlopen(LAYER + "?" + urllib.parse.urlencode(prm), timeout=60))["features"]
    by = {}
    for f in feats:
        a = f["attributes"]
        by.setdefault("baa-" + slugify(a.get("BAA_Name")), []).append(a)
    ramps, miss = {}, []
    for sid, r in recs.items():
        if not sid.startswith("baa-"):
            continue
        c = by.get(sid)
        if not c:
            miss.append(sid); continue
        a = min(c, key=lambda x: mi(r["la"], r["lo"], x["Latitude"], x["Longitude"]) if r.get("la") is not None else 0)
        if r.get("la") is not None and mi(r["la"], r["lo"], a["Latitude"], a["Longitude"]) > 0.1:
            miss.append(sid + " (too far)"); continue
        ramps.setdefault(sid, []).append({"source": "NCWRC Boating Access Areas feature service", "url": PAGE, "checked": TODAY, "rows": ncwrc_rows(a)})
    for sid, blocks in MANUAL.items():
        for src, url, rows in blocks:
            ramps.setdefault(sid, []).append({"source": src, "url": url, "checked": TODAY, "rows": rows})
    doc = {"note": "Verified, sourced access details. Official listings and published schedules only; none of this states whether a ramp is open or closed now.",
           "retrieved": TODAY, "ramps": ramps}
    (ROOT / "stations/byl_access_facts.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(len(ramps), "ramps with facts; unmatched:", miss)


if __name__ == "__main__":
    main()
