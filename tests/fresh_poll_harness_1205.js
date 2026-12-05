// Offline virtual-time harness for fresh-home.js and the inline FRESH_JS (t750u items 1 and 2).
// usage: node harness.js <js-file> <inline|module> <scenario>
const fs = require("fs"), vm = require("vm");
const [, , file, mode, scenario] = process.argv;
let now = 0, seq = 0, q = [];
global.Date = { now: () => now };
global.setTimeout = (fn, ms) => { const id = ++seq; q.push({ id, at: now + ms, fn }); return id; };
global.clearTimeout = (id) => { q = q.filter((t) => t.id !== id); };
const status = { textContent: "Loading official readings…" };
const el = {
  attrs: { "data-fresh-pending": "1", "data-fresh-region": "falls-lake", "data-fresh-public": "1", "aria-busy": "true" },
  retryBtn: null,
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; },
  setAttribute(n, v) { this.attrs[n] = String(v); },
  removeAttribute(n) { delete this.attrs[n]; },
  querySelector(sel) {
    if (sel === ".cg-retry") return this.retryBtn;
    if (sel === ".cg-foot") return null;
    if (sel.indexOf(".cg-load") >= 0) return status;
    return null;
  },
  appendChild(b) { this.retryBtn = b; },
  insertBefore(b) { this.retryBtn = b; },
  parentNode: {},
};
status.parentNode = { insertBefore(b) { el.retryBtn = b; } };
const calls = [];
const R = { falls: "falls-lake" };
const inflight = { ok: true, pending: true, complete: false, region: { id: "falls-lake" } };
function respond() {
  switch (scenario) {
    case "inflight": case "retry": return inflight;
    case "failed": return { ok: true, pending: false, complete: false, retryAfterS: 45, region: { id: "falls-lake" } };
    case "neterr": return "reject";
    case "late": return now >= 100000 ? { ok: true, pending: false, complete: true, region: { id: "falls-lake" } } : inflight;
  }
}
global.fetch = (url) => { calls.push([now, url]); const r = respond();
  return r === "reject" ? Promise.reject(new Error("net")) : Promise.resolve({ json: () => Promise.resolve(r) }); };
global.window = global;
global.addEventListener = () => {};
global.location = { pathname: "/" };
global.AbortController = AbortController;
global.document = { readyState: "complete", getElementById: () => el, createElement: () => ({}), addEventListener() {} };
const flush = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };
async function run(until) {
  for (;;) {
    await flush();
    q.sort((a, b) => a.at - b.at);
    const t = q[0];
    if (!t || t.at > until) break;
    q.shift(); now = t.at; t.fn();
  }
  await flush(); now = until;
}
const snap = (label) => ({ label, text: status.textContent, retry: !!el.retryBtn, pending: el.getAttribute("data-fresh-pending"), calls: calls.length });
(async () => {
  vm.runInThisContext(fs.readFileSync(file, "utf8").replace(/^<script>|<\/script>\s*$/g, ""));
  const out = [];
  await run(30000); out.push(snap("t30"));
  await run(61000); out.push(snap("t61"));
  await run(140000); out.push(snap("t140"));
  await run(160000); out.push(snap("t160"));
  await run(240000); out.push(snap("t240"));
  if (scenario === "retry") {
    const btn = { disabled: false };
    if (mode === "module") FreshHome.retry(btn);
    else { /* inline: simulate the click handler through the registered listener */ }
    out.push(snap("afterRetry"));
    await run(240000 + 61000); out.push(snap("retry+61"));
    await run(240000 + 160000); out.push(snap("retry+160"));
  }
  if (scenario === "guard") {}
  console.log(JSON.stringify(out));
})();
