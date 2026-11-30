"""Wind observation quality flag (Ed t629u D3, authorized t630u). Local fixtures only; no network."""
from __future__ import annotations

import copy
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import conditions  # noqa: E402
import wind_quality  # noqa: E402

T = datetime(2026, 11, 30, 14, 18, tzinfo=timezone.utc)   # 9:18 AM ET
JM = ("8658163", "Wrightsville Beach, Johnnie Mercer's Pier")


def row(sid, name, lat, lon, kt, gust=None, mins=-6, status="fresh"):
    return {"id": sid, "name": name, "lat": lat, "lon": lon, "status": status,
            "observedAt": conditions.iso(T + timedelta(minutes=mins)), "wind": {"speedKt": kt, "gustKt": gust}}


MBNN7 = lambda kt, **k: row("MBNN7", "Masonboro Inlet North", 34.171, -77.824, kt, **k)      # coastal, ~6 km
KILM = lambda kt, **k: row("KILM", "Wilmington International", 34.271, -77.903, kt, **k)     # airfield, ~12 km
B41038 = lambda kt, **k: row("41038", "Wrightsville / Masonboro (UNCW)", 34.141, -77.715, kt, **k)   # offshore
KSUT = lambda kt, **k: row("KSUT", "Cape Fear Regional, Oak Island", 33.931, -78.075, kt, **k)  # ~41 km


class Base(unittest.TestCase):
    def setUp(self):
        wind_quality._WQ_HIST.clear()

    def q(self, kt, gust, rows, sid=JM[0], name=JM[1], when=T, **kw):
        return wind_quality.wind_quality(sid, name, kt, gust, when, rows=rows, **kw)


class Scenarios(Base):
    def test_legitimate_calm_corroborated_by_nearby_calm(self):
        q = self.q(0, 1, [MBNN7(3), KILM(4)])
        self.assertEqual(q["status"], "ok")
        self.assertTrue(q["corroboratedBy"])

    def test_suspect_near_zero_with_two_comparable_strong_stations(self):
        q = self.q(0, 0, [MBNN7(17, gust=22), KILM(16, gust=24)], forecast_text="SW winds 20 to 25 kt")
        self.assertEqual(q["status"], "questionable")
        self.assertEqual(q["label"], "Questionable · uncorroborated")
        self.assertIn("Questionable, uncorroborated reading", q["note"])
        self.assertIn("Shown exactly as reported", q["note"])
        self.assertIn("20 to 25 kt", q["note"])
        for bad in ("broken", "fault", "failed", "malfunction"):
            self.assertNotIn(bad, q["note"].lower())

    def test_single_stronger_station_is_never_conclusive(self):
        self.assertNotEqual(self.q(0, 0, [MBNN7(19)])["status"], "questionable")

    def test_recent_drop_alone_is_never_conclusive(self):
        self.q(18, 24, [], when=T - timedelta(minutes=40))
        q = self.q(1, 2, [])
        self.assertNotEqual(q["status"], "questionable")

    def test_rapid_transition_front_passage_not_flagged(self):
        # This station was 18 kt 40 min ago; a neighbour is now light too: the calm is real.
        self.q(18, 24, [], when=T - timedelta(minutes=40))
        q = self.q(1, 2, [MBNN7(4), KILM(17)])
        self.assertEqual(q["status"], "ok")

    def test_one_strong_neighbour_plus_own_history_is_questionable(self):
        self.q(18, 24, [], when=T - timedelta(minutes=40))
        q = self.q(0, 0, [MBNN7(17)])
        self.assertEqual(q["status"], "questionable")
        self.assertIsNotNone(q["ownHistory"])

    def test_sheltered_station_not_judged_by_exposed_stations(self):
        # Duke Marine Lab (sheltered harbour) near-calm while Cape Lookout (exposed) and a buoy blow.
        rows = [row("CLKN7", "Cape Lookout", 34.611, -76.528, 20), row("41064", "Onslow Bay", 34.207, -76.949, 22)]
        q = self.q(1, 2, rows, sid="8656483", name="Beaufort, Duke Marine Lab")
        self.assertNotEqual(q["status"], "questionable")

    def test_sheltered_station_lighter_but_nonzero_is_ok(self):
        q = self.q(6, 9, [MBNN7(18), KILM(17)], sid="8656483", name="Beaufort, Duke Marine Lab")
        self.assertEqual(q["status"], "ok")

    def test_offshore_buoy_does_not_count_against_a_coastal_pier(self):
        self.assertNotEqual(self.q(0, 0, [B41038(25), MBNN7(17)])["status"], "questionable")

    def test_distance_and_time_window(self):
        self.assertNotEqual(self.q(0, 0, [KSUT(20), MBNN7(17, mins=-120)])["status"], "questionable")

    def test_unavailable_corroboration_neutral_note_only(self):
        q = self.q(0, 0, [], forecast_text="SW winds 20 to 25 kt")
        self.assertEqual(q["status"], "unchecked")
        self.assertIn("not cross-checked", q["note"])
        self.assertNotIn("Questionable", q["note"])

    def test_forecast_is_never_the_basis(self):
        q = self.q(0, 0, [MBNN7(8)], forecast_text="SW winds 25 to 30 kt with gusts up to 35 kt")
        self.assertEqual(q["status"], "ok")

    def test_recovery_clears_flag(self):
        self.assertEqual(self.q(0, 0, [MBNN7(17), KILM(16)])["status"], "questionable")
        self.assertEqual(self.q(16, 22, [MBNN7(17), KILM(16)], when=T + timedelta(minutes=12))["status"], "ok")

    def test_stale_or_gust_only_rows_ignored(self):
        rows = [MBNN7(17, status="stale"), KILM(16, status="gust_only")]
        self.assertNotEqual(self.q(0, 0, rows)["status"], "questionable")


