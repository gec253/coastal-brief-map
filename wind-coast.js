(function (root) {
  "use strict";
  const D = Math.PI / 180, MAXLAT = 85.0511287798;

  function project(lon, lat, z) {
    const s = 256 * Math.pow(2, z), la = Math.max(Math.min(MAXLAT, lat), -MAXLAT), sn = Math.sin(la * D);
    return [s * (0.5 + lon / 360), s * (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI))];
  }
  function unproject(x, y, z) {
    const s = 256 * Math.pow(2, z);
    return [x / s * 360 - 180, Math.atan(Math.sinh(Math.PI * (1 - 2 * y / s))) / D];
  }

  function decode(doc) {
    const q = doc.q;
    return doc.polys.map(function (p) {
      return {
        b: p.b.map((v) => v / q),
        r: p.r.map(function (a) {
          const out = new Float64Array(a.length);
          let x = 0, y = 0;
          for (let i = 0; i < a.length; i += 2) { x += a[i]; y += a[i + 1]; out[i] = x / q; out[i + 1] = y / q; }
          return out;
        }),
      };
    });
  }

  function pointInLand(polys, lon, lat) {
    for (const p of polys) {
      if (lon < p.b[0] || lon > p.b[2] || lat < p.b[1] || lat > p.b[3]) continue;
      let inside = false;
      for (const r of p.r) {
        for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
          const xi = r[i], yi = r[i + 1], xj = r[j], yj = r[j + 1];
          if ((yi > lat) !== (yj > lat) && lon < (xj - xi) * (lat - yi) / (yj - yi) + xi) inside = !inside;
        }
      }
      if (inside) return true;
    }
    return false;
  }
  const CoastMath = { project, unproject, decode, pointInLand, HI_ZOOM: 8, ENC_ZOOM: 11 };
  if (typeof module === "object" && module.exports) { module.exports = CoastMath; return; }
  root.CBCoastMath = CoastMath;
  if (typeof document === "undefined" || !root.L) return;

  function layer(opts) {
    const cache = {};
    function data(lod) {
      if (!cache[lod]) cache[lod] = fetch(opts.base + lod + ".json").then((r) => r.json()).then(function (doc) {
        return { polys: decode(doc), cover: doc.cover ? decode({ q: doc.q, polys: doc.cover }) : null };
      });
      return cache[lod];
    }
    function loadFor(c) {
      const census = data(c.z >= CoastMath.HI_ZOOM ? "hi" : "lo");
      if (!(opts.encLod && c.z >= (opts.encZoom || CoastMath.ENC_ZOOM))) {
        return census.then(function (d) { return { polys: d.polys }; });
      }
      return census.then(function (d) {
        return data(opts.encLod).then(function (e) { return { polys: d.polys, enc: e }; },
          function () { return { polys: d.polys }; });
      });
    }
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const stats = { tiles: 0, maxMs: 0, totalMs: 0 };
    function trace(x, polys, ox, oy, c, nw, se) {
      let any = false;
      for (const p of polys) {
        if (p.b[2] < nw[0] || p.b[0] > se[0] || p.b[3] < se[1] || p.b[1] > nw[1]) continue;
        any = true;
        for (const r of p.r) {
          for (let i = 0; i < r.length; i += 2) {
            const pt = project(r[i], r[i + 1], c.z), px = pt[0] - ox, py = pt[1] - oy;
            if (i) x.lineTo(px, py); else x.moveTo(px, py);
          }
          x.closePath();
        }
      }
      return any;
    }
    function paint(x, polys, ox, oy, c, nw, se) {
      x.beginPath();
      if (trace(x, polys, ox, oy, c, nw, se)) {
        x.fillStyle = opts.land; x.fill("evenodd");
        x.lineJoin = "round"; x.strokeStyle = opts.line; x.lineWidth = opts.lineWidth * (c.z >= CoastMath.HI_ZOOM ? 1.15 : 1); x.stroke();
      }
    }
    function draw(t, c, polys, enc) {
      const t0 = performance.now();
      const x = t.getContext("2d"), ox = c.x * 256, oy = c.y * 256;
      x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, t.width, t.height);
      x.setTransform(dpr, 0, 0, dpr, 0, 0);
      const nw = unproject(ox - 2, oy - 2, c.z), se = unproject(ox + 258, oy + 258, c.z);
      paint(x, polys, ox, oy, c, nw, se);
      if (enc && enc.cover) {
        x.beginPath();
        if (trace(x, enc.cover, ox, oy, c, nw, se)) {
          x.globalCompositeOperation = "destination-out";
          x.fill("evenodd");
          x.globalCompositeOperation = "source-over";
        }
      }
      if (enc && enc.polys) paint(x, enc.polys, ox, oy, c, nw, se);
      const ms = performance.now() - t0;
      stats.tiles++; stats.totalMs += ms; if (ms > stats.maxMs) stats.maxMs = ms;
    }

    const queue = [];
    let pumping = false;
    function pump() {
      const t0 = performance.now();
      let job = queue.shift();
      if (job) { draw(job.t, job.c, job.polys, job.enc); if (job.done) job.done(null, job.t); }

      while (job && job.restyle && queue.length && queue[0].restyle && performance.now() - t0 < 6) {
        job = queue.shift(); draw(job.t, job.c, job.polys, job.enc);
      }
      if (queue.length) schedule(); else pumping = false;
    }
    function schedule() {
      pumping = true;

      if (document.hidden || !root.requestAnimationFrame) setTimeout(pump, 16); else requestAnimationFrame(pump);
    }
    const Coast = L.GridLayer.extend({
      createTile: function (c, done) {
        const t = document.createElement("canvas");
        t.width = t.height = Math.round(256 * dpr);
        loadFor(c).then(function (d) {
          queue.push({ t: t, c: c, polys: d.polys, enc: d.enc, done: done });
          if (!pumping) schedule();
        }, function (e) { done(e, t); });
        return t;
      },
    });
    const l = new Coast(Object.assign({ updateWhenIdle: true, keepBuffer: 1, maxNativeZoom: 12 }, opts.leaflet));
    l.stats = stats; l.data = data;

    l.restyle = function (o) {
      for (const k in o) opts[k] = o[k];
      for (let i = queue.length - 1; i >= 0; i--) if (queue[i].restyle) queue.splice(i, 1);
      const tiles = this._tiles || {};
      for (const key in tiles) {
        const tl = tiles[key];
        if (!tl.loaded || !tl.el) continue;
        const c = tl.coords;
        loadFor(c).then(function (d) {
          queue.push({ t: tl.el, c: c, polys: d.polys, enc: d.enc, restyle: true });
          if (!pumping) schedule();
        });
      }
      return this;
    };
    return l;
  }
  root.CBCoast = { layer: layer };
})(typeof window !== "undefined" ? window : this);
