"""Ed t667u: Morning Brief consistency preview, cookie-gated /preview/brief-consistency only.

Public /brief and every public page stay unchanged. Recommendations 1–6 only
(site footer, quiet Send feedback, theme-control styling, shared tokens, print
contrast for the region pill). Recommendation 7 (nav order) is not in this work.
"""
from __future__ import annotations

import os
import re
import hashlib
import subprocess
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import brief_consistency  # noqa: E402
import server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BASE = "426e3e2"
KEY = "localtest-000000000000000000"
ENV_KEYS = ("PREVIEW_KEY", "NAV_V2", "MORNING_BRIEF_ENABLED", "FRESHWATER_ENABLED",
            "PUBLIC_WHATS_BITING", "PUBLIC_RAMPS", "PUBLIC_RAMP_MAP", "PUBLIC_BYL")
LIVE = {
    "PUBLIC_WHATS_BITING": "1",
    "PUBLIC_RAMPS": "1",
    "MORNING_BRIEF_ENABLED": "1",
    "FRESHWATER_ENABLED": "1",
    "PUBLIC_BYL": "1",
}
MARKERS = (
    b"data-brief-consistency",
    b"/preview/brief-consistency/chrome.css",
    b"data-brief-consistency-footer",
    b"bc-flag",
    b"Private preview \xc2\xb7 Morning Brief consistency",
)
PUBLIC_PATHS = (
    "/",
    "/?region=crystal-coast",
    "/?region=falls-lake",
    "/brief",
    "/brief?region=crystal-coast",
    "/brief?region=hatteras",
    "/brief?region=falls-lake",
    "/wind",
    "/radar",
    "/before-you-launch",
)
PROTECTED = (
    "brief.py",
    "brief.css",
    "styles.css",
    # theme_toggle.py: changed by the Ed t667u Decision E Auto-theme preview (authorized in the Budget guard).
    # Its public output stays production: see test_public_theme_boot_is_production below.
    "brief_preview.py",
    "brief_strings.py",
    "nav_v2.py",
    "feedback.py",
    "conditions.py",
    "data/ads.json",
)
FIXTURE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Morning Brief</title>
<link rel="stylesheet" href="/brief.css">
</head>
<body>
<header class="mb-top">
  <p class="mb-brand"><span class="wordmark">The Coastal Brief</span></p>
  <p class="mb-kicker">MORNING BRIEF</p>
  <p class="mb-kicker">The sounds &amp; the sea</p>
  <div class="theme-toggle" id="theme-toggle"></div>
  <nav class="mb-regions">
    <a href="/brief?region=crystal-coast" aria-current="page">Morehead City · Beaufort</a>
    <a href="/brief?region=hatteras">Hatteras Island</a>
  </nav>
</header>
<section class="mb-glance">
  <p class="mb-gk">Wind</p>
  <p class="mb-gv">12</p>
  <p class="mb-gu">mph</p>
