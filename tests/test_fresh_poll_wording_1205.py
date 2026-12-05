"""t750u items 1 and 2: accurate wording while a fetch is in flight, and loaded readings are never relabelled.

Runs fresh-home.js and the inline FRESH_JS (signature_helm) in node with a virtual clock and a fake DOM
(tests/fresh_poll_harness_1205.js). Offline.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import signature_helm

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "tests" / "fresh_poll_harness_1205.js"
NODE = shutil.which("node")


def _snaps(js_path, mode, scenario):
    out = subprocess.run([NODE, str(HARNESS), str(js_path), mode, scenario], capture_output=True, text=True,
                         check=True, timeout=60).stdout
    return {s["label"]: s for s in json.loads(out)}


@unittest.skipUnless(NODE, "node is required")
class PollWording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        inline = Path(cls.tmp.name) / "inline.js"
        inline.write_text(signature_helm.FRESH_JS, encoding="utf-8")
        cls.targets = (("module", ROOT / "fresh-home.js"), ("inline", inline))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def each(self, scenario):
        for mode, path in self.targets:
            yield mode, _snaps(path, mode, scenario)

    def test_in_flight_past_60s_says_still_waiting_never_unavailable(self):
        for mode, s in self.each("inflight"):
            with self.subTest(mode):
                self.assertEqual(s["t30"]["text"], "Loading official readings…")
                self.assertEqual(s["t61"]["text"], "Still waiting on official readings…")
                self.assertFalse(s["t61"]["retry"], "no Retry button while a fetch is still in flight")
                self.assertEqual(s["t140"]["text"], "Still waiting on official readings…")
                for k in ("t61", "t140", "t160", "t240"):
                    self.assertNotIn("unavailable", s[k]["text"].lower())

    def test_extended_window_is_bounded_then_retry_with_neutral_wording(self):
        for mode, s in self.each("inflight"):
            with self.subTest(mode):
                self.assertEqual(s["t160"]["text"], "Still waiting on official readings. Try again in a moment.")
                self.assertTrue(s["t160"]["retry"])
                self.assertEqual(s["t160"]["calls"], s["t240"]["calls"], "polling must stop at the bound")
                # 2 s cadence to 60 s, then 5 s cadence to 150 s: well under 60 requests in total.
                self.assertLess(s["t240"]["calls"], 60)

    def test_source_that_returned_nothing_is_unavailable(self):
        for mode, s in self.each("failed"):
            with self.subTest(mode):
                self.assertEqual(s["t61"]["text"], "Readings unavailable")
                self.assertTrue(s["t61"]["retry"])
                self.assertEqual(s["t61"]["calls"], s["t240"]["calls"])

    def test_our_own_request_failing_is_not_called_a_source_failure(self):
        for mode, s in self.each("neterr"):
            with self.subTest(mode):
                self.assertNotIn("unavailable", s["t61"]["text"].lower())
                self.assertTrue(s["t61"]["retry"])

    def test_fetch_that_finishes_inside_the_extended_window_stops_polling(self):
        for mode, s in self.each("late"):
            with self.subTest(mode):
                self.assertEqual(s["t140"]["calls"], s["t240"]["calls"])
                self.assertFalse(s["t140"]["retry"])

    def test_retry_after_the_wait_starts_a_fresh_accurate_cycle(self):
        s = _snaps(ROOT / "fresh-home.js", "module", "retry")
        self.assertEqual(s["afterRetry"]["text"], "Loading official readings…")
        self.assertEqual(s["afterRetry"]["pending"], "1")
        self.assertEqual(s["retry+61"]["text"], "Still waiting on official readings…")
        self.assertEqual(s["retry+160"]["text"], "Still waiting on official readings. Try again in a moment.")


@unittest.skipUnless(NODE, "node is required")
class LoadedReadingsArePreserved(unittest.TestCase):
    def _should_apply(self, live_pending, html):
        script = (
            "global.window=global;require(process.argv[1]);"
            "const el={getAttribute:n=>({'data-fresh-region':'falls-lake','data-fresh-pending':process.argv[2]==='1'?'1':null}[n]||null)};"
            "process.stdout.write(String(FreshHome.shouldApply('falls-lake',el,{region:{id:'falls-lake'},html:process.argv[3]})));"
        )
        return subprocess.run([NODE, "-e", script, str(ROOT / "fresh-home.js"), "1" if live_pending else "0", html],
                              capture_output=True, text=True, check=True).stdout

    def test_loaded_section_is_never_replaced_by_a_loading_shell(self):
        shell = '<section id="conditions" data-fresh-pending="1">Loading</section>'
        self.assertEqual(self._should_apply(False, shell), "false")

    def test_loading_shell_still_accepts_loaded_html_and_loaded_accepts_loaded(self):
        loaded = '<section id="conditions" data-fresh-region="falls-lake">tiles</section>'
        self.assertEqual(self._should_apply(True, loaded), "true")
        self.assertEqual(self._should_apply(False, loaded), "true")

    def test_retry_after_wording_only_in_loading_slot_or_retry_box(self):
        src = (ROOT / "fresh-home.js").read_text(encoding="utf-8")
        self.assertIn('next.querySelector(".cg-retry-status")', src)
        self.assertIn('else if (next.getAttribute("data-fresh-pending") === "1") setStatus(next, "Readings still unavailable', src)

    def test_inline_helm_script_never_swaps_in_a_pending_page(self):
        js = signature_helm.FRESH_JS
        self.assertIn('n.getAttribute("data-fresh-pending")!=="1"', js)
        self.assertIn('off(rid,fl?D:null)', js)
        self.assertIn('e.getAttribute("data-fresh-pending")!=="1")return;S(e,t||"Readings unavailable")', js)


if __name__ == "__main__":
    unittest.main()
