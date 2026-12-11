"""t750u item 6: the Hatteras backup is labelled 'Coastal backup station', not 'Related station'."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import helm_phase1
import wind_instrument as W
from test_wind_instrument import NOW, _r


def _hatteras(primary_status="stale", backup_age=10):
    rd = {"wind": _r(primary_status, "41025", "Diamond Shoals", 200),
          "harborWind": _r("ok", "8654467", "USCG Station Hatteras", backup_age, speed=11, d=45, stale=45)}
    return W.region_wind("hatteras", rd, now=NOW)


class BackupLabel(unittest.TestCase):
    def test_backup_state_label_and_identity(self):
        s = _hatteras()
        self.assertEqual((s["kind"], s["role"], s["station_id"]), ("related", "backup", "8654467"))
        self.assertEqual(s["label"], "COASTAL BACKUP STATION")

    def test_rendered_tag_and_station_name(self):
        html = helm_phase1.render_wind_instrument(_hatteras())
        self.assertIn("Coastal backup station", html)
        self.assertNotIn("Related station", html)
        self.assertIn("USCG Station Hatteras", html)  # the backup stays named, never anonymous

    def test_non_backup_related_readings_keep_related_station(self):
        card = {"key": "wind_obs", "kind": "rel", "kt": 8, "gust_kt": None, "deg": 225, "calm": False,
                "source": "NWS KNJM · Bogue Field MCALF, 2.1 mi", "when": "5:15 AM", "role": "primary"}
        s = W.from_byl_card(card, now=NOW)
        self.assertEqual(s["label"], "RELATED STATION")

    def test_primary_buoy_reporting_is_not_called_a_backup(self):
        rd = {"wind": _r("ok", "41025", "Diamond Shoals", 10, speed=14, d=200),
              "harborWind": _r("ok", "8654467", "USCG Station Hatteras", 10, speed=11, d=45, stale=45)}
        s = W.region_wind("hatteras", rd, now=NOW)
        self.assertEqual(s["role"], "primary")
        self.assertNotEqual(s["label"], "COASTAL BACKUP STATION")

    def test_missing_backup_is_unavailable_not_zero(self):
        rd = {"wind": _r("stale", "41025", "Diamond Shoals", 200),
              "harborWind": {"status": "unavailable", "station": {"id": "8654467", "name": "USCG Station Hatteras"}}}
        s = W.region_wind("hatteras", rd, now=NOW)
        self.assertNotEqual(s.get("speed_kt"), 0)
        self.assertIn(s["kind"], ("unavailable", "stale"))


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
# Duck Pier station review, Dec 9 2026 (Ed Priority 5). Nags Head wind, air and
# barometer are configured ["8651370" Duck Pier, "8652587" Oregon Inlet Marina].
# When Duck Pier has no usable report and the marina supplies the reading, the
# configured role ("Air at Duck Pier") must not keep naming Duck Pier, and the
# dashboard source caption must not call the marina the "preferred station"
# when the preferred station itself is the one shown (stale or unavailable).
# Frozen clock: NOW is the fixed instant from tests/test_wind_instrument.py.
# ---------------------------------------------------------------------------
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
from datetime import timedelta  # noqa: E402
from unittest.mock import patch  # noqa: E402

import conditions  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _nags():
    cfg = conditions.load_regions()
    reg = next(r for r in cfg["regions"] if r["id"] == "nags-head")
    return reg, cfg["stations"]


def _rep(age_min, **values):
    base = {"speedKt": 8.0, "gustKt": 10.0, "dirDeg": 0.0, "dirCompass": "N",
            "f": 53.4, "c": 11.9, "inHg": 30.10, "hPa": 1019.3}
    base.update(values)
    return {"time": NOW - timedelta(minutes=age_min), "url": "https://example.invalid/obs",
            "values": base, "raw": {}, "rawUnits": "test"}


def _resolve(kind, reports):
    reg, stations = _nags()
    with patch.object(conditions, "fetch_one", side_effect=lambda k, sid, s: reports.get(sid)):
        return conditions.resolve_reading(kind, reg["readings"][kind], stations, reg["anchor"], NOW)


class DuckPierFallbackLabels(unittest.TestCase):
    def test_primary_duck_ok_keeps_role(self):
        for kind in ("wind", "airTemp", "pressure"):
            out = _resolve(kind, {"8651370": _rep(10), "8652587": _rep(10)})
            self.assertEqual(out["status"], "ok")
            self.assertEqual(out["station"]["id"], "8651370")
            self.assertEqual(out["tried"], [])
        self.assertEqual(_resolve("airTemp", {"8651370": _rep(10)})["role"], "Air at Duck Pier")

    def test_duck_no_report_backup_names_marina_in_role(self):
        out = _resolve("airTemp", {"8651370": None, "8652587": _rep(10)})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["station"]["id"], "8652587")
        self.assertEqual(out["role"], "Air at Oregon Inlet Marina (sound side)")
        self.assertEqual(out["tried"], [{"id": "8651370", "result": "no report"}])
        p = _resolve("pressure", {"8651370": None, "8652587": _rep(10)})
        self.assertEqual(p["role"], "Barometer at Oregon Inlet Marina (sound side)")

    def test_duck_stale_backup_fresh_names_marina_in_role(self):
        out = _resolve("airTemp", {"8651370": _rep(180), "8652587": _rep(10)})
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["station"]["id"], "8652587")
        self.assertEqual(out["role"], "Air at Oregon Inlet Marina (sound side)")
        self.assertTrue(out["tried"][0]["result"].startswith("last report"))

    def test_duck_missing_both_unavailable_not_zero_or_calm(self):
        out = _resolve("wind", {"8651370": None, "8652587": None})
        self.assertEqual(out["status"], "unavailable")
        self.assertNotIn("values", out)
        self.assertEqual(out["role"], "Duck Pier")
        self.assertEqual([t["id"] for t in out["tried"]], ["8651370", "8652587"])

    def test_both_stale_shows_preferred_duck_as_stale(self):
        out = _resolve("wind", {"8651370": _rep(180), "8652587": _rep(150)})
        self.assertEqual(out["status"], "stale")
        self.assertEqual(out["station"]["id"], "8651370")

    def test_all_too_old_role_names_station_whose_last_report_is_cited(self):
        # Every source older than MAX_AGE_H (12 h): unavailable, nothing shown; the newest too-old report is cited.
        out = _resolve("airTemp", {"8651370": _rep(14 * 60), "8652587": _rep(13 * 60)})
        self.assertEqual(out["status"], "unavailable")
        self.assertNotIn("values", out)
        self.assertEqual(out["station"]["id"], "8652587")
        self.assertEqual(out["role"], "Air at Oregon Inlet Marina (sound side)")
        out = _resolve("airTemp", {"8651370": _rep(13 * 60), "8652587": _rep(20 * 60)})
        self.assertEqual(out["station"]["id"], "8651370")
        self.assertEqual(out["role"], "Air at Duck Pier")
        out = _resolve("airTemp", {"8651370": None, "8652587": None})
        self.assertEqual(out["role"], "Air at Duck Pier")

NODE = shutil.which("node")

_JS_EXTRACT = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) {
  const i = src.indexOf('function ' + name + '(');
  if (i < 0) throw new Error('missing ' + name);
  let depth = 0, j = src.indexOf('{', i);
  for (let k = j; k < src.length; k++) {
    if (src[k] === '{') depth++;
    else if (src[k] === '}') { depth--; if (depth === 0) return src.slice(i, k + 1); }
  }
}
eval(grab('shownFromBackup'));
const cases = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
console.log(JSON.stringify(cases.map(c => shownFromBackup(c))));
"""