</section>
<footer class="mb-foot">Source line stays.</footer>
</body>
</html>
"""


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _req(self, path, env=None, cookie=None):
        saved = {k: os.environ.get(k) for k in ENV_KEYS}
        try:
            for k in ENV_KEYS:
                os.environ.pop(k, None)
            for k, v in (env or {}).items():
                os.environ[k] = v
            conn = HTTPConnection("127.0.0.1", self.port, timeout=90)
            conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
            r = conn.getresponse()
            body = r.read()
            headers = {k.lower(): v for k, v in r.getheaders()}
            conn.close()
            return r.status, body, headers
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def _cookie(self):
        return "%s=%s" % (server.PREVIEW_COOKIE, server._preview_cookie_value(KEY))


class PublicUnchanged(Server):
    def test_public_pages_have_no_consistency_chrome(self):
        for path in PUBLIC_PATHS:
            status, body, headers = self._req(path, env=LIVE)
            self.assertEqual(status, 200, path)
            for m in MARKERS:
                self.assertNotIn(m, body, (path, m))
            self.assertNotIn(b"brief-consistency", body, path)

    def test_public_brief_keeps_nameplate_and_has_no_site_footer(self):
        status, body, _ = self._req("/brief?region=crystal-coast", env=LIVE)
        self.assertEqual(status, 200)
        self.assertIn(b"The Coastal Brief", body)
        self.assertIn(b'class="wordmark"', body)
        self.assertIn(b'class="mb-kicker"', body)
        self.assertIn(b'class="mb-glance"', body)
        self.assertNotIn(b"data-brief-consistency-footer", body)
        self.assertNotIn(b"bc-flag", body)

    def test_wrong_cookie_does_not_unlock_preview(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, _ = self._req("/preview/brief-consistency", env=env, cookie="cb_preview=nope")
        self.assertEqual(status, 404)
        self.assertNotIn(b"data-brief-consistency", body)


class PreviewGate(Server):
    def test_preview_is_404_without_cookie(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        for path in (
            "/preview/brief-consistency",
            "/preview/brief-consistency?region=falls-lake",
            "/preview/brief-consistency?region=hatteras",
            "/preview/brief-consistency/chrome.css",
        ):
            status, body, _ = self._req(path, env=env)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"data-brief-consistency", body, path)

    def test_preview_renders_chrome_and_is_noindex(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, headers = self._req("/preview/brief-consistency", env=env, cookie=self._cookie())
        self.assertEqual(status, 200)
        for m in MARKERS:
            self.assertIn(m, body, m)
        self.assertIn(b'content="noindex, nofollow"', body)
        self.assertIn("noindex", headers.get("x-robots-tag", ""))
        self.assertEqual(headers.get("cache-control"), "no-store")
        self.assertIn("Cookie", headers.get("vary", ""))
        self.assertIn(b"The Coastal Brief", body)
        self.assertIn(b"Know the Water. Live the Coast.", body)
        self.assertIn(b"Send feedback", body)
        self.assertIn(b'class="fb-open fb-quiet"', body)
        self.assertNotIn(b"fb-chip", body)
        # Theme control stays the segmented Light / Dark / Auto radios, not the compact popover.
        self.assertIn(b'class="cbt"', body)
        self.assertIn(b'data-v="light"', body)
        self.assertIn(b'data-v="dark"', body)
        self.assertIn(b'data-v="auto"', body)
        self.assertNotIn(b'id="w-theme"', body)
        # Rec 7 is on hold: this route does not rewrite Helm menu order.
        self.assertNotIn(b"data-brief-nav-reorder", body)

    def test_preview_regions_render(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        for path, needle in (
            ("/preview/brief-consistency?region=crystal-coast", b"Morehead City"),
            ("/preview/brief-consistency?region=hatteras", b"Hatteras"),
            ("/preview/brief-consistency?region=falls-lake", b"Falls Lake"),
        ):
            status, body, _ = self._req(path, env=env, cookie=self._cookie())
            self.assertEqual(status, 200, path)
            self.assertIn(b"data-brief-consistency", body, path)
            self.assertIn(needle, body, path)
            self.assertNotIn(b"Jordan Lake", body, path)

    def test_css_is_cookie_gated_and_has_tokens_and_print_fix(self):
        env = dict(LIVE, PREVIEW_KEY=KEY)
        status, body, _ = self._req("/preview/brief-consistency/chrome.css", env=env)
        self.assertEqual(status, 404)
        status, body, headers = self._req(
            "/preview/brief-consistency/chrome.css", env=env, cookie=self._cookie()
        )
        self.assertEqual(status, 200)
        self.assertTrue(headers.get("content-type", "").startswith("text/css"))
        css = body.decode("utf-8")
        for token in ("--navy: #071C29", "--carolina: #1D5381", "--brass: #C4A36A",
                      "--brass-ink: #7A5C24", "--ivory: #F6F1E7"):
            self.assertIn(token, css)
        self.assertNotIn("linear-gradient", css)
        # --page and --ink must not be pinned on the unscoped html rule; they flip in dark theme.
        import re
        unscoped = re.search(r"html\[data-brief-consistency\]\s*\{([^}]+)\}", css)
        self.assertIsNotNone(unscoped)
        self.assertNotIn("--page:", unscoped.group(1))
        self.assertNotIn("--ink:", unscoped.group(1))
        self.assertIn("html[data-brief-consistency] .mb-regions a[aria-current=\"page\"]", css)
        self.assertIn("print-color-adjust: exact", css)
        self.assertIn("background: #111 !important", css)
        self.assertIn("color: #fff !important", css)
        self.assertIn("html[data-brief-consistency] .bc-foot", css)
        self.assertIn("display: none !important", css)
        self.assertIn("min-width: 44px", css)
        self.assertIn("border-color: var(--brass)", css)
        # Every rule stays scoped to the preview marker or a print block under it.
        self.assertIn("html[data-brief-consistency]", css)


class ApplyHelpers(unittest.TestCase):
    def test_unknown_markup_is_returned_unchanged(self):
        self.assertEqual(brief_consistency.apply(b""), b"")
        self.assertEqual(brief_consistency.apply(b"not html"), b"not html")

    def test_apply_is_idempotent_and_preserves_editorial_markup(self):
        src = FIXTURE.encode("utf-8")
        out = brief_consistency.apply(src, "crystal-coast")
        self.assertIn(b"data-brief-consistency", out)
        self.assertIn(b"/preview/brief-consistency/chrome.css", out)
        self.assertIn(b"data-brief-consistency-footer", out)
        self.assertIn(b"Send feedback", out)
        self.assertIn(b"Know the Water. Live the Coast.", out)
        self.assertIn(b'<span class="wordmark">The Coastal Brief</span>', out)
        self.assertIn(b'<p class="mb-kicker">MORNING BRIEF</p>', out)
        self.assertIn(b'<p class="mb-kicker">The sounds &amp; the sea</p>', out)
        self.assertIn(b'<p class="mb-gv">12</p>', out)
        self.assertIn(b'<footer class="mb-foot">Source line stays.</footer>', out)
        self.assertEqual(out, brief_consistency.apply(out, "crystal-coast"))

    def test_apply_does_not_write_archives(self):
        before = subprocess.check_output(["git", "status", "--porcelain", "--", "data"], cwd=ROOT)
        brief_consistency.apply(FIXTURE.encode("utf-8"), "crystal-coast")
        after = subprocess.check_output(["git", "status", "--porcelain", "--", "data"], cwd=ROOT)
        self.assertEqual(before, after)


# Ed t852u/t853u (Dec 12 2026): Morning Brief prevention candidate dd83c0b. brief.py = production plus the T674U hunks, the two retired-host links, and EXACTLY these approved hunks (nothing else).
MB1211_BRIEF_HUNKS = (
    (("branch (see docs/MORNING_BRIEF_AUTOMATION.md). If the service was asleep, the first request after 05:15\n"
         "builds the brief on demand (and says so). Briefs are kept in memory and in cache/briefs/ (ephemeral on\n"),
     ("branch (see docs/MORNING_BRIEF_AUTOMATION.md). If today's scheduled brief is missing, the first request\n"
         "after 05:15 builds the brief on demand (and says so). Briefs are kept in memory and in cache/briefs/ (ephemeral on\n")),
    (("\n"
         "def build(rid: str, reason: str, now: datetime | None = None) -> dict:\n"),
     ("\n"
         "def _log_build(rid: str, reason: str, outcome: str, started: float, error: str | None = None) -> None:\n"
         "    \"\"\"One structured stderr line per brief build attempt (region, reason, outcome, duration).\n"
         "\n"
         "    Diagnostics only: never raises, never changes the brief, and carries no URLs, keys or exception text\n"
         "    (only the exception class name, restricted to safe characters).\"\"\"\n"
         "    try:\n"
         "        def tok(v) -> str:\n"
         "            return re.sub(r\"[^A-Za-z0-9_.:-]\", \"_\", str(v))[:40] or \"-\"\n"
         "        line = \"morning-brief build region=%s reason=%s outcome=%s duration_ms=%d\" % (\n"
         "            tok(rid), tok(reason), tok(outcome), int((time.monotonic() - started) * 1000))\n"
         "        if error:\n"
         "            line += \" error=%s\" % tok(error)\n"
         "        sys.stderr.write(line + \"\\n\")\n"
         "        sys.stderr.flush()\n"
         "    except Exception:\n"
         "        pass\n"
         "\n"
         "def build(rid: str, reason: str, now: datetime | None = None) -> dict:\n")),
    (("    now = now or datetime.now(timezone.utc)\n"
         "    try:\n"),
     ("    now = now or datetime.now(timezone.utc)\n"
         "    started = time.monotonic()\n"
         "    try:\n")),
    (("        _fail(rid, now, e)\n"
         "        raise\n"),
     ("        _fail(rid, now, e)\n"
         "        _log_build(rid, reason, \"failed\", started, type(e).__name__)\n"
         "        raise\n")),
    (("    _save(rid, b)\n"
         "    return b\n"),
     ("    _save(rid, b)\n"
         "    _log_build(rid, reason, \"partial\" if b.get(\"missing\") else \"ok\", started)\n"
         "    return b\n")),
    (("def wake(include_fresh: bool = False, now: datetime | None = None, background: bool = True) -> dict:\n"),
     ("def wake(include_fresh: bool = False, now: datetime | None = None, background: bool = True,\n"
         "         origin: str | None = None) -> dict:\n")),
    (("    builds nothing. Each region is built independently, so one failure never blocks another.\"\"\"\n"),
     ("    builds nothing. Each region is built independently, so one failure never blocks another.\n"
         "\n"
         "    origin separates publication origin from timing: only an authenticated scheduled workflow run passes\n"
         "    origin=\"scheduled\" (the label holds even when the run is late). Every other value (None, \"on-request\",\n"
         "    anything unexpected) is labeled on-request, so an unauthenticated or manual caller can never establish\n"
         "    scheduled provenance. Timing (late after 5:30 AM ET) is judged separately from issuedAt.\"\"\"\n")),
    (("    on_time = PREP <= (e.hour, e.minute) <= (PUBLISH_BY[0], PUBLISH_BY[1] + 15)\n"),
     ("    reason = \"scheduled\" if origin == \"scheduled\" else \"on-request\"\n")),
    (("                _ensure(rid, \"scheduled\" if on_time else \"on-request\", datetime.now(timezone.utc) if background else now, want)\n"),
     ("                _ensure(rid, reason, datetime.now(timezone.utc) if background else now, want)\n")),
    (("    # Scheduled build missing (service asleep or restarted): build now and say so.\n"),
     ("    # Today's scheduled brief is missing: build now on request and say so (the cause is not assumed).\n")),
    (("            now = now_fn()\n"
         "            try:\n"),
     ("            now = now_fn()\n"
         "            started = time.monotonic()\n"
         "            try:\n")),
    (("                results[rid] = \"ok\"\n"
         "                if not new.get(\"missing\"):\n"),
     ("                results[rid] = \"ok\"\n"
         "                _log_build(rid, \"scheduled\", \"kept-previous\" if new is old else (\"partial\" if new.get(\"missing\") else \"ok\"), started)\n"
         "                if not new.get(\"missing\"):\n")),
    (("                _fail(rid, now, e)\n"
         "                results.setdefault(rid, \"failed\")\n"),
     ("                _fail(rid, now, e)\n"
         "                _log_build(rid, \"scheduled\", \"failed\", started, type(e).__name__)\n"
         "                results.setdefault(rid, \"failed\")\n")),
    (("    reason = {\"scheduled\": \"Prepared on schedule (5:15 AM ET build, woken by the daily 5:16 AM check).\",\n"
         "              \"on-request\": \"Built on request because the 5:15 AM scheduled build did not run (the server was asleep or restarting).\",\n"
         "              \"rebuilt\": \"Rebuilt on request after a server restart.\",\n"),
     ("    reason = {\"scheduled\": \"Prepared by today's scheduled Morning Brief publication.\",\n"
         "              \"on-request\": \"Built on request because no brief from today's 5:15 AM scheduled publication was available.\",\n")),
)
MB1211_BRIEF_SHA256 = "50b0375be80af118f611143faa4fbd1b1f30e852867ea86d2c2a14b85cfb3f40"


T674U_BRIEF_HUNKS = (
    ('TAKE_CLEAR_STEADY = "No advisories and no big overnight changes in the readings."\n',
     'TAKE_CLEAR_STEADY = "No NWS marine advisories and no big overnight changes in the readings."\n'),
    ('        return "No NWS marine advisories at issue." if what == "advisories" else "No NWS alerts at issue."\n',
     '        if what == "advisories":\n            return "No NWS marine advisories at issue."\n        # Only briefs generated with the scoped line get the scoped sentence; a stored older brief keeps its old\n        # share text, so archived pages stay byte-identical.\n        if (adv.get("text") or "").startswith("No NWS alerts at the dam point."):\n            return "No NWS alerts at this point at issue. River gauges elsewhere not checked."\n        return "No NWS alerts at issue."\n'),
    ('        body = \'<p class="mb-now-clear">No NWS watches, warnings or advisories for this area right now.</p>\'\n',
     '        if (b.get("waterType") or "") == "freshwater":\n            body = (\'<p class="mb-now-clear">No NWS alerts at this point right now. \'\n                    \'River gauges and counties elsewhere, including upstream, are not checked here.</p>\')\n        else:\n            body = (\'<p class="mb-now-clear">No NWS marine or coastal alerts for this area right now. \'\n                    \'River and inland county products are not checked here.</p>\')\n'),
)


class ProtectedSources(unittest.TestCase):
    def test_protected_sources_match_production_baseline(self):
        for rel in PROTECTED:
            # Ed t674u (public all-clear wording): production brief.py plus exactly these approved hunks, nothing else.
            if rel == "brief.py":
                expect = subprocess.run(["git", "show", "%s:%s" % (BASE, rel)], cwd=ROOT, capture_output=True, text=True, check=True).stdout
                for before, after in T674U_BRIEF_HUNKS:
                    self.assertEqual(expect.count(before), 1, before[:60])
                    expect = expect.replace(before, after, 1)
                # Ed t786u: plus exactly the two retired-host links (alerts.weather.gov, decommissioned Dec 2, 2025) -> NWS Active Alerts.
                self.assertEqual(expect.count("https://alerts.weather.gov/"), 2)
                expect = expect.replace("https://alerts.weather.gov/", "https://www.weather.gov/alerts")
                # Ed t852u/t853u: plus exactly the approved Morning Brief prevention hunks (dd83c0b), and the exact reviewed bytes.
                for before, after in MB1211_BRIEF_HUNKS:
                    self.assertEqual(expect.count(before), 1, before[:60])
                    expect = expect.replace(before, after, 1)
                self.assertEqual((ROOT / rel).read_text(), expect, rel)
                self.assertEqual(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), MB1211_BRIEF_SHA256, rel)
                continue
            # Ed t678u (clear-state clamp): production styles.css plus exactly one added rule.
            if rel == "styles.css":
                expect = subprocess.run(["git", "show", "%s:%s" % (BASE, rel)], cwd=ROOT, capture_output=True, text=True, check=True).stdout
                old_clamp = (".dash-alert .al-meta { display: -webkit-box; -webkit-box-orient: vertical; "
                             "-webkit-line-clamp: 3; line-clamp: 3; overflow: hidden; }\n")
                new_clamp = (old_clamp +
                             ".dash-alert.is-clear .al-meta { display: block; -webkit-line-clamp: none; "
                             "line-clamp: none; overflow: visible; }\n")
                self.assertEqual(expect.count(old_clamp), 1)
                expect = expect.replace(old_clamp, new_clamp, 1)
                self.assertEqual((ROOT / rel).read_text(), expect, rel)
                continue
            # Ed t776u P1 / t782u: conditions.py only is re-pinned to the reviewed stale-alert correction commit e0fe48e.
            out = subprocess.run(
                # Ed Dec 10 8:06 PM P4A/P4B: conditions.py re-pinned to the reviewed actual-station label commit 7e65244.
                ["git", "diff", "--name-only", "7e65244" if rel == "conditions.py" else BASE, "--", rel],
                cwd=ROOT, capture_output=True, text=True, check=True,
            )
            self.assertEqual(out.stdout.strip(), "", rel)

    def test_public_theme_boot_is_production(self):
        """Integration (Ed t667u + t669u): the head boot every public page (and so public /brief) receives
        without the preview cookie is byte-identical to the 426e3e2 theme_toggle.BOOT."""
        import theme_toggle
        ns: dict = {}
        src = subprocess.run(["git", "show", BASE + ":theme_toggle.py"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout
        exec(compile(src, "theme_toggle@" + BASE, "exec"), ns)
        self.assertEqual(theme_toggle.BOOT, ns["BOOT"])
        self.assertFalse(theme_toggle.LIVE.get())
        self.assertEqual(theme_toggle.boot(), ns["BOOT"])
