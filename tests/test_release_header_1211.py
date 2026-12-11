"""X-CB-Release runtime identity header (Ed Dec 10 2026 evening directive t827u, Priority 1).

The header must carry the identity of the RUNNING build (RENDER_GIT_COMMIT, else the local checkout's git HEAD, else
"unknown"), never a hardcoded or assumed commit, and must expose nothing but a 7-character commit id.
"""
import re
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SHAPE = re.compile(r"^(?:[0-9a-f]{7}|unknown)$")


def _git_head():
    out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return out[:7] if len(out) == 40 else "unknown"


class ResolveReleaseId(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls.nogit = tempfile.TemporaryDirectory()  # outside any git checkout

    @classmethod
    def tearDownClass(cls):
        cls.nogit.cleanup()

    def test_render_commit_is_used_and_shortened(self):
        for full in ("abcdef0123456789abcdef0123456789abcdef01", "0123456789abcdef0123456789abcdef01234567"):
            self.assertEqual(self.server._resolve_release_id({"RENDER_GIT_COMMIT": full}, self.nogit.name), full[:7])
        self.assertEqual(self.server._resolve_release_id({"RENDER_GIT_COMMIT": " 85d535b45e862b66ef91e1074ec8a7de7fd3bc1c\n"},
                                                         self.nogit.name), "85d535b")

    def test_invalid_render_values_are_never_echoed(self):
        sentinel = "SENTINEL-SECRET-VALUE-do-not-echo"
        for bad in ("", " ", "main", "abc12", "ABCDEF0123456789ABCDEF0123456789ABCDEF01", "85d535b; rm -rf /",
                    "../../etc/passwd", "a" * 41, sentinel, "85d535b\r\nX-Injected: 1"):
            got = self.server._resolve_release_id({"RENDER_GIT_COMMIT": bad}, self.nogit.name)
            self.assertEqual(got, "unknown", repr(bad))
            self.assertNotIn("SENTINEL", got)

    def test_local_checkout_head_when_not_on_render(self):
        self.assertEqual(self.server._resolve_release_id({}, ROOT), _git_head())
        self.assertRegex(_git_head(), r"^[0-9a-f]{7}$")

    def test_render_commit_takes_precedence_over_local_git(self):
        self.assertEqual(self.server._resolve_release_id({"RENDER_GIT_COMMIT": "f" * 40}, ROOT), "fffffff")

    def test_unknown_when_git_is_unavailable_or_fails(self):
        self.assertEqual(self.server._resolve_release_id({}, self.nogit.name), "unknown")
        with mock.patch("subprocess.run", side_effect=FileNotFoundError("git")):
            self.assertEqual(self.server._resolve_release_id({}, ROOT), "unknown")
        with mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("git", 5)):
            self.assertEqual(self.server._resolve_release_id({}, ROOT), "unknown")

    def test_module_value_is_resolved_not_hardcoded(self):
        import os
        self.assertRegex(self.server.RELEASE_ID, SHAPE)
        self.assertEqual(self.server.RELEASE_ID, self.server._resolve_release_id(os.environ, ROOT))
        src = (ROOT / "server.py").read_text()
        self.assertEqual(src.count('"X-CB-Release"'), 1)
        self.assertIn('self.send_header("X-CB-Release", RELEASE_ID)', src)
        self.assertIn("RELEASE_ID = _resolve_release_id()", src)
        self.assertIsNone(re.search(r"RELEASE_ID\s*=\s*['\"]", src), "RELEASE_ID must not be a string literal")


class ReleaseHeaderOnResponses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _fetch(self, path, method="GET"):
        req = urllib.request.Request(self.base + path, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.headers

    def test_header_on_api_static_head_and_error_responses(self):
        for path, method, status in (("/api/health", "GET", 200), ("/api/health", "HEAD", 404), ("/lake.js", "HEAD", 404),  # HEAD there is 404 (unchanged behavior)
                                     ("/robots.txt", "GET", 200),
                                     ("/lake.js", "GET", 200), ("/no-such-page-release-test", "GET", 404)):
            code, headers = self._fetch(path, method)
            self.assertEqual(code, status, path)
            values = headers.get_all("X-CB-Release") or []
            self.assertEqual(values, [self.server.RELEASE_ID], (path, method))
            self.assertRegex(values[0], SHAPE)

    def test_header_matches_running_checkout_when_not_on_render(self):
        import os
        if os.environ.get("RENDER_GIT_COMMIT"):
            self.skipTest("RENDER_GIT_COMMIT set in this environment")
        _, headers = self._fetch("/api/health")
        self.assertEqual(headers.get("X-CB-Release"), _git_head())

    def test_header_exposes_no_environment_details(self):
        _, headers = self._fetch("/api/health")
        v = headers.get("X-CB-Release")
        self.assertLessEqual(len(v), 7)
        for bad in ("/", "\\", ":", "=", "@", ".", " ", str(ROOT), "render", "RENDER", "srv-", "python", "release/"):
            self.assertNotIn(bad, v)
        self.assertEqual([k for k in headers.keys() if k.lower().startswith("x-cb-")], ["X-CB-Release"])


if __name__ == "__main__":
    unittest.main()
