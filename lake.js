/* The Coastal Brief: freshwater pages (on by default; FRESHWATER_ENABLED=0/false/off is the kill switch).
   Renders /api/freshwater for Falls Lake, Jordan Lake and the Neuse River.
   Every number shows its source and time; missing or stale readings are said
   out loud, never filled in. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isNum = (v) => typeof v === "number" && isFinite(v);
  const tfmt = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  const when = (t) => (t ? tfmt.format(new Date(t)) + " ET" : "");
  // NWPS stage forecast: no "crest" unless a rise is forecast (the highest stage is not the
  // first forecast point); issue time shown; older than NWPS_STALE_H hours is stale, never current.
  const NWPS_STALE_H = 18;
  function nwpsLine(f) {
    const ser = (f.series || []).filter(function (p) { return p && typeof p[1] === "number"; });
    const noRise = ser.length > 0 && ser[0][1] >= f.crestStage;
    const iss = f.issued ? new Date(f.issued) : null;
    const issOk = iss && !isNaN(iss.getTime());
    const stale = issOk && (Date.now() - iss.getTime()) / 3600e3 > NWPS_STALE_H;
    const head = (noRise ? " NWS forecast: no rise, highest " : " NWS crest ") + f.crestStage.toFixed(1) + " ft " + esc(when(f.crestTime));
    const cat = f.category && f.category !== "no_flooding" ? " · " + esc(f.category.replace("_", " ")) : " · no flooding forecast";
    const issued = issOk
      ? " · " + (stale ? "<strong>" : "") + "NWS forecast issued " + esc(when(f.issued)) + (stale ? " · stale</strong>" : "")
      : " · NWS did not give an issue time";
    return '<p class="fw-meta' + (stale ? " is-stale" : "") + '">' + tag("forecast") + head + cat + issued + "</p>";
  }
  const signed = (v, d) => (v > 0 ? "+" : v < 0 ? "−" : "±") + Math.abs(v).toFixed(d);
  const cfs = (v) => (v >= 100 ? Math.round(v).toLocaleString("en-US") : v.toFixed(1));
  const hide = (id) => { const el = $(id); if (el) { el.hidden = true; el.style.display = "none"; } };
  const floodOf = (s) => (s && s.nwps && s.nwps.floodStages) || (s && s.floodStages) || {};

  // theme toggle, same storage key as the main site
  function setTheme(t, save) {
    document.documentElement.setAttribute("data-theme", t);
    const b = $("theme-toggle");
    if (b) { b.textContent = t === "dark" ? "Light mode" : "Dark mode"; b.setAttribute("aria-pressed", String(t === "dark")); b.setAttribute("aria-label", t === "dark" ? "Switch to light mode" : "Switch to dark mode"); }
    if (save) try { localStorage.setItem("coastalBrief.theme", t); } catch (e) {}
  }
  setTheme(document.documentElement.getAttribute("data-theme") || "light", false);
  if ($("theme-toggle")) $("theme-toggle").addEventListener("click", () => setTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark", true));

  const tag = (k) => '<span class="tag tag-' + k + '">' + (k === "observed" ? "Observed" : "Forecast") + "</span>";
  const head = (title, kind) => '<header class="inst-h"><h3 class="inst-k">' + esc(title) + "</h3>" + (kind ? tag(kind) : "") + "</header>";
  const foot = (id, name, time, url, extra) =>
    '<div class="inst-foot"><details class="src"><summary><span class="src-id">' + esc(id) + '</span><span class="src-name">' + esc(name) + '</span><span class="src-time">' + esc(time) + "</span></summary>" +
    '<div class="src-body">' + (extra || "") + (url ? '<p class="src-links"><a href="' + esc(url) + '" target="_blank" rel="noopener">Open the official page</a></p>' : "") + "</div></details></div>";
  function fill(id, html) { const el = $(id); if (!el) return; el.classList.remove("is-loading"); el.innerHTML = html; }
  const unavailable = (msg) => '<p class="fw-unavail">' + esc(msg) + "</p>";
  const staleNote = (r) => (r && r.stale ? '<p class="fw-note"><strong>Stale:</strong> last report ' + esc(when(r.time)) + ".</p>" : "");

  function poolSvg(level, guide) {
    // vertical scale with the guide curve (USACE target) and the current level
    const lo = Math.floor(Math.min(level, guide) - 2), hi = Math.ceil(Math.max(level, guide) + 1);
    const step = hi - lo > 8 ? 2 : 1;
    const y = (v) => 8 + (hi - v) / (hi - lo) * 164;
    let ticks = "";
    for (let v = lo + ((lo % step) + step) % step; v <= hi; v += step) ticks += '<line x1="34" x2="40" y1="' + y(v) + '" y2="' + y(v) + '" stroke="currentColor" stroke-opacity=".35"/><text x="30" y="' + (y(v) + 4) + '" text-anchor="end">' + v + "</text>";
    return '<svg class="fw-pool" viewBox="0 0 120 180" role="img" aria-label="Lake level ' + level.toFixed(2) + " feet against a guide curve of " + guide + ' feet">' +
      '<rect x="42" y="8" width="34" height="164" rx="4" fill="none" stroke="currentColor" stroke-opacity=".3"/>' +
      '<rect x="42" y="' + y(level).toFixed(1) + '" width="34" height="' + (172 - y(level)).toFixed(1) + '" rx="4" fill="var(--teal)" fill-opacity=".6"/>' + ticks +
      '<line x1="38" x2="82" y1="' + y(guide) + '" y2="' + y(guide) + '" stroke="var(--copper)" stroke-width="2.5" stroke-dasharray="5 3"/>' +
      '<text class="lbl" x="84" y="' + (y(guide) - 2) + '" style="fill:var(--copper)">Guide</text><text class="lbl" x="84" y="' + (y(guide) + 11) + '" style="fill:var(--copper)">' + guide + '</text>' +
      '<text class="lbl" x="84" y="' + (y(level) + 4) + '">Now</text></svg>';
  }
  function sparkSvg(series) {
    if (!series || series.length < 4) return "";
    const ts = series.map((p) => new Date(p[0]).getTime()), vs = series.map((p) => p[1]);
    const t0 = ts[0], t1 = ts[ts.length - 1];
    let lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs);
    if (hi - lo < 0.2) { const m = (hi + lo) / 2; lo = m - 0.1; hi = m + 0.1; }
    const W = 340, H = 104, x = (t) => 46 + (t - t0) / (t1 - t0) * (W - 52), yy = (v) => 10 + (hi - v) / (hi - lo) * (H - 32);
    const d = series.map((p, i) => (i ? "L" : "M") + x(ts[i]).toFixed(1) + " " + yy(vs[i]).toFixed(1)).join(" ");
    return '<p class="fw-k" style="margin-top:10px">Past 7 days</p><svg class="fw-spark" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Lake elevation over the past seven days, from ' + vs[0].toFixed(2) + " to " + vs[vs.length - 1].toFixed(2) + ' feet">' +
      '<line x1="46" x2="' + (W - 6) + '" y1="' + yy(hi) + '" y2="' + yy(hi) + '" stroke="currentColor" stroke-opacity=".12"/><line x1="46" x2="' + (W - 6) + '" y1="' + yy(lo) + '" y2="' + yy(lo) + '" stroke="currentColor" stroke-opacity=".12"/>' +
      '<text x="40" y="' + (yy(hi) + 4) + '" text-anchor="end">' + hi.toFixed(2) + '</text><text x="40" y="' + (yy(lo) + 4) + '" text-anchor="end">' + lo.toFixed(2) + "</text>" +
      '<path d="' + d + '" fill="none" stroke="var(--teal)" stroke-width="2.2" stroke-linejoin="round"/>' +
      '<text x="46" y="' + (H - 4) + '">' + esc(new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric" }).format(new Date(t0))) + '</text><text x="' + (W - 6) + '" y="' + (H - 4) + '" text-anchor="end">Now</text></svg>';
  }

  function renderLake(L) {
    if (!L) { hide("fw-lake"); return; }
    const site = L.siteName || ("USGS " + L.usgs);
    const e = L.elevation;
    if (!e) { fill("fw-lake", head("Lake level", "observed") + unavailable("USGS lake elevation is not available right now.") + foot("USGS " + L.usgs, site, "", L.url)); return; }
    const vs = L.vsGuideFt;
    const vsTxt = isNum(vs) ? (Math.abs(vs) < 0.05 ? "At the guide curve" : Math.abs(vs).toFixed(2) + " ft " + (vs < 0 ? "below" : "above") + " guide curve") : "";
    const fl = floodOf(L);
    let h = head("Lake level", "observed") +
      '<div class="fw-big">' + e.value.toFixed(2) + "<small>ft</small></div>" +
      '<p class="fw-vs' + (vs < -1 ? " low" : "") + '">' + esc(vsTxt) + "</p>" +
      '<p class="fw-note">Elevation above NGVD 1929, the datum USACE uses for the ' + esc(L.guideCurveFt) + " ft guide curve" + (isNum(L.datumOffsetFt) && L.navd88 ? ". Same reading on NAVD 1988: " + L.navd88.value.toFixed(2) + " ft (" + L.datumOffsetFt.toFixed(2) + " ft lower)." : ".") + "</p>" +
      staleNote(e) +
      '<div class="fw-row">' + poolSvg(e.value, L.guideCurveFt) +
      '<dl class="fw-dl"><div><dt>24 h change</dt><dd>' + (isNum(L.change24hFt) ? signed(L.change24hFt, 2) + " ft" : "—") + "</dd></div>" +
      "<div><dt>7 day change</dt><dd>" + (isNum(L.change7dFt) ? signed(L.change7dFt, 2) + " ft" : "—") + "</dd></div>" +
      "<div><dt>Guide curve</dt><dd>" + esc(L.guideCurveFt) + " ft</dd></div>" +
      "<div><dt>NWS flood action</dt><dd>" + (isNum(fl.action) ? fl.action + " ft" : "—") + "</dd></div></dl></div>" +
      sparkSvg(L.series7d) +
      foot("USGS " + L.usgs, site, "Reported " + when(e.time), L.url,
        "<p>USGS parameter 62614 (lake elevation above NGVD 1929), provisional. Guide curve " + esc(L.guideCurveFt) + " ft from USACE Wilmington District (" + esc(L.guideCurveNote || "") + ") checked " + esc(L.guideCurveChecked) + '. <a href="' + esc(L.guideCurveSource) + '" target="_blank" rel="noopener">USACE data</a>.</p>' +
        (L.nwps && L.nwps.status === "ok" ? '<p>NWS flood categories for the lake (NWPS ' + esc(L.nwps.lid) + "): action " + fl.action + ", minor " + fl.minor + ", moderate " + fl.moderate + ", major " + fl.major + " ft. NWPS publishes no forecast for the lake itself.</p>" : ""));
    fill("fw-lake", h);
  }
  function renderTemp(w, opts) {
    if (opts && opts.hide) { hide("fw-temp"); return; }
    const site = (w && w.usgs) ? ("USGS " + w.usgs) : "USGS";
    const name = (w && w.usgs) ? (opts && opts.siteName) || "Dam" : "No sensor";
    if (!w || w.status !== "ok") {
      fill("fw-temp", head("Water temp", "observed") + unavailable(w && w.note ? w.note : "No current USGS water temperature at this location.") + foot(site, name, "", w && w.usgs ? "https://waterdata.usgs.gov/monitoring-location/" + w.usgs + "/" : ""));
      return;
    }
    fill("fw-temp", head("Water temp", "observed") + '<div class="fw-mid">' + w.f.toFixed(0) + "<small>°F</small></div>" +
      '<p class="fw-note">' + w.c.toFixed(1) + " °C · " + esc(w.note) + "</p>" + staleNote(w) +
      foot("USGS " + w.usgs, name, "Reported " + when(w.time), "https://waterdata.usgs.gov/monitoring-location/" + w.usgs + "/", "<p>USGS parameter 00010, provisional.</p>"));
  }
  function bandHtml(s) {
    if (!s.band) return "";
    const st = s.stats || {};
    return '<span class="fw-band ' + esc(s.band.key) + '">' + esc(s.band.label) + "</span>" +
      '<p class="fw-meta">Compared with USGS daily-mean flows for this date (' + esc(st.years || "") + "): 10th pct " + (isNum(st.p10) ? cfs(st.p10) : "—") + ", median " + (isNum(st.p50) ? cfs(st.p50) : "—") + " cfs." + (s.regulated ? " Flow here is set by dam releases." : "") + "</p>";
  }
  function renderRelease(s) {
    if (!s) { hide("fw-release"); return; }
    const title = s.tileTitle || "Release below dam";
    if (!s.flowCfs) { fill("fw-release", head(title, "observed") + unavailable("USGS flow below the dam is not available right now.")); return; }
    const extra = s.note ? "<p>" + esc(s.note) + "</p>" : "<p>USGS discharge (00060) just below the dam, provisional. USACE sets releases; this gauge shows the result.</p>";
    fill("fw-release", head(title, "observed") + '<div class="fw-mid">' + cfs(s.flowCfs.value) + "<small>cfs</small></div>" + bandHtml(s) + staleNote(s.flowCfs) +
      foot("USGS " + s.usgs, s.label, "Reported " + when(s.flowCfs.time), s.url, extra));
  }
  function renderRain(r) {
    if (!r) { hide("fw-rain"); return; }
    const q = r.qpf || {};
    let h = head("Rain", null) + '<div class="fw-two">';
    h += "<div>" + tag("observed") + '<p class="fw-k" style="margin-top:6px">Past 24 h</p><p class="fw-v">' + (isNum(r.last24In) ? r.last24In.toFixed(2) + " in" : "—") + '</p><p class="fw-k">Past 7 days</p><p class="fw-v">' + (isNum(r.last7dIn) ? r.last7dIn.toFixed(2) + " in" : "—") + "</p></div>";
    h += "<div>" + tag("forecast") + '<p class="fw-k" style="margin-top:6px">Next 24 h</p><p class="fw-v">' + (q.status === "ok" ? q.next24In.toFixed(2) + " in" : "—") + '</p><p class="fw-k">Next 72 h</p><p class="fw-v">' + (q.status === "ok" ? q.next72In.toFixed(2) + " in" : "—") + "</p></div></div>";
    if (r.status !== "ok") h += unavailable("USGS rain gauge at the dam is not reporting.");
    h += foot("USGS " + r.usgs + " · NWS RAH", "Dam rain gauge · NWS gridded QPF", r.time ? "Reported " + when(r.time) : "", q.sourceUrl,
      "<p>" + esc(r.note || "") + "</p><p>Forecast amounts are NWS quantitative precipitation forecasts (QPF) for the grid cell at the dam" + (q.updated ? ", updated " + esc(when(q.updated)) : "") + ". " + esc(q.note || "") + "</p>");
    fill("fw-rain", h);
  }
  function gaugeCard(s) {
    const fl = floodOf(s);
    let h = '<div class="inst fw-g"><h3>' + esc(s.label) + "</h3>";
    if (s.stageOnly || (!s.flowCfs && s.stageFt)) {
      if (s.stageFt) h += '<div class="fw-mid">' + s.stageFt.value.toFixed(2) + "<small>ft stage</small></div>";
      else h += unavailable("Stage is not available from USGS right now.");
      if (s.flowNote) h += '<p class="fw-meta">' + esc(s.flowNote) + "</p>";
    } else if (s.flowCfs) {
      h += '<div class="fw-mid">' + cfs(s.flowCfs.value) + "<small>cfs</small></div>";
    } else {
      h += '<p class="fw-unavail">' + esc(s.flowNote || "Flow not available right now.") + "</p>";
    }
    h += bandHtml(s);
    const n = s.nwps && s.nwps.status === "ok" ? s.nwps : null;
    if (!(s.stageOnly || (!s.flowCfs && s.stageFt))) {
      h += '<p class="fw-meta">Stage ' + (s.stageFt ? s.stageFt.value.toFixed(2) + " ft" : "—") + (isNum(fl.minor) ? " · flood stage " + fl.minor + " ft" : "") + (s.stageFt ? " · " + esc(when(s.stageFt.time)) : "") + "</p>";
    } else {
      h += '<p class="fw-meta">' + (isNum(fl.minor) ? "Flood stage " + fl.minor + " ft" : "Stage only") + (s.stageFt ? " · " + esc(when(s.stageFt.time)) : "") + "</p>";
    }
    if (n && n.forecast) h += nwpsLine(n.forecast);
    if ((s.flowCfs && s.flowCfs.stale) || (s.stageFt && s.stageFt.stale)) h += '<p class="fw-meta"><strong>Stale reading.</strong></p>';
    if (!s.stageFt && !s.flowCfs) h += unavailable("Not available from USGS right now.");
    h += '<p class="fw-meta"><a href="' + esc(s.url) + '" target="_blank" rel="noopener">USGS ' + esc(s.usgs) + "</a>" + (n ? ' · <a href="' + esc(n.url) + '" target="_blank" rel="noopener">NWPS ' + esc(n.lid) + "</a>" : "") + "</p></div>";
    return h;
  }
  function renderForecast(f, label) {
    const box = $("fw-fc");
    if (!f || f.status !== "ok") { box.innerHTML = '<div class="fw-unavail">NWS forecast unavailable.</div>'; return; }
    box.innerHTML = f.periods.slice(0, 4).map((p) => "<div><b>" + esc(p.name) + '</b><span class="t">' + (isNum(p.tempF) ? p.tempF + "°" : "") + "</span><span>" + esc(p.short) + "</span><span>" + esc((p.windDir || "") + " " + (p.windMph || "")) + "</span></div>").join("");
    $("fw-fc-meta").innerHTML = "NWS Raleigh point forecast for " + esc(label || "this location") + (f.updated ? ", updated " + esc(when(f.updated)) : "") + '. <a href="' + esc(f.sourceUrl) + '" target="_blank" rel="noopener">Full forecast</a>';
  }
  // Ed t790u: alerts on an open page age on their own. FRESH_MS is the server's 300 s limit (freshwater.ASSEMBLED_TTL).
  const FRESH_MS = 300000, REREAD_MS = 60000, LK_MS = 12 * 3600000, HANG_MS = 45000;
  let shownAlerts = null, shownWhere = "";
  function ended(it, now) { const t = Date.parse((it && it.ends) || ""); return !!t && t <= now; }
  function etTime(s) { try { return tfmt.format(new Date(s)).replace(/^\w+ \d+, /, "") + " ET"; } catch (e) { return ""; } }
  // Ed t791u: last-known products still eligible on an open page: read in the last 12 h, not ended. Re-checked on every
  // render, so an open page drops them on its own clock (no request needed).
  function lkOf(a, now) {
    const lk = a && a.lastKnown;
    if (!lk) return null;
    const t = Date.parse(lk.retrievedAt || "");
    const items = (lk.items || []).filter((it) => it.event && !ended(it, now));
    if (!t || now < t || now - t > LK_MS || !items.length) return null;
    return Object.assign({}, lk, { items });
  }
  // Ed t790u P2: same model as the dashboard. Coverage unverified; unended products from an answer read in the last
  // 12 h listed as LAST KNOWN with the ET read time, never as active and never as Clear.
  function lastKnownHtml(a, now) {
    const lk = lkOf(a, now);
    if (!lk) return '<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">' + (a && a.coverage === "unverified" ? "Current NWS coverage unverified. See weather.gov before heading out." : "Could not check NWS alerts. See weather.gov.") + "</span></div>";
    const items = lk.items;
    const w = lk.retrievedAtET || etTime(lk.retrievedAt);
    return '<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Current NWS coverage unverified. Last known as of ' + esc(w) + "; these may have changed or ended. Check weather.gov before heading out.</span></div>" +
      items.map((it) => '<div class="al-item al-lk"><span class="al-dot"></span><span class="al-ev">LAST KNOWN · ' + esc(it.event) + '</span><span class="al-meta">Retrieved ' + esc(w) + (it.ends ? "; listed until " + esc(when(it.ends)) : "") + "</span></div>").join("");
  }
  function aged(a, now) {
    // An ok answer past the limit (or with ended products) becomes Unavailable with its unended items as last known.
    if (!a || a.status !== "ok") return a;
    const t = Date.parse(a.checkedAt || "");
    if (t && now - t <= FRESH_MS) return Object.assign({}, a, { items: (a.items || []).filter((it) => !ended(it, now)) });
    return { status: "unavailable", items: [], coverage: "unverified", lastKnown: t ? { items: a.items || [], retrievedAt: a.checkedAt } : null };
  }
  function renderAlerts(a, where) {
    const box = $("fw-alert");
    const link = '<a class="al-link" href="https://www.weather.gov/alerts" target="_blank" rel="noopener">NWS alerts</a>';
    const loc = where || "this location";
    shownAlerts = a; shownWhere = where || "";
    a = aged(a, Date.now());
    if (!a || a.status !== "ok") { box.className = "dash-alert is-unknown"; box.innerHTML = lastKnownHtml(a, Date.now()) + link; return; }
    if (!a.items.length) { box.className = "dash-alert is-clear"; box.innerHTML = '<div class="al-item"><span class="al-dot"></span><span class="al-ev">No NWS alerts at this point</span><span class="al-meta">None right now at ' + esc(loc) + ". River gauges and counties elsewhere, including upstream, are not checked here.</span></div>" + link; return; }
    box.className = "dash-alert is-active";
    box.innerHTML = a.items.map((it) => '<div class="al-item"><span class="al-dot"></span><span class="al-ev">' + esc(it.event) + '</span><span class="al-meta">' + (it.ends ? "until " + esc(when(it.ends)) : "") + "</span></div>").join("") + link;
  }
  function renderSources(d) {
    const L = d.lake, rows = [];
    if (L) {
      rows.push(["Lake elevation", "USGS " + L.usgs + " (62614, NGVD29; 62615, NAVD88)", "Every 15 min, about 1 h delay", L.elevation ? when(L.elevation.time) : "unavailable", L.url]);
      rows.push(["Guide curve", "USACE Wilmington District, " + L.guideCurveFt + " ft every day", "Fixed in the water control plan", d.guideCheck && d.guideCheck.status === "ok" ? (d.guideCheck.matches ? "Matches the USACE page today" : "Does not match the USACE page: check") : "USACE page not reachable", L.guideCurveSource]);
    }
    if (d.waterTemp && d.region && d.region.instrumentSet === "freshwater-lake") {
      rows.push(["Water temperature", d.waterTemp.usgs ? ("USGS " + d.waterTemp.usgs + " (00010)") : "No USGS sensor at the dam", d.waterTemp.usgs ? "Every 15 min" : "—", d.waterTemp.time ? when(d.waterTemp.time) : "unavailable", L && L.url]);
    }
    if (d.rain) {
      rows.push(["Rain, observed", "USGS " + d.rain.usgs + " (00045)", "15-min totals", d.rain.time ? when(d.rain.time) : "unavailable", L && L.url]);
      rows.push(["Rain, forecast", "NWS gridded QPF", "About hourly", d.rain.qpf && d.rain.qpf.updated ? when(d.rain.qpf.updated) : "unavailable", d.rain.qpf && d.rain.qpf.sourceUrl]);
    }
    const flowSites = []
      .concat(d.release ? [d.release.usgs] : [])
      .concat((d.river || []).map((s) => s.usgs))
      .concat((d.inflows || []).map((s) => s.usgs));
    if (flowSites.length) {
      rows.push(["Flows and stages", "USGS " + flowSites.join(", "), "Every 15 min", "see each card", "https://waterdata.usgs.gov/"]);
      rows.push(["Flow percentiles", "USGS daily statistics", "Daily means for each calendar day", "", "https://waterservices.usgs.gov/docs/statistics/"]);
    }
    const lids = []
      .concat(d.release && d.release.nwps ? [d.release.nwps.lid] : [])
      .concat((d.river || []).map((s) => s.nwps && s.nwps.lid).filter(Boolean))
      .concat(L && L.nwps ? [L.nwps.lid] : []);
    if (lids.length) rows.push(["River forecasts and flood stages", "NWS NWPS (" + lids.join(", ") + ")", "Issued by SERFC / NWS", "", "https://water.noaa.gov/"]);
    rows.push(["Forecast and alerts", "NWS Raleigh point forecast; alerts for this location", "Hourly", d.forecast && d.forecast.updated ? when(d.forecast.updated) : "", "https://www.weather.gov/rah/"]);
    $("fw-sources").innerHTML = '<table class="fw-src"><thead><tr><th>Reading</th><th>Source</th><th>Updates</th><th>Latest</th></tr></thead><tbody>' +
      rows.map((r) => "<tr><td><strong>" + esc(r[0]) + "</strong></td><td>" + (r[4] ? '<a href="' + esc(r[4]) + '" target="_blank" rel="noopener">' + esc(r[1]) + "</a>" : esc(r[1])) + "</td><td>" + esc(r[2]) + "</td><td>" + esc(r[3]) + "</td></tr>").join("") + "</tbody></table>" +
      '<p class="fine">USGS data are provisional. Duke Energy lake levels are not shown (their terms do not allow republishing). Generated ' + esc(when(d.generatedAt)) + ".</p>";
  }

  const rid = new URLSearchParams(location.search).get("region") || "falls-lake";
  document.querySelectorAll(".fw-regions a").forEach((a) => {
    try {
      const u = new URL(a.getAttribute("href"), location.href);
      if (u.pathname === "/lake" && (u.searchParams.get("region") || "falls-lake") === rid) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    } catch (e) {}
  });
  // Ed t790u / t791u: an open page keeps its alert box honest on its own. Every tick (30 s, and at once when a hidden
  // tab becomes visible again) it first ages the answer locally (300 s limit, ended products, 12 h last-known limit),
  // whatever the network is doing; then it re-reads /api/freshwater (the server's cache; no NWS request) when the
  // answer is near the limit, a listed product has ended, or the box is Unavailable (so it recovers with no reload).
  // One request at a time; a request that hangs past HANG_MS is abandoned. A response from an abandoned request, or
  // an ok answer read before one already accepted, is ignored: an older state is never restored.
  let alSeq = 0, alBusy = false, alBusyAt = 0, alNewest = 0, alAbort = null;
  function okAt(a) { return a && a.status === "ok" ? (Date.parse(a.checkedAt || "") || 0) : 0; }
  function lkAt(a) { return (a && a.lastKnown && Date.parse(a.lastKnown.retrievedAt || "")) || 0; }
  function acceptAlerts(n) {
    const cur = shownAlerts;
    if (n.status === "ok") {
      const t = okAt(n);
      if (!t || t < alNewest) return;
      alNewest = t; renderAlerts(n, shownWhere); return;
    }
    // Unavailable: keep the newest last-known products this page has seen (still subject to the 12 h / ended rules).
    const mine = okAt(cur) ? { items: cur.items || [], retrievedAt: cur.checkedAt } : (cur && cur.lastKnown);
    const keep = mine && (Date.parse(mine.retrievedAt || "") || 0) > lkAt(n) ? mine : n.lastKnown;
    renderAlerts(Object.assign({}, n, { lastKnown: keep || null }), shownWhere);
  }
  function alertCheck() {
    if (!shownAlerts) return;
    const now = Date.now();
    renderAlerts(shownAlerts, shownWhere);
    const a = shownAlerts;
    if (a.status === "ok") {
      const t = okAt(a);
      const gone = (a.items || []).some((it) => ended(it, now));
      if (!gone && t && now - t <= FRESH_MS - REREAD_MS) return;
    }
    if (alBusy && now - alBusyAt < HANG_MS) return;
    if (alAbort) { try { alAbort.abort(); } catch (e) {} }
    const my = ++alSeq;
    alBusy = true; alBusyAt = now;
    alAbort = typeof AbortController === "function" ? new AbortController() : null;
    fetch("/api/freshwater?region=" + encodeURIComponent(rid), alAbort ? { signal: alAbort.signal } : undefined).then((r) => r.json()).then(function (d) {
      if (my === alSeq && d && d.ok && d.alerts) acceptAlerts(d.alerts);
    }).catch(function () {}).then(function () {
      if (my !== alSeq) return;
      alBusy = false; alAbort = null;
      if (shownAlerts) renderAlerts(shownAlerts, shownWhere);
    });
  }
  if (typeof window !== "undefined") window.__cbLakeAlertCheck = alertCheck;
  if (typeof setInterval === "function") setInterval(alertCheck, 30000);
  if (typeof document !== "undefined" && document.addEventListener) document.addEventListener("visibilitychange", function () { if (document.visibilityState !== "hidden") alertCheck(); });
  if (typeof window !== "undefined" && window.addEventListener) window.addEventListener("pageshow", alertCheck);
  fetch("/api/freshwater?region=" + encodeURIComponent(rid)).then((r) => r.json()).then(function (d) {
    if (!d.ok) throw new Error(d.error || "unavailable");
    const isRiver = (d.region && d.region.instrumentSet) === "freshwater-river";
    const where = isRiver ? "this reach" : "the dam";
    $("fw-h").textContent = d.region.name; $("fw-sub").textContent = d.region.area || "";
    if ($("fw-eyebrow")) $("fw-eyebrow").textContent = isRiver ? "Live river instruments" : "Live lake instruments";
    $("fw-badge").textContent = "Updated " + tfmt.format(new Date(d.generatedAt)).replace(/^\w+ \d+, /, "") + " ET";
    if (isRiver && $("fw-footer-note")) $("fw-footer-note").textContent = "Not boating or safety advice. Water levels change; always check official sources before going out.";
    alNewest = okAt(d.alerts); renderAlerts(d.alerts, where);
    if (isRiver) {
      hide("fw-grid");
    } else {
      renderLake(d.lake);
      renderTemp(d.waterTemp, { siteName: d.lake && d.lake.siteName });
      renderRelease(d.release);
      renderRain(d.rain);
    }
    if (d.river && d.river.length) {
      if ($("fw-river-h")) $("fw-river-h").textContent = isRiver ? "River gauges" : "Neuse River below the lake";
      $("fw-river").innerHTML = d.river.map(gaugeCard).join("");
      $("fw-river").classList.toggle("three", d.river.length >= 3);
    } else {
      hide("fw-river-sec");
    }
    if (d.inflows && d.inflows.length) {
      if ($("fw-inflows-h")) $("fw-inflows-h").textContent = "Main inflows";
      $("fw-inflows").innerHTML = d.inflows.map(gaugeCard).join("");
    } else {
      hide("fw-inflows-sec");
    }
    const fcLabel = (d.region && d.region.anchor && d.region.anchor.label) || (isRiver ? "this reach" : "the dam");
    if ($("fw-fc-h")) $("fw-fc-h").textContent = isRiver ? "NWS forecast" : "NWS forecast at the dam";
    renderForecast(d.forecast, fcLabel);
    $("fw-links").innerHTML = (d.links || []).map((l) => '<li><a href="' + esc(l.url) + '" target="_blank" rel="noopener">' + esc(l.label) + "</a></li>").join("");
    renderSources(d);
  }).catch(function (e) {
    $("fw-badge").textContent = "Readings unavailable"; $("fw-badge").classList.add("amber");
    ["fw-lake", "fw-temp", "fw-release", "fw-rain"].forEach((id) => { if ($(id)) fill(id, head($(id).dataset.title, null) + unavailable("Could not load readings: " + e.message)); });
  });
})();
