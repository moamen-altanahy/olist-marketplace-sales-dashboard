"""The dashboard figures come from Postgres, and they match the published cube.

The reference here is the old file-based computation, reimplemented straight
from data/cube.json. If SQL and the file disagree for any filter combination the
test fails, so the database can never quietly drift from the published numbers.
"""
import json
import os

import pytest
from fastapi.testclient import TestClient

from app import aggregates, main as main_mod

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUBE = json.load(open(os.path.join(ROOT, "data", "cube.json"), encoding="utf-8"))

needs_db = pytest.mark.skipif(not aggregates.enabled(), reason="DATABASE_URL is not set")

MONTHS, STATES = CUBE["months"], CUBE["states"]


def reference(state="ALL", frm="", to=""):
    """The published computation, straight from the cube file."""
    a = MONTHS.index(frm) if frm in MONTHS else 0
    b = MONTHS.index(to) if to in MONTHS else len(MONTHS) - 1
    a, b = a, max(a, b)
    st = state if state in STATES else None
    ok = lambda m, s: a <= m <= b and (st is None or STATES[s] == st)  # noqa: E731

    orders = pay = dn = ds = late = rn = rs = 0
    monthly = {m: {"month": MONTHS[m], "orders": 0, "revenue": 0.0, "late": 0, "delivered": 0} for m in range(a, b + 1)}
    state_rows = {}
    for m, s, o, p, n, sm, l, rcount, rsum in CUBE["cube"]:
        if not ok(m, s):
            continue
        orders += o; pay += p; dn += n; ds += sm; late += l; rn += rcount; rs += rsum
        monthly[m]["orders"] += o; monthly[m]["late"] += l; monthly[m]["delivered"] += n
        r = state_rows.setdefault(s, {"state": STATES[s], "orders": 0, "revenue": 0.0, "late": 0, "delivered": 0})
        r["orders"] += o; r["late"] += l; r["delivered"] += n
    rev = fr = items = 0
    cat_rows = {}
    for m, s, c, r, f, it, o in CUBE["items"]:
        if not ok(m, s):
            continue
        rev += r; fr += f; items += it
        monthly[m]["revenue"] += r
        state_rows.setdefault(s, {"state": STATES[s], "orders": 0, "revenue": 0.0, "late": 0, "delivered": 0})["revenue"] += r
        cr = cat_rows.setdefault(c, {"category": CUBE["cats"][c], "revenue": 0.0, "items": 0})
        cr["revenue"] += r; cr["items"] += it
    pay_rows = {}
    for m, s, t, v, n in CUBE["pay"]:
        if ok(m, s):
            pay_rows[CUBE["ptypes"][t]] = pay_rows.get(CUBE["ptypes"][t], 0.0) + v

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


@pytest.fixture(scope="module", autouse=True)
def seeded():
    if aggregates.enabled():
        aggregates.seed()
        main_mod._DIMS["data"] = None


@needs_db
@pytest.mark.parametrize("state,frm,to", [
    ("ALL", "", ""),
    ("SP", "", ""),
    ("RJ", "2017-03", "2017-09"),
    ("ALL", "2018-01", "2018-06"),
])
def test_the_sql_view_matches_the_published_cube(state, frm, to):
    served = main_mod.compute(state, frm, to)
    expected = reference(state, frm, to)
    assert served["kpi"] == expected["kpi"]
    assert served["monthly"] == expected["monthly"]
    assert served["states"] == expected["states"]
    assert served["categories"] == expected["categories"]
    assert served["payments"] == expected["payments"]


@needs_db
def test_the_facts_are_rows_in_the_database():
    """533 order rows, 11,657 item rows and 1,612 payment rows, not arrays in a file."""
    counts = aggregates.seed()
    assert counts["orders"] == len(CUBE["cube"])
    assert counts["items"] == len(CUBE["items"])
    assert counts["payments"] == len(CUBE["pay"])


@needs_db
def test_the_api_serves_the_sql_view():
    client = TestClient(main_mod.app)
    body = client.get("/api/overview").json()
    assert body["kpi"] == reference("ALL", "", "")["kpi"]
    csv_body = client.get("/api/states.csv").text
    assert csv_body.count("\n") == len(reference("ALL", "", "")["states"]) + 1


def test_without_a_database_the_api_refuses_instead_of_reading_the_file(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(main_mod, "_DIMS", {"data": None})
    client = TestClient(main_mod.app, raise_server_exceptions=False)
    r = client.get("/api/overview")
    assert r.status_code == 503
    assert "database" in r.text.lower()
