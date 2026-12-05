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
