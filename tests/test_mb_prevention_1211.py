"""Morning Brief prevention candidate (Dec 11, 2026): widened 4:30-9:30 AM ET guard window, two later
cron slots, one structured build-outcome log line per build attempt, and honest on-request banner wording.

Offline: injected clocks, fake source data, temp store. Nothing is published and no network is used."""
import importlib.util
import io
import json
import os
import re
import unittest
from contextlib import redirect_stderr
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import brief
from tests import test_brief_automation as base
from tests.test_brief_automation import Base, et

ROOT = Path(__file__).resolve().parents[1]
WF = (ROOT / ".github" / "workflows" / "morning-brief-wake.yml").read_text()


def load_helper():
    spec = importlib.util.spec_from_file_location("morning_brief_prev", ROOT / ".github" / "scripts" / "morning_brief.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def crons():
    return re.findall(r'^\s+- cron: "(\d+) (\d+) \* \* \*"', WF, re.M)


class GuardWindow(unittest.TestCase):
    def setUp(self):
        self.m = load_helper()

    def test_window_is_0430_to_0930(self):
        self.assertEqual(self.m.WINDOW, ((4, 30), (9, 30)))

    def test_delayed_runs_up_to_0930_act_in_est_and_edt(self):
        d = self.m.decide
        for day in (datetime(2026, 12, 11), datetime(2026, 7, 14)):
            for h, mi, go in ((6, 59, True), (7, 0, True), (8, 16, True), (9, 16, True), (9, 30, True),
                              (9, 31, False), (10, 0, False), (13, 0, False), (4, 29, False), (3, 35, False)):
                t = day.replace(hour=h, minute=mi, tzinfo=base.ET)
                self.assertEqual(d("schedule", t, "2026-12-31")[0], go, (day.date(), h, mi))

    def test_authorization_end_date_still_wins(self):
        self.assertFalse(self.m.decide("schedule", et(2026, 12, 1, 8, 0), "2026-11-30")[0])

    def test_late_issue_is_still_labeled_late(self):
        b = {"ok": True, "regionId": "hatteras", "issueDate": "2026-12-11", "issuedAt": et(2026, 12, 11, 7, 40).isoformat(),
             "reason": "on-request", "validation": {"status": "ok"}, "missing": []}
        with mock.patch.object(self.m, "http", lambda *a, **k: (200, b)):
            ok, row, _ = self.m.check("hatteras", "2026-12-11")
        self.assertTrue(ok)
        self.assertEqual(row["result"], "published, LATE (after 5:30 AM ET)")

    def test_two_later_cron_slots_land_inside_window_in_both_dst_halves(self):
        slots = crons()
        self.assertEqual(len(slots), 8)
        self.assertIn(("16", "12"), slots)
        self.assertIn(("16", "13"), slots)
        for mi, hh in slots:
            utc = datetime(2026, 1, 1, int(hh), int(mi), tzinfo=timezone.utc)
            for date in (datetime(2026, 12, 11), datetime(2026, 7, 14)):
                local = utc.replace(year=date.year, month=date.month, day=date.day).astimezone(base.ET)
                # every slot is either for the other DST half (skipped, before 4:30) or inside 4:30-9:30
                self.assertTrue((local.hour, local.minute) < (4, 30) or (4, 30) <= (local.hour, local.minute) <= (9, 30),
                                (mi, hh, local))
        # at least one slot is scheduled after 6:59 AM ET in each DST half
        for date in (datetime(2026, 12, 11), datetime(2026, 7, 14)):
            late = [s for s in slots if (lambda l: (7, 0) <= (l.hour, l.minute) <= (9, 30))(
                datetime(date.year, date.month, date.day, int(s[1]), int(s[0]), tzinfo=timezone.utc).astimezone(base.ET))]
            self.assertGreaterEqual(len(late), 2, date)


LINE = re.compile(r"^morning-brief build region=(\S+) reason=(\S+) outcome=(\S+) duration_ms=(\d+)(?: error=(\S+))?$")


class BuildLogging(Base):
    def lines(self, buf):
        return [l for l in buf.getvalue().splitlines() if l.startswith("morning-brief build")]

    def test_on_request_build_logs_one_line(self):
        buf = io.StringIO()
        with redirect_stderr(buf):
            b = brief.build("hatteras", "on-request", self.clock)
        ls = self.lines(buf)
        self.assertEqual(len(ls), 1)
        m = LINE.match(ls[0])
        self.assertTrue(m, ls[0])
        self.assertEqual((m.group(1), m.group(2), m.group(3), m.group(5)), ("hatteras", "on-request", "ok", None))
        self.assertEqual(b["reason"], "on-request")

    def test_partial_and_failed_builds_are_logged(self):
        buf = io.StringIO()
        self.opts["hatteras"] = {"drop": ("swell",)}
        with redirect_stderr(buf):
            brief.build("hatteras", "scheduled", self.clock)
        self.assertIn("region=hatteras reason=scheduled outcome=partial", buf.getvalue())
        self.fail = {"crystal-coast"}
        buf = io.StringIO()
        with redirect_stderr(buf), self.assertRaises(RuntimeError):
            brief.build("crystal-coast", "scheduled", self.clock)
        ls = self.lines(buf)
        self.assertEqual(len(ls), 1)
        self.assertIn("region=crystal-coast reason=scheduled outcome=failed", ls[0])
        self.assertIn("error=RuntimeError", ls[0])
        self.assertNotIn("source down", ls[0])  # exception text is never logged

    def test_scheduler_window_logs_each_attempt(self):
        self.fail = {"hatteras"}
        t = [self.clock]

        def sleep(s):
            t[0] += timedelta(seconds=s)
            self.clock = t[0]
        buf = io.StringIO()
        with redirect_stderr(buf):
            brief.run_window(now_fn=lambda: t[0], sleep_fn=sleep)
        ls = self.lines(buf)
        self.assertTrue(any("region=crystal-coast reason=scheduled outcome=ok" in l for l in ls), ls)
        self.assertTrue(any("region=hatteras reason=scheduled outcome=failed duration_ms=0 error=RuntimeError" in l for l in ls), ls)
        for l in ls:
            self.assertRegex(l, LINE)

    def test_logging_failure_never_breaks_a_build(self):
        class Broken:
            def write(self, *_):
                raise OSError("stderr closed")
            def flush(self):
                raise OSError("stderr closed")
        with mock.patch.object(brief.sys, "stderr", Broken()):
            b = brief.build("hatteras", "scheduled", self.clock)
        self.assertEqual(b["issueDate"], "2026-11-14")

    def test_logging_does_not_change_brief_content(self):
        a = brief.build("hatteras", "scheduled", self.clock)
        brief._mem.clear()
        for f in (brief.STORE).glob("*.json"):
            f.unlink()
        with redirect_stderr(io.StringIO()):
            c = brief.build("hatteras", "scheduled", self.clock)
        self.assertEqual(a, c)

    def test_unsafe_characters_are_sanitized(self):
        buf = io.StringIO()
        with redirect_stderr(buf):
            brief._log_build("x y?key=abc", "on request", "ok", 0.0)
        l = self.lines(buf)[0]
        self.assertNotIn("key=", l)
        self.assertRegex(l, LINE)


class Banner(unittest.TestCase):
    def render(self, reason):
        b = {"ok": True, "regionId": "crystal-coast", "region": {"name": "Morehead City"}, "issueDate": "2026-12-11",
             "issuedEt": "Fri Dec 11, 9:12 AM ET", "reason": reason, "words": 10, "items": [], "take": []}
        return brief.page(b)

    def test_on_request_banner_does_not_blame_render(self):
        html = self.render("on-request")
        self.assertIn("Built on request because no brief from today&#x27;s 5:15 AM scheduled publication was available.", html.replace("today's", "today&#x27;s"))
        for bad in ("asleep", "restarting", "Render", "did not run"):
            self.assertNotIn(bad, html)

    def test_scheduled_wording_claims_no_specific_github_wake_up(self):
        html = self.render("scheduled")
        self.assertIn("Prepared by today&#x27;s scheduled Morning Brief publication.", html.replace("today's", "today&#x27;s"))
        for bad in ("woken", "5:16 AM check", "asleep", "restart"):
            self.assertNotIn(bad, html)

    def test_rebuilt_label_retired_and_unknown_reason_renders_blank_safely(self):
        self.assertNotIn("Rebuilt on request after a server restart.", self.render("rebuilt"))
        self.assertIn('<p class="mb-why"> · ', self.render("rebuilt"))
        self.assertIn("Built manually for testing.", self.render("manual"))


class OriginVsTiming(Base):
    def reason(self, rid="crystal-coast"):
        return brief._stored(rid)["reason"]

    def clear(self):
        brief._mem.clear()
        for f in brief.STORE.glob("*.json"):
            f.unlink()

    def test_late_scheduled_wake_is_scheduled(self):
        for h, mi in ((5, 46), (7, 16), (8, 16), (9, 16), (9, 30)):
            self.clear()
            brief.wake(now=et(2026, 11, 14, h, mi), background=False, origin="scheduled")
            self.assertEqual(self.reason(), "scheduled", (h, mi))

    def test_late_scheduled_wake_in_edt_is_scheduled(self):
        brief.wake(now=et(2026, 7, 14, 8, 16), background=False, origin="scheduled")
        self.assertEqual(self.reason(), "scheduled")

    def test_manual_dispatch_wake_stays_on_request_even_near_515(self):
        brief.wake(now=et(2026, 11, 14, 5, 20), background=False, origin="on-request")
        self.assertEqual(self.reason(), "on-request")

    def test_on_time_scheduled_wake_is_scheduled(self):
        brief.wake(now=et(2026, 11, 14, 5, 16), background=False, origin="scheduled")
        self.assertEqual(self.reason(), "scheduled")

    def test_visitor_page_build_is_on_request(self):
        st, b = brief.get("crystal-coast", now=et(2026, 11, 14, 7, 30))
        self.assertEqual((st, b["reason"]), (200, "on-request"))

    def test_without_or_unexpected_origin_never_establishes_scheduled(self):
        for origin in (None, "", "bogus", "SCHEDULED", "Scheduled", " scheduled", "on-request"):
            for h, mi in ((5, 20), (5, 16), (8, 0)):
                self.clear()
                brief.wake(now=et(2026, 11, 14, h, mi), background=False, origin=origin)
                self.assertEqual(self.reason(), "on-request", (origin, h, mi))

    def test_origin_does_not_bypass_expiration_or_before_515(self):
        r = brief.wake(now=et(2026, 11, 14, 4, 50), background=False, origin="scheduled")
        self.assertEqual(r["building"], 0)
        with mock.patch.dict(os.environ, {"MORNING_BRIEF_AUTO_UNTIL": "2026-11-13"}):
            r = brief.wake(now=et(2026, 11, 14, 7, 0), background=False, origin="scheduled")
        self.assertEqual(r["building"], 0)
        self.assertIn("paused", r)
        self.assertIsNone(brief._stored("crystal-coast"))

    def test_origin_wake_is_idempotent(self):
        brief.wake(now=et(2026, 11, 14, 7, 0), background=False, origin="scheduled")
        n = len(self.calls)
        brief.wake(now=et(2026, 11, 14, 8, 0), background=False, origin="on-request")
        self.assertEqual(len(self.calls), n)
        self.assertEqual(self.reason(), "scheduled")

    def test_workflow_sends_origin_from_event(self):
        m = load_helper()
        with mock.patch.dict(os.environ, {"EVENT": "schedule"}):
            self.assertEqual(m.wake_origin(), "scheduled")
        for ev in ("workflow_dispatch", "", "other"):
            with mock.patch.dict(os.environ, {"EVENT": ev}):
                self.assertEqual(m.wake_origin(), "on-request")
        script = (ROOT / ".github" / "scripts" / "morning_brief.py").read_text()
        self.assertEqual(script.count('headers={"X-CB-Brief-Origin": wake_origin()}'), 2)
        self.assertEqual(script.count('http("/api/brief/wake"'), 2)  # URL unchanged
        run_step = WF.split("morning_brief.py run")[0].rsplit("- name:", 1)[1]
        self.assertIn("EVENT: " + "$" + "{{ github.event_name }}", run_step)
        self.assertIn("permissions: {}", WF)

    def test_early_window_wake_before_515_builds_nothing_for_any_origin(self):
        for origin in (None, "scheduled", "on-request"):
            self.assertEqual(brief.wake(now=et(2026, 11, 14, 5, 14), background=False, origin=origin)["building"], 0)
        self.assertEqual(self.calls, [])

    def test_archived_provenance_is_immutable_and_not_rebuilt(self):
        brief.wake(now=et(2026, 11, 14, 5, 20), background=False, origin="scheduled")
        before = {k: (v["reason"], v["issuedAt"]) for k, v in ((r, brief._stored(r)) for r in ("crystal-coast", "hatteras"))}
        n = len(self.calls)
        brief.wake(now=et(2026, 11, 14, 9, 0), background=False, origin="on-request")
        brief.wake(now=et(2026, 11, 14, 9, 5), background=False, origin=None)
        self.assertEqual(len(self.calls), n)
        after = {k: (v["reason"], v["issuedAt"]) for k, v in ((r, brief._stored(r)) for r in ("crystal-coast", "hatteras"))}
        self.assertEqual(before, after)
        self.assertEqual({v[0] for v in after.values()}, {"scheduled"})


SYN = "synthetic-wake-token-unit-test-only"


class FakeHeaders(dict):
    def get(self, k, d=None):
        return super().get(k, d)


class AuthenticatedOrigin(Base):
    """server._wake_origin + the real /api/brief/wake handler. Synthetic credentials only."""

    def setUp(self):
        super().setUp()
        import server
        self.server = server
        self.env = mock.patch.dict(os.environ, {"MORNING_BRIEF_WAKE_TOKEN": SYN})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        super().tearDown()

    def hdr(self, token=SYN, origin="scheduled"):
        h = {}
        if token is not None:
            h["X-CB-Wake-Token"] = token
        if origin is not None:
            h["X-CB-Brief-Origin"] = origin
        return FakeHeaders(h)

    def test_authenticated_scheduled_and_manual(self):
        self.assertEqual(self.server._wake_origin(self.hdr()), "scheduled")
        self.assertEqual(self.server._wake_origin(self.hdr(origin="on-request")), "on-request")

    def test_anonymous_forged_scheduled_header_fails_closed(self):
        self.assertEqual(self.server._wake_origin(self.hdr(token=None)), "on-request")

    def test_missing_empty_wrong_and_unconfigured_credentials_fail_closed(self):
        for t in (None, "", "   ", "wrong-synthetic", SYN + "x", SYN[:-1], "\u00e9" + SYN):
            self.assertEqual(self.server._wake_origin(self.hdr(token=t)), "on-request", t)
        for cfg in ("", "   "):
            with mock.patch.dict(os.environ, {"MORNING_BRIEF_WAKE_TOKEN": cfg}):
                self.assertEqual(self.server._wake_origin(self.hdr(token="")), "on-request")
                self.assertEqual(self.server._wake_origin(self.hdr()), "on-request")
        with mock.patch.dict(os.environ):
            os.environ.pop("MORNING_BRIEF_WAKE_TOKEN")
            self.assertEqual(self.server._wake_origin(self.hdr()), "on-request")

    def test_bad_origin_values_fail_closed_even_with_valid_token(self):
        for o in (None, "", "bogus", "SCHEDULED", "Scheduled", "scheduled,on-request", "scheduled;x", "schedule", "recovered", "rebuilt"):
            self.assertEqual(self.server._wake_origin(self.hdr(origin=o)), "on-request", o)

    def test_compare_is_constant_time_and_endpoint_uses_it(self):
        src = (ROOT / "server.py").read_text()
        self.assertIn("hmac.compare_digest(provided.encode(\"utf-8\"), configured.encode(\"utf-8\"))", src)
        self.assertIn("origin=_wake_origin(self.headers)", src)
        self.assertNotIn("X-CB-Brief-Origin\") or \"\").strip()\n            return self._json_private", src)

    def _serve(self, rec):
        import threading
        from http.server import ThreadingHTTPServer
        real = brief.wake
        clock = self.clock

        def wake(**kw):
            rec.append(kw.get("origin"))
            kw.pop("now", None); kw.pop("background", None)
            return real(now=clock, background=False, **kw)
        patches = [mock.patch.object(brief, "wake", wake), mock.patch.object(brief, "flag_on", lambda: True)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), self.server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        return "http://127.0.0.1:%d" % httpd.server_address[1]

    def call(self, base_url, headers):
        import urllib.request
        req = urllib.request.Request(base_url + "/api/brief/wake", headers=headers)
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read().decode(), dict(r.headers)

    def test_endpoint_end_to_end_labels_and_confidentiality(self):
        rec = []
        url = self._serve(rec)
        cases = [({}, "on-request"), ({"X-CB-Brief-Origin": "scheduled"}, "on-request"),
                 ({"X-CB-Brief-Origin": "scheduled", "X-CB-Wake-Token": "wrong"}, "on-request"),
                 ({"X-CB-Brief-Origin": "SCHEDULED", "X-CB-Wake-Token": SYN}, "on-request"),
                 ({"X-CB-Brief-Origin": "on-request", "X-CB-Wake-Token": SYN}, "on-request"),
                 ({"X-CB-Brief-Origin": "scheduled", "X-CB-Wake-Token": SYN}, "scheduled")]
        for hdrs, want in cases:
            brief._mem.clear()
            for f in brief.STORE.glob("*.json"):
                f.unlink()
            status, body, rh = self.call(url, hdrs)
            self.assertEqual(status, 200)
            self.assertEqual(rec[-1], want, hdrs)
            self.assertEqual(brief._stored("crystal-coast")["reason"], want, hdrs)
            self.assertNotIn(SYN, body)
            self.assertNotIn(SYN, repr(rh))
            self.assertNotIn(SYN, json.dumps(brief._stored("crystal-coast")))

    def test_unauthenticated_wake_still_works_and_flag_off_still_404(self):
        rec = []
        url = self._serve(rec)
        self.assertEqual(self.call(url, {})[0], 200)
        with mock.patch.object(brief, "flag_on", lambda: False), mock.patch.object(self.server, "_preview_secret", lambda: ""):
            import urllib.error
            with self.assertRaises(urllib.error.HTTPError) as cm:
                self.call(url, {"X-CB-Brief-Origin": "scheduled", "X-CB-Wake-Token": SYN})
            self.assertEqual(cm.exception.code, 404)

    def test_visitor_get_stays_on_request_with_token_configured(self):
        st, b = brief.get("crystal-coast", now=et(2026, 11, 14, 7, 30))
        self.assertEqual((st, b["reason"]), (200, "on-request"))

    def test_expiration_and_duplicates_with_valid_credentials(self):
        with mock.patch.dict(os.environ, {"MORNING_BRIEF_AUTO_UNTIL": "2026-11-13"}):
            r = brief.wake(now=et(2026, 11, 14, 7, 0), background=False, origin=self.server._wake_origin(self.hdr()))
        self.assertEqual(r["building"], 0)
        self.assertIn("paused", r)
        brief.wake(now=et(2026, 11, 14, 7, 0), background=False, origin=self.server._wake_origin(self.hdr()))
        n = len(self.calls)
        brief.wake(now=et(2026, 11, 14, 7, 1), background=False, origin=self.server._wake_origin(self.hdr()))
        self.assertEqual(len(self.calls), n)


class HelperCredentialSafety(unittest.TestCase):
    def setUp(self):
        self.m = load_helper()

    def test_trusted_urls_only(self):
        t = self.m.trusted_url
        for u in ("https://thecoastalbrief.com/api/brief/wake", "https://www.thecoastalbrief.com/x",
                  "https://coastal-brief-map-server.onrender.com/api/brief/wake"):
            self.assertTrue(t(u), u)
        for u in ("http://thecoastalbrief.com/x", "https://evil.example/x", "https://thecoastalbrief.com.evil.example/x",
                  "https://user:pw@thecoastalbrief.com/x", "https://thecoastalbrief.com:8443/x", "ftp://thecoastalbrief.com/x",
                  "https://thecoastalbrief.com@evil.example/x", ""):
            self.assertFalse(t(u), u)

    def _capture(self, site, env):
        seen = []

        class R:
            status = 200

            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n=-1): return b"{}"

        def fake_open(req, timeout=None):
            seen.append(req)
            return R()
        with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(self.m, "SITE", site), \
                mock.patch.object(self.m._OPENER, "open", fake_open):
            self.m.http("/api/brief/wake", headers={"X-CB-Brief-Origin": "scheduled"})
            self.m.http("/api/health")
        return seen

    def test_token_attached_only_to_trusted_https_wake(self):
        seen = self._capture("https://thecoastalbrief.com", {"MORNING_BRIEF_WAKE_TOKEN": " " + SYN + " "})
        self.assertEqual(seen[0].get_header("X-cb-wake-token"), SYN)
        self.assertNotIn(SYN, seen[0].full_url)
        self.assertIsNone(seen[1].get_header("X-cb-wake-token"))  # health pings never carry it
        self.assertTrue(self.m.trusted_wake_url("https://thecoastalbrief.com:443/api/brief/wake"))
        for u in ("https://thecoastalbrief.com/api/health", "https://thecoastalbrief.com/api/brief?region=hatteras",
                  "https://thecoastalbrief.com:8443/api/brief/wake", "https://thecoastalbrief.com/api/brief/wake#f"):
            self.assertFalse(self.m.trusted_wake_url(u), u)
        for site in ("http://thecoastalbrief.com", "https://evil.example", "http://127.0.0.1:8000"):
            seen = self._capture(site, {"MORNING_BRIEF_WAKE_TOKEN": SYN})
            self.assertTrue(all(r.get_header("X-cb-wake-token") is None for r in seen), site)

    def test_unset_or_empty_token_is_omitted_cleanly(self):
        for v in (None, "", "  "):
            env = {} if v is None else {"MORNING_BRIEF_WAKE_TOKEN": v}
            with mock.patch.dict(os.environ):
                os.environ.pop("MORNING_BRIEF_WAKE_TOKEN", None)
                seen = self._capture("https://thecoastalbrief.com", env)
            self.assertIsNone(seen[0].get_header("X-cb-wake-token"))
            self.assertEqual(seen[0].get_header("X-cb-brief-origin"), "scheduled")

    def test_redirects_strip_credentials_off_host_or_on_downgrade(self):
        import urllib.request
        h = self.m._SafeRedirect()

        def redir(newurl):
            req = urllib.request.Request("https://thecoastalbrief.com/api/brief/wake",
                                         headers={"X-CB-Wake-Token": SYN, "X-CB-Brief-Origin": "scheduled", "User-Agent": "t"})
            return h.redirect_request(req, None, 302, "Found", {}, newurl)
        for bad in ("http://thecoastalbrief.com/api/brief/wake", "https://evil.example/x",
                    "https://www.thecoastalbrief.com/api/brief/wake", "https://coastal-brief-map-server.onrender.com/x",
                    "https://thecoastalbrief.com/other", "https://thecoastalbrief.com/brief",
                    "https://thecoastalbrief.com/api/brief", "https://thecoastalbrief.com/api/brief/wake/extra",
                    "https://thecoastalbrief.com/api/brief/wake?x=1", "https://thecoastalbrief.com:8443/api/brief/wake",
                    "https://thecoastalbrief.com:80/api/brief/wake", "http://thecoastalbrief.com:443/api/brief/wake",
                    "https://u:p@thecoastalbrief.com/api/brief/wake"):
            nr = redir(bad)
            self.assertIsNone(nr.get_header("X-cb-wake-token"), bad)
            self.assertIsNone(nr.get_header("X-cb-brief-origin"), bad)
            self.assertEqual(nr.get_header("User-agent"), "t")
        nr = redir("https://thecoastalbrief.com/api/brief/wake")  # exact wake endpoint, same host, https
        self.assertEqual(nr.get_header("X-cb-wake-token"), SYN)

    def test_token_never_logged_or_in_exception_output(self):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"MORNING_BRIEF_WAKE_TOKEN": SYN}), mock.patch.object(self.m, "SITE", "https://thecoastalbrief.com"), \
                mock.patch.object(self.m._OPENER, "open", side_effect=RuntimeError("boom " + SYN)), \
                mock.patch("sys.stdout", buf), mock.patch("time.sleep", lambda s: None):
            code, data = self.m.http("/api/brief/wake", tries=2)
        self.assertEqual(code, 0)
        self.assertNotIn(SYN, buf.getvalue())

    def test_workflow_passes_token_only_on_wake_step_without_new_permissions(self):
        self.assertEqual(WF.count("secrets."), 1)
        self.assertEqual(len([l for l in WF.splitlines() if "MORNING_BRIEF_WAKE_TOKEN" in l]), 1)
        self.assertIn("MORNING_BRIEF_WAKE_TOKEN: " + "$" + "{{ secrets.MORNING_BRIEF_WAKE_TOKEN }}", WF)
        step = WF.split("morning_brief.py run")[0].rsplit("- name:", 1)[1]
        self.assertIn("MORNING_BRIEF_WAKE_TOKEN", step)
        self.assertIn("\npermissions: {}\n", WF)
        self.assertEqual(WF.count("contents: read"), 1)
        self.assertEqual(WF.count("contents: write"), 1)
        self.assertNotIn("secrets.", WF.split("  archive:")[1])
        for bad in ("render.com/", "keepalive-render", "onrender.com"):
            self.assertNotIn(bad, WF)

    def test_script_has_no_literal_secret_and_workflow_docs_unchanged_urls(self):
        script = (ROOT / ".github" / "scripts" / "morning_brief.py").read_text()
        self.assertNotIn(SYN, script)
        self.assertEqual(script.count('http("/api/brief/wake"'), 2)


if __name__ == "__main__":
    unittest.main()
