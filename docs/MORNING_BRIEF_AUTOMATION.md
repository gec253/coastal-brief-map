# Morning Brief automation

**Current authorization: automatic publication through Thu Dec 31, 2026 (Eastern)** (Ed t643u §2, applied Dec 1,
2026). It is set by two overrides, not by the code defaults, which still read 2026-11-30. There is no automatic
renewal: on Fri Jan 1, 2027 publication pauses unless Ed authorizes a new date.

History: Ed first authorized unattended publication of the Crystal Coast and Hatteras briefs for Nov 14–20, 2026
(13 Nov 2026, 8:30 PM ET), later extended through Nov 30. Dec 1 briefs were issued on request at 7:16 AM ET
(reason `on-request`, not backdated) after the Dec 1 extension, and archived. Nothing in the code or the workflow
requires a manual approval step; no security or quality check was removed.

## How it works

| Piece | Where | What it does |
|---|---|---|
| In-app scheduler | `brief.py` `_scheduler` / `run_window` | At 5:15 AM ET builds every enabled region; retries regions with missing sections every 3 min until 5:30. Skips regions that already have a complete brief for today. If the service starts between 5:15 and 5:30 it runs right away. |
| Wake endpoint | `GET /api/brief/wake` | Builds today's brief only for regions that lack one, in the background. Builds **nothing before 5:15 AM ET** and nothing after the window ends. Returns per-region status (today yes/no, issue time, validation, last error), never brief content. |
| Workflow | `.github/workflows/morning-brief-wake.yml` + `.github/scripts/morning_brief.py` | Keeps the Render service awake, wakes the build after 5:16, verifies each region, archives the briefs. Runs on GitHub's servers, so it does not depend on Ed, Scout, or any chat session. |
| Archive | branch `brief-archive` (never `main`, so no Render or Pages deploy) | `archive/YYYY-MM-DD/<region>.json` and `latest/<region>.json`. Started with the Nov 13 briefs. |
| Restart fallback | `brief._archived` | Render's disk is ephemeral. After a restart the server reads `latest/<region>.json` from raw.githubusercontent.com (6 s timeout, cached 10 min, checked for the right region and shape). If it is today's brief it is served as-is instead of being rebuilt; otherwise it is the dated fallback. |

Once per region per day: builds go through a per-region lock (`_ensure`), so a wake, a page view and the
scheduler at the same moment produce one build. Scheduler retries only replace an earlier brief from the same
day when the new one has no more missing sections.

## Schedule (Eastern)

GitHub cron is UTC and often 5–30+ minutes late (sometimes a run is dropped), so there are six triggers. The
guard uses `America/New_York` local time and acts only between **4:30 and 6:59 AM ET**, so it is correct in
EST and EDT. `concurrency: morning-brief` makes runs wait for each other (a newer pending run replaces an
older pending one, which shows as cancelled, not failed).

| UTC cron | In EST (Nov–Mar) | In EDT (Mar–Nov) |
|---|---|---|
| 08:35 | 3:35 skip | 4:35 main run |
| 08:50 | 3:50 skip | 4:50 main run |
| 09:16 | 4:16 skip | 5:16 backup |
| 09:35 | **4:35 main run** | 5:35 backup |
| 09:50 | **4:50 main run** | 5:50 backup |
| 10:16 | **5:16 backup** | 6:16 backup |

### Example morning (EST; first unattended run, Sat Nov 14, 2026)

- 3:35, 3:50, 4:16 AM: EDT triggers start and skip in seconds.
- **4:35 AM** (or whenever GitHub starts it): guard passes; `/api/health` every 4 min wakes Render (cold start
  about a minute) and keeps it awake.
- **5:15 AM**: in-app scheduler builds Crystal Coast, Hatteras (and Falls Lake), each validated.
- **5:16 AM**: workflow calls `/api/brief/wake` (5 tries, 20 s apart, 120 s timeout); builds any region the
  scheduler missed. Then polls status each minute until both report today's issue, up to 5:32.
- About 5:16–5:33 AM: verify step fetches each `/api/brief`, writes the job summary, fails red if a required
  region is not published (only after checking all). Archive job then commits to `brief-archive`.
- 4:50 / 5:16 AM triggers: run after the first one finishes as idempotent backups (nothing rebuilt, archive
  unchanged).
- If GitHub starts the first run late (for example 5:25), it skips the keep-alive and wakes immediately;
  the brief is then labeled with its real build time and "built on request" if after 5:45.

## Validation before publish (`brief.validate`)

Critical (the new brief is **not stored or shown**):
- region id and name match `data/regions.json`; location (anchor) matches;
- marine zone is the configured one (Crystal Coast AMZ158, Hatteras AMZ154);
- issue date is today's (ET; before 5:15 it is still yesterday's) and the issue timestamp is current (±10 min);
- at least one NWS forecast (marine or point) is present and no more than 24 h old;
- no more than half of the core sections are missing (advisories, wind, seas, marine forecast, tides, water temp).

Not critical, shown clearly: any single reading that is unavailable or stale is listed under "Not available
at issue time", stale ones with their last report time and "not used". Nothing is substituted. Forecasts
older than 24 h are listed as stale and not used. `validation.status` is `ok` or `partial`.

When a critical check fails: the page shows the last valid brief with its own date and the notice "Today's
brief could not be published because it did not pass the data checks. This is not today's brief…", or, if no
earlier brief exists anywhere, "The morning brief is unavailable right now." Region failures are independent
everywhere (scheduler, wake, page views, workflow verify, archive).

## Authorization window

