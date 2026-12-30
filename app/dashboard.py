"""The analytics dashboard's own routes: its page, its JSON, and its star-schema export.

Nothing here touches the app's existing screens. The page lives at /dashboard, the figures come
from the three fact tables in Postgres, and every number is a SQL aggregate over them - the cube
file is only the seed.

    GET /dashboard                      the page (English by default, Arabic behind the switch)
    GET /api/dash/meta                  months, states, categories, payment types, source note
    GET /api/dash/summary               orders, deliveries, revenue and the period before it
    GET /api/dash/children              one level of the tree, with growth on the period before
    GET /api/dash/trend                 one point per month, for the profile columns
    GET /api/dash/powerbi/<table>.csv   star-schema export for Power BI Desktop
"""
import csv
import io

from fastapi import HTTPException, Query
from fastapi.responses import HTMLResponse, Response

from . import aggregates
from .dashboard_ui import PAGE

DIMS = ("state", "category", "month", "payment")


def _order_where(months_from, months_to, state=None, month=None):
    conds, args = ["month >= %s", "month <= %s"], [months_from, months_to]
    if state:
        conds.append("state = %s")
        args.append(state)
    if month:
        conds.append("month = %s")
        args.append(month)
    return " AND ".join(conds), args


def _item_where(months_from, months_to, state=None, category=None, month=None):
    conds, args = ["month >= %s", "month <= %s"], [months_from, months_to]
    if state:
        conds.append("state = %s")
        args.append(state)
    if category:
        conds.append("category = %s")
        args.append(category)
    if month:
        conds.append("month = %s")
        args.append(month)
    return " AND ".join(conds), args


def _pay_where(months_from, months_to, state=None, payment=None, month=None):
    conds, args = ["month >= %s", "month <= %s"], [months_from, months_to]
    if state:
        conds.append("state = %s")
        args.append(state)
    if payment:
        conds.append("payment_type = %s")
        args.append(payment)
    if month:
        conds.append("month = %s")
        args.append(month)
    return " AND ".join(conds), args


def _rows(sql, args):
    def run():
        con = aggregates._connect()
        try:
            with con.cursor() as cur:
                cur.execute(sql, tuple(args))
                return cur.fetchall()
        finally:
            con.close()

    return aggregates._retry(run)


def _summary(months_from, months_to, state=None, category=None, month=None, payment=None):
    ow, oa = _order_where(months_from, months_to, state, month)
    iw, ia = _item_where(months_from, months_to, state, category, month)
    order = _rows(
        "SELECT coalesce(sum(orders),0)::int AS orders, coalesce(sum(delivered),0)::int AS delivered,"
        " coalesce(sum(late),0)::int AS late, coalesce(sum(reviews),0)::int AS reviews,"
        " coalesce(sum(review_sum),0) AS review_sum"
        " FROM olist_order_fact WHERE " + ow, oa)[0]
    item = _rows(
        "SELECT coalesce(sum(revenue),0) AS revenue, coalesce(sum(items),0)::int AS items,"
        " coalesce(sum(freight),0) AS freight FROM olist_item_fact WHERE " + iw, ia)[0]
    paid = None
    if payment:
        pw, pa = _pay_where(months_from, months_to, state, payment, month)
        paid = _rows("SELECT coalesce(sum(value),0) AS value FROM olist_payment_fact WHERE " + pw, pa)[0]["value"]
    orders = int(order["orders"] or 0)
    delivered = int(order["delivered"] or 0)
    late = int(order["late"] or 0)
    revenue = float(item["revenue"] or 0)
    reviews = int(order["reviews"] or 0)
    return {
        "orders": orders,
        "delivered": delivered,
        "late": late,
        "revenue": round(revenue, 2),
        "items": int(item["items"] or 0),
        "freight": round(float(item["freight"] or 0), 2),
        "aov": round(revenue / orders, 2) if orders else 0.0,
        "delivered_pct": round(delivered / orders * 100, 2) if orders else 0.0,
        "late_rate": round(late / delivered * 100, 2) if delivered else 0.0,
        "review_avg": round(float(order["review_sum"] or 0) / reviews, 2) if reviews else 0.0,
        "payments": round(float(paid), 2) if paid is not None else None,
    }


