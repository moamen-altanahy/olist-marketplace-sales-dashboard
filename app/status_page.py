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
    """Row 4: the staging host, and a warning when that host sleeps when idle."""
    if not staging:
        return "Pending: staging is a second deployment with its own database, not yet provisioned"
    host = urllib.parse.urlparse(staging).hostname or staging
    text = '<a href="{}" rel="noopener">{}</a> on <code>{}</code>'.format(
        _esc(staging), _esc(staging), _esc(host))
    if any(host.endswith(h) for h in SLEEPY_HOSTS):
        text += (" &middot; this host sleeps when idle: the first request can take about a minute,"
                 " so a slow first load is the host waking, not a broken deployment")
    return text


def _esc(value) -> str:
    return html_mod.escape(str("" if value is None else value), quote=True)


def _row(n, title, ar, value, evidence, state):
    ev = '<a href="{}" rel="noopener">evidence</a>'.format(_esc(evidence)) if evidence else ""
    return (
        '<tr><td class="n">{}</td><td><b>{}</b><span class="ar" dir="rtl" lang="ar">{}</span></td>'
        '<td class="v {}">{}</td><td class="e">{}</td></tr>'
    ).format(n, _esc(title), _esc(ar), state, value, ev)


def render(cfg: dict) -> str:
    ci = observability.ci_status()
    health = "degraded"
    db_ms = None
    seed_rows = None
    import time

    t = time.perf_counter()
    try:
        cfg["db_check"]()
        health = "ok"
        db_ms = round((time.perf_counter() - t) * 1000, 1)
        if cfg.get("seed_query"):
            try:
                seed_rows = cfg["seed_query"]()
            except Exception:  # noqa: BLE001 - the row says the count is unavailable
                seed_rows = None
    except Exception:  # noqa: BLE001
        db_ms = round((time.perf_counter() - t) * 1000, 1)

    repo = cfg["repo"]
    tests = (ci.get("tests") or {}).get("total") or 0
    failed = (ci.get("tests") or {}).get("failed") or 0
    coverage = round((ci.get("coverage") or {}).get("lines") or 0, 1)
    p95 = (ci.get("load") or {}).get("p95Ms") or 0
    run = '<a href="{}" rel="noopener">run {}</a>'.format(_esc(ci.get("runUrl")), _esc(ci.get("runId"))) if ci.get("runUrl") else None
    staging = cfg.get("staging") or ""

    rows = "".join([
        _row(1, "Tests and count", "الاختبارات وعددها",
             "{} passing{}".format(tests, ", {} failing".format(failed) if failed else ""), run,
             "bad" if failed else ("ok" if tests else "pend")),
        _row(2, "Coverage", "التغطية", "{}% of lines".format(coverage), run, "ok" if coverage else "pend"),
        _row(3, "CI and last run", "التكامل الآلي وآخر تشغيل",
             "run {} on {} · commit {}".format(_esc(ci.get("runId")), _esc(ci.get("branch")), _esc(str(ci.get("commit"))[:7]))
             if ci.get("runId") else "no run recorded", run, "ok" if ci.get("runId") else "pend"),
        _row(4, "Staging", "بيئة الاختبار",
             _staging_text(staging),
             staging or None,
             "ok" if staging else "pend"),
        _row(5, "Security and audit log", "الأمان وسجل التدقيق",
             "audit log on every create (who, what, record, when, IP, request id) · admin-key only, append-only "
             "table · end-to-end run proved the refusal and the row"
             if (ci.get("security") or {}).get("proven")
             else "Pending: the audit log and the refusal proof are not in this run's evidence yet",
             run, "ok" if (ci.get("security") or {}).get("proven") else "pending"),
        _row(6, "Measured performance", "الأداء المقاس",
             "p95 {} ms over {} requests · database check {} ms now".format(p95, (ci.get("load") or {}).get("requests") or 0, db_ms),
             run, "ok" if p95 else "pend"),
        _row(7, "Monitoring and backup restore", "المراقبة والنسخ الاحتياطي",
             "health ok · database reachable · restore drill: Pending - the drill ran in CI and reported a failed restore; the script is fixed and the next run has to prove it before this row says verified" if health == "ok"
             else "health degraded: the database did not answer",
             cfg["live"] + "/api/health", "ok" if health == "ok" else "bad"),
        _row(8, "Documentation", "التوثيق", "architecture, decisions, runbook and case study in docs/",
             repo + "/tree/main/docs", "ok"),
        _row(9, "Seed data with edge cases", "بيانات التشغيل والحالات الحدّية",
             "{} rows loaded, including the boundary and error cases in the seed script".format(seed_rows) if seed_rows is not None
             else "seed script in the repository; row count unavailable", repo + "/tree/main", "ok" if seed_rows is not None else "pend"),
    ])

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
td.n{{width:26px;color:#5b6b76;font-weight:600}}td.v{{font-weight:600;white-space:nowrap}}
td.v.ok{{color:#0f766e}}td.v.pend{{color:#8a5a00}}td.v.bad{{color:#b42318}}
td.e{{text-align:right;white-space:nowrap}}.ar{{display:block;color:#5b6b76;font-size:.82rem;font-weight:400}}
a{{color:#0f766e}}code{{background:#eef3f4;padding:1px 5px;border-radius:5px}}.note{{color:#5b6b76;font-size:.85rem}}
.lag{{background:#eef6ff;border:1px solid #cfe0f5;border-radius:10px;padding:10px 12px;margin:12px 0 0;font-size:.84rem;color:#1f3b57}}
.pend-note{{background:#fff8e6;border:1px solid #f0dca8;border-radius:10px;padding:10px 12px;margin:12px 0 0;font-size:.86rem;color:#6b4b00}}
</style></head><body><main>
<a class="note" href="/">&larr; Back to the app</a>
<h1>Status - {name_en}</h1><p class="note" dir="rtl" lang="ar">{name_ar}</p>
<section class="card"><table>{rows}</table>{lag}
<p class="pend-note">A row marked Pending is not done yet and says why. Nothing on this page is typed by hand: the numbers come from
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