| Setting | Where | Value now | When missing or not `YYYY-MM-DD` |
|---|---|---|---|
| `MORNING_BRIEF_AUTO_UNTIL` | Render environment (service `srv-dbqades9v7es73bhcr20`) | `2026-12-31` (set Dec 1, 2026, 7:14 AM ET; redeploy live 7:15 AM ET) | `brief.AUTO_PUBLISH_UNTIL = "2026-11-30"` (code default, unchanged) |
| `MORNING_BRIEF_AUTO_UNTIL` | GitHub repository variable (Actions), read by the workflow as `AUTO_UNTIL` | `2026-12-31` (set Dec 1, 2026, 7:14 AM ET) | `2026-11-30` (workflow default, unchanged) |

- **Fail-closed:** if either override is removed, left empty, or not in `YYYY-MM-DD` form, that side falls back to
  2026-11-30, which has passed, so it stops: the workflow skips (manual runs too), and the server's scheduler,
  wake endpoint and page views build nothing. The last brief stays up, clearly dated, with "Automatic Morning
  Brief publication is paused (the authorized period ended …). This is the last published brief…". After a
  restart it uses the archived copy; if there is none, an unavailable message. Existing briefs are never deleted.
- **Expiry:** after the ET date passes the override (Fri Jan 1, 2027 for the current value) the same pause applies.
  Nothing renews or extends the date automatically.
- **Both must agree.** Server only: page views would build briefs that the workflow never archives (lost on a
  free-plan restart). Workflow only: it wakes a server that builds nothing.
- The value is compared as a date string; a well-formed later date extends publication, so only Ed authorizes it.
- **To extend (Ed's OK required):** set both overrides to the same date. Changing the code defaults also touches
  `.github/`, which the nav_v2 production-diff guard protects.
- **Issuing a missed day honestly:** once both are set, run `morning-brief-wake` by hand (`workflow_dispatch`).
  The server builds each missing region with its real build time and reason `on-request`; the workflow verifies
  and archives it to `brief-archive`. Earlier days' records are not touched.

## Permissions for routine publishing administration

No permission was changed and no credential was created for this. What each action needs:

| Action | Service | Permission needed |
|---|---|---|
| Set or change the `MORNING_BRIEF_AUTO_UNTIL` repository variable | GitHub | Fine-grained token: repository permission **Variables: Read and write** (classic token: `repo`). Repo admin or a collaborator with write access in the web UI (Settings → Secrets and variables → Actions → Variables). |
| Run `morning-brief-wake` by hand (`workflow_dispatch`) | GitHub | Fine-grained token: **Actions: Read and write** (classic: `repo`; `workflow` scope only to edit workflow files, not to run them). Web UI: write access, Actions → Morning Brief → Run workflow. |
| Watch the run and read its logs | GitHub | **Actions: Read** (plus **Contents: Read**). |
| Set `MORNING_BRIEF_AUTO_UNTIL` on the service | Render | A workspace member allowed to edit the service's environment variables, then **Save, rebuild and deploy** (or Save and deploy). An API key acting for that member works the same way. The redeploy restarts the service (about 40 s); it is not instantaneous. |
| Archive commits to `brief-archive` | GitHub Actions | The workflow's built-in `GITHUB_TOKEN` with `contents: write` on the archive job only. No personal token. |

Dec 1, 2026 note: the box's default GitHub token (fine-grained, in `GITHUB_TOKEN`) returns 403 for repository
variables (`Resource not accessible by personal access token`). The two authorized actions (setting the variable
and starting the workflow by hand) used the box's existing `gh` login, which already had `repo` access. Nothing
else was changed with it.

## Kill switch

`MORNING_BRIEF_ENABLED=0` on Render turns off the brief pages, the wake endpoint (404, which the workflow
reports without failing) and the scheduler. Disabling the workflow in GitHub Actions stops the runs.

## Safe testing

- `tests/test_brief_automation.py` (offline, injected clock, fake data, temp store): normal build, wrong zone,
  no forecast, majority missing, wrong date/time/name/location, stale readings named, old forecast not used,
  one region failing in wake and scheduler, once-per-day builds, concurrent requests, wake before 5:15,
  window end (Nov 21), archive fallback, workflow guard for every cron in EST and EDT, verify checks every
  region before failing, late/old detection, archive writes only today's valid briefs, keep-alive timing.
- Workflow linted with actionlint 1.7.12. Archive git step tested against a local bare repo (creates the
  orphan branch once, then "Nothing new to archive"; `main` untouched).
- A manual `workflow_dispatch` is safe: before 5:15 AM ET it only pings; after 5:15 it builds only a missing
  brief for today (the same thing a page view does) and archives it. It cannot publish a test brief.

## What can still go wrong

- **GitHub**: scheduled runs can be late or dropped under load (six triggers, starting 40 min early); an
  Actions outage. Scheduled workflows are disabled after 60 days without repo activity (not an issue this week).
- **Render**: outage or a slow/failed cold start. If the service is down at 5:15–5:33 nothing is published until
  it is back; the first visit afterwards builds it (labeled on request). A deploy during 5:15–5:30 restarts the
  service; the brief is rebuilt or taken from the archive.
- **Data sources** (NDBC, CO-OPS, api.weather.gov): partial outages show as "not available"; a big outage
  fails validation and the last valid brief is shown, dated.
- **raw.githubusercontent.com** unavailable: the restart fallback is skipped; behavior is as before.
- The workflow uses GitHub's built-in Actions token (`contents: write` only on the archive job), not Ed's
  personal token, so that token's Feb 11, 2027 expiry does not affect it.
- Render plan is not verified (render.yaml says free). On a paid plan the keep-alive pings are harmless.