def _level(dim, months_from, months_to, state=None, category=None, month=None, payment=None, limit=8):
    """One level of the tree: a real grouping, never a fabricated row."""
    if dim == "state":
        ow, oa = _order_where(months_from, months_to, state, month)
        iw, ia = _item_where(months_from, months_to, state, category, month)
        rows = _rows(
            "WITH o AS (SELECT state, sum(orders) AS orders, sum(delivered) AS delivered, sum(late) AS late"
            " FROM olist_order_fact WHERE " + ow + " GROUP BY state),"
            " f AS (SELECT state, sum(revenue) AS revenue FROM olist_item_fact WHERE " + iw + " GROUP BY state)"
            " SELECT COALESCE(o.state, f.state) AS key, COALESCE(o.orders,0)::int AS orders,"
            " COALESCE(o.delivered,0)::int AS delivered, COALESCE(o.late,0)::int AS late,"
            " COALESCE(f.revenue,0) AS revenue FROM o FULL JOIN f ON o.state = f.state"
            " ORDER BY COALESCE(f.revenue,0) DESC", oa + ia)
    elif dim == "category":
        iw, ia = _item_where(months_from, months_to, state, category, month)
        rows = _rows(
            "SELECT category AS key, sum(revenue) AS revenue, sum(items)::int AS items, sum(orders)::int AS orders"
            " FROM olist_item_fact WHERE " + iw + " GROUP BY category ORDER BY sum(revenue) DESC", ia)
    elif dim == "month":
        ow, oa = _order_where(months_from, months_to, state, month)
        iw, ia = _item_where(months_from, months_to, state, category, month)
        rows = _rows(
            "WITH o AS (SELECT month, sum(orders) AS orders, sum(delivered) AS delivered, sum(late) AS late"
            " FROM olist_order_fact WHERE " + ow + " GROUP BY month),"
            " f AS (SELECT month, sum(revenue) AS revenue FROM olist_item_fact WHERE " + iw + " GROUP BY month)"
            " SELECT COALESCE(o.month, f.month) AS key, COALESCE(o.orders,0)::int AS orders,"
            " COALESCE(o.delivered,0)::int AS delivered, COALESCE(o.late,0)::int AS late,"
            " COALESCE(f.revenue,0) AS revenue FROM o FULL JOIN f ON o.month = f.month ORDER BY 1", oa + ia)
    elif dim == "payment":
        pw, pa = _pay_where(months_from, months_to, state, payment, month)
        rows = _rows(
            "SELECT payment_type AS key, sum(value) AS revenue FROM olist_payment_fact WHERE " + pw +
            " GROUP BY payment_type ORDER BY sum(value) DESC", pa)
    else:
        raise HTTPException(status_code=400, detail="by must be state, category, month or payment")
    return rows


def _growth(dim, months, start, end, span, **filters):
    """The same grouping one window earlier, keyed the same way, for the change on the period."""
    if _index(months, start) - span < 0:
        return {}  # no full window before this one: growth would compare against a stub
    before = _level(dim, _step(months, start, -span), _step(months, end, -span), limit=10000, **filters)
    return {str(r["key"]): float(r["revenue"] or 0) for r in before}


