"""The status page: nine sections, one per item of the production standard, each with the real value
and a link to its evidence. A value that does not exist yet says Pending and why.

Rendered on the server so it answers as a page on the deployed host, and it reads the same
status.json that CI writes, so no number here is typed by hand.
"""

from __future__ import annotations

import html as html_mod
import json
import os
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from . import observability


SLEEPY_HOSTS = ("onrender.com", "railway.app", "up.railway.app", "fly.dev", "koyeb.app")


def _staging_text(staging):
    """The staging host in row 3, and a warning when that host sleeps when idle.

    No host is printed until one serves: a URL on this row is a claim that a stranger can open it.
    """
    if not staging:
        return "not deployed yet"
    host = urllib.parse.urlparse(staging).hostname or staging
    text = '<a href="{}" rel="noopener">{}</a>'.format(_esc(host), _esc(host))
    if any(host.endswith(h) for h in SLEEPY_HOSTS):
        text += " (this host sleeps when idle: the first request can take about a minute)"
    return text


def _esc(value) -> str:
    return html_mod.escape(str("" if value is None else value), quote=True)


def _server_latency_text():
    """The percentiles this process actually served, next to the burst the load test measured."""
    try:
        doc = observability.latency_summary()
    except Exception:  # noqa: BLE001
        return ""
    if not doc.get("samples"):
        return " · server p50/p95: no requests measured since this instance started"
    return " · server p50 {} ms / p95 {} ms over {} requests since this instance started".format(
        doc["p50Ms"], doc["p95Ms"], doc["samples"])


def _audit_summary_answers():
    """True only when the public audit summary really answers.

    The row's evidence link is that URL, so pointing at it while it errors would name a broken link
    as proof. When it cannot answer, the evidence falls back to the run that proved the refusal.
    """
    from . import audit
    try:
        doc = audit.summary()
        return isinstance(doc, dict) and doc.get("entries") is not None
    except Exception:  # noqa: BLE001 - a status page must render even when a dependency is down
        return False


def _row(n, title, ar, value, evidence, state):
    ev = '<a href="{}" rel="noopener">evidence</a>'.format(_esc(evidence)) if evidence else ""
    return (
        '<tr><td class="n">{}</td><td><b>{}</b><span class="ar" dir="rtl" lang="ar">{}</span></td>'
        '<td class="v {}">{}</td><td class="e">{}</td></tr>'
    ).format(n, _esc(title), _esc(ar), state, value, ev)


