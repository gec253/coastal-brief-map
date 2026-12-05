/* Freshwater homepage fill: replace #conditions only, once official readings arrive.
   Never invent values. Ignore a response if the visitor has already changed region.
   NAV_V2 water switch (.cbw) sits above #conditions and must not be replaced.
   Retry reuses the single-flight refresh and never overwrites verified readings
   with unavailable or older unverified numbers (merge happens on the server).
   The visitor-facing wait does not cancel an in-flight USGS request: keep
   polling /api/fresh-home until the background single-flight lands or the
   window expires. */
(function (root) {
  "use strict";

  var retrying = false;
  var POLL_MS = 2000;
  var POLL_MAX_MS = 60000;
  // Ed t750u item 1: past the normal window, a fetch that is still in flight is "still waiting",
  // not "unavailable". Poll more slowly for a bounded extra window, then offer Retry with the
  // same neutral wording. "Readings unavailable" is kept for a source that actually failed.
  var SLOW_POLL_MS = 5000;
  var WAIT_MAX_MS = 150000;
  var WAITING_TEXT = "Still waiting on official readings\u2026";
  var DELAYED_TEXT = "Still waiting on official readings. Try again in a moment.";

  function liveConditions() {
    return document.getElementById("conditions");
  }

  function liveRegion(el) {
    if (!el) return "";
    return el.getAttribute("data-fresh-region") || "";
  }

  function shouldApply(requested, el, data) {
    if (!el || !requested) return false;
    if (liveRegion(el) && liveRegion(el) !== requested) return false;
    if (data && data.region && data.region.id && data.region.id !== requested) return false;
    // Item 2 (Ed t750u): readings that already loaded are never replaced by a loading shell, so a
    // late or partial response cannot turn loaded tiles back into "Loading" or "unavailable".
    if (data && data.html && String(data.html).indexOf('data-fresh-pending="1"') >= 0 &&
        el.getAttribute("data-fresh-pending") !== "1") return false;
    return !!(data && data.html);
  }

  function applyHtml(el, html) {
    var wrap = document.createElement("div");
    wrap.innerHTML = html;
    var next = wrap.querySelector("#conditions");
    if (!next || !el || !el.parentNode) return false;
    el.replaceWith(next);
    return true;
  }

  function setStatus(el, text) {
    if (!el) return;
    var status = el.querySelector(".cg-retry-status, .cg-load, [role='status']");
    if (status) status.textContent = text;
  }

  function markUnavailable(el, requested, text) {
    if (!el || liveRegion(el) !== requested) return;
    text = text || "Readings unavailable";
    setStatus(el, text);
    el.removeAttribute("data-fresh-pending");
    el.removeAttribute("aria-busy");
    if (!el.querySelector(".cg-retry")) {
      var box = document.createElement("div");
      box.className = "cg-retry-box";
      box.innerHTML = '<button type="button" class="cg-retry" id="fresh-retry">Retry readings</button>' +
        '<p class="cg-retry-status" role="status" aria-live="polite"></p>';
      var foot = el.querySelector(".cg-foot");
      if (foot) el.insertBefore(box, foot);
      else el.appendChild(box);
      el.setAttribute("data-fresh-retry", "1");
    }
    setStatus(el, text);
  }

  // Past the window while the source is slow or in flight: neutral wording, Retry offered, and
  // never the word "unavailable" (nothing has failed that we know of).
  function markDelayed(el, requested) {
    markUnavailable(el, requested, DELAYED_TEXT);
  }

  function request(rid, pub, retry, signal, poll) {
    var url = "/api/fresh-home?region=" + encodeURIComponent(rid) + "&public=" + pub;
    if (retry) url += "&retry=1";
    if (poll) url += "&poll=1";
    return fetch(url, { signal: signal, credentials: "same-origin" }).then(function (r) { return r.json(); });
  }

  function startPoll(rid, pub, firstRetry) {
    var ac = new AbortController();
    var started = Date.now();
    var timer = null;
    var stopped = false;
    if (firstRetry) retrying = true;
    function finishRetry() { if (firstRetry) retrying = false; }
    function abort() {
      stopped = true;
      finishRetry();
      if (timer) clearTimeout(timer);
      try { ac.abort(); } catch (e) {}
    }
    window.addEventListener("pagehide", abort, { once: true });
    function tick(isPoll, useRetry) {
      if (stopped) return;
      request(rid, pub, useRetry, ac.signal, isPoll)
        .then(function (data) {
          if (stopped) return;
          var live = liveConditions();
          if (liveRegion(live) && liveRegion(live) !== rid) return;
          if (shouldApply(rid, live, data)) {
            applyHtml(live, data.html);
          }
          var next = liveConditions();
          if (next && data && data.retryAfterS) {
            // Only the loading slot or the retry box may carry this wording; loaded tiles are never relabelled.
            var rs = next.querySelector(".cg-retry-status");
            if (rs) rs.textContent = "Readings still unavailable. Try again in a moment.";
            else if (next.getAttribute("data-fresh-pending") === "1") setStatus(next, "Readings still unavailable. Try again in a moment.");
          }
          var done = data && data.complete;
          var elapsed = Date.now() - started;
          // data.pending: the server still has an official fetch in flight for this region.
          var inFlight = !!(data && data.pending);
          if (!done && elapsed < POLL_MAX_MS) {
            timer = setTimeout(function () { tick(true, false); }, POLL_MS);
          } else if (!done && inFlight && elapsed < WAIT_MAX_MS) {
            // Item 1: still in flight past the normal window. Accurate wording, slower polling.
            if (next && liveRegion(next) === rid && next.getAttribute("data-fresh-pending") === "1") {
              setStatus(next, WAITING_TEXT);
            }
            timer = setTimeout(function () { tick(true, false); }, SLOW_POLL_MS);
          } else if (!done) {
            if (next && liveRegion(next) === rid && next.getAttribute("data-fresh-pending") === "1") {
              // Nothing in flight: the source returned nothing, so "unavailable" is accurate.
              // Still in flight at the cap: neutral wording plus Retry, never "unavailable".
              if (inFlight) markDelayed(next, rid);
              else markUnavailable(next, rid);
            }
            finishRetry();
          } else {
            finishRetry();
          }
        })
        .catch(function (err) {
          if (stopped) return;
          if (err && err.name === "AbortError") return;
          var elapsed = Date.now() - started;
          if (elapsed < POLL_MAX_MS) {
            timer = setTimeout(function () { tick(true, false); }, POLL_MS);
          } else {
            // Our own request failed; we do not know that the official source failed.
            markDelayed(liveConditions(), rid);
            finishRetry();
          }
        });
    }
    tick(false, firstRetry);
  }

  function fill(el) {
    if (!el || el.getAttribute("data-fresh-pending") !== "1") return;
    var rid = liveRegion(el);
    if (!rid) return;
    var pub = el.getAttribute("data-fresh-public") === "1" ? "1" : "0";
    startPoll(rid, pub, false);
  }

  function retry(btn) {
    var el = liveConditions();
    var rid = liveRegion(el);
    if (!el || !rid || retrying) return;
    // Only the loading slot or the 150 s Retry box may start a retrieval. A loaded
    // section (no pending, no retry box) is left untouched, so official readings stay.
    if (el.getAttribute("data-fresh-pending") !== "1" && el.getAttribute("data-fresh-retry") !== "1") return;
    retrying = true;
    if (btn) btn.disabled = true;
    el.setAttribute("aria-busy", "true");
    // Back to the loading state so a second slow fetch gets the same accurate wording (item 1).
    el.setAttribute("data-fresh-pending", "1");
    setStatus(el, "Loading official readings…");
    var pub = el.getAttribute("data-fresh-public") === "1" ? "1" : "0";
    startPoll(rid, pub, true);
  }

  root.FreshHome = { shouldApply: shouldApply, applyHtml: applyHtml, markUnavailable: markUnavailable, markDelayed: markDelayed, fill: fill, retry: retry };

  if (typeof document !== "undefined") {
    document.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest && e.target.closest(".cg-retry");
      if (!btn) return;
      e.preventDefault();
      retry(btn);
    });
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () { fill(liveConditions()); });
    } else {
      fill(liveConditions());
    }
  }
})(typeof window !== "undefined" ? window : this);
