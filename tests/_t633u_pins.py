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
                   '" · " + se.meanDirCompass : "") : "observed", R.seas) +\n')],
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
 'sprint_home.py': [('G3-D1',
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
                     'coastal backup shown">%s</span>\'\n')],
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
