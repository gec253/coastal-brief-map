"""Ed t790u (Dec 7, 2026): freshwater NWS alert refresh, decoupled from USGS, plus last-known warnings on the freshwater
homepage and /lake pages. Deterministic: virtual clock (time.time and freshwater.datetime patched), no network (the
freshwater fetch is a fixture), fixture NWS bodies only. Already-open pages run lake.js / the homepage hazards script in
node on the same kind of virtual clock (tests/fw_alert_clock_harness.js)."""
import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import conditions  # noqa: E402
import freshwater  # noqa: E402
import signature_helm  # noqa: E402
import sprint_home  # noqa: E402

HARNESS = ROOT / "tests" / "fw_alert_clock_harness.js"
T0 = datetime(2026, 12, 7, 17, 0, tzinfo=timezone.utc)   # 12:00 PM ET
ET = timezone(timedelta(hours=-5))
PUBLIC = ["falls-lake", "neuse-river", "jordan-lake"]
POINTS = {"falls-lake": "35.9411,-78.5833", "neuse-river": "35.6472,-78.4053", "jordan-lake": "35.6547,-79.0683"}


def feature(event, ends, status="Actual", mtype="Alert", fid=None):
    return {"id": fid or event, "properties": {"id": fid or event, "event": event, "status": status, "messageType": mtype,
            "onset": (T0 - timedelta(hours=1)).isoformat(), "ends": ends.isoformat() if ends else None,
            "expires": ends.isoformat() if ends else None, "severity": "Moderate", "areaDesc": "FIXTURE",
            "headline": event + " (FIXTURE)"}}


class Clock:
    def __init__(self, t):
        self.t = t.timestamp()

    def time(self):
        return self.t

    def now(self, tz=None):
        return datetime.fromtimestamp(self.t, tz or timezone.utc)

    def advance(self, s):
        self.t += s


class Upstream:
    """Fixture NWS point endpoint. Per region: features, a latency (advances the virtual clock) or a failure."""

    def __init__(self, clock):
        self.clock, self.calls, self.mode = clock, [], {}
        for rid in PUBLIC:
            self.mode[rid] = {"features": [feature("Flood Warning", T0 + timedelta(hours=8))], "delay": 2, "fail": False}

    def rid_for(self, url):
        for rid, pt in POINTS.items():
            if ("point=" + pt) in url:
                return rid
        return None

    def __call__(self, url, timeout=None, tries=None):
        rid = self.rid_for(url)
        self.calls.append((self.clock.t, rid, url))
        if not url.startswith("https://api.weather.gov/alerts") or rid is None:
            return 503, "text/plain", b"not in fixture"
        m = self.mode[rid]
        self.clock.advance(m["delay"])
        if m["fail"]:
            return 503, "text/plain", b"FIXTURE outage"
        return 200, "application/geo+json", json.dumps({"type": "FeatureCollection", "features": m["features"]}).encode()

    def count(self, rid=None):
        return sum(1 for c in self.calls if rid is None or c[1] == rid)


