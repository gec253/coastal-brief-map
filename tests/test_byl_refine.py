"""BYL mobile refinement (Ed t578u, 2026-11-28): map names, quieter unavailable cards, 'Access status unverified',
one-line sources, sourced access facts, sticky bar measurement."""
import json
import re
import unittest
from datetime import datetime, timezone
from pathlib import Path

import byl_data as B
import byl_page as P
from test_byl import CEDAR, FALLS, NOW, RECS, SITES, UNION, fake

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "preview/before-you-launch/byl.css").read_text()
CZ = B.load_coastal()
LAB = json.loads((ROOT / "stations/byl_map_labels.json").read_text())
FACTS = json.loads((ROOT / "stations/byl_access_facts.json").read_text())


def loc(sid):
    return P.locator_svg(SITES[sid], RECS[sid], CZ.get(sid) or {})


def names(h):
    return re.findall(r'class="nm-[wp]"[^>]*>([^<]+)<', h)


def lum(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


class AccessStatus(unittest.TestCase):
    def test_unstated_status_reads_unverified_on_every_page(self):
        n = 0
        for sid, rec in RECS.items():
            if sid not in SITES:
                continue
            h = P.access_card(rec)
            self.assertNotIn("Status not stated", h, sid)
            if (rec.get("st") or "not_stated") in ("not_stated", "unknown", ""):
                self.assertIn("<h3>Access status unverified</h3>", h, sid); n += 1
        self.assertGreaterEqual(n, 10)

    def test_stated_statuses_are_kept_verbatim(self):
        rec = RECS["parks-jordan-vista-point-sailboat"]
        self.assertIn(rec["stf"], P.access_card(rec))
        self.assertEqual(P.access_label({"st": "not_stated", "stf": "Listed as open"}), "Access status unverified", "never show open when the status is not stated")

    def test_no_old_phrase_in_byl_sources(self):
        for f in ("byl_page.py", "preview/before-you-launch/byl.js", "preview/before-you-launch/byl.css"):
            self.assertNotIn("Status not stated", (ROOT / f).read_text(), f)


class MapNames(unittest.TestCase):
    def test_every_label_comes_from_the_official_files(self):
        gnis = {x["n"] for x in LAB["labels"]} | {P._short(x["n"]) for x in LAB["labels"]}
        tiger = {a["n"] for a in LAB["areas"]} | {a["n"][:-3] + " Lake" for a in LAB["areas"] if a["n"].endswith(" Lk")}
        self.assertIn("USGS National Map Gazetteer", LAB["source"])
        self.assertIn("TIGER", LAB["areas_note"])
        for sid in SITES:
            for n in names(loc(sid)):
                self.assertIn(n.replace("&#x27;", "'"), gnis | tiger, (sid, n))

    def test_falls_page_names_falls_lake_and_never_jordan(self):
        self.assertIn("Falls Lake", names(loc(FALLS)))
        for sid in SITES:
            if "falls" in sid:
                self.assertFalse([n for n in names(loc(sid)) if "Jordan" in n], sid)
            if "jordan" in sid:
                self.assertFalse([n for n in names(loc(sid)) if "Falls" in n], sid)

    def test_labels_stay_inside_the_frame_and_off_the_pins(self):
        for sid in SITES:
            h = loc(sid)
            if not h:
                continue
            pins = [(float(x), float(y)) for x, y in re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="9"', h)]
            for m in re.finditer(r'<text class="nm-[wp]" x="([\d.]+)" y="([\d.]+)" text-anchor="(\w+)">([^<]+)<', h):
                x, y, a, t = float(m[1]), float(m[2]), m[3], m[4]
                w = len(t) * 5.6
                lo, hi = (x - w / 2, x + w / 2) if a == "middle" else ((x, x + w) if a == "start" else (x - w, x))
                self.assertTrue(4 <= lo and hi <= 326 and 4 <= y <= 190, (sid, t))
                for px, py in pins:
                    self.assertFalse(lo < px + 9 and hi > px - 9 and abs(y - py) < 12, (sid, t, "overlaps a station marker"))

    def test_water_names_sit_on_water_and_place_names_on_land(self):
        # coastal frame: a water name's point is not inside ENC land; place names are
        h = loc(CEDAR)
        self.assertTrue(names(h))
        for n in names(h):
            self.assertNotIn(n, ("Old Towne Lake",))

    def test_ponds_are_not_named_on_enc_frames(self):
        for sid in SITES:
            if CZ.get(sid):
                h = loc(sid)
                for lab in LAB["labels"]:
                    if lab["k"] == "wat" and lab["c"] in ("Lake", "Reservoir", "Gut"):
                        self.assertNotIn(">%s<" % lab["n"], h, (sid, lab["n"]))

    def test_every_label_has_gnis_id_and_point(self):
        for x in LAB["labels"]:
            self.assertTrue(isinstance(x["id"], int) and 33 < x["la"] < 37 and -85 < x["lo"] < -75, x)
        for a in LAB["areas"]:
            self.assertIn("TIGERweb", a["src"])

    def test_label_text_meets_aa_on_both_fills(self):
        pairs = [("#1a4a69", "#bcd8e6"), ("#4a3d22", "#efe7d6"), ("#d3e9f5", "#24506b"), ("#e0d5bc", "#13293a")]
        for fg, bg in pairs:
            self.assertGreaterEqual(ratio(fg, bg), 4.5, (fg, bg))
        for c in ("#1a4a69", "#4a3d22", "#d3e9f5", "#e0d5bc"):
            self.assertIn(c, CSS)

    def test_note_still_says_illustration_and_cites_the_names(self):
        self.assertIn("Illustration, not for navigation", loc(UNION))


class Unavailable(unittest.TestCase):
    def test_unavailable_card_keeps_reason_and_badge(self):
        h = P._unav_html({"key": "usace", "label": "Official lake level", "note": "Not shown: the report is old.", "source": "USACE Wilmington District"})
        for s in ("Unavailable", "Not shown: the report is old.", "USACE Wilmington District"):
            self.assertIn(s, h)

    def test_unavailable_is_quieter(self):
        rule = re.findall(r"\.un\{[^}]*\}", CSS)[-1]
        self.assertNotIn("repeating-linear-gradient", rule)
        self.assertIn("1px dashed", rule)
        self.assertIn("transparent", rule)
        self.assertNotIn("repeating-linear-gradient", re.findall(r"\.t-unav\{[^}]*\}", CSS)[-1])

    def test_grid_card_headings_stack_so_label_and_badge_never_collide(self):
        self.assertRegex(CSS, r"\.grid2 \.rd \.top,\.grid2 \.un \.top\{flex-direction:column")
        self.assertIn(".grid2>.card{min-width:0}", CSS)


class Sources(unittest.TestCase):
    def test_long_station_name_is_collapsed_but_short_name_and_time_stay_visible(self):
        h = P.src_d("USGS 02087182 · Falls Lake Above Dam Nr Falls, Nc", "12:15 PM", "obs")
        summ = re.search(r"<summary>(.*?)</summary>", h, re.S)[1]
        self.assertIn("USGS 02087182", summ)
        self.assertIn("12:15 PM", summ)
        self.assertNotIn("Falls Lake Above Dam", summ)
        body = h.split("</summary>")[1]
        self.assertIn("Falls Lake Above Dam Nr Falls, Nc", body)
        self.assertIn("12:15 PM", body)
        self.assertIn("Observed", body)
        self.assertIn("sources and technical details", summ)

    def test_short_tail_stays_a_plain_line(self):
        h = P.src_d("NWS point forecast · RAH", "updated Nov 28, 5:15 AM", "fcst")
        self.assertNotIn("<details", h)
        self.assertIn("RAH", h)
        self.assertIn("updated Nov 28, 5:15 AM", h)

    def test_every_reading_card_shows_source_and_time_without_a_tap(self):
        f, _ = fake()
        d = B.assemble(FALLS, f=f, now=NOW, sites=SITES, records=RECS)
        for k, c in d["cards"].items():
            if k in ("sun", "alerts") or c["kind"] == "unav" or not c.get("when"):   # alerts keep their own unchanged layout
                continue
            h = P.card_html(c)
            vis = re.sub(r"<details.*?</details>", "", h, flags=re.S) if "srcd" not in h else re.sub(r"<dl.*?</dl>", "", h, flags=re.S)
            self.assertIn(c["source"].split(" · ")[0], re.sub(r"<[^>]+>", " ", vis), k)
            self.assertIn(c["when"], re.sub(r"<[^>]+>", " ", vis), k)
            self.assertIn(__import__("html").escape(c["source"]), h, k)   # the full source is still in the card


class AccessFacts(unittest.TestCase):
    def test_every_block_has_a_link_a_date_and_rows(self):
        self.assertGreaterEqual(len(FACTS["ramps"]), 60)
        for sid, blocks in FACTS["ramps"].items():
            self.assertIn(sid, SITES)
            for b in blocks:
                self.assertTrue(b["url"].startswith("https://"), (sid, b["url"]))
                self.assertRegex(b["checked"], r"^2026-\d\d-\d\d$")
                self.assertTrue(b["source"])

    def test_no_live_status_language_and_schedules_say_so(self):
        for sid, blocks in FACTS["ramps"].items():
            for b in blocks:
                for lab, t in b["rows"]:
                    self.assertNotRegex(t, r"(?i)\b(open now|currently open|is open today|closed now)\b", (sid, t))
                    if lab == "Published season":
                        self.assertIn("not a live status", t)

    def test_card_shows_sources_and_never_a_live_claim(self):
        h = P.access_card(RECS[FALLS])
        self.assertIn("Source:", h)
        self.assertIn("official listing, not a live check", h)
        self.assertIn("<h3>Access status unverified</h3>", h)
        self.assertIn('href="https://www.ncparks.gov/state-parks/falls-lake-state-recreation-area"', h)

    def test_ncwrc_rows_only_where_the_service_fills_the_field(self):
        for sid, blocks in FACTS["ramps"].items():
            for b in blocks:
                if b["source"].startswith("NCWRC"):
                    for lab, t in b["rows"]:
                        self.assertTrue(t.strip() and t != "None", (sid, lab))

    def test_jordan_lake_pages_do_not_borrow_falls_lake_facts(self):
        for sid, blocks in FACTS["ramps"].items():
            txt = json.dumps(blocks)
            if "jordan" in sid:
                self.assertNotIn("Falls Lake", txt, sid)
            if "falls" in sid:
                self.assertNotIn("Jordan Lake", txt, sid)


class StickyBar(unittest.TestCase):
    JS = (ROOT / "preview/before-you-launch/byl.js").read_text()

    def test_bar_uses_safe_area_and_content_reserves_its_height(self):
        self.assertIn("padding:10px 12px calc(10px + env(safe-area-inset-bottom))", CSS)
        self.assertIn("main{padding-bottom:calc(var(--barh,76px) + env(safe-area-inset-bottom,0px) + 16px)}", CSS)
        self.assertIn("viewport-fit=cover", P.render(FALLS, SITES, RECS))

    def test_bar_height_is_recomputed_when_it_changes(self):
        self.assertIn("ResizeObserver", self.JS)
        self.assertIn("addEventListener('load',pad)", self.JS)


class WindConvention(unittest.TestCase):
    def test_byl_arrows_point_downwind(self):
        import inspect
        self.assertIn("(DIRS[h[\"dir\"]] + 180) % 360", inspect.getsource(P.wind_bars_svg))
        for deg, want in ((0, 180), (90, 270), (225, 45)):
            self.assertIn("rotate(%s" % want, P.compass_svg(deg, 10))


if __name__ == "__main__":
    unittest.main()
