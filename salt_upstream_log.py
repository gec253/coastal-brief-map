"""Diagnostic logs for saltwater upstream requests (proposal only; Ed t776u).

One line per conditions hook result (cache hit, miss, or stale fallback) and
one line per WeatherAPI radar.json fetch. Does not change timeouts, retries,
cache TTLs, or background refresh. Never logs credentials, API keys, or a
full query string that may contain a key.

This module is intentionally separate from conditions.py so it does not
overlap the weather-alert safety correction.
"""
from __future__ import annotations

import re
import sys
import threading
import time
from urllib.parse import parse_qsl, urlparse

# Query keys that may be logged (public station/product metadata only).
_SAFE_QUERY = frozenset({
    "product", "station", "interval", "datum", "begin_date", "end_date",
    "range", "zone",
})
# Exact names, plus any key ending in these suffixes, are stripped.
_SECRET_KEYS = frozenset({
    "key", "api_key", "apikey", "api-key", "token", "access_token",
    "auth", "authorization", "password", "secret", "preview", "preview_key",
    "github_token", "gh_token", "webhook", "signature",
})
_SECRET_SUFFIXES = ("_key", "-key", "_token", "-token", "_secret", "-secret", "_password")
# Ed t823u P3-C: an allowlisted query value is echoed only if it is short public metadata (station ids, zone
# lists, product names, dates). Anything else (e-mail, user agent, free text, encoded blobs) is dropped.
_SAFE_VALUE = re.compile(r"^[A-Za-z0-9,._:\-]{1,119}$")
# Ed t823u P3-C: a URL path is logged only for these recognised upstream hosts. For any other host the path is
# replaced by "path=redacted host=other" so a secret or identifier embedded in a path segment never appears.
_KNOWN_HOST_SUFFIXES = (
    "tidesandcurrents.noaa.gov", "ndbc.noaa.gov", "weather.gov", "weatherapi.com", "usgs.gov",
    "water.noaa.gov",
)
_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
# Line prefixes. "salt upstream" is unchanged. Events from conditions hooks that freshwater code reaches
# (e.g. the lake NWS forecast block it runs on its own pool threads) use "freshwater-conditions upstream".
SCOPE_SALT = "salt"
SCOPE_FRESH = "freshwater-conditions"

_TLS = threading.local()
_LOCK = threading.Lock()
_SINK = None  # None -> stderr; list or callable for tests
_ENABLED = True


def set_sink(sink=None):
    """Capture log lines in a list or callable. None restores stderr."""
    global _SINK
    _SINK = sink


def set_enabled(on: bool = True):
    global _ENABLED
    _ENABLED = bool(on)


def mark_attempt(n: int) -> None:
    """Record the 1-based attempt index for the in-flight fetch_url call."""
    try:
        _TLS.attempts = int(n)
    except Exception:
        pass


def mark_result(result: str) -> None:
    try:
        _TLS.result = str(result) if result else None
    except Exception:
        pass


def take_attempts():
    try:
        n = getattr(_TLS, "attempts", None)
        _TLS.attempts = None
        return n
    except Exception:
        return None


def take_result():
    try:
        r = getattr(_TLS, "result", None)
        _TLS.result = None
        return r
    except Exception:
        return None


def classify(url: str) -> str:
    host = (urlparse(url or "").hostname or "").lower()
    path = (urlparse(url or "").path or "").lower()
    if "tidesandcurrents.noaa.gov" in host or "co-ops" in host:
        return "coops"
    if "ndbc.noaa.gov" in host:
        return "ndbc"
    if host.endswith("weather.gov") or host == "api.weather.gov":
        return "nws"
    if "weatherapi.com" in host:
        return "weatherapi"
    if "usgs.gov" in host:
        return "usgs"
    if "water.noaa.gov" in host or "/nwps/" in path:
        return "nwps"
    return "other"


def _known_host(host: str) -> bool:
    h = (host or "").lower().rstrip(".")
    return any(h == suf or h.endswith("." + suf) for suf in _KNOWN_HOST_SUFFIXES)


