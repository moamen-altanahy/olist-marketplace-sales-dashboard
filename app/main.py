"""Live API: Olist marketplace sales (Brazil), served from the cube built by pipeline.py."""
import csv
import io
import json
import logging
import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from pydantic import BaseModel

from . import hardening, state_notes, whats_new
from .ui import PAGE

log = logging.getLogger("olist.sales")

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cube.json")
with open(DATA, encoding="utf-8") as fh:
    D = json.load(fh)
MONTHS, STATES, CATS, PTYPES = D["months"], D["states"], D["cats"], D["ptypes"]

app = FastAPI(title="Olist marketplace", docs_url="/docs", redoc_url=None)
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
    a = MONTHS.index(frm) if frm in MONTHS else 0
    b = MONTHS.index(to) if to in MONTHS else len(MONTHS) - 1
    return a, max(a, b)


def sel(state):
    return state if state in STATES else None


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
    if state != "ALL" and state not in STATES:
        raise HTTPException(400, "unknown state; use ALL or one of: " + ", ".join(STATES))
    for label, value in (("frm", frm), ("to", to)):
        if value and value not in MONTHS:
            raise HTTPException(
                400, "unknown month in %s; use YYYY-MM from %s to %s" % (label, MONTHS[0], MONTHS[-1])
            )


def compute(state, frm, to):
    a, b = span(frm, to)
    st = sel(state)
    ok = lambda m, s: a <= m <= b and (st is None or STATES[s] == st)
    orders = pay = dn = ds = late = rn = rs = 0
    monthly = {m: {"month": MONTHS[m], "orders": 0, "revenue": 0.0, "late": 0, "delivered": 0} for m in range(a, b + 1)}
    state_rows = {}
    for m, s, o, p, n, sm, l, rcount, rsum in D["cube"]:
        if not ok(m, s):
            continue
        orders += o; pay += p; dn += n; ds += sm; late += l; rn += rcount; rs += rsum
        monthly[m]["orders"] += o; monthly[m]["late"] += l; monthly[m]["delivered"] += n
        r = state_rows.setdefault(s, {"state": STATES[s], "orders": 0, "revenue": 0.0, "late": 0, "delivered": 0})
        r["orders"] += o; r["late"] += l; r["delivered"] += n
    rev = fr = items = 0
    cat_rows = {}
    for m, s, c, r, f, it, o in D["items"]:
        if not ok(m, s):
            continue
        rev += r; fr += f; items += it
        monthly[m]["revenue"] += r
        state_rows.setdefault(s, {"state": STATES[s], "orders": 0, "revenue": 0.0, "late": 0, "delivered": 0})["revenue"] += r
        cr = cat_rows.setdefault(c, {"category": CATS[c], "revenue": 0.0, "items": 0})
        cr["revenue"] += r; cr["items"] += it
    pay_rows = {}
    for m, s, t, v, n in D["pay"]:
        if ok(m, s):
            pay_rows[PTYPES[t]] = pay_rows.get(PTYPES[t], 0.0) + v
    kpi = {"orders": orders, "item_revenue": round(rev, 2), "freight": round(fr, 2), "items": items,
           "avg_order_value": round(rev / orders, 2) if orders else None, "payments": round(pay, 2),
           "late_rate": round(late / dn, 4) if dn else None,
           "avg_delivery_days": round(ds / dn, 1) if dn else None,
           "avg_review": round(rs / rn, 2) if rn else None,
           "from": MONTHS[a], "to": MONTHS[b], "state": st or "ALL"}
    for v in monthly.values():
        v["revenue"] = round(v["revenue"], 2)
    for v in state_rows.values():
        v["revenue"] = round(v["revenue"], 2)
        v["late_rate"] = round(v["late"] / v["delivered"], 4) if v["delivered"] else None
    for v in cat_rows.values():
        v["revenue"] = round(v["revenue"], 2)
    return {"kpi": kpi,
            "monthly": [monthly[k] for k in sorted(monthly)],
            "states": sorted(state_rows.values(), key=lambda r: -r["revenue"]),
            "categories": sorted(cat_rows.values(), key=lambda r: -r["revenue"]),
            "payments": [{"type": k, "value": round(v, 2)} for k, v in sorted(pay_rows.items(), key=lambda kv: -kv[1])]}


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE.replace("</body>", whats_new.BADGE + "</body>")


@app.get("/api/health")
def health(request: Request):
    return hardening.cached_json(
        request,
        {"ok": True, "orders": D["raw"]["orders"], "states": len(STATES),
         "categories": len(CATS), "dataset": "Olist Brazilian E-Commerce"},
        max_age=300,
    )


@app.get("/api/meta")
def meta(request: Request):
    return hardening.cached_json(request, {"months": MONTHS, "states": STATES}, max_age=300)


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


STATE_ORDERS = {}
STATE_REVENUE = {}
for _m, _s, _o, _p, _n, _sm, _l, _rc, _rs in D["cube"]:
    STATE_ORDERS[STATES[_s]] = STATE_ORDERS.get(STATES[_s], 0) + _o
for _m, _s, _c, _r, _f, _it, _o in D["items"]:
    STATE_REVENUE[STATES[_s]] = STATE_REVENUE.get(STATES[_s], 0.0) + _r
PAGE = PAGE.replace("{states}", "".join("<option>%s</option>" % s_ for s_ in STATES))


class NoteIn(BaseModel):
    state: str
    body: str


def _with_state(row):
    out = dict(row)
    out["orders"] = STATE_ORDERS.get(row["state"], 0)
    out["revenue"] = round(STATE_REVENUE.get(row["state"], 0.0), 2)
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
    if n.state not in STATES:
        raise HTTPException(400, "unknown state")
    body = " ".join(n.body.split())
    if len(body) < 3 or len(body) > state_notes.NOTE_MAX:
        raise HTTPException(400, "note must be 3 to %d characters" % state_notes.NOTE_MAX)
    row = state_notes.add_note(n.state, body)
    if row is None:
        raise HTTPException(429, "note limit reached")
    return _with_state(row)
