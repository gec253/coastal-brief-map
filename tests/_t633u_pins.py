"""Ed t633u / t634u (Nov 30, 2026): the exact approved hunks for the named protected files, by group.
Replacement protection for their former byte pins: undoing exactly these hunks must give back the
previously pinned bytes, so any other change still fails. Named files only; no wildcards."""
import subprocess

APPROVED = {'dashboard.js': [('G3-D1',
                   '    return "";\n'
                   '  }\n'
                   '  function qualityChip(r) {   // Ed t633u D1: observation quality, separate from freshness and '
                   'source type\n'
                   '    return r && r.quality && r.quality.status === "questionable" ? \'<span class="chip-stale" '
                   'title="Shown exactly as reported">Questionable reading</span>\' : "";\n'
                   '  }\n'
                   '  function head(title, r, kind) {\n'
                   '    return \'<header class="inst-h"><h3 class="inst-k">\' + esc(title) + "</h3>" + statusChip(r) '
                   '+ qualityChip(r) + kindTag(kind || (r && r.kind)) + "</header>";\n'
                   '  }\n'
                   '  function stateClass(el, r) {\n',
                   '    return "";\n'
                   '  }\n'
                   '  function head(title, r, kind) {\n'
                   '    return \'<header class="inst-h"><h3 class="inst-k">\' + esc(title) + "</h3>" + statusChip(r) '
                   '+ kindTag(kind || (r && r.kind)) + "</header>";\n'
                   '  }\n'
                   '  function stateClass(el, r) {\n'),
                  ('G3-D1',
                   '      ? ("PARTIAL · " + (isNum(w.gustKt) ? "gust " + Math.round(w.gustKt) + " kt" : "coastal '
                   'backup"))\n'
                   '      : (isNum(w.gustKt) ? "gust " + Math.round(w.gustKt) + " kt" : "observed");\n'
                   '    const wQ = wr && wr.quality && wr.quality.status === "questionable" ? "questionable reading '
                   '· " : "";\n'
                   '    const ev = ((d.tides && d.tides.events) || []).filter(function (e) { return e.t > '
                   'Date.now(); })[0];\n'
                   '    const tideR = d.tides && d.tides.status === "ok" ? { status: "ok" } : null;\n'
                   '    box.innerHTML =\n'
                   '      cell("i-wind", wKey, isNum(w.speedKt) ? (w.dirCompass ? w.dirCompass + " " : "") + '
                   'Math.round(w.speedKt) + " kt" : "—",\n'
                   '        wQ + wSub, wr) +\n'
                   '      cell("i-seas", "Seas", isNum(se.heightFt) ? fmt(se.heightFt, 1) + " ft" : "—",\n'
                   '        isNum(se.dominantPeriodS) ? Math.round(se.dominantPeriodS) + " s" + (se.meanDirCompass ? '
                   '" · " + se.meanDirCompass : "") : "observed", R.seas) +\n',
                   '      ? ("PARTIAL · " + (isNum(w.gustKt) ? "gust " + Math.round(w.gustKt) + " kt" : "coastal '
                   'backup"))\n'
                   '      : (isNum(w.gustKt) ? "gust " + Math.round(w.gustKt) + " kt" : "observed");\n'
                   '    const ev = ((d.tides && d.tides.events) || []).filter(function (e) { return e.t > '
                   'Date.now(); })[0];\n'
                   '    const tideR = d.tides && d.tides.status === "ok" ? { status: "ok" } : null;\n'
                   '    box.innerHTML =\n'
                   '      cell("i-wind", wKey, isNum(w.speedKt) ? (w.dirCompass ? w.dirCompass + " " : "") + '
                   'Math.round(w.speedKt) + " kt" : "—",\n'
                   '        wSub, wr) +\n'
                   '      cell("i-seas", "Seas", isNum(se.heightFt) ? fmt(se.heightFt, 1) + " ft" : "—",\n'
                   '        isNum(se.dominantPeriodS) ? Math.round(se.dominantPeriodS) + " s" + (se.meanDirCompass ? '
                   '" · " + se.meanDirCompass : "") : "observed", R.seas) +\n'),
                  ('G4-D3swell',
                   '    return "";\n'
                   '  }\n'
                   "  function periodTxt(p) {   // Ed t633u D3: the source's precision (10.5 s), never an invented "
                   'decimal (11 s)\n'
                   '    return Math.abs(p - Math.round(p)) < 0.05 ? String(Math.round(p)) : p.toFixed(1);\n'
                   '  }\n'
                   '  function qualityChip(r) {   // Ed t633u D1: observation quality, separate from freshness and '
                   'source type\n'
                   '    return r && r.quality && r.quality.status === "questionable" ? \'<span class="chip-stale" '
                   'title="Shown exactly as reported">Questionable reading</span>\' : "";\n',
                   '    return "";\n'
                   '  }\n'
                   '  function qualityChip(r) {   // Ed t633u D1: observation quality, separate from freshness and '
                   'source type\n'
                   '    return r && r.quality && r.quality.status === "questionable" ? \'<span class="chip-stale" '
                   'title="Shown exactly as reported">Questionable reading</span>\' : "";\n'),
                  ('G4-D3swell',
                   '        : \'<div class="swell-top"><div><div class="big-read"><span class="big-num">\' + '
                   'numSpan("swh", sw, 1) + \'</span><span class="big-unit">ft</span></div>\' +\n'
                   '          \'<div class="big-label">Swell height</div></div>\' +\n'
                   '          \'<dl class="readouts stack"><div><dt>Swell period</dt><dd>\' + (isNum(v.periodS) ? '
                   'periodTxt(v.periodS) + " s" : "—") + "</dd></div>" +\n'
                   '          "<div><dt>Swell direction</dt><dd>" + (v.dirCompass ? '
                   'dirArrow(COMPASS_DEG[v.dirCompass]) + "from " + esc(v.dirCompass) : "—") + '
                   '"</dd></div></dl></div>" +\n'
                   '          \'<div class="energy-wrap">\' + bar("Swell", sw, v.periodS, v.dirCompass, "is-swell") '
                   '+ bar("Wind sea", ww, v.windWavePeriodS, v.windWaveDirCompass, "is-wind") + "</div>") +\n',
                   '        : \'<div class="swell-top"><div><div class="big-read"><span class="big-num">\' + '
                   'numSpan("swh", sw, 1) + \'</span><span class="big-unit">ft</span></div>\' +\n'
                   '          \'<div class="big-label">Swell height</div></div>\' +\n'
                   '          \'<dl class="readouts stack"><div><dt>Swell period</dt><dd>\' + (isNum(v.periodS) ? '
                   'fmt(v.periodS, 1) + " s" : "—") + "</dd></div>" +\n'
                   '          "<div><dt>Swell direction</dt><dd>" + (v.dirCompass ? '
                   'dirArrow(COMPASS_DEG[v.dirCompass]) + "from " + esc(v.dirCompass) : "—") + '
                   '"</dd></div></dl></div>" +\n'
                   '          \'<div class="energy-wrap">\' + bar("Swell", sw, v.periodS, v.dirCompass, "is-swell") '
                   '+ bar("Wind sea", ww, v.windWavePeriodS, v.windWaveDirCompass, "is-wind") + "</div>") +\n')],
 'homepage_boot.py': [('G3-D1',
                       '\nimport conditions\nimport wind_quality\n\nET = ZoneInfo("America/New_York")\n',
                       '\nimport conditions\n\nET = ZoneInfo("America/New_York")\n'),
                      ('G3-D1',
                       '        )\n'
                       '\n'
                       '    sel = wind_quality.attach_from_payload(d)   # Ed t633u D1: chosen_wind plus the separate '
                       'quality record\n'
                       '    wr = sel.get("reading") if sel else R.get("wind")\n'
                       '    wq = "questionable reading · " if ((wr or {}).get("quality") or {}).get("status") == '
                       '"questionable" else ""\n'
                       '    w, se, wt = _val(wr), _val(R.get("seas")), _val(R.get("waterTemp"))\n'
                       '    evs = [e for e in ((d.get("tides") or {}).get("events") or []) if e.get("t") and e["t"] '
                       '> _now_ms()]\n',
                       '        )\n'
                       '\n'
                       '    sel = conditions.chosen_wind(d)\n'
                       '    wr = sel.get("reading") if sel else R.get("wind")\n'
                       '    w, se, wt = _val(wr), _val(R.get("seas")), _val(R.get("waterTemp"))\n'
                       '    evs = [e for e in ((d.get("tides") or {}).get("events") or []) if e.get("t") and e["t"] '
                       '> _now_ms()]\n'),
                      ('G3-D1',
                       '        cell("i-wind", "Wind · coastal backup" if (sel or {}).get("role") == "backup" else '
                       '"Wind",\n'
                       '             wind_v,\n'
                       '             wq + (("PARTIAL · " + wind_s) if (sel or {}).get("role") == "backup" else '
                       'wind_s),\n'
                       '             wr)\n'
                       '        + cell("i-seas", "Seas", seas_v, seas_s, R.get("seas"))\n',
                       '        cell("i-wind", "Wind · coastal backup" if (sel or {}).get("role") == "backup" else '
                       '"Wind",\n'
                       '             wind_v,\n'
                       '             ("PARTIAL · " + wind_s) if (sel or {}).get("role") == "backup" else wind_s,\n'
                       '             wr)\n'
                       '        + cell("i-seas", "Seas", seas_v, seas_s, R.get("seas"))\n')],
 'sprint_home.py': [('t644u-photo', '\n# Ed t644u: each freshwater region\'s dedicated photo belongs to that region only. Statewide editorial\n# photography (Fontana, Linville, Cape Fear, Mattamuskeet, ...) stays in every freshwater pool with its credit.\nREGION_PHOTOS = {"falls-lake": "falls-lake-pier", "jordan-lake": "jordan-lake-ebenezer", "neuse-river": "neuse-river-cliffs"}\n\n\ndef _character_photo(m: dict, P: dict) -> dict | None:\n', '\ndef _character_photo(m: dict, P: dict) -> dict | None:\n'),
                    ('t644u-photo', 'def _character_photo(m: dict, P: dict) -> dict | None:\n    """A licensed rotation frame that is not today\'s horizon. Salt pages stay salt-eligible;\n    freshwater pages never show another region\'s dedicated photo."""\n    fresh = m.get("water") == "fresh"\n', 'def _character_photo(m: dict, P: dict) -> dict | None:\n    """A licensed rotation frame that is not today\'s horizon. Salt pages stay salt-eligible."""\n    fresh = m.get("water") == "fresh"\n'),
                    ('t644u-photo', '    fresh = m.get("water") == "fresh"\n    rid = (m.get("region") or {}).get("id") or ""\n    hero_id = ""\n', '    fresh = m.get("water") == "fresh"\n    hero_id = ""\n'),
                    ('t644u-photo', '    hero_id = ""\n    other_regions = set()\n    if not fresh:\n', '    hero_id = ""\n    if not fresh:\n'),
                    ('t644u-photo', '        hero_id = ((P.get("featured") or {}).get("id") or "")\n    else:\n        if rid == "falls-lake":\n            hero_id = "falls-lake-pier"\n        other_regions = {pid for r, pid in REGION_PHOTOS.items() if r != rid}\n    try:\n', '        hero_id = ((P.get("featured") or {}).get("id") or "")\n    elif (m.get("region") or {}).get("id") == "falls-lake":\n        hero_id = "falls-lake-pier"\n    try:\n'),
                    ('t644u-photo', '            pool = [e for e in photos if photo_rotation.salt_eligible(e)]\n        pool = [e for e in pool if e.get("id") != hero_id and e.get("id") not in other_regions]\n        if not pool:\n', '            pool = [e for e in photos if photo_rotation.salt_eligible(e)]\n        pool = [e for e in pool if e.get("id") != hero_id]\n        if not pool:\n'),
                    ('G3-D1',
                     'import alert_status\n'
                     'import conditions\n'
                     'import wind_quality\n'
                     'import homepage_boot\n'
                     'import photo_rotation\n',
                     'import alert_status\nimport conditions\nimport homepage_boot\nimport photo_rotation\n'),
                    ('G3-D1',
                     'def salt_model(payload: dict) -> dict:\n'
                     '    R = payload.get("readings") or {}\n'
                     '    sel = wind_quality.attach_from_payload(payload)   # Ed t633u D1: chosen_wind plus the '
                     'separate quality record\n'
                     '    wr = sel.get("reading") or R.get("wind")\n'
                     '    wname = "Wind"\n',
                     'def salt_model(payload: dict) -> dict:\n'
                     '    R = payload.get("readings") or {}\n'
                     '    sel = conditions.chosen_wind(payload)\n'
                     '    wr = sel.get("reading") or R.get("wind")\n'
                     '    wname = "Wind"\n'),
                    ('G3-D1',
                     '    elif sel.get("role") == "none":\n'
                     '        wt["note"] = (sel.get("note") or (wr or {}).get("note") or wt.get("note") or "")\n'
                     '    q = (wr or {}).get("quality") or {}\n'
                     '    if q.get("status") == "questionable":   # observation quality: separate from freshness and '
                     'source type\n'
                     '        wt["quality"], wt["qualityNote"] = "questionable", q.get("note") or ""\n'
                     '    tide = _tide_tile(payload.get("tides"))\n'
                     '    cf = _coastal_flood(payload.get("alerts"))\n',
                     '    elif sel.get("role") == "none":\n'
                     '        wt["note"] = (sel.get("note") or (wr or {}).get("note") or wt.get("note") or "")\n'
                     '    tide = _tide_tile(payload.get("tides"))\n'
                     '    cf = _coastal_flood(payload.get("alerts"))\n'),
                    ('G3-D1',
                     '    else:\n'
                     '        chip = ""  # loading slot: do not imply an Observed value\n'
                     '    if t.get("quality") == "questionable":\n'
                     '        chip += \'<span class="t-chip c-stale c-wq" title="%s">Questionable reading</span>\' % '
                     '_esc(t.get("qualityNote") or "", True)\n'
                     '    if t.get("badge"):\n'
                     '        chip += (\'<span class="t-chip c-stale" title="Primary offshore source is not usable; '
                     'coastal backup shown">%s</span>\'\n',
                     '    else:\n'
                     '        chip = ""  # loading slot: do not imply an Observed value\n'
                     '    if t.get("badge"):\n'
                     '        chip += (\'<span class="t-chip c-stale" title="Primary offshore source is not usable; '
                     'coastal backup shown">%s</span>\'\n'),
                    ('G4-D3swell',
                     '\n'
                     '_num = homepage_boot._is_num\n'
                     'def period_s(v) -> str:\n'
                     '    """Swell period as the source gives it (Ed t633u D3): 10.5 stays 10.5; a whole-second '
                     'value stays whole.\n'
                     '    Never adds a decimal the source did not supply."""\n'
                     '    f = float(v)\n'
                     '    return "%d" % round(f) if abs(f - round(f)) < 0.05 else ("%.1f" % f)\n'
                     '\n'
                     '\n'
                     '_r0 = homepage_boot._round0\n'
                     '_fmt = homepage_boot._fmt\n',
                     '\n_num = homepage_boot._is_num\n_r0 = homepage_boot._round0\n_fmt = homepage_boot._fmt\n'),
                    ('G4-D3swell',
                     '    bits = []\n'
                     '    if _num(v.get("periodS")):\n'
                     '        bits.append("%s s" % period_s(v["periodS"]))\n'
                     '    if v.get("dirCompass"):\n'
                     '        bits.append("from " + v["dirCompass"])\n',
                     '    bits = []\n'
                     '    if _num(v.get("periodS")):\n'
                     '        bits.append("%s s" % _r0(v["periodS"]))\n'
                     '    if v.get("dirCompass"):\n'
                     '        bits.append("from " + v["dirCompass"])\n')],
 'wind-viewer.js': [('G3-D1',
                     '      if (w.dirDeg != null) num += " from " + (w.dirCompass || M.compass(w.dirDeg)) + " (" + '
                     'Math.round(w.dirDeg) + "°)";\n'
                     '      const line = c.status === "stale" ? ("Stale — last report " + t) : (t + (c.ageMin != '
                     'null ? " · " + ageTxt(c.ageMin) : "") + " · Fresh");\n'
                     '      const q = s.quality && s.quality.status === "questionable" ? "<span '
                     'class=\\"w-sub\\">Questionable reading · shown as reported</span>" : "";\n'
                     '      return head + num + "<span class=\\"w-sub\\">" + line + "</span>" + q + src;\n'
                     '    }\n'
                     '    function staRow(id) { return staPack && (staPack.stations || []).filter(function (s) { '
                     'return s.id === id; })[0]; }\n',
                     '      if (w.dirDeg != null) num += " from " + (w.dirCompass || M.compass(w.dirDeg)) + " (" + '
                     'Math.round(w.dirDeg) + "°)";\n'
                     '      const line = c.status === "stale" ? ("Stale — last report " + t) : (t + (c.ageMin != '
                     'null ? " · " + ageTxt(c.ageMin) : "") + " · Fresh");\n'
                     '      return head + num + "<span class=\\"w-sub\\">" + line + "</span>" + src;\n'
                     '    }\n'
                     '    function staRow(id) { return staPack && (staPack.stations || []).filter(function (s) { '
                     'return s.id === id; })[0]; }\n')]}


