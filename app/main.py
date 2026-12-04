"""Live API: Olist marketplace sales (Brazil), served from the cube built by pipeline.py."""
import csv
import io
import json
import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response

from pydantic import BaseModel

from . import state_notes
from .ui import PAGE

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cube.json")
with open(DATA, encoding="utf-8") as fh:
    D = json.load(fh)
MONTHS, STATES, CATS, PTYPES = D["months"], D["states"], D["cats"], D["ptypes"]

app = FastAPI(title="Olist marketplace", docs_url="/docs", redoc_url=None)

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
    return PAGE


@app.get("/api/health")
def health():
    return {"ok": True, "orders": D["raw"]["orders"], "states": len(STATES), "categories": len(CATS), "dataset": "Olist Brazilian E-Commerce"}


@app.get("/api/meta")
def meta():
    return {"months": MONTHS, "states": STATES}


@app.get("/api/overview")
def overview(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    return compute(state, frm, to)


@app.get("/api/states.csv")
def states_csv(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    r = compute(state, frm, to)["states"]
    return _csv("states.csv", ["state", "orders", "item_revenue", "late_deliveries", "delivered", "late_rate"],
                [[x["state"], x["orders"], x["revenue"], x["late"], x["delivered"], x["late_rate"]] for x in r])


@app.get("/api/categories.csv")
def categories_csv(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    r = compute(state, frm, to)["categories"]
    return _csv("categories.csv", ["category", "item_revenue", "items"], [[x["category"], x["revenue"], x["items"]] for x in r])


@app.get("/api/monthly.csv")
def monthly_csv(state: str = Query(default="ALL"), frm: str = Query(default=""), to: str = Query(default="")):
    r = compute(state, frm, to)["monthly"]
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
def post_state_note(n: NoteIn):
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
