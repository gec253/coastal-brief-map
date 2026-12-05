"""t753u: the 150 s Retry button cannot duplicate an in-flight retrieval, overload USGS, or discard loaded readings."""
import json
import shutil
import subprocess
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import freshwater

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
JS = ROOT / "fresh-home.js"


def _node(script, *args):
    return subprocess.run([NODE, "-e", script, str(JS), *args], capture_output=True, text=True, check=True, timeout=30)


@unittest.skipUnless(NODE, "node is required")
class ClientRetryGuard(unittest.TestCase):
    def test_retry_on_a_loaded_section_is_a_noop(self):
        # A loaded #conditions has no pending flag and no retry box. retry() must not
        # stamp pending, must not rewrite the status, and must not fetch.
        script = r"""
const fs=require("fs"),vm=require("vm");
const calls=[];
global.fetch=(url)=>{calls.push(url);return Promise.resolve({json:()=>Promise.resolve({ok:true,complete:true,html:"<section id=conditions>x</section>"})})};
global.window=global; global.addEventListener=()=>{};
global.AbortController=AbortController; global.setTimeout=()=>0; global.clearTimeout=()=>{};
const status={textContent:"250.12 ft"};
const el={
  attrs:{"data-fresh-region":"falls-lake","data-fresh-public":"1"},
  getAttribute(n){return n in this.attrs?this.attrs[n]:null},
  setAttribute(n,v){this.attrs[n]=String(v)},
  removeAttribute(n){delete this.attrs[n]},
  querySelector(sel){return sel.indexOf(".cg-load")>=0||sel.indexOf("status")>=0?status:null},
  parentNode:{}
};
global.document={getElementById:()=>el,createElement:()=>({}),addEventListener(){},readyState:"complete"};
vm.runInThisContext(fs.readFileSync(process.argv[1],"utf8"));
FreshHome.retry({disabled:false});
process.stdout.write(JSON.stringify({calls:calls.length,pending:el.getAttribute("data-fresh-pending"),text:status.textContent,retryingCalled:el.getAttribute("aria-busy")}));
"""
        out = json.loads(_node(script).stdout)
        self.assertEqual(out["calls"], 0)
        self.assertIsNone(out["pending"])
        self.assertEqual(out["text"], "250.12 ft")
        self.assertIsNone(out["retryingCalled"])

    def test_second_retry_while_the_first_is_in_flight_does_not_fetch(self):
        # After the 150 s Retry starts, retrying stays true for the whole poll, not just the first
        # response, so a second click cannot open another retrieval.
        script = r"""
const fs=require("fs"),vm=require("vm");
let now=150000, seq=0, q=[];
global.Date={now:()=>now};
global.setTimeout=(fn,ms)=>{const id=++seq;q.push({id,at:now+ms,fn});return id};
global.clearTimeout=(id)=>{q=q.filter(t=>t.id!==id)};
const calls=[];
global.fetch=(url)=>{calls.push(url);return Promise.resolve({json:()=>Promise.resolve({ok:true,pending:true,complete:false,region:{id:"falls-lake"}})})};
global.window=global; global.addEventListener=()=>{};
global.AbortController=AbortController;
const status={textContent:"Still waiting on official readings. Try again in a moment."};
const el={
  attrs:{"data-fresh-region":"falls-lake","data-fresh-public":"1","data-fresh-retry":"1"},
  retryBtn:null,
  getAttribute(n){return n in this.attrs?this.attrs[n]:null},
  setAttribute(n,v){this.attrs[n]=String(v)},
  removeAttribute(n){delete this.attrs[n]},
  querySelector(sel){if(sel===".cg-retry")return this.retryBtn; if(sel.indexOf(".cg-load")>=0||sel.indexOf("status")>=0)return status; return null},
  appendChild(b){this.retryBtn=b}, insertBefore(b){this.retryBtn=b}, parentNode:{}
};
global.document={getElementById:()=>el,createElement:()=>({}),addEventListener(){},readyState:"complete"};
vm.runInThisContext(fs.readFileSync(process.argv[1],"utf8"));
const flush=async()=>{for(let i=0;i<8;i++)await new Promise(r=>setImmediate(r))};
(async()=>{
  FreshHome.retry({disabled:false});
  await flush();
  const afterFirst=calls.length;
  FreshHome.retry({disabled:false});
  await flush();
  process.stdout.write(JSON.stringify({afterFirst, afterSecond:calls.length, pending:el.getAttribute("data-fresh-pending")}));
})();
"""
        out = json.loads(subprocess.run([NODE, "-e", script, str(JS)], capture_output=True, text=True, check=True, timeout=30).stdout)
        self.assertGreaterEqual(out["afterFirst"], 1)
        self.assertEqual(out["afterSecond"], out["afterFirst"], "a second Retry must not start another poll")
        self.assertEqual(out["pending"], "1")

    def test_loaded_html_is_never_replaced_by_a_retry_loading_shell(self):
        script = (
            "global.window=global;require(process.argv[1]);"
            "const el={getAttribute:n=>({'data-fresh-region':'falls-lake'}[n]||null)};"
            "const html='<section id=\"conditions\" data-fresh-pending=\"1\">Loading</section>';"
            "process.stdout.write(String(FreshHome.shouldApply('falls-lake',el,{region:{id:'falls-lake'},html})));"
        )
        self.assertEqual(_node(script).stdout, "false")


