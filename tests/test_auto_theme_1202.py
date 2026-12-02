"""Ed t661u (Dec 2 2026): Auto theme repair. NEW tests only; no existing assertion was changed.

Ed t667u (Dec 2 2026), Decision E: the repair is PREVIEW ONLY. Public pages keep the production (426e3e2) head boot,
Before You Launch script and map.js byte for byte; the live-follow variants (theme_toggle.BOOT_LIVE,
byl_page.THEME_JS_LIVE, ramp_map.map_js(True)) are served only to a browser holding the valid preview cookie
(and on the cookie-gated preview routes). The 2 s poll was removed (see docs/AUTO_THEME_1202.md).

Root causes found (see docs/AUTO_THEME_1202.md):
* Before You Launch (the public /before-you-launch pages) read the device once at load and never listened,
  so a page opened in Light stayed Light when the phone went Dark (Auto looked "stuck in Light");
* the shared head boot relied only on the media-query change event; where that event is missed or the tab was
  asleep (Safari suspends background tabs; headless WebKit also defers the event until the next rendering update)
  Auto never caught up. Hardening, not a confirmed production defect on its own;
* ?theme=light|dark forces a theme but the control still claimed Auto;
* the ramp map treated a stale stored value as an explicit Light.
Intended behaviour (unchanged): Auto follows the device (prefers-color-scheme); no sunrise/sunset rule."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import byl_page  # noqa: E402
import theme_toggle  # noqa: E402

NODE = shutil.which("node")

_BOOT_HARNESS = r"""
const [boot, planJson] = process.argv.slice(-2), plan = JSON.parse(planJson);
const store = new Map(Object.entries(plan.stored || {}));
let sysDark = !!plan.sysDark; const sysL = [];
const attrs = {}; const winL = {}; const docL = {};
global.document = {hidden: false, documentElement: {setAttribute(k, v) { attrs[k] = String(v); }, getAttribute(k) { return k in attrs ? attrs[k] : null; }},
  addEventListener: (t, f) => (docL[t] = docL[t] || []).push(f)};
global.localStorage = {getItem: k => store.has(k) ? store.get(k) : null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k)};
global.location = {search: plan.search || ""};
global.CustomEvent = function (t, o) { this.type = t; this.detail = o && o.detail; };
const mql = q => { const m = {get matches() { return /dark/.test(q) ? sysDark : false; }};
  if (plan.legacyMql) m.addListener = f => sysL.push(f); else m.addEventListener = (t, f) => sysL.push(f); return m; };
global.window = {matchMedia: mql, addEventListener: (t, f) => (winL[t] = winL[t] || []).push(f),
  dispatchEvent: e => (winL[e.type] || []).forEach(f => f(e)), setInterval: (f, ms) => { global.__poll = f; return 1; }};
new Function(boot.replace(/^<script[^>]*>/, "").replace(/<\/script>$/, ""))();
const out = [];
const snap = tag => out.push({tag, theme: attrs["data-theme"], pref: attrs["data-theme-pref"], stored: store.has("coastalBrief.theme") ? store.get("coastalBrief.theme") : null,
  pageApi: window.__cbTheme.pref()});