# ---- helpers
def restore(rel, text):
    for _grp, after, before in reversed(APPROVED.get(rel, [])):
        assert text.count(after) == 1, (rel, _grp, after[:80])
        text = text.replace(after, before, 1)
    return text


def assert_pinned(tc, root, rel, pin):
    """rel with its approved hunks undone must equal the file at the previous pin commit."""
    cur = (root / rel).read_text()
    base = subprocess.check_output(["git", "show", "%s:%s" % (pin, rel)], cwd=root).decode()
    tc.assertEqual(restore(rel, cur), base, rel)


# Ed t674u (public all-clear wording): exact approved hunks, appended after the earlier groups. Undoing them
# (newest first) gives back the previously pinned bytes, so any other change still fails.
APPROVED.setdefault('homepage_boot.py', []).append(("t674u-allclear",
    '\n# All-clear wording (public). A Clear names what was checked; it never speaks for river or inland county products.\nALLCLEAR_COASTAL_EV = "No NWS marine or coastal alerts"\nALLCLEAR_COASTAL_SCOPE = "River and inland county products are not checked here."\nALLCLEAR_POINT_EV = "No NWS alerts at this point"\nALLCLEAR_POINT_SCOPE = "River gauges and counties elsewhere, including upstream, are not checked here."\n\n\ndef render_alerts_html(a: dict | None) -> tuple[str, str]:\n',
    '\ndef render_alerts_html(a: dict | None) -> tuple[str, str]:\n'))