class Selection(Base):
    def payload(self, kt):
        reading = {"kind": "observed", "status": "ok", "time": conditions.iso(T),
                   "station": {"id": JM[0], "name": JM[1]}, "values": {"speedKt": kt, "gustKt": 0, "dirDeg": None}}
        return {"readings": {"wind": reading}, "region": {"id": "wilmington"}}

    def test_original_reading_preserved_and_fields_distinct(self):
        p = self.payload(0)
        before = copy.deepcopy(p["readings"]["wind"])
        sel = wind_quality.attach_wind_quality("wilmington", conditions.select_wind("wilmington", p["readings"]), p,
                                             rows=[MBNN7(17), KILM(16)])
        self.assertEqual(p["readings"]["wind"], before)              # never mutated
        disp = sel["reading"]
        self.assertEqual(disp["values"], before["values"])           # same values and units
        self.assertEqual(disp["time"], before["time"])
        self.assertEqual(disp["station"], before["station"])
        self.assertEqual(disp["status"], "ok")                       # freshness unchanged
        self.assertEqual(sel["role"], "primary")                     # source type unchanged
        self.assertEqual(disp["quality"]["status"], "questionable")  # reliability is its own field
        self.assertNotIn("sourceRole", disp)                         # no silent backup
        self.assertNotIn("displayName", disp)                        # title unchanged; a separate chip shows quality
        self.assertIn("Questionable, uncorroborated reading", disp["note"])

    def test_api_conditions_attaches_quality_on_a_copy(self):
        src = (ROOT / "server.py").read_text()
        self.assertIn("payload = dict(payload, windSelection=wind_quality.attach_from_payload(payload))", src)
        p = self.payload(0)
        before = copy.deepcopy(p)
        sel = wind_quality.attach_from_payload(p, rows=[MBNN7(17), KILM(16)])
        self.assertEqual(p, before)
        self.assertEqual(sel["quality"]["status"], "questionable")


class Surfaces(Base):
    def test_dashboard_wind_viewer_brief_and_byl_wired(self):
        dash = (ROOT / "dashboard.js").read_text()
        self.assertIn("statusChip(r) + qualityChip(r) + kindTag(", dash)   # quality chip beside, not replacing, freshness
        self.assertIn('(r.note ? "<p>" + esc(r.note) + "</p>" : "")', dash)
        self.assertIn("wind_quality.annotate_station_quality", (ROOT / "server.py").read_text())
        self.assertIn("wind_quality.attach_from_payload(d)", (ROOT / "brief.py").read_text())
        self.assertIn("_wq.wind_quality(", (ROOT / "byl_data.py").read_text())

    def test_byl_card_carries_same_quality(self):
        import byl_data
        old = wind_quality.WIND_CORROBORATOR_SOURCE
        wind_quality.WIND_CORROBORATOR_SOURCE = lambda: [MBNN7(17), KILM(16)]
        try:
            class F:
                def get(self, kind, url):
                    return {"data": [{"t": "2026-11-30 14:18", "s": "0.0", "g": "0.0", "d": "200"}]}
            st = {"source": "NOAA CO-OPS", "id": JM[0], "name": JM[1], "distance_mi": 3.0, "exposure": "ocean_pier"}
            card = byl_data.wind_obs(st, T + timedelta(minutes=5), F())
        finally:
            wind_quality.WIND_CORROBORATOR_SOURCE = old
        self.assertEqual(card["quality"], "questionable")
        self.assertEqual(card["kt"], 0)
        self.assertTrue(card["note"].startswith("Questionable, uncorroborated reading"))

    def test_wind_viewer_rows_annotated(self):
        rows = [row(JM[0], JM[1], 34.2133, -77.7867, 0, gust=0), MBNN7(17), KILM(16)]
        out = wind_quality.annotate_station_quality(rows)
        self.assertEqual(out[0]["quality"]["status"], "questionable")
        self.assertEqual(out[1]["quality"]["status"], "ok")
        self.assertNotIn("quality", rows[0])



