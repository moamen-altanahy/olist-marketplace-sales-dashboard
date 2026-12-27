"""The guided demo, served by the app at /demo.

Every button sends a real request to the live API and prints the real answer. The probes are the
cases a company tests before trusting an app: a permission refusal, invalid input, the boundary
values, a duplicate, an empty result, a write that is rolled back, and the health check. Every probe
is a request the API is supposed to refuse, or a read of what is already stored, so pressing all of
them leaves no data behind.
"""

BANNER = (
    "<b>This is a guided demo, not the product.</b> Each button sends a real request to the live API "
    "and prints the real answer. Every probe is a request the API is supposed to refuse, or a read of "
    "what is already stored, so pressing all of them leaves no data behind."
)

PROBES = [
    {
        "id": "permission",
        "title": "1. A permission refusal",
        "note": "The audit log needs an admin key. Called without it, the API refuses with 401.",
        "js": "show('permission', await call('/api/audit'));",
    },
    {
        "id": "validation",
        "title": "2. Invalid input",
        "note": "A note on a state that is not in the data. The API refuses it with 400 and says which field is wrong.",
        "js": "show('validation', await call('/api/state-notes', { method: 'POST', body: JSON.stringify({ state: 'ZZ', body: 'hello' }) }));",
    },
    {
        "id": "boundary",
        "title": "3. The boundary values and the company limits",
        "note": "A note two characters long, then one far longer than the limit. Both are refused, and the limits that cause the refusals are printed from the database.",
        "js": "{\n      const limits = await (await fetch('/api/limits')).json();\n      const short = await call('/api/state-notes', { method: 'POST', body: JSON.stringify({ state: 'SP', body: 'ab' }) });\n      const long = await call('/api/state-notes', { method: 'POST', body: JSON.stringify({ state: 'SP', body: 'x'.repeat(5000) }) });\n      show('boundary', 'the limits the app enforces:\\n' + JSON.stringify(limits, null, 2) + '\\n\\ntwo characters -> ' + short + '\\nfive thousand characters -> ' + long);\n    }",
    },
    {
        "id": "duplicate",
        "title": "4. A duplicate",
        "note": "The same note twice is accepted twice, on purpose: the notes are a log, not a set. The count shows both.",
        "js": "{\n      const state = 'SP';\n      const body = 'duplicate probe ' + Date.now();\n      const first = await call('/api/state-notes', { method: 'POST', body: JSON.stringify({ state, body }) });\n      const second = await call('/api/state-notes', { method: 'POST', body: JSON.stringify({ state, body }) });\n      const after = await (await fetch('/api/state-notes?state=' + state)).json();\n      show('duplicate', 'first:  ' + first.split('\\n')[0] + '\\nsecond: ' + second.split('\\n')[0] + '\\nnotes now on this state: ' + (after.notes || []).length);\n    }",
    },
    {
        "id": "empty",
        "title": "5. An empty result",
        "note": "A state with no notes answers 200 with an empty list, not an error and not an invented row.",
        "js": "show('empty', await call('/api/state-notes?state=AC'));",
    },
    {
        "id": "rollback",
        "title": "6. A write that is refused leaves nothing behind",
        "note": "Counts the notes, sends one the API must refuse, counts again. The two counts are the same.",
        "js": "{\n      const state = 'SP';\n      const before = await (await fetch('/api/state-notes?state=' + state)).json();\n      const refused = await call('/api/state-notes', { method: 'POST', body: JSON.stringify({ state: 'ZZ', body: 'x' }) });\n      const after = await (await fetch('/api/state-notes?state=' + state)).json();\n      show('rollback', 'before: ' + (before.notes || []).length + ' notes\\nrefused: ' + refused.split('\\n')[0] + '\\nafter:  ' + (after.notes || []).length + ' notes\\nunchanged: ' + ((before.notes || []).length === (after.notes || []).length));\n    }",
    },
    {
        "id": "health",
        "title": "7. Monitoring",
        "note": "The health check that reads the database, and the status page with the CI numbers.",
        "js": "show('health', await call('/api/health'));",
    },
    {
        "id": "audit",
        "title": "8. The audit log records every write",
        "note": "A public, redacted count of the writes that are recorded and the last one. The full log, with the actor and the IP, needs the admin key.",
        "js": "show('audit', await call('/api/audit/summary'));",
    },
]

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Guided demo - __NAME__</title><style>
body{margin:0;background:#f7fafb;color:#14212b;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Arial,sans-serif}
main{max-width:880px;margin:0 auto;padding:28px 18px 60px}h1{font-size:1.45rem;margin:0 0 4px}
.banner{background:#fff4d6;border:1px solid #efd79a;border-radius:12px;padding:12px 14px;margin:14px 0 18px;color:#6b4b00}
.card{background:#fff;border:1px solid #dfe7ea;border-radius:14px;padding:16px 18px;margin:0 0 14px}
.card h2{font-size:1.05rem;margin:0 0 6px}
button{font:inherit;padding:8px 14px;border-radius:9px;border:1px solid #0f766e;background:#0f766e;color:#fff;cursor:pointer}
button[disabled]{opacity:.6;cursor:default}
pre{background:#0f172a;color:#d7e3ea;padding:12px;border-radius:10px;overflow:auto;font-size:.84rem}
code{background:#eef3f4;padding:1px 5px;border-radius:5px}.note{color:#5b6b76;font-size:.85rem}a{color:#0f766e}
</style></head><body><main>
<a class="note" href="/">&larr; Back to the app</a>
<h1>Guided demo - __NAME__</h1>
<p class="note" dir="rtl" lang="ar">__NAME_AR__</p>
<div class="banner">__BANNER__</div>
__CARDS__
<p class="note">__LINKS__</p>
<script>
function show(id, text) { document.getElementById('out-' + id).textContent = text; }
async function call(path, options) {
  const res = await fetch(path, Object.assign({ headers: { 'Content-Type': 'application/json' } }, options || {}));
  const body = await res.text();
  return res.status + ' ' + res.statusText + (res.headers.get('retry-after') ? ' (Retry-After ' + res.headers.get('retry-after') + ')' : '') + '\\n' + body.slice(0, 700);
}
const RUNNERS = [__RUNNERS__];
document.querySelectorAll('button[data-probe]').forEach(function (b) {
  b.addEventListener('click', async function () {
    const which = b.dataset.probe;
    b.disabled = true;
    try {
      const runner = RUNNERS.find(function (p) { return p.id === which; });
      await runner.run();
    } catch (e) { show(which, 'request failed: ' + e.message); }
    b.disabled = false;
  });
});
</script>
</main></body></html>"""


def render(cfg):
    name = cfg.get("name_en", "Guided demo")
    repo = cfg.get("repo", "")
    cards = "".join(
        '<section class="card"><h2>{}</h2>\n<p class="note">{}</p>'
        '<button data-probe="{}">Try it</button> <pre id="out-{}">not run yet</pre></section>\n'.format(
            p["title"], p["note"], p["id"], p["id"])
        for p in PROBES
    )
    links = '<a href="/status">Status page</a>'
    if repo:
        links += ' &middot; <a href="{}/tree/main/docs" rel="noopener">Documentation</a> &middot; <a href="{}/blob/main/docs/CASE-STUDY.md" rel="noopener">Case study</a>'.format(repo, repo)
    runners = ",\n".join("{{ id: '{}', run: async function () {{ {} }} }}".format(p["id"], p["js"]) for p in PROBES)
    page = PAGE
    page = page.replace("__NAME__", name).replace("__NAME_AR__", cfg.get("name_ar", ""))
    page = page.replace("__BANNER__", BANNER).replace("__CARDS__", cards).replace("__LINKS__", links)
    page = page.replace("__RUNNERS__", runners)
    return page
