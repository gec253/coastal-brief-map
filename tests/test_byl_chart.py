"""BYL 14-day chart (Ed t581u, Phase A): the history has its own pending state ("usgs_hist"), one shared request and
one reused worker, a non-blocking once-per-process startup warm, and a client that keeps asking for the chart only
until it arrives, fails, hits the limit, or the visitor leaves. Current readings are never affected.
Time scale: the production limit is 45 s, so a 22 s and a 40 s upstream are tested as 0.22 s and 0.40 s against a
patched 0.45 s limit (same ratios); nothing here sleeps for tens of seconds."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

import byl_data as B
import byl_page as P
from test_byl import FALLS, NOW, RECS, ROOT, SITES, UNION, CEDAR, fake, usgs_payload

JORDAN = "parks-jordan-ebenezer"


def hist_payload(n=57, gauges=("0208706575", "02087182", "02098197")):
    ts = []
    for sid in gauges:
        for pc in ("62614", "62615"):
            vals = [{"dateTime": (NOW - timedelta(hours=6 * (n - 1 - i))).isoformat(), "value": "%.2f" % (245.0 + i / 100)} for i in range(n)]
            ts.append({"sourceInfo": {"siteCode": [{"value": sid}]}, "variable": {"variableCode": [{"value": pc}]}, "values": [{"value": vals}]})
    return json.dumps({"value": {"timeSeries": ts}}).encode()


def mk(delay=0.0, fail=False, n=57):
    f, _ = fake()
    orig = f.opener
    hist = []

    def op(url, t):
        if "period=PT25H" in url:
            return json.dumps(usgs_payload(0.5, ids=["02087182", "02087183", "02098197", "0208706575"])).encode()
        if "period=P14D" in url:
            hist.append(url)
            time.sleep(delay)
            if fail:
                raise OSError("down")
            return hist_payload(n)
        return orig(url, t)
    f.opener = op
    clock = [1000.0]
    f.clock = lambda: clock[0]
    return f, hist, clock


def run(sid, f, **kw):
    return B.assemble(sid, f=f, now=NOW, sites=SITES, records=RECS, **kw)


def until_ready(f, limit=5.0):
    t = time.time()
    while time.time() - t < limit:
        if B.hist_status(f)[0] != "loading":
            return
        time.sleep(0.02)
    raise AssertionError("history never finished")


def frag(d):
    return P.fragments(d)["lake"]


class ColdWarmExpired(unittest.TestCase):
    def test_cold_cache_current_readings_first_then_the_chart_with_its_own_pending(self):
        f, hist, _ = mk(delay=0.7)
        d = run(FALLS, f)
        self.assertEqual(d["pending"], ["usgs_hist"], "only the chart is pending; readings are already in")
        lake = d["cards"]["lake"]
        self.assertEqual((lake["kind"], lake["value"]), ("obs", 245.8))
        self.assertNotIn("hist", lake)
        self.assertEqual(lake["hist_state"], "loading")
        self.assertIn('data-hist="loading"', frag(d))
        self.assertIn("current reading above is already live", frag(d))
        self.assertIn("temp", d["cards"]); self.assertIn("below_dam", d["cards"])
        until_ready(f)
        d2 = run(FALLS, f)
        self.assertEqual(d2["pending"], [])
        self.assertGreater(len(d2["cards"]["lake"]["hist"]), 8)
        self.assertIn('class="chart"', frag(d2))
        self.assertEqual(len(hist), 1)

    def test_warm_cache_has_the_chart_on_the_first_answer_and_no_second_request(self):
        f, hist, _ = mk()
        B.hist_status(f); until_ready(f)
        for sid in (FALLS, JORDAN, FALLS):
            d = run(sid, f)
            self.assertEqual(d["pending"], [], sid)
            self.assertGreater(len(d["cards"]["lake"]["hist"]), 8, sid)
        self.assertEqual(len(hist), 1)

    def test_expired_cache_refetches_once_and_current_readings_stay_live(self):
        f, hist, clock = mk(delay=0.7)
        B.hist_status(f); until_ready(f, 5)
        self.assertEqual(len(hist), 1)
        clock[0] += SOURCES_TTL() + 1
        d = run(FALLS, f)
        self.assertEqual(d["pending"], ["usgs_hist"])
        self.assertEqual(d["cards"]["lake"]["kind"], "obs")
        self.assertNotIn("hist", d["cards"]["lake"], "expired history is not shown as current")
        until_ready(f, 5)
        self.assertEqual(len(hist), 2)
        self.assertEqual(run(FALLS, f)["pending"], [])

    def test_warm_does_not_start_history_and_other_pages_never_ask_for_it(self):
        f, hist, _ = mk()
        B.warm(f); time.sleep(0.3)
        self.assertEqual(hist, [])
        for sid in (UNION, CEDAR, "baa-goldsboro"):
            d = run(sid, f)
            self.assertNotIn("usgs_hist", d["pending"], sid)
        self.assertEqual(hist, [], "river, coastal and estuary pages never request the 14-day lake history")


def SOURCES_TTL():
    return B.SOURCES["usgs_hist"]["ttl"]


class SlowUpstream(unittest.TestCase):
    def _slow(self, delay):
        with mock.patch.object(B, "HIST_LIMIT", 0.45):
            f, hist, _ = mk(delay=delay)
            t = time.time(); seen = []
            while True:
                d = run(FALLS, f)
                seen.append(d)
                if not d["pending"]:
                    break
                self.assertEqual(d["pending"], ["usgs_hist"])
                self.assertEqual(d["cards"]["lake"]["value"], 245.8)
                time.sleep(0.05)
                self.assertLess(time.time() - t, 3)
            return d, hist, time.time() - t, seen

    def test_22s_analog_fills_in_after_several_chart_only_polls(self):
        d, hist, took, seen = self._slow(0.22)
        self.assertGreater(len(d["cards"]["lake"].get("hist") or []), 8)
        self.assertEqual(len(hist), 1)

    def test_40s_analog_still_inside_the_limit_fills_in(self):
        d, hist, took, seen = self._slow(0.40)
        self.assertGreater(len(d["cards"]["lake"].get("hist") or []), 8)
        self.assertGreaterEqual(took, 0.35)
        self.assertGreaterEqual(len(seen), 2, "at least one chart-only answer before it landed")
        self.assertEqual(len(hist), 1)

    def test_past_the_limit_is_unavailable_with_its_reason_and_a_late_arrival_still_fills_the_cache(self):
        with mock.patch.object(B, "HIST_LIMIT", 0.45):
            f, hist, _ = mk(delay=1.5)
            run(FALLS, f)
            time.sleep(0.4)
            d = run(FALLS, f)
            self.assertEqual(d["pending"], [], "the page stops asking once the limit has passed")
            lake = d["cards"]["lake"]
            self.assertEqual((lake["kind"], lake["hist_state"]), ("obs", "failed"))
            self.assertIn("did not arrive within", lake["hist_why"])
            self.assertIn("Unavailable", frag(d))
            self.assertEqual(len(hist), 1, "no second request while the first is still running")
            for _ in range(200):
                if B.hist_status(f)[0] == "ready":
                    break
                time.sleep(0.02)
            self.assertGreater(len(run(FALLS, f)["cards"]["lake"]["hist"]), 8)


class Failure(unittest.TestCase):
    def test_upstream_failure_makes_history_unavailable_with_reason_and_readings_unaffected(self):
        f, hist, clock = mk(fail=True)
        d = run(FALLS, f)
        time.sleep(0.1)
        d = run(FALLS, f)
        self.assertEqual(d["pending"], [])
        lake = d["cards"]["lake"]
        self.assertEqual((lake["kind"], lake["value"], lake["when"] is not None), ("obs", 245.8, True))
        self.assertEqual(lake["hist_state"], "failed")
        h = frag(d)
        self.assertIn('data-hist="failed"', h); self.assertIn("14-day chart unavailable", h); self.assertIn("USGS did not return the history", h)
        self.assertIn("current reading above is unaffected", h)
        self.assertIn("USGS 02087182", h, "source attribution stays")
        for k in ("temp", "below_dam", "forecast"):
            self.assertIn(d["cards"][k]["kind"], ("obs", "fcst"), k)
        n = len(hist)
        run(FALLS, f); run(JORDAN, f)
        self.assertEqual(len(hist), n, "no hammering inside the failure backoff")
        clock[0] += B.SOURCES["usgs_hist"]["backoff"] + B.SOURCES["usgs_hist"]["ttl"]
        run(FALLS, f); time.sleep(0.1)
        self.assertGreater(len(hist), n, "retried after the backoff")

    def test_too_few_readings_for_a_gauge_is_unavailable_not_a_flat_line(self):
        f, hist, _ = mk(n=5)
        B.hist_status(f); until_ready(f)
        d = run(FALLS, f)
        self.assertEqual(d["pending"], [])
        self.assertEqual(d["cards"]["lake"]["hist_state"], "failed")
        self.assertIn("too few readings", d["cards"]["lake"]["hist_why"])


class OneRequestOneWorker(unittest.TestCase):
    def test_concurrent_cold_pages_share_one_request_and_one_worker(self):
        f, hist, _ = mk(delay=0.5)
        out = []
        th = [threading.Thread(target=lambda sid=sid: out.append(run(sid, f)), daemon=True) for sid in (FALLS, JORDAN) * 5]
        [x.start() for x in th]; [x.join() for x in th]
        self.assertEqual(len(hist), 1)
        self.assertLessEqual(len(f.hist_state["ex"]._threads), 1)
        until_ready(f, 5)
        for _ in range(20):
            B.hist_status(f)
        self.assertEqual(len(hist), 1)
        self.assertLessEqual(len(f.hist_state["ex"]._threads), 1)

    def test_every_page_sharing_a_gauge_gets_its_own_series_from_the_one_request(self):
        f, hist, _ = mk()
        B.hist_status(f); until_ready(f)
        for sid, gauge in ((FALLS, "02087182"), (JORDAN, "02098197")):
            lake = run(sid, f)["cards"]["lake"]
            self.assertIn(gauge, lake["source"])
            self.assertGreater(len(lake["hist"]), 8)
        self.assertEqual(len(hist), 1)

    def test_history_request_covers_only_the_reviewed_lake_gauges(self):
        f, hist, _ = mk()
        B.hist_status(f); until_ready(f)
        ids = re.search(r"sites=([\d,]+)", hist[0]).group(1).split(",")
        self.assertEqual(sorted(ids), ["0208706575", "02087182", "02098197"])
        self.assertIn("period=P14D", hist[0])
        self.assertEqual(B.SOURCES["usgs_hist"]["timeout"], 45)
        self.assertEqual(B.HIST_LIMIT, 45)


class StartupWarm(unittest.TestCase):
    def setUp(self):
        self._w = list(B._WARMED); B._WARMED.clear()

    def tearDown(self):
        B._WARMED[:] = self._w

    def test_runs_once_per_process_off_the_boot_path_and_logs(self):
        f, hist, _ = mk(delay=0.4)
        lines = []
        t = time.time()
        th = threading.Thread(target=B.startup_warm, kwargs={"f": f, "log": lines.append}, daemon=True)
        th.start()
        self.assertLess(time.time() - t, 0.2, "starting the warm does not wait for USGS")
        th.join(5)
        self.assertEqual(len(hist), 1)
        self.assertEqual(B.hist_status(f)[0], "ready")
        self.assertTrue(any("started" in l for l in lines) and any("ready" in l and "3 gauges" not in l and "(6 series)" in l for l in lines), lines)
        self.assertFalse(B.startup_warm(f=f, log=lines.append), "a second call in the same process is a no-op")
        self.assertEqual(len(hist), 1)

    def test_failure_is_logged_and_never_raises(self):
        f, hist, _ = mk(fail=True)
        lines = []
        self.assertTrue(B.startup_warm(f=f, log=lines.append))
        self.assertTrue(any("failed" in l for l in lines), lines)

    def test_start_helper_uses_one_daemon_thread_and_can_be_switched_off(self):
        calls = []
        with mock.patch.object(B, "startup_warm", side_effect=lambda **k: (time.sleep(0.3), calls.append(1))):
            t = time.time()
            th = B.start_startup_warm(log=print)
            self.assertLess(time.time() - t, 0.15)
            self.assertTrue(th.daemon)
            th.join(2)
        self.assertEqual(calls, [1])
        with mock.patch.dict(os.environ, {"BYL_STARTUP_WARM": "0"}):
            self.assertIsNone(B.start_startup_warm())

    def test_server_starts_it_after_the_listener_exists_and_before_serving(self):
        src = (ROOT / "server.py").read_text()
        a = src.index("httpd = ThreadingHTTPServer((args.host, args.port), Handler)")
        b = src.index("byl_data.start_startup_warm(")
        c = src.index("httpd.serve_forever()")
        self.assertTrue(a < b < c)
        self.assertIn("except Exception", src[b:c], "a warm-up problem never stops the server")


NODE = shutil.which("node")
HARNESS = r"""
const src=require('fs').readFileSync(process.argv[2],'utf8');const sc=JSON.parse(process.argv[3]);
const T0=1e6;let now=T0,seq=0,timers=[];const log={fetches:[],applied:[],ph:'Loading',live:''};
const setTimeout_=(fn,ms)=>{const id=++seq;timers.push({id,t:now+ms,fn});return id};
const clearTimeout_=id=>{timers=timers.filter(x=>x.id!==id)};
class AC{constructor(){this.signal={aborted:false}}abort(){this.signal.aborted=true}}
const handlers={},dh={};let hidden=false;let ri=0;
const phEl={get textContent(){return log.ph},set textContent(v){log.ph=v}};
const doc={get hidden(){return hidden},documentElement:{classList:{toggle(){}},style:{setProperty(){}}},
 querySelectorAll(){return []},
 querySelector(s){if(s.startsWith('[data-card=')){const k=s.match(/"(.*)"/)[1];return {set outerHTML(v){log.applied.push([k,v,ri])}}}
   if(s.includes('chart-ph'))return log.phGone?null:phEl;return null},
 getElementById(id){if(id==='main')return{dataset:{id:'x'}};if(id==='live')return{set textContent(v){log.live=v},get textContent(){return log.live}};return null},
 addEventListener(e,fn){dh[e]=fn},body:{}};