APPROVED.setdefault('homepage_boot.py', []).append(("t674u-allclear",
    '                \'<div class="al-item"><span class="al-dot"></span>\'\n                \'<span class="al-ev">\' + ALLCLEAR_COASTAL_EV + \'</span>\'\n                \'<span class="al-meta">None right now for \'\n                + _esc(zones)\n',
    '                \'<div class="al-item"><span class="al-dot"></span>\'\n                \'<span class="al-ev">No NWS alerts right now</span>\'\n                \'<span class="al-meta">No watches, warnings, or advisories for \'\n                + _esc(zones)\n'))
APPROVED.setdefault('homepage_boot.py', []).append(("t674u-allclear",
    '                + _esc(zones)\n                + ". " + ALLCLEAR_COASTAL_SCOPE + "</span></div>"\n            )\n',
    '                + _esc(zones)\n                + ".</span></div>"\n            )\n'))
APPROVED.setdefault('dashboard.js', []).append(("t674u-allclear",
    '      box.innerHTML = (a && a.status === "ok"\n        ? \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">No NWS marine or coastal alerts</span><span class="al-meta">None right now for \' + esc((a.zones || []).join(", ")) + ". River and inland county products are not checked here.</span></div>"\n        : \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Could not check NWS alerts. See weather.gov before heading out.</span></div>\') +\n',
    '      box.innerHTML = (a && a.status === "ok"\n        ? \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">No NWS alerts right now</span><span class="al-meta">No watches, warnings, or advisories for \' + esc((a.zones || []).join(", ")) + ".</span></div>"\n        : \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Could not check NWS alerts. See weather.gov before heading out.</span></div>\') +\n'))
