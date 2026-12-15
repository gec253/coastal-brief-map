"""Regression coverage for two public-endpoint corrections (Ed Dec 15 2026, Phase Three, proposed authorization reference CB-2026-12-15-P3-PROD-01):
  1. /api/snapshot and /data/snapshot.json are retired: HTTP 410 Gone, flat explanatory JSON, no readings, never an all-clear.
  2. /data/ads.json is not publicly served (404, every path variant); /api/ads keeps working; the other data/*.json files stay public.
Offline: no network and no write to data/ads.json (server.get_ads is stubbed for the /api/ads routing check)."""
import json
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import server  # noqa: E402

OTHER_DATA_FILES = ["featured-photos.json", "homepage-feature.json", "regions.json", "tide-stations.json", "whats_biting.json",
                    "wind-labels.json", "wind-stations.json", "windspd-colors.json"]
SNAPSHOT_VARIANTS = ["/api/snapshot", "/api/snapshot/", "/api/snapshot?x=1", "/api/Snapshot", "/data/snapshot.json",
                     "/data/Snapshot.JSON", "/data/%73napshot.json", "/data//snapshot.json", "/data/./snapshot.json",
                     "/data/x/../snapshot.json", "//data/snapshot.json", "//api/snapshot", "/data/snapshot.json?v=1", "/api/%73napshot"]
ADS_JSON_VARIANTS = ["/data/ads.json", "/data/ADS.json", "/data/%61ds.json", "/data//ads.json", "/data/./ads.json",
                     "/data/x/../ads.json", "//data/ads.json", "///data/ads.json", "/data/ads.json?v=1", "/data/Ads.Json"]
FORBIDDEN_SNAPSHOT_KEYS = ("alerts", "buoy", "tides", "forecast", "count", "features", "sst", "adPause", "clear", "allClear",
                           "all_clear", "wind", "waves", "readings", "knownWarnings", "generatedAt", "fetchedAtET", "fetchedAtISO")


class EndpointCorrections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def req(self, path, method="GET"):
        c = HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=20)
        try:
            c.request(method, path)
            r = c.getresponse()
            return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
        finally:
            c.close()

    def test_snapshot_paths_return_410_with_flat_explanatory_body(self):
        for p in SNAPSHOT_VARIANTS:
            st, h, b = self.req(p)
            self.assertEqual(st, 410, p)
            self.assertEqual(h.get("cache-control"), "no-store", p)
            self.assertTrue(h.get("content-type", "").startswith("application/json"), p)
            self.assertIn("x-cb-release", h, p)
            j = json.loads(b)
            self.assertIs(j["ok"], False, p)
            self.assertIs(j["retired"], True, p)
            self.assertEqual(j["status"], 410, p)
            self.assertEqual(j["currentConditions"], "/api/conditions", p)
            self.assertEqual(j["officialAlerts"], "https://www.weather.gov/alerts", p)
            for k in FORBIDDEN_SNAPSHOT_KEYS:
                self.assertNotIn(k, j, (p, k))
            for v in j.values():
                self.assertNotIsInstance(v, (list, dict), p)
            self.assertIn("Nov 10 2026", j["message"], p)
            self.assertIn("not an all-clear", j["message"], p)
            self.assertNotIn("Beaufort", b.decode(), p)
            self.assertNotIn("41025", b.decode(), p)

    def test_snapshot_head_returns_410_with_no_body(self):
        for p in SNAPSHOT_VARIANTS:
            st, h, b = self.req(p, "HEAD")
            self.assertEqual((st, b), (410, b""), p)
            self.assertEqual(h.get("cache-control"), "no-store", p)

    def test_snapshot_post_is_not_served(self):
        c = HTTPConnection("127.0.0.1", self.httpd.server_address[1], timeout=20)
        try:
            c.request("POST", "/api/snapshot", body=b"{}")
            r = c.getresponse()
            r.read()
        finally:
            c.close()
        self.assertNotEqual(r.status, 200)

    def test_snapshot_file_stays_in_repo_but_is_never_served(self):
        self.assertTrue((ROOT / "data" / "snapshot.json").is_file())
        st, _, b = self.req("/data/snapshot.json")
        self.assertEqual(st, 410)
        self.assertNotIn(b"2026-11-10T", b)

    def test_ads_json_variants_are_404_for_get_and_head(self):
        for p in ADS_JSON_VARIANTS:
            for m in ("GET", "HEAD"):
                st, _, b = self.req(p, m)
                self.assertEqual(st, 404, (m, p))
                if m == "GET":
                    self.assertNotIn(b"adsOn", b, p)

    def test_static_allowed_unit(self):
        self.assertFalse(server._static_allowed("/data/ads.json"))
        for n in OTHER_DATA_FILES:
            self.assertTrue(server._static_allowed("/data/" + n), n)
        for p in ("/", "/index.html", "/styles.css", "/app.js"):
            self.assertTrue(server._static_allowed(p), p)
        for p in ("/docs/x.md", "/tests/x.py", "/stations/x.json", "/server.py"):
            self.assertFalse(server._static_allowed(p), p)

    def test_api_ads_route_still_works_while_ads_json_is_denied(self):
        stub = {"adsOn": False, "mode": "paused", "hardPause": True, "reducedRegions": [], "reasons": ["stub"]}
        with mock.patch.object(server, "get_ads", return_value=stub):
            for p in ("/api/ads", "/api/ads?x=1"):
                st, h, b = self.req(p)
                self.assertEqual(st, 200, p)
                self.assertTrue(h.get("content-type", "").startswith("application/json"), p)
                self.assertEqual(json.loads(b), stub, p)
            self.assertEqual(self.req("/data/ads.json")[0], 404)
        self.assertTrue(callable(server.evaluate_ads))
        self.assertEqual(server.ADS_PATH, Path(server.ROOT) / "data" / "ads.json")

    def test_other_data_files_unchanged_and_public(self):
        for n in OTHER_DATA_FILES:
            for m in ("GET", "HEAD"):
                st, _, b = self.req("/data/" + n, m)
                self.assertEqual(st, 200, (m, n))
                if m == "GET":
                    self.assertEqual(b, (ROOT / "data" / n).read_bytes(), n)

    def test_unrelated_routes_unchanged(self):
        for p, want in (("/api/health", 200), ("/styles.css", 200), ("/app.js", 200), ("/data/", 404), ("/data/nothing.json", 404),
                        ("/tests/test_x.py", 404), ("/docs/README.md", 404)):
            self.assertEqual(self.req(p)[0], want, p)


if __name__ == "__main__":
    unittest.main()