def _is_secret_key(name: str) -> bool:
    n = (name or "").lower()
    if n in _SECRET_KEYS:
        return True
    return any(n.endswith(suf) for suf in _SECRET_SUFFIXES)


def detail_from_url(url: str) -> str:
    """Safe, short identity for a request. Never includes secrets or raw query."""
    try:
        return _detail_from_url(url)
    except Exception:
        return "path=-"


def _detail_from_url(url: str) -> str:
    p = urlparse(url or "")
    host = (p.hostname or "").lower()
    path = p.path or ""
    parts = []
    redacted = False
    # WeatherAPI URLs carry key= in the query; never echo the query.
    if "weatherapi.com" in host:
        parts.append("path=%s" % (path or "/"))
        if p.query:
            redacted = True
        if redacted:
            parts.append("redacted=key")
        return " ".join(parts)
    if p.username or p.password:
        redacted = True
    for k, v in parse_qsl(p.query, keep_blank_values=True):
        if _is_secret_key(k):
            redacted = True
            continue
        if k in _SAFE_QUERY and v and len(v) < 120:
            # Zone lists can be long; keep them (they are public NWS ids).
            v = v.replace(" ", "")
            if _SAFE_VALUE.match(v) and not _IPV4.search(v):
                parts.append("%s=%s" % (k, v))
    if not _known_host(host):
        # Unrecognised host: host class only, never the path (Ed t823u P3-C).
        parts.append("path=redacted")
        parts.append("host=other")
    elif path.startswith("/data/realtime2/"):
        fname = path.rsplit("/", 1)[-1]
        if "." in fname:
            sta, ext = fname.split(".", 1)
            parts.append("station=%s" % sta)
            parts.append("file=%s" % ext)
        else:
            parts.append("station=%s" % fname)
    elif "/gridpoints/" in path:
        # /gridpoints/MHX/93,86/forecast
        bits = [b for b in path.split("/") if b]
        try:
            i = bits.index("gridpoints")
            parts.append("kind=forecast")
            parts.append("grid=%s/%s" % (bits[i + 1], bits[i + 2]))
        except (ValueError, IndexError):
            parts.append("kind=forecast")
    elif "/zones/coastal/" in path or "/zones/forecast/" in path:
        bits = [b for b in path.split("/") if b]
        parts.append("kind=marine")
        if "coastal" in bits:
            parts.append("zone=%s" % bits[bits.index("coastal") + 1])
        elif "forecast" in bits and bits[0] == "zones":
            parts.append("zone=%s" % bits[bits.index("forecast") + 1] if "forecast" in bits else "")
    elif "/alerts" in path:
        parts.append("kind=alerts")
    elif "/stations/" in path and "/observations" in path:
        bits = [b for b in path.split("/") if b]
        parts.append("kind=obs")
        try:
            parts.append("station=%s" % bits[bits.index("stations") + 1])
        except (ValueError, IndexError):
            pass
    elif path and not parts:
        # Host path only, no query.
        parts.append("path=%s" % path)
    if redacted:
        parts.append("redacted=key")
    return " ".join(p for p in parts if p and not p.endswith("=")) or "path=-"


def format_line(
    source: str,
    duration: float,
    cache: str,
    status,
    result: str | None = None,
    timeout=None,
    tries=None,
    attempts=None,
    detail: str = "",
    scope: str = SCOPE_SALT,
) -> str:
    def dash(v, suffix=""):
        if v is None or v == "":
            return "-"
        return "%s%s" % (v, suffix)

    st = "-" if status is None else str(status)
    res = result or ("ok" if st == "200" else ("http" if st not in ("-", "0") else "error"))
    prefix = SCOPE_FRESH if scope == SCOPE_FRESH else SCOPE_SALT
    line = "%s upstream %s %.3fs cache=%s status=%s result=%s timeout=%s tries=%s attempts=%s" % (
        prefix,
        source or "other",
        float(duration or 0.0),
        cache or "miss",
        st,
        res,
        dash(timeout, "s") if timeout not in (None, "") else "-",
        dash(tries),
        dash(attempts),
    )
    if detail:
        line += " " + detail
    return line