class ServerSingleFlightAndBackoff(unittest.TestCase):
    def setUp(self):
        freshwater.reset_caches()

    def tearDown(self):
        freshwater.reset_caches()

    def test_two_retry_assembles_share_one_in_flight_refresh(self):
        calls = {"n": 0}
        gate = threading.Event()

        def fake_iv(*a, **k):
            calls["n"] += 1
            gate.wait(timeout=2)
            return {}, {}

        with mock.patch("freshwater.usgs_iv", side_effect=fake_iv), \
                mock.patch("freshwater.usgs_daily_stats", return_value=None), \
                mock.patch("freshwater.nwps", return_value={"status": "unavailable"}), \
                mock.patch("freshwater.qpf_block", return_value={"status": "unavailable"}), \
                mock.patch("freshwater.alerts_point", return_value={"status": "ok", "items": []}), \
                mock.patch("freshwater.usace_guide_check", return_value={"status": "unavailable"}), \
                mock.patch("conditions.forecast_block", return_value={"status": "unavailable"}):
            results = []

            def run():
                results.append(freshwater.assemble("falls-lake", force=True, wait=5))

            threads = [threading.Thread(target=run) for _ in range(2)]
            for th in threads:
                th.start()
            time.sleep(0.15)
            started = calls["n"]
            gate.set()
            for th in threads:
                th.join(timeout=6)
        self.assertTrue(all(st == 200 for st, _ in results))
        # One Falls assemble is at most three IV groups (lake P7D, corridor, inflows). Two retries share it.
        self.assertLessEqual(started, 3)
        self.assertLessEqual(calls["n"], 3)

    def test_retry_during_backoff_starts_no_new_usgs_fetch(self):
        calls = {"n": 0}

        def boom(*a, **k):
            calls["n"] += 1
            raise RuntimeError("usgs down")

        with mock.patch("freshwater.usgs_iv", side_effect=boom), \
                mock.patch("freshwater.usgs_daily_stats", side_effect=RuntimeError("stats down")), \
                mock.patch("freshwater.nwps", return_value={"status": "unavailable"}), \
                mock.patch("freshwater.qpf_block", return_value={"status": "unavailable"}), \
                mock.patch("freshwater.alerts_point", side_effect=RuntimeError("alerts down")), \
                mock.patch("freshwater.usace_guide_check", return_value={"status": "unavailable"}), \
                mock.patch("conditions.forecast_block", side_effect=RuntimeError("forecast down")):
            freshwater.assemble("falls-lake", wait=5)
            n1 = calls["n"]
            freshwater.assemble("falls-lake", force=True, wait=5)
            self.assertEqual(calls["n"], n1)

    def test_failed_retry_does_not_drop_a_cached_verified_reading(self):
        payload = {
            "ok": True,
            "region": {"id": "falls-lake", "name": "Falls Lake", "waterType": "freshwater",
                       "instrumentSet": "freshwater-lake"},
            "lake": {"usgs": "02087182", "kind": "observed",
                     "elevation": {"value": 250.12, "time": "2026-12-05T12:00:00+00:00", "stale": False}},
            "alerts": {"status": "ok", "items": []},
        }
        stamp = time.time() - 30
        freshwater._ASSEMBLED["falls-lake"] = (stamp, payload)
        with mock.patch("freshwater.usgs_iv", side_effect=RuntimeError("down")), \
                mock.patch("freshwater.usgs_daily_stats", return_value=None), \
                mock.patch("freshwater.nwps", return_value={"status": "unavailable"}), \
                mock.patch("freshwater.qpf_block", return_value={"status": "unavailable"}), \
                mock.patch("freshwater.alerts_point", return_value={"status": "unavailable", "items": []}), \
                mock.patch("freshwater.usace_guide_check", return_value={"status": "unavailable"}), \
                mock.patch("conditions.forecast_block", return_value={"status": "unavailable"}):
            status, body = freshwater.assemble("falls-lake", force=True, wait=5)
        self.assertEqual(status, 200)
        self.assertEqual(body["lake"]["elevation"]["value"], 250.12)
        self.assertEqual(freshwater.peek("falls-lake")["lake"]["elevation"]["value"], 250.12)
        self.assertAlmostEqual(freshwater._ASSEMBLED["falls-lake"][0], stamp, places=2)

    def test_bounds_cap_retries_and_concurrency(self):
        self.assertEqual(freshwater.IV_EXTRA_TRIES, 1)
        self.assertEqual(freshwater.STAT_EXTRA_TRIES, 1)
        self.assertEqual(freshwater.USGS_CONCURRENCY, 4)
        self.assertEqual(freshwater.FAIL_BACKOFF, 45)
        self.assertLessEqual(freshwater.IV_TOTAL_BUDGET, freshwater.FETCH_TIMEOUT)
        # Client: 2 s for 60 s, then 5 s for 90 s, plus the first request, is well under 60 calls per click.
        # Documented in tests/test_fresh_poll_wording_1205.py (inflight t240 calls < 60, and polling stops at the bound).


if __name__ == "__main__":
    unittest.main()