class Base(unittest.TestCase):
    def setUp(self):
        freshwater.reset_caches()
        self.clock = Clock(T0)
        self.up = Upstream(self.clock)
        self.cache_reads, self.cache_puts = [], []
        self.saved_hooks = dict(conditions._hooks)
        self.saved_fetch = freshwater._FETCH
        conditions._hooks["cache_get"] = lambda url: (self.cache_reads.append(url), (200, "application/json", b'{"features": []}'))[1]
        conditions._hooks["cache_put_ttl"] = lambda url, ttl, raw: self.cache_puts.append((url, ttl))
        conditions._hooks["cache_get_any"] = lambda url: None
        freshwater.install_fetch(self.up)
        self.patches = [patch("time.time", side_effect=self.clock.time),
                        patch.object(freshwater, "datetime", wraps=datetime)]
        for p in self.patches:
            m = p.start()
            if p.attribute == "datetime":
                m.now.side_effect = self.clock.now
        self.addCleanup(self._restore)

    def _restore(self):
        for p in reversed(self.patches):
            p.stop()
        conditions._hooks.clear()
        conditions._hooks.update(self.saved_hooks)
        freshwater.install_fetch(self.saved_fetch)
        freshwater.reset_caches()

    # A payload as the USGS assemble leaves it: instrument stamp now, alerts read now.
    def seed(self, rids=PUBLIC):
        """Instant reads (latency 0) so every seeded answer is read at T0, then the configured latencies return."""
        delays = {rid: self.up.mode[rid]["delay"] for rid in PUBLIC}
        for rid in PUBLIC:
            self.up.mode[rid]["delay"] = 0
        for rid in rids:
            al = freshwater.alerts_point(*freshwater._alert_point(freshwater.regions()[rid]))
            self.assertEqual(al["status"], "ok")
            with freshwater._LOCK:
                freshwater._ASSEMBLED[rid] = (self.clock.t, {"ok": True, "region": {"id": rid}, "alerts": al,
                                                             "generatedAt": self.clock.now().isoformat()})
        for rid in PUBLIC:
            self.up.mode[rid]["delay"] = delays[rid]
        self.up.calls.clear()

    def view(self, rid):
        with freshwater._LOCK:
            hit = freshwater._ASSEMBLED.get(rid)
        return freshwater._view(rid, hit[1]) if hit else None

    def run_cycles(self, seconds, step=None):
        """Background alert loop only (USGS never refreshes: the instrument stamp never moves). Samples each region."""
        step = step or freshwater.ALERT_WARM_EVERY
        samples = {rid: [] for rid in PUBLIC}
        end = self.clock.t + seconds
        while self.clock.t < end:
            self.clock.advance(step)
            freshwater._alert_pass()
            for rid in PUBLIC:
                v = self.view(rid)
                if v is None:
                    continue
                a = v["alerts"]
                age = freshwater._alert_age(a, self.clock.now())
                samples[rid].append((self.clock.t, a.get("status"), age, [i["event"] for i in a.get("items") or []], a))
        return samples


class Limits(unittest.TestCase):
    def test_limits_and_margin(self):
        # The 300 s presentation limit is unchanged; the refresh fires well before it, with room for a slow answer.
        self.assertEqual(freshwater.ASSEMBLED_TTL, 300)
        self.assertEqual((freshwater.ALERT_REFRESH_AT, freshwater.ALERT_WARM_EVERY, freshwater.ALERT_RETRY_S), (150, 30, 60))
        self.assertLess(freshwater.ALERT_REFRESH_AT + freshwater.ALERT_WARM_EVERY + freshwater.FETCH_TIMEOUT, freshwater.ASSEMBLED_TTL)
        self.assertEqual(freshwater.LAST_KNOWN_MAX_S, 12 * 3600)
        self.assertEqual(signature_helm.ALERT_FRESH_S, freshwater.ASSEMBLED_TTL)
        self.assertIn("const FRESH_MS = 300000", (ROOT / "lake.js").read_text())
        self.assertEqual(conditions.ASSEMBLED_TTL, 90)   # saltwater assembled cache unchanged


