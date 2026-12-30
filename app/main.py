"""Live API: Olist marketplace sales (Brazil), served from the cube built by pipeline.py."""
import csv
import io
import json
import logging
import os

from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from pydantic import BaseModel

from . import aggregates, audit, dashboard, demo_page, errors, hardening, limits, observability as obs, state_notes, whats_new
from . import status_page as status_page_mod
from .ui import PAGE
from pathlib import Path

log = logging.getLogger("olist.sales")

_DIMS = {"data": None}


def dims():
    """Months, states, categories and payment types come from the database, not a file."""
    if _DIMS["data"] is None:
        if not aggregates.enabled():
            raise HTTPException(503, "database not configured")
        aggregates.ensure_seeded()
        _DIMS["data"] = aggregates.dimensions()
    return _DIMS["data"]


def months_list():
    return dims()["month"]


def states_list():
    return dims()["state"]

app = FastAPI(title="Olist marketplace", docs_url="/docs", redoc_url=None)

# The dashboard's browser code is TypeScript compiled to app/static; the page loads it as a module.
_STATIC = Path(__file__).resolve().parent / "static"
if _STATIC.is_dir():
    app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")
app.add_middleware(hardening.Hardening)


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    """One JSON answer for an unexpected failure, with an id the log also carries."""
    rid = getattr(request.state, "request_id", hardening.new_id())
    log.exception("unhandled error request_id=%s path=%s", rid, request.url.path)
    return JSONResponse(
        {"detail": "server error; reference %s" % rid, "code": "server_error", "request_id": rid},
        status_code=500,
    )