@unittest.skipUnless(NODE, "node not installed")
class DashboardCaptionBackupWording(unittest.TestCase):
    def _run(self, cases):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            js = os.path.join(d, "x.js")
            cj = os.path.join(d, "c.json")
            open(js, "w").write(_JS_EXTRACT)
            json.dump(cases, open(cj, "w"))
            out = subprocess.run([NODE, js, str(ROOT / "dashboard.js"), cj], capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_caption_distinguishes_backup_from_also_checked(self):
        duck = {"id": "8651370"}
        marina = {"id": "8652587"}
        cases = [
            {"status": "ok", "station": marina, "tried": [{"id": "8651370", "result": "no report"}]},
            {"status": "stale", "station": marina, "tried": [{"id": "8651370", "result": "no report"}]},
            {"status": "stale", "station": duck, "tried": [{"id": "8651370", "result": "last report 3 h old"}, marina]},
            {"status": "unavailable", "station": duck, "tried": [{"id": "8651370", "result": "no report"}, marina]},
            {"status": "ok", "station": duck, "tried": []},
        ]
        self.assertEqual(self._run(cases), [True, True, False, False, False])

    def test_caption_text_for_unavailable_says_also_checked(self):
        src = (ROOT / "dashboard.js").read_text()
        self.assertIn('"<p>Also checked: "', src)
        self.assertIn("shownFromBackup(r)", src)