class TimestampHonesty(Base):
    def test_cache_is_never_read_and_checked_at_is_request_start(self):
        self.up.mode["falls-lake"]["delay"] = 40   # slow upstream
        start = self.clock.now()
        a = freshwater.alerts_point(35.9411, -78.5833)
        self.assertEqual(a["checkedAt"], start.isoformat())          # not the (later) answer time
        self.assertEqual(self.cache_reads, [])                        # a cached copy is never read for alerts
        self.assertEqual(self.cache_puts, [])                         # nor written, so it can never be re-served
        self.assertEqual(self.up.count("falls-lake"), 1)
        self.clock.advance(5)
        b = freshwater.alerts_point(35.9411, -78.5833)
        self.assertEqual(self.up.count("falls-lake"), 2)              # a new checkedAt only from a new upstream read
        self.assertGreater(b["checkedAt"], a["checkedAt"])

    def test_failed_read_has_no_checked_at(self):
        self.up.mode["falls-lake"]["fail"] = True
        self.assertEqual(freshwater.alerts_point(35.9411, -78.5833), {"status": "unavailable", "items": []})

    def test_test_and_cancelled_products_excluded(self):
        self.up.mode["falls-lake"]["features"] = [feature("Flood Warning", T0 + timedelta(hours=3), status="Test"),
                                                   feature("Flood Watch", T0 + timedelta(hours=3), status="Exercise")]
        a = freshwater.alerts_point(35.9411, -78.5833)
        self.assertEqual((a["status"], a["items"]), ("ok", []))

    def test_reading_the_cached_payload_never_renews(self):
        self.seed(["falls-lake"])
        t = self.view("falls-lake")["alerts"]["checkedAt"]
        for _ in range(5):
            self.clock.advance(20)
            freshwater.peek_age("falls-lake")
            self.assertEqual(self.view("falls-lake")["alerts"]["checkedAt"], t)
        self.assertEqual(self.up.count(), 0)