def render(cfg: dict) -> str:
    """One row per item of the client's nine-point standard, in his order."""
    import time

    ci = observability.ci_status()
    db_ok = False
    db_ms = None
    seed_rows = None
    index_count = None
    errors_24h = None

    t = time.perf_counter()
    try:
        cfg["db_check"]()
        db_ok = True
        db_ms = round((time.perf_counter() - t) * 1000, 1)
        for key, setter in (("index_query", "index_count"), ("errors_query", "errors_24h")):
            fn = cfg.get(key)
            if fn:
                try:
                    value = fn()
                except Exception:  # noqa: BLE001 - the row says the value is unavailable
                    value = None
                if setter == "index_count":
                    index_count = value
                else:
                    errors_24h = value
        if cfg.get("seed_query"):
            try:
                seed_rows = cfg["seed_query"]()
            except Exception:  # noqa: BLE001 - the row says the count is unavailable
                seed_rows = None
    except Exception:  # noqa: BLE001
        db_ms = round((time.perf_counter() - t) * 1000, 1)

    repo = cfg["repo"]
    live = cfg["live"]
    run = ('<a href="{}" rel="noopener">run {}</a>'.format(_esc(ci.get("runUrl")), _esc(ci.get("runId")))
           if ci.get("runUrl") else None)

    tests_doc = ci.get("tests") or {}
    tests = tests_doc.get("total") or 0
    failed = (ci.get("tests") or {}).get("failed") or 0
    unit = (ci.get("tests") or {}).get("unit") or 0
    e2e = (ci.get("tests") or {}).get("e2e") or 0
    cov_files = int((ci.get("coverage") or {}).get("files") or 0)
    raw_coverage = (ci.get("coverage") or {}).get("lines")
    coverage = round(raw_coverage, 1) if isinstance(raw_coverage, (int, float)) and cov_files > 0 else None
    p95 = (ci.get("load") or {}).get("p95Ms") or None
    proven = bool((ci.get("security") or {}).get("proven"))
    restore = bool((ci.get("restore") or {}).get("proven"))
    restore_tables = (ci.get("restore") or {}).get("tables") or 0

    # 1. the database and the API behind the page
    data_path = cfg.get("data_path") or "/api/health"
    row1 = _row(1, "Database and API", "قاعدة البيانات والـ API",
                ("{} rows read from Postgres on this request ({} ms) · the page reads <code>{}</code>, which queries the database, not a data file".format(
                    seed_rows, db_ms, _esc(data_path)) if seed_rows is not None
                 else "Postgres answers in {} ms · the page reads <code>{}</code>, which queries the database on every request, not a data file".format(
                    db_ms, _esc(data_path)))
                if db_ok else "Pending: the database did not answer on this request, so nothing behind the page is proven",
                live + data_path if db_ok else None, "ok" if db_ok else "bad")

    # 2. tests and coverage
    counts_valid = tests_doc.get("valid") is not False
    if not counts_valid:
        row2 = _row(2, "Tests and coverage", "الاختبارات والتغطية",
                    "Pending: " + (tests_doc.get("reason") or "the recorded test counts cannot all be true"),
                    run, "pend")
    elif not tests:
        row2 = _row(2, "Tests and coverage", "الاختبارات والتغطية",
                    "Pending: no test run has been recorded for this deployment yet", run, "pend")
    else:
        cov_text = ("coverage: Pending - the coverage step reported no table in this run" if coverage is None
                    else "{}% of lines over {} files".format(coverage, cov_files))
        # The numbers come from the latest CI run, fetched at request time; the build serving this
        # page can be older, and saying so is the honest thing.
        served_commit = (os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("GIT_COMMIT") or "")[:7]
        ran_commit = str(ci.get("commit") or "")[:7]
        if ran_commit and served_commit and ran_commit != served_commit:
            build_note = " · numbers from run {} on commit {}, while the build serving this page is {}".format(
                ci.get("runId") or "unknown", ran_commit, served_commit)
        elif ran_commit:
            build_note = " · numbers from run {} on commit {}".format(ci.get("runId") or "unknown", ran_commit)
        else:
            build_note = ""
        row2 = _row(2, "Tests and coverage", "الاختبارات والتغطية",
                    "{} unit + {} end-to-end passing{} · {}{}".format(unit, e2e, ", {} failing".format(failed) if failed else "", cov_text, build_note),
                    run, "bad" if failed else ("ok" if coverage is not None else "pend"))

    # 3. CI/CD and staging
    staging = cfg.get("staging") or ""
    row3 = _row(3, "CI/CD and staging", "التكامل الآلي وبيئة الاختبار",
                ("run {} on {} · commit {} deploys this build · staging: {}".format(
                    _esc(ci.get("runId")), _esc(ci.get("branch")), _esc(str(ci.get("commit"))[:7]), _staging_text(staging))
                 if ci.get("runId") else
                 "Pending: no CI run recorded · staging: {}".format(_staging_text(staging))),
                (repo + "/actions?query=branch%3Astaging") if staging else run,
                "ok" if (ci.get("runId") and staging) else "pend")

    # 4. security
    row4 = _row(4, "Security", "الأمان",
                ("{} · rate limits from configuration with 429 and Retry-After · security headers on every answer · "
                 "audit log of who changed what, when, from which IP and with which request id, admin-key only and append-only · "
                 "a test proves the refusal and the row".format(_esc(cfg.get("audit_text") or "permission checks on the write routes"))
                 if proven else "Pending: the end-to-end run has not yet proven the refusal and the audit row"),
                (live + "/api/audit/summary") if (proven and _audit_summary_answers()) else (ci.get("runUrl") or repo + "/blob/main/tests/e2e.py"),
                "ok" if proven else "pend")

    # 5. performance
    row5 = _row(5, "Performance", "الأداء",
                ("p95 {} ms over {} requests in the load test · {} · {} · database check {} ms now{}".format(
                    p95, (ci.get("load") or {}).get("requests") or 0,
                    ("{} indexes on the read path".format(index_count) if index_count is not None
                     else "indexes: Pending - the database did not report them"),
                    _esc(cfg.get("cache_text") or "no cache layer"), db_ms, _server_latency_text())
                 if p95 else "Pending: no load test number in this run"),
                run, "ok" if (p95 and index_count) else "pend")

    # 6. monitoring and restore
    if not db_ok:
        row6 = _row(6, "Monitoring and restore", "المراقبة والاستعادة",
                    "health degraded: the database did not answer", live + "/api/health", "bad")
    else:
        row6 = _row(6, "Monitoring and restore", "المراقبة والاستعادة",
                    "health check reads the database on every request · structured JSON logs carrying the request id · {} · {}".format(
                        ("{} browser and server errors tracked in the last 24 h".format(errors_24h) if errors_24h is not None
                         else "error tracking: Pending - the table did not answer"),
                        ("restore drill passed in CI: the database was dumped, restored into a scratch database and {} tables matched row for row".format(restore_tables)
                         if restore else "restore drill: Pending - it has not passed in a run yet")),
                    live + "/api/health", "ok" if (restore and errors_24h is not None) else "pend")

    # 7. documentation
    root = Path(__file__).resolve().parent.parent
    doc_files = (("docs/ARCHITECTURE.md", "architecture"), ("docs/DECISIONS.md", "decisions"),
                 ("docs/API.md", "API reference"), ("docs/RUNBOOK.md", "runbook"))
    missing = [label for rel, label in doc_files if not (root / rel).exists()]
    row7 = _row(7, "Documentation", "التوثيق",
                "Pending: missing {} in docs/".format(_esc(", ".join(missing))) if missing
                else "architecture · decisions · API reference · runbook, in docs/",
                repo + "/tree/main/docs", "pend" if missing else "ok")

    # 8. seed data and the limits a visitor can try
    row8 = _row(8, "Seed data and limits", "بيانات التشغيل والحدود",
                ("{} rows seeded, including the boundary and error cases · the limits are tryable at <a href=\"/demo\">/demo</a>".format(seed_rows)
                 if seed_rows is not None else
                 "Pending: the row count could not be read from the database on this request"),
                live + "/demo", "ok" if seed_rows is not None else "pend")

    # 9. the demo video and the case study
    video = (root / "docs/walkthrough-video.mp4").exists()
    case_study = (root / "docs/CASE-STUDY.md").exists()
    missing9 = [label for label, present in (("the walkthrough video", video), ("the case study", case_study)) if not present]
    row9 = _row(9, "Demo video and case study", "فيديو العرض ودراسة الحالة",
                "a short walkthrough video and a written case study, both in docs/" if not missing9
                else "Pending: {} not in docs/ yet".format(_esc(" and ".join(missing9))),
                repo + "/blob/main/docs/walkthrough-video.mp4" if video else repo + "/blob/main/docs/CASE-STUDY.md",
                "ok" if not missing9 else "pend")

    rows = "".join([row1, row2, row3, row4, row5, row6, row7, row8, row9])

    build_commit = os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_COMMIT") or "unknown"
    lag = ""
    if ci.get("commit") and not str(build_commit).startswith(str(ci.get("commit"))[:7]):
        lag = ('<p class="lag">The numbers above come from <code>{}</code> and this page was built from <code>{}</code>. '
               'That gap is expected: CI commits the numbers back, so a page always trails the run that produced them by one build.</p>'
               ).format(_esc(str(ci.get("commit"))[:7]), _esc(str(build_commit)[:7]))
    items = "".join("<li>{}</li>".format(_esc(x)) for x in (ci.get("whatsNew") or [])) or "<li>the first CI run fills this list</li>"

    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Status - {name_en}</title><style>