const fetch_=(u,o)=>{log.fetches.push(now-T0);const r=sc.responses[Math.min(ri++,sc.responses.length-1)];
  return new Promise((res,rej)=>{if(o&&o.signal&&o.signal.aborted)return rej(new Error('abort'));res({ok:true,json:()=>Promise.resolve(r)})})};
const flush=async()=>{for(let i=0;i<30;i++)await Promise.resolve()};
async function tick(ms){const end=now+ms;for(;;){await flush();timers.sort((a,b)=>a.t-b.t);const n=timers[0];if(!n||n.t>end){now=end;await flush();return}
  now=Math.max(now,n.t);timers=timers.filter(x=>x!==n);n.fn()}}
const fn=new Function('document','window','addEventListener','location','fetch','CSS','localStorage','matchMedia','MutationObserver','setTimeout','clearTimeout','Date','AbortController',src);
fn(doc,{AbortController:AC},(e,f)=>{handlers[e]=f},{pathname:'/preview/before-you-launch/x'},fetch_,{escape:s=>s},{getItem(){return null},setItem(){},removeItem(){}},
  ()=>({matches:false}),class{observe(){}},setTimeout_,clearTimeout_,{now:()=>now},AC);
(async()=>{for(const st of sc.steps){
  if(st[0]==='tick')await tick(st[1]);
  else if(st[0]==='pagehide'){handlers.pagehide&&handlers.pagehide()}
  else if(st[0]==='hidden'){hidden=st[1];dh.visibilitychange&&dh.visibilitychange();await flush()}
  else if(st[0]==='phgone'){log.phGone=true}}
  log.now=now-T0;console.log(JSON.stringify(log))})();