snap("load");
for (const step of plan.steps || []) {
  if (step.silentSys !== undefined) sysDark = step.silentSys;            // the device changed, no event reached the page
  if (step.sys !== undefined) { sysDark = step.sys; sysL.forEach(f => f({matches: sysDark})); }
  if (step.set) window.__cbTheme.set(step.set);
  if (step.check) window.__cbTheme.check();
  if (step.wake) { (docL.visibilitychange || []).forEach(f => f()); }
  if (step.focus) { (winL.focus || []).forEach(f => f()); }
  if (step.resize) { (winL.resize || []).forEach(f => f()); }
  if (step.load) { (winL.load || []).forEach(f => f()); }
  if (step.poll) { global.__poll(); }
  if (step.pageshow !== undefined) { (winL.pageshow || []).forEach(f => f({persisted: step.pageshow})); }
  snap(step.tag);
}
console.log(JSON.stringify({out, pollSet: !!global.__poll}));
"""


@unittest.skipUnless(NODE, "node not installed")
class SharedBootSafetyNet(unittest.TestCase):
    def run_boot(self, plan):
        r = subprocess.run([NODE, "-e", _BOOT_HARNESS, "--", theme_toggle.BOOT_LIVE, json.dumps(plan)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        return {x["tag"]: x for x in d["out"]}, d

    def test_auto_follows_device_both_directions_with_legacy_addlistener(self):
        for legacy in (False, True):
            o, _ = self.run_boot({"sysDark": False, "legacyMql": legacy, "steps": [
                {"tag": "dark", "sys": True}, {"tag": "light", "sys": False}, {"tag": "dark2", "sys": True}]})
            self.assertEqual([o[t]["theme"] for t in ("load", "dark", "light", "dark2")], ["light", "dark", "light", "dark"], legacy)
            self.assertTrue(all(o[t]["stored"] is None for t in o), "Auto never writes a value")

    def test_missed_device_event_is_caught_on_wake_focus_resize_and_check(self):
        for how in ("wake", "focus", "resize", "check"):
            o, d = self.run_boot({"sysDark": False, "steps": [
                {"tag": "load2", "load": True},
                {"tag": "missed", "silentSys": True},                      # no change event delivered
                {"tag": "caught", "silentSys": True, how: True},
                {"tag": "missed-back", "silentSys": False},
                {"tag": "caught-back", "silentSys": False, how: True}]})
            self.assertEqual(o["missed"]["theme"], "light", how)           # nothing happened without a trigger
            self.assertEqual(o["caught"]["theme"], "dark", how)
            self.assertEqual(o["caught-back"]["theme"], "light", how)
            self.assertEqual(o["caught"]["pref"], "auto")
            self.assertIsNone(o["caught"]["stored"])
            self.assertFalse(d["pollSet"])                                 # Ed t667u: no timer is armed

    def test_pageshow_always_resyncs_not_only_from_the_back_forward_cache(self):
        o, _ = self.run_boot({"sysDark": False, "steps": [{"tag": "a", "silentSys": True, "pageshow": False}]})
        self.assertEqual(o["a"]["theme"], "dark")

    def test_explicit_choice_is_never_touched_by_the_safety_net(self):
        for saved, phone in (("light", True), ("dark", False)):
            o, _ = self.run_boot({"sysDark": phone, "stored": {"coastalBrief.theme": saved}, "steps": [
                {"tag": "flip", "silentSys": not phone, "wake": True, "focus": True, "resize": True, "poll": False, "check": True}]})
            self.assertEqual((o["load"]["theme"], o["flip"]["theme"], o["flip"]["stored"]), (saved, saved, saved))

    def test_explicit_light_then_auto_returns_to_device_dark(self):
        o, _ = self.run_boot({"sysDark": True, "steps": [{"tag": "light", "set": "light"}, {"tag": "auto", "set": "auto"},
                                                         {"tag": "phone-light", "sys": False}]})
        self.assertEqual((o["light"]["theme"], o["light"]["stored"]), ("light", "light"))
        self.assertEqual((o["auto"]["theme"], o["auto"]["pref"], o["auto"]["stored"]), ("dark", "auto", None))
        self.assertEqual(o["phone-light"]["theme"], "light")

    def test_query_override_is_reported_honestly_and_releases_on_auto(self):
        o, _ = self.run_boot({"sysDark": True, "search": "?theme=light", "steps": [
            {"tag": "flip", "sys": False}, {"tag": "flip2", "sys": True}, {"tag": "auto", "set": "auto"}]})
        self.assertEqual((o["load"]["theme"], o["load"]["pref"], o["load"]["pageApi"]), ("light", "light", "light"))
        self.assertEqual(o["flip2"]["theme"], "light")                      # forced, and the control says Light, not Auto
        self.assertEqual((o["auto"]["theme"], o["auto"]["pref"]), ("dark", "auto"))

    def test_no_sunset_or_clock_rule_was_added(self):
        boot = (theme_toggle.BOOT_LIVE + theme_toggle.BOOT).lower()
        for word in ("sunset", "sunrise", "gethours", "night", "astro", "date.now", "new date"):
            self.assertNotIn(word, boot)


_BYL_HARNESS = r"""
const [js, planJson] = process.argv.slice(-2), plan = JSON.parse(planJson);
const store = new Map(Object.entries(plan.stored || {}));
let sysDark = !!plan.sysDark; const sysL = []; const winL = {}; const docL = {}; const cls = new Set(); let poll = null;
const root = {classList: {contains: c => cls.has(c), add: c => cls.add(c), remove: c => cls.delete(c)}};
global.document = {hidden: false, documentElement: root, addEventListener: (t, f) => (docL[t] = docL[t] || []).push(f)};
global.localStorage = {getItem: k => store.has(k) ? store.get(k) : null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k)};
const m = {get matches() { return sysDark; }};
if (plan.legacyMql) m.addListener = f => sysL.push(f); else m.addEventListener = (t, f) => sysL.push(f);
global.matchMedia = () => m;
global.window = {matchMedia: global.matchMedia, addEventListener: (t, f) => (winL[t] = winL[t] || []).push(f)};
global.setInterval = f => { poll = f; return 1; };
global.window.setInterval = global.setInterval;
new Function(js)();
const out = []; const snap = tag => out.push({tag, dark: cls.has("dark")}); snap("load");
for (const s of plan.steps || []) {
  if (s.silentSys !== undefined) sysDark = s.silentSys;
  if (s.sys !== undefined) { sysDark = s.sys; sysL.forEach(f => f({matches: sysDark})); }
  if (s.store !== undefined) { if (s.store === null) store.delete("coastalBrief.theme"); else store.set("coastalBrief.theme", s.store); (winL.storage || []).forEach(f => f({key: "coastalBrief.theme"})); }
  if (s.wake) (docL.visibilitychange || []).forEach(f => f());
  if (s.focus) (winL.focus || []).forEach(f => f());
  if (s.load) (winL.load || []).forEach(f => f());
  if (s.poll) poll();
  if (s.pageshow) (winL.pageshow || []).forEach(f => f({persisted: false}));
  snap(s.tag);
}
console.log(JSON.stringify({out, polling: !!poll}));
"""


@unittest.skipUnless(NODE, "node not installed")
class BeforeYouLaunchTheme(unittest.TestCase):
    def run_js(self, plan):
        r = subprocess.run([NODE, "-e", _BYL_HARNESS, "--", byl_page.THEME_JS_LIVE, json.dumps(plan)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        return {x["tag"]: x["dark"] for x in d["out"]}, d

    def test_auto_opened_in_light_goes_dark_and_back_live(self):
        """The reported bug: BYL read the device once. Both directions, both listener styles."""
        for legacy in (False, True):
            o, _ = self.run_js({"sysDark": False, "legacyMql": legacy, "steps": [
                {"tag": "dark", "sys": True}, {"tag": "light", "sys": False}, {"tag": "dark2", "sys": True}]})
            self.assertEqual([o[t] for t in ("load", "dark", "light", "dark2")], [False, True, False, True], legacy)

    def test_dark_at_load_before_first_paint(self):
        o, _ = self.run_js({"sysDark": True})
        self.assertTrue(o["load"])

    def test_saved_choice_overrides_auto_and_stays(self):
        o, _ = self.run_js({"sysDark": True, "stored": {"coastalBrief.theme": "light"}, "steps": [
            {"tag": "flip", "sys": False}, {"tag": "flip2", "sys": True, "wake": True, "focus": True, "load": True}]})
        self.assertFalse(o["load"]); self.assertFalse(o["flip2"])
        o, _ = self.run_js({"sysDark": False, "stored": {"coastalBrief.theme": "dark"}, "steps": [
            {"tag": "flip", "silentSys": False, "sys": False, "wake": True, "load": True}]})
        self.assertTrue(o["load"]); self.assertTrue(o["flip"])

    def test_stale_saved_value_is_auto_not_light(self):
        o, _ = self.run_js({"sysDark": True, "stored": {"coastalBrief.theme": "auto"}})
        self.assertTrue(o["load"])
        o, _ = self.run_js({"sysDark": True, "stored": {"coastalBrief.theme": "night"}})
        self.assertTrue(o["load"])

    def test_missed_event_caught_on_wake_focus_pageshow_and_other_tab(self):
        for how in ("wake", "focus", "pageshow"):
            o, d = self.run_js({"sysDark": False, "steps": [
                {"tag": "arm", "load": True}, {"tag": "quiet", "silentSys": True}, {"tag": "caught", how: True}]})
            self.assertFalse(o["quiet"], how); self.assertTrue(o["caught"], how); self.assertFalse(d["polling"])
        o, _ = self.run_js({"sysDark": False, "steps": [{"tag": "other-tab", "store": "dark"}, {"tag": "cleared", "store": None}]})
        self.assertTrue(o["other-tab"]); self.assertFalse(o["cleared"])

    def test_script_survives_a_browser_without_matchmedia_or_storage(self):
        r = subprocess.run([NODE, "-e", "global.document={documentElement:{classList:{contains:()=>false,add(){},remove(){}}},addEventListener(){}};"
                            "global.window={addEventListener(){}};new Function(process.argv.slice(-1)[0])();console.log('ok')", "--", byl_page.THEME_JS_LIVE],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok"), r.stderr)

    def test_every_byl_template_runs_it_in_head_before_the_stylesheet(self):
        src = (ROOT / "byl_page.py").read_text()
        heads = re.findall(r"<script>\{THEME_JS[^}]*\}</script>(.{0,200})", src)
        self.assertGreaterEqual(len(heads), 3)
        for h in heads:
            self.assertRegex(h, r"(PRELOAD|<link rel=\"stylesheet\")")

    def test_no_sunset_rule(self):
        for word in ("sunset", "sunrise", "gethours", "night", "astro"):
            self.assertNotIn(word, (byl_page.THEME_JS_LIVE + byl_page.THEME_JS).lower())


class RampMapTheme(unittest.TestCase):
    import ramp_map as _rm
    JS = _rm.map_js(True).decode()          # the live (preview) variant
    PY = _rm.THEME_BOOT_LIVE

    def test_stale_stored_value_is_auto_in_both_places(self):
        self.assertIn('PREF = qt ? qt[1] : (sv === "light" || sv === "dark" ? sv : "auto")', self.JS)
        self.assertIn('t!=="light"&&matchMedia("(prefers-color-scheme:dark)").matches', self.PY)

    def test_live_and_wake_resync(self):
        self.assertIn('(MQ.addEventListener ? MQ.addEventListener.bind(MQ, "change") : MQ.addListener.bind(MQ))', self.JS)
        for hook in ('addEventListener("pageshow", resync)', 'addEventListener("focus", resync)', '"visibilitychange"'):
            self.assertIn(hook, self.JS)
        self.assertNotIn("setInterval(resync", self.JS)   # Ed t667u: no poll
        self.assertIn('if (PREF === "auto" && MQ.matches !== document.documentElement.classList.contains("dark")) applyTheme();', self.JS)


def _chrome():
    c = Path("/usr/bin/google-chrome")
    if not c.exists():
        return None
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        return None
    return c


# With the preview cookie (Ed t667u: live-follow is preview-only). Before You Launch is tested on its cookie-gated
# preview route: the public BYL route is cache-backed and never reads the cookie, so it always serves production.
PAGES = ("/", "/wind", "/radar", "/dashboard", "/brief?region=crystal-coast", "/ramps", "/ramps/map",
         "/preview/before-you-launch/baa-beaufort", "/lake?region=falls-lake", "/catch-wall", "/reports/crystal-coast")
ENV = {"PUBLIC_WHATS_BITING": "1", "PUBLIC_RAMPS": "1", "PUBLIC_RAMP_MAP": "1", "PUBLIC_BYL": "1",
       "MORNING_BRIEF_ENABLED": "1", "FRESHWATER_ENABLED": "1", "HOME_SHOWCASE": "1",
       "PREVIEW_KEY": "localtest-000000000000000000"}
STATE = """() => { const d = document.documentElement; return d.getAttribute('data-theme') ? d.getAttribute('data-theme') : (d.classList.contains('dark') ? 'dark' : 'light'); }"""


class LiveBrowser(unittest.TestCase):
    """Real Chrome against the in-process server: emulated device appearance on every public page (390 and 1280)."""

    @classmethod
    def setUpClass(cls):
        if not _chrome():
            raise unittest.SkipTest("playwright or chrome missing")
        import server
        cls._env = {k: os.environ.get(k) for k in ENV}
        os.environ.update(ENV)
        cls._ads = (ROOT / "data" / "ads.json").read_bytes()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--headless=new", "--no-sandbox", "--disable-gpu"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop()
        cls.httpd.shutdown(); cls.httpd.server_close()
        for k, v in cls._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        ads = ROOT / "data" / "ads.json"
        if ads.exists() and ads.read_bytes() != cls._ads:
            ads.write_bytes(cls._ads)

    def _page(self, width, scheme):
        ctx = self.browser.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme)
        import server
        ctx.add_cookies([{"name": server.PREVIEW_COOKIE, "value": server._preview_cookie_value(ENV["PREVIEW_KEY"]),
                          "url": self.base}])
        pg = ctx.new_page()
        pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith(self.base) else r.abort())
        return ctx, pg

    def _wait(self, pg, want):
        try:
            pg.wait_for_function("(w) => { const d = document.documentElement; const t = d.getAttribute('data-theme') || (d.classList.contains('dark') ? 'dark' : 'light'); return t === w }", arg=want, timeout=4000)
        except Exception:
            pass
        return pg.evaluate(STATE)

    def test_auto_follows_the_device_live_on_every_public_page(self):
        bad = []
        for width in (390, 1280):
            for path in PAGES:
                ctx, pg = self._page(width, "light")
                pg.goto(self.base + path, wait_until="domcontentloaded")
                seq = [pg.evaluate(STATE)]
                for scheme in ("dark", "light", "dark"):
                    pg.emulate_media(color_scheme=scheme)
                    seq.append(self._wait(pg, scheme))
                if seq != ["light", "dark", "light", "dark"]:
                    bad.append((width, path, seq))
                ctx.close()
        self.assertEqual(bad, [])

    def test_dark_device_loads_dark_before_paint(self):
        bad = []
        for path in PAGES:
            ctx, pg = self._page(390, "dark")
            pg.add_init_script("document.addEventListener('readystatechange', () => {});")
            pg.goto(self.base + path, wait_until="commit")
            # as soon as <body> exists, the theme must already be right: no light first paint
            pg.wait_for_function("() => !!document.body", timeout=8000)
            first = pg.evaluate(STATE)
            if first != "dark":
                bad.append((path, first))
            ctx.close()
        self.assertEqual(bad, [])

    def test_saved_light_or_dark_overrides_auto_and_survives_reload(self):
        bad = []
        for path in ("/", "/wind", "/ramps", "/preview/before-you-launch/baa-beaufort", "/ramps/map"):
            for saved, scheme in (("light", "dark"), ("dark", "light")):
                ctx, pg = self._page(390, scheme)
                pg.goto(self.base + path, wait_until="domcontentloaded")
                pg.evaluate("(v) => localStorage.setItem('coastalBrief.theme', v)", saved)
                pg.reload(wait_until="domcontentloaded")
                a = pg.evaluate(STATE)
                pg.emulate_media(color_scheme=("light" if scheme == "dark" else "dark"))
                pg.wait_for_timeout(2600)
                b = pg.evaluate(STATE)
                if (a, b) != (saved, saved):
                    bad.append((path, saved, a, b))
                ctx.close()
        self.assertEqual(bad, [])


# ---- Ed t667u Decision E: public pages keep production behaviour and bytes until Ed authorizes the fix ----
PROD_T667U = "426e3e2"


def _git_show(rel: str) -> str:
    return subprocess.run(["git", "show", "%s:%s" % (PROD_T667U, rel)], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout


class PublicThemeUnchangedT667u(unittest.TestCase):
    def test_public_boot_is_byte_identical_to_production(self):
        ns: dict = {}
        exec(compile(_git_show("theme_toggle.py"), "theme_toggle@426e3e2", "exec"), ns)
        self.assertEqual(theme_toggle.BOOT, ns["BOOT"])
        self.assertNotEqual(theme_toggle.BOOT_LIVE, theme_toggle.BOOT)
        self.assertIn("/*cb-theme-live*/", theme_toggle.BOOT_LIVE)
        for js in (theme_toggle.BOOT_LIVE, byl_page.THEME_JS_LIVE):
            self.assertNotIn("setInterval", js)

    def test_public_byl_script_is_byte_identical_to_production(self):
        import ast
        line = [x for x in _git_show("byl_page.py").splitlines() if x.startswith("THEME_JS = ")][0]
        self.assertEqual(byl_page.THEME_JS, ast.literal_eval(line.split("=", 1)[1].strip()))

    def test_public_map_html_and_js_are_byte_identical_to_production(self):
        import importlib.util
        import tempfile
        import ramp_map
        self.assertEqual((ROOT / "preview/ramp-finder/map/map.js").read_text(), _git_show("preview/ramp-finder/map/map.js"))
        self.assertEqual(ramp_map.map_js(False).decode(), _git_show("preview/ramp-finder/map/map.js"))
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "ramp_map_prod.py"
            f.write_text(_git_show("ramp_map.py"))
            spec = importlib.util.spec_from_file_location("ramp_map_prod", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        self.assertEqual(ramp_map.render_html(public=True), mod.render_html(public=True))
        tok = theme_toggle.LIVE.set(True)
        try:
            self.assertIn(ramp_map.THEME_BOOT_LIVE, ramp_map.render_html(public=True))
            self.assertIn(b"function resync()", ramp_map.map_js(ramp_map._live(True)))
        finally:
            theme_toggle.LIVE.reset(tok)
        self.assertIn(ramp_map.THEME_BOOT_LIVE, ramp_map.render_html(public=False))   # private map is cookie-gated

    def test_paint_uses_production_boot_unless_live(self):
        page = b"<html><head><title>x</title></head><body><header>h</header></body></html>"
        self.assertIn(theme_toggle.BOOT.encode(), theme_toggle.paint(page))
        tok = theme_toggle.LIVE.set(True)
        try:
            out = theme_toggle.paint(page)
        finally:
            theme_toggle.LIVE.reset(tok)
        self.assertIn(theme_toggle.BOOT_LIVE.encode(), out)
        self.assertNotIn(theme_toggle.BOOT.encode(), out)


class PublicThemeServedT667u(unittest.TestCase):
    """In-process server: no cookie means the production boot on every page; the cookie means the live boot."""

    @classmethod
    def setUpClass(cls):
        import server
        cls.server = server
        cls._env = {k: os.environ.get(k) for k in ENV}
        os.environ.update(ENV)
        cls._ads = (ROOT / "data" / "ads.json").read_bytes()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.port = cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close()
        for k, v in cls._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        ads = ROOT / "data" / "ads.json"
        if ads.exists() and ads.read_bytes() != cls._ads:
            ads.write_bytes(cls._ads)

    def _get(self, path, cookie):
        from http.client import HTTPConnection
        h = {}
        if cookie:
            h["Cookie"] = "%s=%s" % (self.server.PREVIEW_COOKIE, self.server._preview_cookie_value(ENV["PREVIEW_KEY"]))
        c = HTTPConnection("127.0.0.1", self.port, timeout=60)
        c.request("GET", path, headers=h)
        r = c.getresponse(); body = r.read(); c.close()
        return r.status, body

    def test_cookie_then_public_request_never_leaks_the_live_boot(self):
        for path in ("/", "/wind", "/radar", "/dashboard", "/ramps", "/ramps/map", "/lake?region=falls-lake",
                     "/before-you-launch/baa-beaufort", "/catch-wall"):
            st_c, live = self._get(path, True)
            st_p, pub = self._get(path, False)
            self.assertEqual((st_c, st_p), (200, 200), path)
            self.assertNotIn(b"/*cb-theme-live*/", pub, path)
            self.assertNotIn(b"function resync()", pub, path)
            if b"data-cb-theme" in pub:
                self.assertIn(theme_toggle.BOOT.encode(), pub, path)
                self.assertIn(b"/*cb-theme-live*/", live, path)
        st, js = self._get("/ramps/map.js", False)
        self.assertEqual(js.decode(), _git_show("preview/ramp-finder/map/map.js"))
        st, live_js = self._get("/ramps/map.js", True)
        self.assertIn(b"function resync()", live_js)
        st, byl = self._get("/preview/before-you-launch/baa-beaufort", True)
        self.assertIn(byl_page.THEME_JS_LIVE.encode(), byl)


if __name__ == "__main__":
    unittest.main()
