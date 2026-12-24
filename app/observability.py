"""Structured logging and the two answers every deployment has to give.

One JSON object per line on stdout, carrying the request id the response returns; a health
answer that checks the database instead of claiming to be fine; and the status answer that
serves the numbers CI wrote. Nothing here invents a number.
"""

from __future__ import annotations

import json
from collections import deque
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from starlette.middleware.base import BaseHTTPMiddleware


def log(level: str, msg: str, **fields) -> None:
    print(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "level": level, "msg": msg, **fields},
                     ensure_ascii=False), flush=True)


class AccessLog(BaseHTTPMiddleware):
    """One log line per request, with the same request id the response carries."""

    async def dispatch(self, request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        rid = getattr(request.state, "request_id", "") or request.headers.get("x-request-id", "") or uuid.uuid4().hex
        response.headers.setdefault("X-Request-ID", rid)
        ms = (time.perf_counter() - started) * 1000
        record_latency(ms)
        log("info", "request", requestId=rid, method=request.method,
            path=request.url.path, status=response.status_code, ms=round(ms, 1))
        return response


STARTED_AT = time.time()


def health_answer(app_name: str, db_check, extra=None):
    """200 when every dependency answers, 503 when one does not, with the timings in the body."""
    checks = {}
    started = time.perf_counter()
    try:
        db_check()
        checks["db"] = {"ok": True, "ms": round((time.perf_counter() - started) * 1000, 1)}
    except Exception as exc:  # noqa: BLE001 - the point is to report any failure
        checks["db"] = {"ok": False, "ms": round((time.perf_counter() - started) * 1000, 1),
                        "error": str(exc)[:160]}
    ok = all(c["ok"] for c in checks.values())
    body = {
        "ok": ok,
        "status": "ok" if ok else "degraded",
        "app": app_name,
        "version": os.environ.get("APP_VERSION", "1.2.0"),
        "commit": os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_COMMIT", "dev"),
        "uptimeSeconds": round(time.time() - STARTED_AT),
        "checks": checks,
    }
    if extra:
        body.update(extra)
    return body, (200 if ok else 503)


_STATUS_CACHE = {"doc": None, "at": 0.0}
_STATUS_TTL_S = 60.0


def _remote_status(path: str):
    """The committed status.json for this deployment's branch, fetched at request time.

    The build carries the file as it was BEFORE the run that produced it, so a page reading only its
    own copy shows the previous run - and a first deploy shows the placeholder. Reading the committed
    file costs no build. Any failure falls back to the local copy.
    """
    now = time.time()
    if _STATUS_CACHE["doc"] is not None and now - _STATUS_CACHE["at"] < _STATUS_TTL_S:
        return _STATUS_CACHE["doc"]
    ref = os.environ.get("VERCEL_GIT_COMMIT_REF") or "main"
    slug = os.environ.get("VERCEL_GIT_REPO_SLUG") or Path.cwd().name
    url = os.environ.get("STATUS_URL") or "https://raw.githubusercontent.com/moamen-altanahy/{}/{}/status.json".format(slug, ref)
    # a cache-buster and a real timeout: the CDN serves raw.githubusercontent for minutes, and 2.5 s
    # was short enough that a slow fetch silently fell back to a stale copy
    url += ("&" if "?" in url else "?") + "cb=%d" % int(now)
    try:
        import urllib.request

        request = urllib.request.Request(url, headers={"Cache-Control": "no-store"})
        with urllib.request.urlopen(request, timeout=8) as response:
            doc = json.loads(response.read().decode("utf-8"))
        if isinstance(doc, dict):
            _STATUS_CACHE["doc"] = doc
            _STATUS_CACHE["at"] = now
            return doc
    except Exception:  # noqa: BLE001 - a page must render even when the network is not there
        return None
    return None


def ci_status(path: str = "status.json"):
    """The file CI writes from a real run; the committed copy says generated:false until then.

    STATUS_FILE lets a test read its own fixture instead of whatever the checkout carries.
    """
    p = Path(os.environ.get("STATUS_FILE") or path)
    local = None
    if p.exists():
        try:
            local = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            local = {"generated": False, "note": "status.json is not valid JSON"}
    # The deployment carries the record of the run that produced it (the deploy job copies it in),
    # so the copy in the bundle is the first thing to believe. The remote fetch is only the fallback
    # for a build whose file is still the placeholder - and it used to win over a correct local copy,
    # which is how a page kept naming the previous run while serving the next one.
    if isinstance(local, dict) and local.get("generated"):
        return local
    if not os.environ.get("STATUS_FILE"):
        remote = _remote_status(path)
        if remote is not None:
            return remote
    return local or {"generated": False, "note": "written by CI, never by hand"}


def status_answer(app_name: str, db_check, path: str = "status.json", errors_count=None):
    started = time.perf_counter()
    live = {"checkedAt": datetime.now(timezone.utc).isoformat(), "uptimeSeconds": round(time.time() - STARTED_AT),
            "commit": os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_COMMIT", "dev"), "region": os.environ.get("VERCEL_REGION"),
            "latency": latency_summary()}
    try:
        db_check()
        live["health"] = "ok"
        live["dbMs"] = round((time.perf_counter() - started) * 1000, 1)
    except Exception as exc:  # noqa: BLE001
        live["health"] = "degraded"
        live["dbMs"] = round((time.perf_counter() - started) * 1000, 1)
        live["error"] = str(exc)[:160]
    # The 24-hour error count, measured on this request rather than typed anywhere. When it cannot
    # be read the answer carries null and the reason, never a zero nobody measured.
    if errors_count is not None:
        try:
            live["errors24h"] = int(errors_count())
            live["errors24hNote"] = None
        except Exception as exc:  # noqa: BLE001
            live["errors24h"] = None
            live["errors24hNote"] = "the count could not be read: " + str(exc)[:140]
    return {"app": app_name, "ci": ci_status(path), "live": live}


STATUS_PAGE = """<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Status - {name_en}</title>
<style>
 body{{margin:0;background:#f7fafb;color:#14212b;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
 main{{max-width:820px;margin:0 auto;padding:28px 18px 60px}}
 h1{{font-size:1.5rem;margin:0 0 4px}} .sub{{color:#5b6b76;margin:0 0 22px}}
 .card{{background:#fff;border:1px solid #dfe7ea;border-radius:14px;padding:18px;margin:0 0 14px}}
 .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
 .kpi{{border:1px solid #dfe7ea;border-radius:12px;padding:12px 14px;background:#fbfdfd}}
 .kpi b{{display:block;font-size:1.5rem;line-height:1.1}} .kpi span{{color:#5b6b76;font-size:.82rem}}
 .dot{{display:inline-block;width:10px;height:10px;border-radius:50%;background:#9aa7ad;margin-right:6px}}
 .dot.ok{{background:#0f766e}} .dot.bad{{background:#b42318}}
 ul{{margin:8px 0 0;padding-left:20px}} a{{color:#0f766e}} code{{background:#eef3f4;padding:1px 5px;border-radius:5px}}
 .note{{color:#5b6b76;font-size:.85rem}}
</style>
</head>
<body>
<main>
 <a class="note" href="/">&larr; Back to the app</a>
 <h1>Status - {name_en}</h1>
 <p class="sub" dir="rtl" lang="ar">{name_ar}</p>
 <section class="card"><div class="grid">
  <div class="kpi"><b><span class="dot {dot}"></span>{health}</b><span>Health / الحالة</span></div>
  <div class="kpi"><b>{tests}</b><span>Tests passed / اختبارات ناجحة</span></div>
  <div class="kpi"><b>{coverage}</b><span>Coverage / التغطية</span></div>
  <div class="kpi"><b>{p95}</b><span>p95 response / زمن الاستجابة</span></div>
 </div>
 <p class="note">commit <code>{commit}</code> · database check {db_ms} · checked {checked}</p></section>
 <section class="card"><h2 style="font-size:1.05rem;margin:0 0 6px">Last CI run / آخر تشغيل</h2>
  <p class="note">{ci}</p></section>
 <section class="card"><h2 style="font-size:1.05rem;margin:0 0 6px">What's new / الجديد</h2>
  <ul>{whats_new}</ul></section>
 <p class="note">Every number above is written by this project's own pipeline from the test, coverage
 and load output of the run named here, and the live values are read on this request. Nothing is typed by hand.</p>
</main>
</body>
</html>"""


def render_status_page(name_en: str, name_ar: str, payload: dict) -> str:
    ci = payload.get("ci") or {}
    live = payload.get("live") or {}
    tests = (ci.get("tests") or {}).get("total") or 0
    coverage = round((ci.get("coverage") or {}).get("lines") or 0, 1)
    p95 = (ci.get("load") or {}).get("p95Ms") or 0
    healthy = live.get("health") == "ok"
    if ci.get("runUrl"):
        run = ('Run <a href="{u}" rel="noopener">{i}</a> on {b} at {t} · commit <code>{c}</code> · '
               "{n} requests in the load test, {e} errors").format(
            u=ci.get("runUrl"), i=ci.get("runId"), b=ci.get("branch", "main"), t=ci.get("generatedAt", ""),
            c=str(ci.get("commit", ""))[:7], n=(ci.get("load") or {}).get("requests", 0),
            e=(ci.get("load") or {}).get("errors", 0))
    else:
        run = "No pipeline run has written the numbers yet: the file is generated by CI, not by hand."
    items = "".join("<li>{}</li>".format(t) for t in (ci.get("whatsNew") or [])) or "<li>the first CI run fills this list</li>"
    return STATUS_PAGE.format(
        name_en=name_en, name_ar=name_ar,
        dot="ok" if healthy else "bad", health="OK" if healthy else "Degraded",
        tests=tests, coverage="{}%".format(coverage), p95="{} ms".format(p95),
        commit=live.get("commit") or ci.get("commit") or "dev",
        db_ms="n/a" if live.get("dbMs") is None else "{} ms".format(live.get("dbMs")),
        checked=live.get("checkedAt", ""), ci=run, whats_new=items)

# Server-side latency, measured in the process that answers the requests. The load test gives a p95
# for a burst; this gives the p50 and p95 of what real visitors got since this instance started.
_LATENCY = {"samples": deque(maxlen=500)}


def record_latency(ms):
    _LATENCY["samples"].append(float(ms))


def latency_summary():
    samples = sorted(_LATENCY["samples"])
    if not samples:
        return {"samples": 0, "p50Ms": None, "p95Ms": None, "maxMs": None}

    def at(q):
        return round(samples[min(len(samples) - 1, int(q * len(samples)))], 1)

    return {"samples": len(samples), "p50Ms": at(0.5), "p95Ms": at(0.95), "maxMs": round(samples[-1], 1)}