"""


@unittest.skipUnless(NODE, "node not installed")
class ClientPolling(unittest.TestCase):
    JS = ROOT / "preview/before-you-launch/byl.js"

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        Path(cls.dir, "h.js").write_text(HARNESS)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def sim(self, responses, steps):
        r = subprocess.run([NODE, str(Path(self.dir, "h.js")), str(self.JS), json.dumps({"responses": responses, "steps": steps})],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    @staticmethod
    def R(pending, lake="LOADING", other="F"):
        return {"fragments": {"lake": lake, "forecast": other}, "pending": pending}

    def test_readings_first_then_chart_only_polls_until_it_arrives_then_stops(self):
        rs = [self.R(["usgs"], lake="SKEL"), self.R(["usgs_hist"]), self.R(["usgs_hist"]), self.R(["usgs_hist"]), self.R([], lake="CHART")]
        a = self.sim(rs, [["tick", 60000]])
        self.assertEqual(len(a["fetches"]), 5)
        self.assertEqual(a["fetches"][:2], [0, 2000], "current readings keep the 2 s cadence")
        self.assertEqual(a["fetches"][2:], [5000, 8000, 11000], "then chart-only polls every 3 s")
        self.assertEqual([x[1] for x in a["applied"] if x[0] == "lake"], ["SKEL", "LOADING", "CHART"], "unchanged chart state is not re-rendered")
        self.assertEqual([x[0] for x in a["applied"]].count("forecast"), 2, "other cards are not re-rendered by chart polls")
        self.assertEqual(a["live"], "Readings loaded.")
        b = self.sim(rs, [["tick", 600000]])
        self.assertEqual(len(b["fetches"]), 5, "nothing is asked after the chart has arrived")

    def test_stops_at_the_limit_and_says_so(self):
        a = self.sim([self.R(["usgs_hist"])], [["tick", 600000]])
        n = len(a["fetches"])
        self.assertLessEqual(n, 19, n)
        self.assertGreaterEqual(n, 10)
        self.assertLessEqual(max(a["fetches"]), 52000)
        self.assertIn("did not load in time", a["ph"])
        self.assertIn("unaffected", a["ph"])

    def test_page_departure_stops_polling(self):
        a = self.sim([self.R(["usgs_hist"])], [["tick", 1000], ["pagehide"], ["tick", 120000]])
        self.assertEqual(len(a["fetches"]), 1)

    def test_hidden_tab_pauses_and_visible_resumes_once(self):
        rs = [self.R(["usgs_hist"]), self.R(["usgs_hist"]), self.R([], lake="CHART")]
        a = self.sim(rs, [["tick", 1000], ["hidden", True], ["tick", 60000], ["hidden", False], ["tick", 60000]])
        self.assertEqual(len(a["fetches"]), 3, a["fetches"])
        self.assertEqual(a["fetches"][1], 61000, "no request while the tab was hidden")

    def test_nothing_pending_means_one_request(self):
        a = self.sim([self.R([], lake="CHART")], [["tick", 600000]])
        self.assertEqual(len(a["fetches"]), 1)

    def test_failed_chart_answer_ends_polling(self):
        rs = [self.R(["usgs_hist"]), self.R([], lake="UNAVAILABLE-WITH-REASON")]
        a = self.sim(rs, [["tick", 600000]])
        self.assertEqual(len(a["fetches"]), 2)

    def test_current_reading_polls_still_stop_after_six_and_mark_the_rest_unavailable(self):
        a = self.sim([self.R(["usgs"])], [["tick", 600000]])
        self.assertEqual(len(a["fetches"]), 6)

    def test_source_has_departure_and_visibility_guards(self):
        js = self.JS.read_text()
        for needle in ("pagehide", "visibilitychange", "AbortController", "usgs_hist", "HIST_MS"):
            self.assertIn(needle, js)


if __name__ == "__main__":
    unittest.main()