class SevenSurfaces(Base):
    """Ed t633u D1: the compact "Questionable reading" indication (text, never colour alone) on every surface,
    rendered from local fixtures. Readings, times, sources and units are unchanged; freshness and source type stay."""
    def setUp(self):
        super().setUp()
        self.old = wind_quality.WIND_CORROBORATOR_SOURCE
        wind_quality.WIND_CORROBORATOR_SOURCE = lambda: [MBNN7(17), KILM(16)]
        self.p = {"readings": {"wind": {"kind": "observed", "status": "ok", "time": conditions.iso(T),
                                        "station": {"id": JM[0], "name": JM[1]},
                                        "values": {"speedKt": 0, "gustKt": 0, "dirDeg": None}}},
                  "region": {"id": "wilmington"}}

    def tearDown(self):
        wind_quality.WIND_CORROBORATOR_SOURCE = self.old

    def test_public_homepage_tile_first_paint_and_async_section(self):
        import sprint_home
        m = sprint_home.salt_model(self.p)
        wt = m["tiles"][0]
        self.assertEqual(wt["quality"], "questionable")
        self.assertEqual(wt["num"], "0")                       # reading unchanged
        h = sprint_home.tile_html(wt)
        self.assertIn(">Questionable reading</span>", h)
        self.assertIn("t-kind", h)                              # source-type chip still there
        # The async refresh returns sprint_home.conditions_html(model) built by the same salt_model/tile_html path.
        self.assertIn("sprint_home.conditions_html(model", (ROOT / "server.py").read_text())

    def test_legacy_homepage_and_helm_instrument(self):
        import helm_phase1
        import signature_helm
        import sprint_home
        wt = sprint_home.salt_model(self.p)["tiles"][0]
        dial = signature_helm.dial_html(wt)
        self.assertIn("QUESTIONABLE READING", dial)
        self.assertIn('class="k obs">OBSERVED', dial)          # freshness/source chip unchanged
        inst = helm_phase1.render_wind_instrument({"kind": "observed", "speed_kt": 0, "station_name": JM[1]}, title="Wind")
        out = helm_phase1.wi_quality_chip(inst, "QUESTIONABLE READING" in dial)
        self.assertIn(">Questionable reading</span>", out)
        self.assertIn("wi-t-observed", out)
        self.assertEqual(helm_phase1.wi_quality_chip(inst, False), inst)
        self.assertIn('"QUESTIONABLE READING" in dial[2]', (ROOT / "helm_phase1.py").read_text())

    def test_homepage_first_paint_glance(self):
        import homepage_boot
        g = homepage_boot.render_glance_html(self.p)
        self.assertIn("questionable reading · ", g)
        self.assertIn("0 kt", g)

    def test_dashboard_chip_and_async_glance(self):
        dash = (ROOT / "dashboard.js").read_text()
        self.assertIn(">Questionable reading</span>", dash)
        self.assertIn('wQ + wSub, wr)', dash)

    def test_wind_viewer_station_panel(self):
        js = (ROOT / "wind-viewer.js").read_text()
        self.assertIn("Questionable reading · shown as reported", js)
        rows = wind_quality.annotate_station_quality([dict(row(JM[0], JM[1], 34.214, -77.785, 0, gust=0)), MBNN7(17), KILM(16)])
        self.assertEqual(rows[0]["quality"]["status"], "questionable")

    def test_byl_public_card_and_preview_instrument(self):
        import byl_page
        import helm_phase1
        import byl_data
        c = byl_data._card("wind_obs", "Wind now (observed)", "rel", "NOAA CO-OPS 8658163", "9:18 AM",
                           note="Questionable, uncorroborated reading: x.", kt=0, mph=0, gust_kt=0, gust_mph=0,
                           deg=None, dir="", calm=True, quality="questionable")
        self.assertIn(">Questionable reading</span>", byl_page.card_html(c))
        self.assertIn(">Questionable reading</span>", helm_phase1.wi_byl_wind_fragment(c))
        self.assertNotIn("Questionable reading", byl_page.card_html(dict(c, quality="ok")))

    def test_new_brief_wind_line(self):
        self.assertIn("wind_quality.attach_from_payload(d)", (ROOT / "brief.py").read_text())


if __name__ == "__main__":
    unittest.main()