APPROVED.setdefault('sprint_home.py', []).append(("t674u-allclear",
    '\ndef _alerts(a, fresh: bool = False) -> dict:\n    a = a or {}\n',
    '\ndef _alerts(a) -> dict:\n    a = a or {}\n'))
APPROVED.setdefault('sprint_home.py', []).append(("t674u-allclear",
    '    if a.get("status") == "ok":\n        ev, scope = ((homepage_boot.ALLCLEAR_POINT_EV, homepage_boot.ALLCLEAR_POINT_SCOPE) if fresh\n                     else (homepage_boot.ALLCLEAR_COASTAL_EV, homepage_boot.ALLCLEAR_COASTAL_SCOPE))\n        return {"state": "clear", "items": [{"event": ev, "meta": scope}]}\n    return {"state": "unknown", "items": [{"event": ALERTS_OFF[0], "meta": ALERTS_OFF[1]}]}\n',
    '    if a.get("status") == "ok":\n        return {"state": "clear", "items": [{"event": "No NWS alerts right now", "meta": ""}]}\n    return {"state": "unknown", "items": [{"event": ALERTS_OFF[0], "meta": ALERTS_OFF[1]}]}\n'))
APPROVED.setdefault('sprint_home.py', []).append(("t674u-allclear",
    '        "water": "fresh", "region": reg, "tiles": tiles, "more": more,\n        "alerts": _alerts(payload.get("alerts"), fresh=True), "alerts_raw": payload.get("alerts"), "forecast": forecast,\n        "updated": et_time(payload.get("generatedAt")), "ok": True,\n',
    '        "water": "fresh", "region": reg, "tiles": tiles, "more": more,\n        "alerts": _alerts(payload.get("alerts")), "alerts_raw": payload.get("alerts"), "forecast": forecast,\n        "updated": et_time(payload.get("generatedAt")), "ok": True,\n'))