def log_event(
    url: str | None = None,
    source: str | None = None,
    duration: float = 0.0,
    cache: str = "miss",
    status=None,
    result: str | None = None,
    timeout=None,
    tries=None,
    attempts=None,
    path: str | None = None,
    detail: str | None = None,
    scope: str = SCOPE_SALT,
) -> None:
    """Emit one diagnostic line. Swallows errors so logging cannot change behaviour."""
    if not _ENABLED:
        return
    try:
        if not source:
            source = classify(url or "")
        if detail is None:
            if url:
                detail = detail_from_url(url)
            elif path:
                detail = "path=%s" % path
            else:
                detail = ""
        line = format_line(
            source, duration, cache, status, result=result,
            timeout=timeout, tries=tries, attempts=attempts, detail=detail, scope=scope,
        )
        # Belt and braces: never emit known secret-bearing patterns.
        if _looks_unsafe(line):
            line = format_line(
                source, duration, cache, status, result=result,
                timeout=timeout, tries=tries, attempts=attempts, detail="redacted=key", scope=scope,
            )
        _emit(line)
    except Exception:
        return


def _looks_unsafe(line: str) -> bool:
    low = (line or "").lower()
    if "key=" in low or "token=" in low or "password=" in low or "secret=" in low:
        # Our own "redacted=key" flag is safe.
        stripped = low.replace("redacted=key", "")
        if "key=" in stripped or "token=" in stripped or "password=" in stripped or "secret=" in stripped:
            return True
    if "://@" in low or "preview_key=" in low:
        return True
    # Ed t823u P3-C: never emit userinfo, an IP address, a user agent or a URL scheme in a diagnostic line.
    if "@" in low or "://" in low or "mozilla/" in low or "user-agent" in low or _IPV4.search(low):
        return True
    return False


def _emit(line: str) -> None:
    sink = _SINK
    if sink is None:
        sys.stderr.write(line + "\n")
        return
    if callable(sink):
        sink(line)
        return
    if isinstance(sink, list):
        sink.append(line)


def _called_from_freshwater(max_depth: int = 4) -> bool:
    """True when a hook was reached from code in the freshwater module.

    Freshwater shares conditions._hooks (cache_get / cache_get_any / cache_put_ttl) with saltwater but has its
    own "freshwater upstream" log line and its own bounded fetch, so its cache lookups must not be logged as
    "salt upstream" events (Ed t820u Priority 2). Inspects only the module name of the nearest few frames;
    any failure means "not freshwater", so a line is logged exactly as before.
    """
    try:
        f = sys._getframe(2)   # 0 = here, 1 = the wrapped hook, 2 = its caller
        for _ in range(max_depth):
            if f is None:
                return False
            if f.f_globals.get("__name__") == "freshwater":
                return True
            f = f.f_back
    except Exception:
        pass
    return False


def _fw_executors(fw):
    return [ex for ex in (getattr(fw, "_POOL", None), getattr(fw, "_AL_POOL", None)) if ex is not None]