def _csv(name, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=" + name})


def span(frm, to):
    MONTHS = months_list()
    a = MONTHS.index(frm) if frm in MONTHS else 0
    b = MONTHS.index(to) if to in MONTHS else len(MONTHS) - 1
    return a, max(a, b)


def sel(state):
    return state if state in states_list() else None


_CACHE = {}
_CACHE_MAX = 256


def compute_cached(state, frm, to):
    """The cube is read once at start-up, so a filter combination is built once."""
    key = (state, frm, to)
    if key in _CACHE:
        return _CACHE[key]
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.clear()
    value = compute(state, frm, to)
    _CACHE[key] = value
    return value


def check_filters(state, frm, to):
    """Refuse a filter that matches nothing instead of quietly widening it."""
    MONTHS = months_list()
    if state != "ALL" and state not in states_list():
        raise HTTPException(400, "unknown state; use ALL or one of: " + ", ".join(states_list()))
    for label, value in (("frm", frm), ("to", to)):
        if value and value not in MONTHS:
            raise HTTPException(
                400, "unknown month in %s; use YYYY-MM from %s to %s" % (label, MONTHS[0], MONTHS[-1])
            )


def compute(state, frm, to):
    """One filtered view of the marketplace, every figure a SQL aggregate."""
    MONTHS = months_list()
    a, b = span(frm, to)
    st = sel(state)
    agg = aggregates.aggregate(MONTHS[a], MONTHS[b], st)

    k = agg["kpi"]
    it = agg["items"]
    orders = k["orders"]
    rev = float(it["revenue"])
    delivered = k["delivered"]
    reviews = k["reviews"]
    kpi = {
        "orders": orders,
        "item_revenue": round(rev, 2),
        "freight": round(float(it["freight"]), 2),
        "items": it["items"],
        "avg_order_value": round(rev / orders, 2) if orders else None,
        "payments": round(float(k["payments"]), 2),
        "late_rate": round(k["late"] / delivered, 4) if delivered else None,
        "avg_delivery_days": round(float(k["delivery_days_sum"]) / delivered, 1) if delivered else None,
        "avg_review": round(float(k["review_sum"]) / reviews, 2) if reviews else None,
        "from": MONTHS[a], "to": MONTHS[b], "state": st or "ALL",
    }

    by_month = {r["month"]: r for r in agg["monthly"]}
    monthly = []
    for i in range(a, b + 1):
        month = MONTHS[i]
        row = by_month.get(month)
        monthly.append({"month": month,
                        "orders": row["orders"] if row else 0,
                        "revenue": round(float(row["revenue"]), 2) if row else 0.0,
                        "late": row["late"] if row else 0,
                        "delivered": row["delivered"] if row else 0})

    state_rows = []
    for r in agg["states"]:
        state_rows.append({"state": r["state"], "orders": r["orders"], "revenue": round(float(r["revenue"]), 2),
                           "late": r["late"], "delivered": r["delivered"],
                           "late_rate": round(r["late"] / r["delivered"], 4) if r["delivered"] else None})
    state_rows.sort(key=lambda r: -r["revenue"])

    cat_rows = [{"category": r["category"], "revenue": round(float(r["revenue"]), 2), "items": r["items"]}
                for r in agg["categories"]]

    pay_rows = [{"type": r["payment_type"], "value": round(float(r["value"]), 2)} for r in agg["payments"]]

    return {"kpi": kpi, "monthly": monthly, "states": state_rows, "categories": cat_rows, "payments": pay_rows}


def _db_check():
    """The dependency this deployment has: the database behind the page and the notes."""
    if not state_notes.enabled():
        raise RuntimeError("DATABASE_URL is not set")
    state_notes.init()
    aggregates.ensure_seeded()



def _scalar(sql: str):
    """One number out of the database, for the status page's evidence rows."""
    with __import__("psycopg").connect(os.environ["DATABASE_URL"]) as conn:
        row = conn.execute(sql).fetchone()
    return int(row[0]) if row else None


class ErrorReport(BaseModel):
    message: str | None = None
    stack: str | None = None
    url: str | None = None
    requestId: str | None = None


@app.get("/api/errors/summary")
def errors_summary():
    """How many errors arrived in the last day, read from the database."""
    try:
        return {"count": errors.count_24h()}
    except Exception:  # noqa: BLE001 - the answer says the count is unavailable
        return {"count": None}


@app.post("/api/errors")
def report_error(body: ErrorReport, request: Request):
    """A browser error report. Stored in this project's own database, not a third party."""
    if not body.message:
        raise HTTPException(400, "message is required")
    try:
        errors.record(body.message, body.stack, body.url, request.headers.get("user-agent"), body.requestId)
    except Exception:  # noqa: BLE001 - a failed report must not fail the page that sent it
        return JSONResponse({"stored": False}, status_code=202)
    return JSONResponse({"stored": True}, status_code=202)

@app.get("/api/limits")
def api_limits():
    """The limits the app enforces: from the database when it is seeded, from configuration otherwise."""
    return limits.all()


STATUS_CFG = {
    "name_en": "Olist Marketplace Sales Dashboard",
    "name_ar": "\u062a\u062d\u0644\u064a\u0644 \u0645\u0628\u064a\u0639\u0627\u062a \u0633\u0648\u0642 \u0623\u0648\u0644\u064a\u0633\u062a",
    "repo": "https://github.com/moamen-altanahy/olist-marketplace-sales-dashboard",
    "live": os.environ.get("LIVE_URL", ""),
    "staging": os.environ.get("STAGING_URL", ""),
    "data_path": "/api/overview",
    "cache_text": "cache: the aggregate payload is loaded once per process and reused by every request",
    "audit_text": "admin key on the state-notes write route, write rate limit",
    "index_query": lambda: _scalar("select count(*) from pg_indexes where schemaname = 'public'"),
    "errors_query": lambda: errors.count_24h(),
    "db_check": _db_check,
    "seed_query": lambda: __import__("psycopg").connect(os.environ["DATABASE_URL"]).execute(
        "select (select count(*) from olist_state_notes)::int + (select count(*) from olist_order_fact)::int").fetchone()[0],
}


@app.get("/status", response_class=HTMLResponse)
def status_page():
    return HTMLResponse(status_page_mod.render(STATUS_CFG))


@app.get("/demo", response_class=HTMLResponse)
def demo_page_route():
    return HTMLResponse(demo_page.render(STATUS_CFG))

@app.get("/demo/video")
def demo_video():
    """The walkthrough recording that lives in this repo, served by the app itself.

    The deployment's static output is not served, so the app has to answer the route; the file is
    put in the build by includeFiles in vercel.json.
    """
    from pathlib import Path

    from fastapi.responses import FileResponse

    recording = Path(__file__).resolve().parents[1] / "docs" / "walkthrough-video.mp4"
    if not recording.exists():
        raise HTTPException(status_code=404, detail="the recording is not in this build")
    return FileResponse(str(recording), media_type="video/mp4",
                        headers={"Cache-Control": "public, max-age=300"})



@app.get("/api/ops/status")
def ops_status():
    return obs.status_answer("olist", _db_check, errors_count=errors.count_24h)


CORS_ORIGIN = "https://moamen-altanahy.github.io"


@app.get("/status.json")
def status_json():
    """The same numbers the status page shows, as JSON.

    The portfolio reads this at request time, so the numbers cannot drift from the run that
    produced them. It is public and carries no secret; the browser only needs the origin allowed.
    """
    # No database call here on purpose: this file is read on every portfolio page view, and its
    # numbers are the CI record committed in status.json, not a live query. A reader who wants the
    # live check can ask /api/health, which is where it belongs.
    record = obs.ci_status()
    # The record itself at the top level, so a reader that opens this URL finds coverage, load and
    # staging where the file puts them instead of behind an extra key. "ci" stays as the same
    # object for anything already reading it that way.
    body = dict(record)
    body["app"] = "olist"
    body["ci"] = record
    body["live"] = {"note": "served from the committed CI record; /api/health runs the live check"}
    return JSONResponse(body, headers={"Access-Control-Allow-Origin": CORS_ORIGIN, "Vary": "Origin"})


# The page is public and its numbers are a published cube; the shell changes only when the data
# does. A minute of cache keeps repeat visits from waking the database for the same eleven kilobytes.
PAGE_CACHE = "public, max-age=60, stale-while-revalidate=300"


@app.get("/", response_class=HTMLResponse)
def home():
    page = PAGE.replace("{states}", "".join("<option>%s</option>" % x for x in states_list()))
    return HTMLResponse(page.replace("</body>", whats_new.BADGE + "</body>"), headers={"Cache-Control": PAGE_CACHE})


@app.get("/api/health")
def health(request: Request):
    """A health answer that checks the database instead of claiming to be fine."""
    extra = set()
    try:
        raw, _cleaning, _tr = aggregates.raw_and_cleaning()
        extra = {("orders", raw.get("orders"))}
    except Exception:
        pass
    body, code = obs.health_answer("olist", _db_check, extra)
    return JSONResponse(body, status_code=code)


def _health_body():
    try:
        raw, _cleaning, _tr = aggregates.raw_and_cleaning()
        d = dims()
        return {"ok": True, "orders": raw.get("orders"), "states": len(d["state"]),
                "categories": len(d["category"]), "dataset": "Olist Brazilian E-Commerce"}
    except Exception:
        return {"ok": False, "dataset": "Olist Brazilian E-Commerce"}


dashboard.install(app)


@app.get("/api/meta")
def meta(request: Request):
    d = dims()
    return hardening.cached_json(request, {"months": d["month"], "states": d["state"]}, max_age=300)


@app.get("/api/overview")
def overview(request: Request, state: str = Query(default="ALL"), frm: str = Query(default=""),
             to: str = Query(default="")):
    check_filters(state, frm, to)
    return hardening.cached_json(request, compute_cached(state, frm, to))


@app.get("/api/states.csv")
def states_csv(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    check_filters(state, frm, to)
    r = compute_cached(state, frm, to)["states"]
    return _csv("states.csv", ["state", "orders", "item_revenue", "late_deliveries", "delivered", "late_rate"],
                [[x["state"], x["orders"], x["revenue"], x["late"], x["delivered"], x["late_rate"]] for x in r])


@app.get("/api/categories.csv")
def categories_csv(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    check_filters(state, frm, to)
    r = compute_cached(state, frm, to)["categories"]
    return _csv("categories.csv", ["category", "item_revenue", "items"], [[x["category"], x["revenue"], x["items"]] for x in r])


@app.get("/api/monthly.csv")
def monthly_csv(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    check_filters(state, frm, to)
    r = compute_cached(state, frm, to)["monthly"]
    return _csv("monthly.csv", ["month", "orders", "item_revenue", "delivered", "late"],
                [[x["month"], x["orders"], x["revenue"], x["delivered"], x["late"]] for x in r])




class NoteIn(BaseModel):
    state: str
    body: str


def _with_state(row):
    """A note carries the state's all-time totals, computed by SQL."""
    out = dict(row)
    totals = aggregates.state_totals().get(row["state"], {})
    out["orders"] = totals.get("orders", 0)
    out["revenue"] = round(totals.get("revenue", 0.0), 2)
    return out


@app.get("/api/state-notes")
def get_state_notes():
    if not state_notes.enabled():
        raise HTTPException(503, "database not configured")
    return {"notes": [_with_state(r) for r in state_notes.list_notes()]}


@app.post("/api/state-notes", status_code=201)
def post_state_note(n: NoteIn, request: Request):
    ok, retry_after = hardening.limiter.allow("note:" + hardening.client_key(request), 10, 600)
    if not ok:
        raise HTTPException(
            429,
            "too many notes from this client; try again in %d seconds" % retry_after,
            headers={"Retry-After": str(retry_after)},
        )
    if not state_notes.enabled():
        raise HTTPException(503, "database not configured")
    if n.state not in states_list():
        raise HTTPException(400, "unknown state")
    body = " ".join(n.body.split())
    if len(body) < 3 or len(body) > state_notes.NOTE_MAX:
        raise HTTPException(400, "note must be 3 to %d characters" % state_notes.NOTE_MAX)
    # Spam guard on a public form: links and identical copies are refused, and the rule is stated on
    # the form so a person is never surprised by it.
    lowered = body.lower()
    if "http://" in lowered or "https://" in lowered or "www." in lowered:
        raise HTTPException(400, "links are not accepted in a note")
    if body in state_notes.recent_bodies():
        raise HTTPException(409, "that exact note is already the most recent one; identical text is refused")
    row = state_notes.add_note(n.state, body)
    if row is None:
        raise HTTPException(429, "note limit reached")
    audit.record(request, "create", "state_note", row.get("id"), {"state": n.state})
    return _with_state(row)


@app.post("/api/state-notes/{note_id}/hide")
def hide_note(note_id: int, request: Request):
    """Moderation. Admin key only; the row and its audit trail stay."""
    if not audit.is_admin(request):
        raise HTTPException(401, "moderation is admin only (X-Admin-Key)")
    row = state_notes.set_hidden(note_id, True)
    if row is None:
        raise HTTPException(404, "no note with that id")
    audit.record(request, "hide", "state_note", note_id)
    return row


@app.delete("/api/state-notes/{note_id}")
def delete_note(note_id: int, request: Request):
    """Remove a note outright. Admin key only; the audit log keeps the record of the delete."""
    if not audit.is_admin(request):
        raise HTTPException(401, "deleting a note is admin only (X-Admin-Key)")
    row = state_notes.delete(note_id)
    if row is None:
        raise HTTPException(404, "no note with that id")
    audit.record(request, "delete", "state_note", note_id)
    return row


@app.get("/api/audit")
def get_audit(request: Request):
    if not audit.is_admin(request):
        raise HTTPException(401, "audit log is admin only (X-Admin-Key)")
    return {"entries": audit.entries()}


@app.get("/api/audit/summary")
def get_audit_summary():
    """Public and redacted: every write is recorded, and here is the last one.

    The full log stays behind the admin key; this is the part a stranger can check without it.
    """
    return audit.summary()