# Ed t776u P1 / t782u (Dec 6, 2026): stale NWS alert correction. dashboard.js and homepage_boot.py gain exactly these hunks
# (last-known history in the existing Unavailable box, boot repaint, official weather.gov links). Undoing them gives back
# the previously pinned bytes, so any other change still fails.
APPROVED.setdefault('dashboard.js', []).append(('t782u-alert-safety-1',
    '    const items = (a && a.items) || [];\n    const lk = a && a.status !== "ok" && a.lastKnown && (a.lastKnown.items || []).length ? a.lastKnown : null;\n    if (!items.length && lk) {\n      // Ed t776u P1: current coverage unverified. Last-known products are history (retrieval time shown), never\n      // current: the box keeps the existing Unavailable (is-unknown) style, never the Active or Clear style.\n      box.hidden = false;\n      box.className = "dash-alert is-unknown";\n      box.innerHTML = \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Current NWS coverage unverified. Last known as of \' + esc(lk.retrievedAtET) + "; may have changed or ended. Check weather.gov before heading out.</span></div>" +\n        lk.items.map(function (it) {\n          return \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">LAST KNOWN · \' + esc(it.event) + "</span>" +\n            \'<span class="al-meta">Retrieved \' + esc(lk.retrievedAtET) + (it.ends ? "; listed until " + esc(etTime(it.ends)) : "") + (it.areas ? " · " + esc(it.areas) : "") + "</span></div>";\n        }).join("") + \'<a class="al-link" href="\' + esc(lk.officialUrl || "https://www.weather.gov/alerts") + \'" target="_blank" rel="noopener">Current NWS alerts</a>\';\n      return;\n    }\n    if (!items.length) {\n',
    '    const items = (a && a.items) || [];\n    if (!items.length) {\n'))
