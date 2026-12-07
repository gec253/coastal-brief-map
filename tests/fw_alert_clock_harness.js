// Ed t790u: already-open freshwater pages on a virtual clock (no network). Fixture data only.
// usage: node fw_alert_clock_harness.js lake <lake.js> <scenario.json>
//        node fw_alert_clock_harness.js haz <scenario.json>
// scenario: {"start": epoch_ms, "rid": "...", "first": <payload or page html>, "steps": [{"advance_s": n, "fetch": "ok"|"fail", "body": <payload or html>}]}
// Each step: advance the clock, set what the next fetch answers, run every interval callback once, let promises settle,
// then record the alert box (class, html, attrs) and the number of fetches made so far.
// Ed t791u step options: "fetch": "hang" (never settles) | "defer" (settles only when a later step has "resolve": <its
// fetch index> with "resolve_body"/"resolve_fail"); "tick": false (no interval runs: a backgrounded, throttled tab);
// "visible": true (the tab returns: visibilitychange listeners run).
const fs = require("fs");
const vm = require("vm");
const mode = process.argv[2];
const src = mode === "lake" ? fs.readFileSync(process.argv[3], "utf8") : null;
const sc = JSON.parse(fs.readFileSync(process.argv[mode === "lake" ? 4 : 3], "utf8"));
let VT = sc.start;
const RealDate = Date;
class FakeDate extends RealDate { constructor(...a) { if (a.length) super(...a); else super(VT); } static now() { return VT; } }
FakeDate.parse = RealDate.parse; FakeDate.UTC = RealDate.UTC;
const intervals = [];
let next = { fetch: "ok", body: sc.first }, fetches = [], deferred = {};
const listeners = { visibilitychange: [], pageshow: [] };
const resp = (b) => ({ json: () => Promise.resolve(b), text: () => Promise.resolve(b) });
function fetchStub(url) {
  fetches.push(url);
  const n = next, idx = fetches.length - 1;
  if (n.fetch === "fail") return Promise.reject(new Error("offline"));
  if (n.fetch === "hang") return new Promise(() => {});
  if (n.fetch === "defer") return new Promise((res, rej) => { deferred[idx] = { res, rej }; });
  return Promise.resolve(resp(n.body));
}
function attrsOf(tag) { const o = {}; tag.replace(/([\w-]+)="([^"]*)"/g, (_m, k, v) => { o[k] = v.replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&"); }); return o; }
function makeEl(id) {
  const cls = new Set();
  return { id, textContent: "", innerHTML: "", hidden: false, style: {}, dataset: { title: id }, attrs: {}, toString() { return ""; },
    classList: { add: (c) => cls.add(c), remove: (c) => cls.delete(c), toggle: (c, on) => (on ? cls.add(c) : cls.delete(c)), _s: cls },
    className: "", setAttribute(k, v) { this.attrs[k] = String(v); if (k === "id") this.id = v; }, removeAttribute(k) { delete this.attrs[k]; },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }, hasAttribute(k) { return k in this.attrs; },
    addEventListener() {}, querySelectorAll() { return []; }, remove() {},
    replaceWith(n) { doc.els.hazards = n; } };
}
function fromHtml(html) {
  const m = /<div class="([^"]*)" id="hazards"([^>]*)>([\s\S]*?)<\/div>\s*(<script|$)/.exec(html);
  if (!m) return null;
  const e = makeEl("hazards"); e.className = m[1]; e.attrs = attrsOf(m[2]); e.innerHTML = m[3];
  return e;
}
const doc = { els: {} };
const document = {
  getElementById: (id) => { if (mode === "lake" && !doc.els[id]) doc.els[id] = makeEl(id); return doc.els[id] || null; },
  querySelectorAll: () => [], documentElement: makeEl("__html"), visibilityState: "visible",
  addEventListener: (k, fn) => { (listeners[k] = listeners[k] || []).push(fn); },
  createElement: () => makeEl(""),
};
document.importNode = (n) => n;
const ctx = { document, console, URL, URLSearchParams, Intl, Date: FakeDate, Math, JSON, String, Number, Promise, Error, Object, Array,
  location: { search: "?region=" + sc.rid, pathname: mode === "lake" ? "/lake" : "/", href: "https://example.test/?region=" + sc.rid },
  localStorage: { getItem: () => null, setItem() {} }, fetch: fetchStub,
  setInterval: (fn) => { intervals.push(fn); return intervals.length; }, setTimeout: () => 0,
  addEventListener: (k, fn) => { (listeners[k] = listeners[k] || []).push(fn); },
  DOMParser: function () { this.parseFromString = (t) => ({ getElementById: (id) => (id === "hazards" ? fromHtml(t) : null) }); } };
ctx.window = ctx;
vm.createContext(ctx);
if (mode === "lake") {
  vm.runInContext(src, ctx);
} else {
  const h = fromHtml(sc.first); if (h) doc.els.hazards = h;
  const js = /<script>([\s\S]*?)<\/script>/.exec(sc.first)[1];
  vm.runInContext(js, ctx);
}
const box = () => doc.els[mode === "lake" ? "fw-alert" : "hazards"] || {};
const snap = (label) => { const b = box(); return { label, t: VT, cls: b.className, html: b.innerHTML, attrs: b.attrs, fetches: fetches.length }; };
const settle = () => new Promise((r) => setImmediate(() => setImmediate(() => setImmediate(r))));
(async () => {
  const out = [];
  await settle(); await settle();
  out.push(snap("first"));
  for (const st of sc.steps) {
    VT += (st.advance_s || 0) * 1000;
    next = { fetch: st.fetch || "ok", body: st.body !== undefined ? st.body : next.body };
    if (st.resolve !== undefined) { const d = deferred[st.resolve]; if (st.resolve_fail) d.rej(new Error("offline")); else d.res(resp(st.resolve_body)); await settle(); }
    if (st.tick !== false) for (const fn of intervals) fn();
    if (st.visible) for (const fn of listeners.visibilitychange) fn();
    await settle(); await settle(); await settle();
    out.push(snap(st.label || ""));
  }
  process.stdout.write(JSON.stringify({ intervals: intervals.length, snaps: out }));
})();