class BackgroundRefresh(Base):
    def test_multiple_cycles_normal_latency_never_unavailable(self):
        self.seed()
        s = self.run_cycles(3600)
        for rid in PUBLIC:
            st = [x[1] for x in s[rid]]
            self.assertEqual(set(st), {"ok"}, rid)
            self.assertTrue(all(x[3] == ["Flood Warning"] for x in s[rid]), rid)   # active across every transition
            self.assertLessEqual(max(x[2] for x in s[rid]), freshwater.ALERT_REFRESH_AT + freshwater.ALERT_WARM_EVERY)
        # No extra traffic: about one read per region per 150-180 s, never one per 30 s tick.
        for rid in PUBLIC:
            n = self.up.count(rid)
            self.assertGreaterEqual(n, 3600 // 180 - 1)
            self.assertLessEqual(n, 3600 // 150 + 1)

    def test_delayed_upstream_near_the_limit(self):
        self.seed()
        for rid in PUBLIC:
            self.up.mode[rid]["delay"] = freshwater.FETCH_TIMEOUT   # every answer arrives at the fetch timeout
        s = self.run_cycles(1800)
        for rid in PUBLIC:
            self.assertEqual({x[1] for x in s[rid]}, {"ok"}, rid)
            self.assertLess(max(x[2] for x in s[rid]), freshwater.ASSEMBLED_TTL)

    def test_usgs_delay_is_independent_of_alerts(self):
        # The instrument stamp is 1 h old (USGS stuck); alerts stay current on their own.
        self.seed()
        s = self.run_cycles(3600)
        with freshwater._LOCK:
            stamps = {rid: freshwater._ASSEMBLED[rid][0] for rid in PUBLIC}
        self.assertEqual(set(stamps.values()), {T0.timestamp()})        # instrument stamp untouched by alert refresh
        for rid in PUBLIC:
            self.assertEqual({x[1] for x in s[rid]}, {"ok"})

    def test_single_flight_and_skip_while_full_refresh_in_flight(self):
        self.seed()
        self.clock.advance(200)
        with freshwater._LOCK:
            freshwater._AL_FLIGHT.add("falls-lake")
        self.assertIsNone(freshwater.refresh_alerts("falls-lake"))
        self.assertEqual(self.up.count("falls-lake"), 0)
        with freshwater._LOCK:
            freshwater._AL_FLIGHT.discard("falls-lake")
            freshwater._FLIGHT["neuse-river"] = threading.Event()   # a full assemble is reading alerts itself
        done = freshwater._alert_pass()
        self.assertEqual(done, ["falls-lake", "jordan-lake"])
        self.assertEqual(self.up.count("neuse-river"), 0)

    def test_concurrent_reads_share_one_request(self):
        gate, started = threading.Event(), threading.Event()
        real = self.up.__call__

        def slow(url, timeout=None, tries=None):
            started.set()
            gate.wait(5)
            return real(url, timeout, tries)
        freshwater.install_fetch(slow)
        out = []
        th = [threading.Thread(target=lambda: out.append(freshwater.alerts_point(35.9411, -78.5833))) for _ in range(3)]
        th[0].start()
        started.wait(5)
        for t in th[1:]:
            t.start()
        gate.set()
        for t in th:
            t.join(5)
        self.assertEqual(len(out), 3)
        self.assertEqual(self.up.count("falls-lake"), 1)

    def test_region_isolation_falls_is_never_jordan(self):
        self.up.mode["falls-lake"]["features"] = [feature("Flood Warning", T0 + timedelta(hours=8))]
        self.up.mode["jordan-lake"]["features"] = []
        self.seed()
        self.run_cycles(600)
        self.assertEqual([i["event"] for i in self.view("falls-lake")["alerts"]["items"]], ["Flood Warning"])
        self.assertEqual(self.view("jordan-lake")["alerts"]["items"], [])
        urls = {c[1]: c[2] for c in self.up.calls}
        self.assertIn("point=35.9411,-78.5833", urls["falls-lake"])
        self.assertIn("point=35.6547,-79.0683", urls["jordan-lake"])


class Outages(Base):
    def test_complete_outage_still_turns_unavailable_with_last_known(self):
        self.seed()
        for rid in PUBLIC:
            self.up.mode[rid]["fail"] = True
        s = self.run_cycles(900)
        for rid in PUBLIC:
            first_un = next(x for x in s[rid] if x[1] != "ok")
            self.assertLessEqual(first_un[0] - T0.timestamp(), freshwater.ASSEMBLED_TTL + freshwater.ALERT_WARM_EVERY)
            for t, st, _age, items, a in s[rid]:
                if t - T0.timestamp() > freshwater.ASSEMBLED_TTL:
                    self.assertEqual(st, "unavailable")
                    self.assertEqual(a["coverage"], "unverified")
                    self.assertEqual([i["event"] for i in a["lastKnown"]["items"]], ["Flood Warning"])
                    self.assertEqual(a["lastKnown"]["retrievedAtET"], "12:00 PM ET")
                    self.assertEqual(items, [])                                  # never as active
            # Retry gap honoured: no more than one attempt per ALERT_RETRY_S after the first failure.
            self.assertLessEqual(self.up.count(rid), 900 // freshwater.ALERT_RETRY_S + 1)

    def test_last_known_dropped_after_12_hours_and_never_clear(self):
        self.seed(["falls-lake"])
        self.up.mode["falls-lake"]["fail"] = True
        self.up.mode["falls-lake"]["features"] = []
        self.clock.advance(12 * 3600 + 60)
        a = self.view("falls-lake")["alerts"]
        self.assertEqual((a["status"], a.get("coverage")), ("unavailable", "unverified"))
        self.assertNotIn("lastKnown", a)
        m = sprint_home._alerts(a, fresh=True)
        self.assertEqual(m["state"], "unknown")
        self.assertEqual(m["items"][0]["meta"], sprint_home.UNVERIFIED_META)

    def test_partial_outage_keeps_verified_actives_elsewhere(self):
        self.seed()
        self.up.mode["neuse-river"]["fail"] = True
        s = self.run_cycles(900)
        self.assertEqual({x[1] for x in s["falls-lake"]}, {"ok"})
        self.assertEqual({x[1] for x in s["jordan-lake"]}, {"ok"})
        self.assertEqual(s["neuse-river"][-1][1], "unavailable")
        self.assertEqual([i["event"] for i in s["neuse-river"][-1][4]["lastKnown"]["items"]], ["Flood Warning"])

    def test_failure_near_the_limit_retries_and_shows_unavailable_only_if_it_persists(self):
        self.seed(["falls-lake"])
        self.up.mode["falls-lake"]["fail"] = True
        self.clock.advance(freshwater.ALERT_REFRESH_AT)
        freshwater._alert_pass()                                   # fails at 150 s
        self.clock.advance(freshwater.ALERT_WARM_EVERY)
        self.assertEqual(freshwater._alert_pass(), [])             # within the retry gap: no request
        self.up.mode["falls-lake"]["fail"] = False
        self.clock.advance(freshwater.ALERT_WARM_EVERY)
        self.assertEqual(freshwater._alert_pass(), ["falls-lake"])  # 210 s: retried, recovered before 300 s
        self.assertEqual(self.view("falls-lake")["alerts"]["status"], "ok")

    def test_recovery_unavailable_to_active_and_to_clear(self):
        self.seed(["falls-lake", "jordan-lake"])
        for rid in ("falls-lake", "jordan-lake"):
            self.up.mode[rid]["fail"] = True
        self.run_cycles(420)
        self.assertEqual(self.view("falls-lake")["alerts"]["status"], "unavailable")
        self.up.mode["falls-lake"]["fail"] = False                       # back, warning still in effect
        self.up.mode["jordan-lake"].update(fail=False, features=[])     # back, nothing in effect: a successful empty answer
        self.run_cycles(120)
        fl, jl = self.view("falls-lake")["alerts"], self.view("jordan-lake")["alerts"]
        self.assertEqual((fl["status"], [i["event"] for i in fl["items"]]), ("ok", ["Flood Warning"]))
        self.assertEqual((jl["status"], jl["items"]), ("ok", []))
        self.assertEqual(sprint_home._alerts(jl, fresh=True)["state"], "clear")

    def test_expiry_during_cache(self):
        self.up.mode["falls-lake"]["features"] = [feature("Flood Advisory", T0 + timedelta(seconds=100))]
        self.seed(["falls-lake"])
        self.clock.advance(90)
        self.assertEqual([i["event"] for i in self.view("falls-lake")["alerts"]["items"]], ["Flood Advisory"])
        self.clock.advance(20)
        self.assertEqual(self.view("falls-lake")["alerts"]["items"], [])   # ended: never shown as active


class AssembleMerge(Base):
    def test_recent_answer_reused_and_newer_answer_wins(self):
        self.seed(["falls-lake"])
        al = self.view("falls-lake")["alerts"]
        self.clock.advance(freshwater.ALERT_REFRESH_AT - 1)
        self.assertEqual(freshwater._recent_alerts("falls-lake")["checkedAt"], al["checkedAt"])   # reused, own time
        self.clock.advance(2)
        self.assertIsNone(freshwater._recent_alerts("falls-lake"))                                 # due: re-read
        old = {"status": "ok", "items": [], "checkedAt": T0.isoformat()}
        new = {"status": "ok", "items": [], "checkedAt": (T0 + timedelta(seconds=60)).isoformat()}
        bad = {"status": "unavailable", "items": []}
        self.assertIs(freshwater._newer_alerts(old, new), new)
        self.assertIs(freshwater._newer_alerts(new, old), new)
        self.assertIs(freshwater._newer_alerts(bad, old), old)
        self.assertIs(freshwater._newer_alerts(old, bad), old)

    def test_build_uses_reuse_and_newer_wins_at_write(self):
        src = (ROOT / "freshwater.py").read_text()
        self.assertIn("f_al = None if al_reuse else _pool().submit(alerts_point, *alert_pt)", src)
        self.assertIn('payload["alerts"] = _newer_alerts(payload.get("alerts"), (cur[1] or {}).get("alerts"))', src)

    def test_api_payload_carries_last_known(self):
        self.seed(["falls-lake"])
        self.up.mode["falls-lake"]["fail"] = True
        self.clock.advance(400)
        with patch.object(freshwater, "_is_complete", return_value=True), patch.object(freshwater, "ensure_refresh"):
            st, body = freshwater.assemble("falls-lake", wait=0)
        a = body["alerts"]
        self.assertEqual((a["status"], a["coverage"], a["officialUrl"]), ("unavailable", "unverified", "https://www.weather.gov/alerts"))
        self.assertEqual([i["event"] for i in a["lastKnown"]["items"]], ["Flood Warning"])


def _view_states(a):
    m = sprint_home._alerts(a, fresh=True)
    helm = signature_helm.hazards_html(m, a, fresh=True)
    strip = sprint_home.alerts_html(m, raw=a)
    return m, helm, strip


class HomepageRender(unittest.TestCase):
    LK = {"status": "unavailable", "items": [], "coverage": "unverified", "officialUrl": "https://www.weather.gov/alerts",
          "lastKnown": {"items": [{"event": "Flood Warning", "ends": (T0 + timedelta(hours=8)).isoformat()}],
                        "retrievedAt": T0.isoformat(), "retrievedAtET": "12:00 PM ET"}}

    def test_last_known_on_freshwater_homepage(self):
        m, helm, strip = _view_states(self.LK)
        self.assertEqual((m["state"], m.get("lastKnown"), m.get("coverage")), ("unknown", True, "unverified"))
        for h in (helm, strip):
            self.assertIn("Alerts unavailable", h)
            self.assertIn("Current NWS coverage unverified. Last known as of 12:00 PM ET", h)
            self.assertIn("LAST KNOWN · Flood Warning", h)
            self.assertIn("retrieved 12:00 PM ET; listed until 8:00 PM", h)
            self.assertIn('href="https://www.weather.gov/alerts"', h)
            self.assertNotIn("haz clear", h)
            self.assertNotIn("al-clear", h)
        self.assertIn('<div class="haz unknown" id="hazards" role="alert" data-coverage="unverified">', helm)
        self.assertNotIn("haz-warn", helm)

    def test_empty_last_known_is_never_clear(self):
        a = {"status": "unavailable", "items": [], "coverage": "unverified"}
        m, helm, strip = _view_states(a)
        self.assertEqual(m["state"], "unknown")
        self.assertIn(sprint_home.UNVERIFIED_META, helm)
        self.assertNotIn("No NWS alerts", helm + strip)

    def test_saltwater_and_unchecked_unchanged(self):
        self.assertEqual(sprint_home._alerts(self.LK)["items"], [{"event": sprint_home.ALERTS_OFF[0], "meta": sprint_home.ALERTS_OFF[1]}])
        self.assertEqual(sprint_home._alerts({}, fresh=True)["items"][0]["meta"], sprint_home.ALERTS_OFF[1])
        h = signature_helm.hazards_html(sprint_home._alerts(self.LK), self.LK, fresh=False)
        self.assertNotIn("LAST KNOWN", h)
        self.assertNotIn("<script>", h)

    def test_ok_answers_carry_read_time_for_open_pages(self):
        a = {"status": "ok", "items": [{"event": "Flood Warning", "ends": (T0 + timedelta(hours=8)).isoformat()}], "checkedAt": T0.isoformat()}
        m, helm, _ = _view_states(a)
        self.assertIn('data-alert-checked="%s"' % T0.isoformat(), helm)
        self.assertIn('data-alert-fresh-s="300"', helm)
        self.assertEqual(helm.count("<script>"), 1)
        self.assertEqual(helm.count("if(window.__cbHaz)return;"), 1)   # one loop per page even after #helm swaps


def _run_harness(mode, scenario):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(scenario, f)
    args = ["node", str(HARNESS), mode] + ([str(ROOT / "lake.js")] if mode == "lake" else []) + [f.name]
    out = subprocess.run(args, check=True, capture_output=True, text=True, cwd=ROOT, timeout=60).stdout
    Path(f.name).unlink()
    return json.loads(out)


def _lake_payload(alerts, gen=T0):
    return {"ok": True, "region": {"id": "falls-lake", "name": "Falls Lake", "instrumentSet": "freshwater-river", "anchor": {"label": "x"}},
            "generatedAt": gen.isoformat(), "alerts": alerts, "river": [], "inflows": [], "links": [], "forecast": None}


def _ok(t, items):
    return {"status": "ok", "items": items, "checkedAt": t.isoformat(), "sourceUrl": "https://www.weather.gov/alerts"}


FW = {"event": "Flood Warning", "ends": (T0 + timedelta(hours=8)).isoformat()}


class OpenLakePage(unittest.TestCase):
    def test_refresh_transitions_expiry_and_staleness(self):
        ms = int(T0.timestamp() * 1000)
        sc = {"start": ms, "rid": "falls-lake", "first": _lake_payload(_ok(T0, [FW])), "steps": [
            {"label": "120s no reread", "advance_s": 120},
            {"label": "250s reread ok", "advance_s": 130, "body": _lake_payload(_ok(T0 + timedelta(seconds=200), [FW]))},
            {"label": "510s reread fails, 310s old", "advance_s": 260, "fetch": "fail"},
            {"label": "recovered clear", "advance_s": 30, "fetch": "ok", "body": _lake_payload(_ok(T0 + timedelta(seconds=520), []))},
        ]}
        r = _run_harness("lake", sc)
        s = r["snaps"]
        self.assertEqual(r["intervals"], 1)
        self.assertEqual(s[0]["cls"], "dash-alert is-active")
        self.assertEqual((s[1]["cls"], s[1]["fetches"]), ("dash-alert is-active", 1))   # no re-read before 240 s
        self.assertEqual((s[2]["cls"], s[2]["fetches"]), ("dash-alert is-active", 2))
        self.assertEqual(s[3]["cls"], "dash-alert is-unknown")                           # aged out on the open page
        self.assertIn("Current NWS coverage unverified. Last known as of", s[3]["html"])
        self.assertIn("LAST KNOWN · Flood Warning", s[3]["html"])
        self.assertIn("https://www.weather.gov/alerts", s[3]["html"])
        self.assertEqual(s[4]["cls"], "dash-alert is-clear")                             # recovery to Clear

    def test_ended_product_dropped_and_server_last_known_rendered(self):
        ms = int(T0.timestamp() * 1000)
        short = {"event": "Flood Advisory", "ends": (T0 + timedelta(seconds=60)).isoformat()}
        lk = {"status": "unavailable", "items": [], "coverage": "unverified",
              "lastKnown": {"items": [FW], "retrievedAt": T0.isoformat(), "retrievedAtET": "12:00 PM ET"}}
        sc = {"start": ms, "rid": "falls-lake", "first": _lake_payload(_ok(T0, [FW, short])), "steps": [
            {"label": "advisory ended, reread fails", "advance_s": 90, "fetch": "fail"},
            {"label": "server says unverified", "advance_s": 30, "body": _lake_payload(lk)},
        ]}
        s = _run_harness("lake", sc)["snaps"]
        self.assertIn("Flood Advisory", s[0]["html"])
        self.assertEqual(s[1]["cls"], "dash-alert is-active")
        self.assertNotIn("Flood Advisory", s[1]["html"])
        self.assertIn("Flood Warning", s[1]["html"])
        self.assertEqual(s[2]["cls"], "dash-alert is-unknown")
        self.assertIn("Last known as of 12:00 PM ET", s[2]["html"])
        self.assertIn("LAST KNOWN · Flood Warning", s[2]["html"])

    def test_empty_last_known_never_clear(self):
        ms = int(T0.timestamp() * 1000)
        sc = {"start": ms, "rid": "falls-lake", "first": _lake_payload(_ok(T0, [])), "steps": [
            {"label": "stale and reread fails", "advance_s": 330, "fetch": "fail"}]}
        s = _run_harness("lake", sc)["snaps"]
        self.assertEqual(s[0]["cls"], "dash-alert is-clear")
        self.assertEqual(s[1]["cls"], "dash-alert is-unknown")
        self.assertIn("Current NWS coverage unverified", s[1]["html"])
        self.assertNotIn("No NWS alerts", s[1]["html"])


class OpenHomepage(unittest.TestCase):
    def page(self, a):
        return "<main>" + signature_helm.hazards_html(sprint_home._alerts(a, fresh=True), a, fresh=True) + "</main>"

    def test_open_homepage_rereads_then_ages_out(self):
        ms = int(T0.timestamp() * 1000)
        p0 = self.page(_ok(T0, [FW]))
        p1 = self.page(_ok(T0 + timedelta(seconds=200), [FW]))
        sc = {"start": ms, "rid": "falls-lake", "first": p0, "steps": [
            {"label": "200s", "advance_s": 200},
            {"label": "250s reread", "advance_s": 50, "body": p1},
            {"label": "520s reread fails", "advance_s": 270, "fetch": "fail"},
        ]}
        s = _run_harness("haz", sc)["snaps"]
        self.assertEqual((s[0]["cls"], s[1]["fetches"]), ("haz haz-warn", 0))
        self.assertEqual((s[2]["cls"], s[2]["fetches"]), ("haz haz-warn", 1))
        self.assertEqual(s[2]["attrs"]["data-alert-checked"], (T0 + timedelta(seconds=200)).isoformat())
        self.assertEqual(s[3]["cls"], "haz unknown")
        self.assertEqual(s[3]["attrs"].get("data-coverage"), "unverified")
        self.assertIn("LAST KNOWN · Flood Warning", s[3]["html"])
        self.assertIn("Last known as of 12:03 PM ET", s[3]["html"])
        self.assertIn("https://www.weather.gov/alerts", s[3]["html"])

    def test_open_clear_homepage_never_stays_clear_when_stale(self):
        ms = int(T0.timestamp() * 1000)
        sc = {"start": ms, "rid": "falls-lake", "first": self.page(_ok(T0, [])), "steps": [
            {"label": "330s reread fails", "advance_s": 330, "fetch": "fail"}]}
        s = _run_harness("haz", sc)["snaps"]
        self.assertEqual(s[0]["cls"], "haz clear")
        self.assertEqual(s[1]["cls"], "haz unknown")
        self.assertIn("Current NWS coverage unverified. See weather.gov", s[1]["html"])
        self.assertNotIn("LAST KNOWN", s[1]["html"])

    def test_open_homepage_ended_product_triggers_reread(self):
        ms = int(T0.timestamp() * 1000)
        short = {"event": "Flood Advisory", "ends": (T0 + timedelta(seconds=60)).isoformat()}
        p1 = self.page(_ok(T0 + timedelta(seconds=80), [FW]))
        sc = {"start": ms, "rid": "falls-lake", "first": self.page(_ok(T0, [FW, short])), "steps": [
            {"label": "90s advisory ended", "advance_s": 90, "body": p1}]}
        s = _run_harness("haz", sc)["snaps"]
        self.assertEqual(s[1]["fetches"], 1)
        self.assertEqual(json.loads(s[1]["attrs"]["data-alert-items"]), [FW])


class FirstPaintMatchesRefresh(unittest.TestCase):
    """The same answer gives the same state on first paint (server), on the fresh-home strip, and in lake.js."""

    def test_states_agree(self):
        ms = int(T0.timestamp() * 1000)
        cases = {
            "active": (_ok(T0, [FW]), "haz haz-warn", "al-active", "dash-alert is-active"),
            "clear": (_ok(T0, []), "haz clear", "al-clear", "dash-alert is-clear"),
            "lastknown": (HomepageRender.LK, "haz unknown", "al-unknown", "dash-alert is-unknown"),
            "unverified": ({"status": "unavailable", "items": [], "coverage": "unverified"}, "haz unknown", "al-unknown", "dash-alert is-unknown"),
        }
        for name, (a, helm_cls, strip_cls, lake_cls) in cases.items():
            m, helm, strip = _view_states(a)
            self.assertIn('class="%s"' % helm_cls, helm, name)
            self.assertIn('class="al %s' % strip_cls, strip, name)
            s = _run_harness("lake", {"start": ms + 1000, "rid": "falls-lake", "first": _lake_payload(a), "steps": []})["snaps"]
            self.assertEqual(s[0]["cls"], lake_cls, name)
            if name == "lastknown":
                for h in (helm, strip, s[0]["html"]):
                    self.assertIn("LAST KNOWN · Flood Warning", h)
                    self.assertIn("12:00 PM ET", h)


if __name__ == "__main__":
    unittest.main()