APPROVED.setdefault('dashboard.js', []).append(('t782u-alert-safety-2',
    '        : \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Could not check NWS alerts. See weather.gov before heading out.</span></div>\') +\n        \'<a class="al-link" href="https://www.weather.gov/alerts" target="_blank" rel="noopener">NWS details</a>\';\n      return;\n',
    '        : \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Could not check NWS alerts. See weather.gov before heading out.</span></div>\') +\n        \'<a class="al-link" href="https://www.weather.gov/mhx/" target="_blank" rel="noopener">NWS details</a>\';\n      return;\n'))
APPROVED.setdefault('dashboard.js', []).append(('t782u-alert-safety-3',
    '        (it.ends ? esc(etTime(it.ends)) : "") + (it.areas ? " · " + esc(it.areas) : "") + "</span></div>";\n    }).join("") + \'<a class="al-link" href="https://www.weather.gov/alerts" target="_blank" rel="noopener">NWS details</a>\';\n  }\n',
    '        (it.ends ? esc(etTime(it.ends)) : "") + (it.areas ? " · " + esc(it.areas) : "") + "</span></div>";\n    }).join("") + \'<a class="al-link" href="https://www.weather.gov/mhx/" target="_blank" rel="noopener">NWS details</a>\';\n  }\n'))