def install(app):
    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard_page():
        return PAGE

    @app.get("/api/dash/meta")
    def dash_meta():
        d = aggregates.dimensions()
        raw, _cleaning, _tr = aggregates.raw_and_cleaning()
        return {
            "source": {"name": "Olist Brazilian e-commerce, public dataset",
                       "rows": raw.get("orders"), "months": len(d["month"])},
            "months": d["month"], "states": d["state"], "categories": d["category"],
            "payments": d["payment_type"],
        }

    @app.get("/api/dash/summary")
    def dash_summary(frm: str = Query(default=""), to: str = Query(default=""),
                     state: str = Query(default=""), category: str = Query(default=""),
                     month: str = Query(default=""), payment: str = Query(default="")):
        months = aggregates.dimensions()["month"]
        start, end = _window(months, frm, to)
        span = _index(months, end) - _index(months, start) + 1
        kpis = _summary(start, end, state or None, category or None, month or None, payment or None)
        before = _summary(max(months[0], _step(months, start, -span)), _step(months, end, -span),
                          state or None, category or None, month or None, payment or None)
        return {"from": start, "to": end, "span": span, "label": _label(start, end), "kpis": kpis,
                "previous": {"from": _step(months, start, -span), "to": _step(months, end, -span),
                             "revenue": before["revenue"], "orders": before["orders"],
                             "delivered_pct": before["delivered_pct"]}}

    @app.get("/api/dash/children")
    def dash_children(by: str = Query(default="state"), frm: str = Query(default=""), to: str = Query(default=""),
                      state: str = Query(default=""), category: str = Query(default=""),
                      month: str = Query(default=""), payment: str = Query(default=""),
                      limit: int = Query(default=8)):
        if by not in DIMS:
            raise HTTPException(status_code=400, detail="by must be state, category, month or payment")
        months = aggregates.dimensions()["month"]
        start, end = _window(months, frm, to)
        span = _index(months, end) - _index(months, start) + 1
        limit = max(1, min(int(limit), 60))
        filters = {"state": state or None, "category": category or None,
                   "month": month or None, "payment": payment or None}
        # a dimension cannot filter itself
        filters.pop(by, None)
        rows = _level(by, start, end, limit=limit, **filters)
        before = _growth(by, months, start, end, span, **filters)
        total = sum(float(r["revenue"] or 0) for r in rows) or 1.0
        out = []
        for r in rows:
            key = str(r["key"])
            revenue = round(float(r["revenue"] or 0), 2)
            prev = before.get(key)
            row = {
                "key": key,
                "label_en": key,
                "label_ar": key,
                "revenue": revenue,
                "share_pct": round(revenue / total * 100, 2),
                "growth_pct": round((revenue - prev) / prev * 100, 2) if prev else None,
                "prev_revenue": round(prev, 2) if prev is not None else None,
            }
            if "orders" in r.keys():
                orders = int(r["orders"] or 0)
                row["orders"] = orders
                if "delivered" in r.keys():
                    delivered = int(r["delivered"] or 0)
                    row["delivered_pct"] = round(delivered / orders * 100, 2) if orders else None
                    row["late_rate"] = round(int(r["late"] or 0) / delivered * 100, 2) if delivered else None
            out.append(row)
        if len(out) > limit:
            head, tail = out[:limit - 1], out[limit - 1:]
            rest = round(sum(r["revenue"] for r in tail), 2)
            head.append({"key": "__other__", "label_en": "Other", "label_ar": "أخرى",
                         "revenue": rest, "share_pct": round(rest / total * 100, 2),
                         "growth_pct": None, "prev_revenue": None, "orders": sum(r.get("orders", 0) for r in tail)})
            out = head
        return {"by": by, "from": start, "to": end, "rows": out}

    @app.get("/api/dash/trend")
    def dash_trend(frm: str = Query(default=""), to: str = Query(default=""), state: str = Query(default=""),
                   category: str = Query(default=""), month: str = Query(default=""),
                   payment: str = Query(default="")):
        months = aggregates.dimensions()["month"]
        start, end = _window(months, frm, to)
        rows = _level("month", start, end, state or None, category or None, None, payment or None, limit=10000)
        return {"rows": [{"period": str(r["key"]), "revenue": round(float(r["revenue"] or 0), 2),
                          "orders": int(r.get("orders") or 0),
                          "delivered_pct": round(int(r.get("delivered") or 0) / int(r["orders"]) * 100, 2)
                          if int(r.get("orders") or 0) else 0.0} for r in rows]}

    @app.get("/api/dash/powerbi/{name}.csv")
    def dash_powerbi(name: str):
        if name == "fact_orders":
            months = aggregates.dimensions()["month"]
            start, end = _window(months, "", "")
            rows = _level("state", start, end, limit=10000)
            head = ["state", "orders", "delivered", "late", "revenue"]
            body = [[r["key"], r["orders"], r["delivered"], r["late"], r["revenue"]] for r in rows]
        elif name == "dim_month":
            months = aggregates.dimensions()["month"]
            head = ["month"]
            body = [[m] for m in months]
        elif name == "dim_category":
            head = ["category"]
            body = [[c] for c in aggregates.dimensions()["category"]]
        else:
            raise HTTPException(status_code=404, detail="unknown table")
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(head)
        writer.writerows(body)
        return Response(content="\ufeff" + buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="%s.csv"' % name})


def _index(months, value):
    try:
        return months.index(value)
    except ValueError:
        return 0


def _step(months, value, delta):
    i = _index(months, value) + delta
    return months[max(0, min(len(months) - 1, i))]


def _window(months, frm, to):
    start = frm if frm in months else months[0]
    end = to if to in months else months[-1]
    if _index(months, start) > _index(months, end):
        start, end = end, start
    return start, end


def _label(start, end):
    return start if start == end else "%s to %s" % (start, end)