def _on_freshwater_pool_thread() -> bool:
    """True when the current thread is a worker of freshwater's own executors (_POOL, _AL_POOL).

    freshwater.py runs conditions functions such as conditions.forecast_block (the lake NWS forecast) on its
    pool threads, where no freshwater frame is on the stack.

    Primary check (Ed Dec 10 8:06 PM P4D): threading.current_thread() is in the executor's worker-thread set
    (ThreadPoolExecutor._threads) or carries the executor's worker-name prefix (_thread_name_prefix + "_"); both
    exist unchanged from Python 3.6 through 3.14. No stack walk, no frame locals.
    Fallback, only if an executor has neither attribute: the worker's bottom frame (concurrent.futures.thread._worker)
    holds a weak reference to its executor, compared by identity. Read-only; any failure means "not freshwater"
    (logged as salt, exactly as before).
    """
    try:
        fw = sys.modules.get("freshwater")
        if fw is None:
            return False
        exs = _fw_executors(fw)
        if not exs:
            return False
        me = threading.current_thread()
        checkable = True
        for ex in exs:
            threads = getattr(ex, "_threads", None)
            prefix = getattr(ex, "_thread_name_prefix", None)
            if isinstance(threads, (set, frozenset)) and me in threads:
                return True
            # A new worker runs its first task before it is added to _threads, so the worker name
            # ("<executor prefix>_<n>", assigned before start) is checked too; race-free.
            if isinstance(prefix, str) and prefix and (me.name or "").startswith(prefix + "_"):
                return True
            if not isinstance(threads, (set, frozenset)) and not (isinstance(prefix, str) and prefix):
                checkable = False
        return False if checkable else _on_freshwater_pool_thread_by_frame(exs)
    except Exception:
        return False


def _on_freshwater_pool_thread_by_frame(exs) -> bool:
    try:
        f = sys._getframe(1)
        for _ in range(200):
            if f is None:
                return False
            if f.f_code.co_name == "_worker" and f.f_globals.get("__name__") == "concurrent.futures.thread":
                ref = f.f_locals.get("executor_reference")
                ex = ref() if callable(ref) else None
                return ex is not None and any(ex is e for e in exs)
            f = f.f_back
    except Exception:
        pass
    return False


def _freshwater_scope() -> str:
    """SCOPE_FRESH when the hook call comes from freshwater code (a freshwater frame within the nearest
    12 frames, or a freshwater pool thread); otherwise SCOPE_SALT. Failure means SCOPE_SALT."""
    try:
        if _called_from_freshwater(max_depth=12) or _on_freshwater_pool_thread():
            return SCOPE_FRESH
    except Exception:
        pass
    return SCOPE_SALT


def wrap_hooks(cache_get, cache_get_any, cache_put_ttl, fetch, timeout=45, tries=2):
    """Wrap conditions.install hooks. Return values and side effects are unchanged."""
    tls = threading.local()

    def _flush_pending():
        rec = getattr(tls, "pending", None)
        if rec:
            tls.pending = None
            log_event(cache="miss", **rec)

    def wrapped_get(url):
        _flush_pending()
        t0 = time.time()
        hit = cache_get(url)
        if hit and hit[0] == 200 and not _called_from_freshwater():
            log_event(
                url=url, duration=time.time() - t0,
                cache="hit", status=hit[0], result="ok",
                timeout=None, tries=None, attempts=None, scope=_freshwater_scope(),
            )
        return hit

    def wrapped_fetch(url):
        _flush_pending()
        take_attempts()
        take_result()
        scope = _freshwater_scope()
        t0 = time.time()
        try:
            status, ctype, body = fetch(url)
        except Exception:
            log_event(
                url=url, duration=time.time() - t0,
                cache="miss", status=0, result=take_result() or "error",
                timeout=timeout, tries=tries, attempts=take_attempts(), scope=scope,
            )
            raise
        rec = dict(
            url=url,
            duration=time.time() - t0,
            status=status,
            result=take_result() or ("ok" if status == 200 else "http"),
            timeout=timeout, tries=tries, attempts=take_attempts(), scope=scope,
        )
        if status == 200 and body:
            log_event(cache="miss", **rec)
        else:
            tls.pending = rec
        return status, ctype, body

    def wrapped_any(url):
        old = cache_get_any(url)
        rec = getattr(tls, "pending", None)
        if rec and rec.get("url") == url:
            tls.pending = None
            log_event(cache="stale" if old else "miss", **rec)
        else:
            _flush_pending()
        return old

    def wrapped_put(*args, **kwargs):
        return cache_put_ttl(*args, **kwargs)

    return wrapped_get, wrapped_any, wrapped_put, wrapped_fetch