APPROVED.setdefault('dashboard.js', []).append(('t782u-alert-safety-4',
    '      renderAlerts(d.alerts, d.marine);\n    } else if (d.alerts && d.alerts.lastKnown) {   // Ed t776u P1: paint last-known history from the boot payload\n      renderAlerts(d.alerts, d.marine);\n    }\n',
    '      renderAlerts(d.alerts, d.marine);\n    }\n'))
APPROVED.setdefault('dashboard.js', []).append(('t782u-alert-safety-5',
    '      al.className = "dash-alert is-unknown";\n      al.innerHTML = \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Could not check NWS alerts. See weather.gov before heading out.</span></div><a class="al-link" href="https://www.weather.gov/alerts" target="_blank" rel="noopener">NWS details</a>\';\n    }\n',
    '      al.className = "dash-alert is-unknown";\n      al.innerHTML = \'<div class="al-item"><span class="al-dot"></span><span class="al-ev">Alerts unavailable</span><span class="al-meta">Could not check NWS alerts. See weather.gov before heading out.</span></div><a class="al-link" href="https://www.weather.gov/mhx/" target="_blank" rel="noopener">NWS details</a>\';\n    }\n'))
APPROVED.setdefault('homepage_boot.py', []).append(('t782u-alert-safety-1',
    '_WD = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")\nNWS_DETAILS = "https://www.weather.gov/alerts"   # Ed t782u/t786u: NWS Active Alerts, every region (MHX, ILM, RAH, AKQ waters)\n\n',
    '_WD = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")\nNWS_DETAILS = "https://www.weather.gov/mhx/"\n\n'))