body{{margin:0;background:#f7fafb;color:#14212b;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
main{{max-width:900px;margin:0 auto;padding:28px 18px 60px}}h1{{font-size:1.5rem;margin:0 0 4px}}
.card{{background:#fff;border:1px solid #dfe7ea;border-radius:14px;padding:6px 18px 18px;margin:0 0 14px}}
table{{width:100%;border-collapse:collapse}}td{{padding:12px 6px;border-top:1px solid #eef3f4;vertical-align:top}}
td.n{{width:26px;color:#5b6b76;font-weight:600}}td.v{{font-weight:600}}
td.v.ok{{color:#0f766e}}td.v.pend{{color:#8a5a00}}td.v.bad{{color:#b42318}}
td.e{{text-align:right;white-space:nowrap}}.ar{{display:block;color:#5b6b76;font-size:.82rem;font-weight:400}}
a{{color:#0f766e}}code{{background:#eef3f4;padding:1px 5px;border-radius:5px}}.note{{color:#5b6b76;font-size:.85rem}}
.lag{{background:#eef6ff;border:1px solid #cfe0f5;border-radius:10px;padding:10px 12px;margin:12px 0 0;font-size:.84rem;color:#1f3b57}}
.pend-note{{background:#fff8e6;border:1px solid #f0dca8;border-radius:10px;padding:10px 12px;margin:12px 0 0;font-size:.86rem;color:#6b4b00}}
</style></head><body><main>
<a class="note" href="/">&larr; Back to the app</a>
<h1>Status - {name_en}</h1><p class="note" dir="rtl" lang="ar">{name_ar}</p>
<section class="card"><table>{rows}</table>{lag}
<p class="pend-note">One row per item of the standard, in the client's order. A row marked Pending is not done yet and says why. Nothing on this page is typed by hand: the numbers come from
<code>status.json</code>, which this project's pipeline writes from the run named above, and the live values are read on this request.</p></section>
<section class="card"><h2 style="font-size:1.05rem;margin:14px 0 6px">What's new / الجديد</h2><ul>{items}</ul></section>
<p class="note">A guided demo of the security, validation and monitoring rows is inside the app at <a href="/demo">/demo</a>.</p>
</main></body></html>""".format(name_en=_esc(cfg["name_en"]), name_ar=_esc(cfg["name_ar"]), rows=rows, items=items, lag=lag)


DEMO_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Guided demo - {name_en}</title><style>
body{{margin:0;background:#f7fafb;color:#14212b;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
main{{max-width:880px;margin:0 auto;padding:28px 18px 60px}}h1{{font-size:1.45rem;margin:0 0 4px}}
.banner{{background:#fff4d6;border:1px solid #efd79a;border-radius:12px;padding:12px 14px;margin:14px 0 18px;color:#6b4b00}}
.card{{background:#fff;border:1px solid #dfe7ea;border-radius:14px;padding:16px 18px;margin:0 0 14px}}
button{{font:inherit;padding:8px 14px;border-radius:9px;border:1px solid #0f766e;background:#0f766e;color:#fff;cursor:pointer}}
button.ghost{{background:#fff;color:#0f766e}}pre{{background:#0f172a;color:#d7e3ea;padding:12px;border-radius:10px;overflow:auto;font-size:.84rem}}
.note{{color:#5b6b76;font-size:.85rem}}a{{color:#0f766e}}
</style></head><body><main>
<a class="note" href="/">&larr; Back to the app</a>
<h1>Guided demo - {name_en}</h1><p class="note" dir="rtl" lang="ar">{name_ar} - عرض تجريبي موجّه</p>
<div class="banner"><b>This is a guided demo, not the product.</b> Each button sends a real request to the live API and prints the real
answer. Nothing here creates, changes or deletes a real record: every write uses data the API is supposed to refuse.</div>
<section class="card"><h2 style="font-size:1.05rem;margin:0 0 6px">1. A validation error</h2>
<p class="note">A write with invalid input. The API refuses it and says why.</p>
<button data-probe="validation">Try it</button> <pre id="out-validation">not run yet</pre></section>
<section class="card"><h2 style="font-size:1.05rem;margin:0 0 6px">2. The rate limiter</h2>
<p class="note">Repeats the invalid write until the limiter answers 429. Only refused requests are sent.</p>
<button data-probe="ratelimit">Try it</button> <pre id="out-ratelimit">not run yet</pre></section>
<section class="card"><h2 style="font-size:1.05rem;margin:0 0 6px">3. Monitoring and evidence</h2>
<button class="ghost" data-probe="health">Check health</button> <pre id="out-health">not run yet</pre>
<p class="note"><a href="/status">Status page</a> &middot; <a href="{repo}/tree/main/docs" rel="noopener">Documentation</a> &middot;
<a href="{repo}/blob/main/docs/CASE-STUDY.md" rel="noopener">Case study</a></p></section>
<script>
function show(id, text) {{ document.getElementById('out-' + id).textContent = text; }}
async function call(path, options) {{
  const res = await fetch(path, Object.assign({{ headers: {{ 'Content-Type': 'application/json' }} }}, options || {{}}));
  const body = await res.text();
  return res.status + ' ' + res.statusText + (res.headers.get('retry-after') ? ' (Retry-After ' + res.headers.get('retry-after') + ')' : '') + '\\n' + body.slice(0, 500);
}}
document.querySelectorAll('button[data-probe]').forEach(function (b) {{
  b.addEventListener('click', async function () {{
    const which = b.dataset.probe; b.disabled = true;
    try {{
      if (which === 'validation') show(which, await call({validation}));
      if (which === 'health') show(which, await call('/api/health'));
      if (which === 'ratelimit') {{
        let lines = [];
        for (let i = 0; i < 15; i++) {{
          const r = await call({validation});
          lines.push('attempt ' + (i + 1) + ': ' + r.split('\\n')[0]);
          if (r.startsWith('429')) {{ lines.push('limiter answered:\\n' + r); break; }}
        }}
        show(which, lines.join('\\n'));
      }}
    }} catch (e) {{ show(which, 'request failed: ' + e.message); }}
    b.disabled = false;
  }});
}});
</script>
</main></body></html>"""