# Ed t790u (Dec 7, 2026): freshwater alert refresh / last-known warnings. sprint_home.py gains exactly this hunk in _alerts
# (freshwater-only last-known model and the read time for open pages). Undoing it gives back the bytes pinned above
# (a94bb04), so any other change still fails.
APPROVED.setdefault('sprint_home.py', []).append(('t790u-fw-alerts-1',
    '            out.append({"event": it.get("event") or "", "meta": meta})\n        m = {"state": "active", "items": out}\n        if fresh:\n            m["client"] = _client_alerts(a)\n        return m\n    if a.get("status") == "ok":\n        ev, scope = ((homepage_boot.ALLCLEAR_POINT_EV, homepage_boot.ALLCLEAR_POINT_SCOPE) if fresh\n                     else (homepage_boot.ALLCLEAR_COASTAL_EV, homepage_boot.ALLCLEAR_COASTAL_SCOPE))\n        m = {"state": "clear", "items": [{"event": ev, "meta": scope}]}\n        if fresh:\n            m["client"] = _client_alerts(a)\n        return m\n    if fresh and a.get("coverage") == "unverified":\n        return _last_known_alerts(a)\n    return {"state": "unknown", "items": [{"event": ALERTS_OFF[0], "meta": ALERTS_OFF[1]}]}\n\n\n# Ed t790u P2: freshwater homepage, same model as the dashboard. Coverage unverified; last-known products (read in\n# the last 12 h, unended) listed with their ET read time, labelled LAST KNOWN, never as active or Clear.\nUNVERIFIED_META = "Current NWS coverage unverified. See weather.gov before heading out."\n\n\ndef _last_known_alerts(a: dict) -> dict:\n    lk = a.get("lastKnown") or {}\n    lki = [it for it in (lk.get("items") or []) if it.get("event")]\n    if not lki:\n        return {"state": "unknown", "coverage": "unverified",\n                "items": [{"event": ALERTS_OFF[0], "meta": UNVERIFIED_META}]}\n    when = lk.get("retrievedAtET") or "an earlier check"\n    rows = [{"event": ALERTS_OFF[0],\n             "meta": "Current NWS coverage unverified. Last known as of %s; these may have changed or ended. "\n                     "Check weather.gov before heading out." % when}]\n    for it in lki:\n        meta = "retrieved " + when + (("; listed until " + et_time(it["ends"])) if it.get("ends") else "")\n        rows.append({"event": "LAST KNOWN · " + it["event"], "meta": meta, "ends": it.get("ends")})\n    return {"state": "unknown", "coverage": "unverified", "lastKnown": True, "items": rows}\n\n\ndef _client_alerts(a: dict) -> dict:\n    """What an already-open page needs to age its alert answer on its own (read time, end times)."""\n    return {"checkedAt": a.get("checkedAt"),\n            "items": [{"event": it.get("event") or "", "ends": it.get("ends")} for it in (a.get("items") or [])]}\n\n',
    '            out.append({"event": it.get("event") or "", "meta": meta})\n        return {"state": "active", "items": out}\n    if a.get("status") == "ok":\n        ev, scope = ((homepage_boot.ALLCLEAR_POINT_EV, homepage_boot.ALLCLEAR_POINT_SCOPE) if fresh\n                     else (homepage_boot.ALLCLEAR_COASTAL_EV, homepage_boot.ALLCLEAR_COASTAL_SCOPE))\n        return {"state": "clear", "items": [{"event": ev, "meta": scope}]}\n    return {"state": "unknown", "items": [{"event": ALERTS_OFF[0], "meta": ALERTS_OFF[1]}]}\n\n'))


# Ed Dec 10 8:06 PM P4A/P4B (Duck Pier / backup station labels, reviewed commit f686acc): exact dashboard.js hunks (P4A authorization).
# Undoing them (newest first) gives back the previously pinned bytes, so any other change still fails.
APPROVED.setdefault('dashboard.js', []).append(("p3b-duck-labels",
    '  }\n  // Duck Pier review 1209: "tried" lists the sources checked before the one shown, in configured\n  // order. Only when the shown station is not the first tried source is it a backup; when the\n  // preferred station itself is shown (stale, or unavailable) the others were merely also checked.\n  function shownFromBackup(r) {\n    const st = (r && r.station) || {};\n    const tried = (r && r.tried) || [];\n    return !!(st.id && tried.length && tried[0] && tried[0].id && tried[0].id !== st.id && r.status !== "unavailable");\n  }\n  function srcCaption(r, opts) {\n',
    '  }\n  function srcCaption(r, opts) {\n'))
APPROVED.setdefault('dashboard.js', []).append(("p3b-duck-labels",
    '      (r.note ? "<p>" + esc(r.note) + "</p>" : "") +\n      (fallback.length ? (shownFromBackup(r)\n        ? "<p>Preferred station " + esc(fallback.map(function (t) { return t.id + " (" + t.result + ")"; }).join(", ")) + ", so this reading is from " + esc(st.id) + ".</p>"\n        : "<p>Also checked: " + esc(fallback.map(function (t) { return t.id + " (" + t.result + ")"; }).join(", ")) + ".</p>") : "") +\n      (r.raw ? "<p>As reported" + (r.rawUnits ? " (" + esc(r.rawUnits) + ")" : "") + ":</p>" + rawList(r.raw) : "") +\n',
    '      (r.note ? "<p>" + esc(r.note) + "</p>" : "") +\n      (fallback.length ? "<p>Preferred station " + esc(fallback.map(function (t) { return t.id + " (" + t.result + ")"; }).join(", ")) + ", so this reading is from " + esc(st.id) + ".</p>" : "") +\n      (r.raw ? "<p>As reported" + (r.rawUnits ? " (" + esc(r.rawUnits) + ")" : "") + ":</p>" + rawList(r.raw) : "") +\n'))
