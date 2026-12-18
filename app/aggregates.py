"""The dashboard's figures, served from Postgres.

Three fact tables hold the published cube: orders per month and state, item
revenue per month, state and category, and payments per month, state and type.
The dashboard's filters become WHERE clauses and its totals become aggregates;
data/cube.json is only the seed.
"""
import csv
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUBE = os.path.join(ROOT, "data", "cube.json")
TRANSLATION = os.path.join(ROOT, "data", "product_category_name_translation.csv")

TABLES = ("olist_order_fact", "olist_item_fact", "olist_payment_fact", "olist_dimension", "olist_meta")

DDL = (
    """CREATE TABLE IF NOT EXISTS olist_order_fact (
        month TEXT NOT NULL,
        state TEXT NOT NULL,
        orders INTEGER NOT NULL,
        payments NUMERIC(14,2) NOT NULL,
        delivered INTEGER NOT NULL,
        delivery_days_sum NUMERIC(14,2) NOT NULL,
        late INTEGER NOT NULL,
        reviews INTEGER NOT NULL,
        review_sum NUMERIC(14,2) NOT NULL,
        PRIMARY KEY (month, state))""",
    """CREATE TABLE IF NOT EXISTS olist_item_fact (
        month TEXT NOT NULL,
        state TEXT NOT NULL,
        category TEXT NOT NULL,
        revenue NUMERIC(14,2) NOT NULL,
        freight NUMERIC(14,2) NOT NULL,
        items INTEGER NOT NULL,
        orders INTEGER NOT NULL,
        PRIMARY KEY (month, state, category))""",
    """CREATE TABLE IF NOT EXISTS olist_payment_fact (
        month TEXT NOT NULL,
        state TEXT NOT NULL,
        payment_type TEXT NOT NULL,
        value NUMERIC(14,2) NOT NULL,
        n INTEGER NOT NULL,
        PRIMARY KEY (month, state, payment_type))""",
    """CREATE TABLE IF NOT EXISTS olist_dimension (
        kind TEXT NOT NULL,
        idx INTEGER NOT NULL,
        label TEXT NOT NULL,
        PRIMARY KEY (kind, idx))""",
    """CREATE TABLE IF NOT EXISTS olist_meta (
        key TEXT PRIMARY KEY,
        value JSONB NOT NULL)""",
)

_ready = False


def enabled():
    return os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql://"))


def _connect():
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=10)


def _retry(fn, attempts=3):
    import psycopg
    last = None
    for i in range(attempts):
        try:
            return fn()
        except psycopg.OperationalError as exc:
            last = exc
            time.sleep(0.7 * (i + 1))
    raise last


def init():
    global _ready
    if _ready:
        return

    def run():
        con = _connect()
        try:
            for stmt in DDL:
                con.execute(stmt)
            con.commit()
        finally:
            con.close()

    _retry(run)
    _ready = True


def is_seeded():
    init()

    def run():
        con = _connect()
        try:
            return con.execute("SELECT count(*)::int AS n FROM olist_order_fact").fetchone()["n"] > 0
        finally:
            con.close()

    return _retry(run)


def _translation():
    """The category slugs in the cube are the English names already; the CSV keeps the mapping honest."""
    out = {}
    if os.path.exists(TRANSLATION):
        # the file carries a byte-order mark on its first header
        with open(TRANSLATION, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                out[row["product_category_name"]] = row["product_category_name_english"]
    return out


def _build_rows():
    cube = json.load(open(CUBE, encoding="utf-8"))
    months, states, cats, ptypes = cube["months"], cube["states"], cube["cats"], cube["ptypes"]

    order_rows = [(months[m], states[s], o, p, n, sm, l, rc, rs)
                  for m, s, o, p, n, sm, l, rc, rs in cube["cube"]]
    item_rows = [(months[m], states[s], cats[c], r, f, it, o)
                 for m, s, c, r, f, it, o in cube["items"]]
    payment_rows = [(months[m], states[s], ptypes[t], v, n)
                    for m, s, t, v, n in cube["pay"]]

    dims = [("month", i, m) for i, m in enumerate(months)]
    dims += [("state", i, s) for i, s in enumerate(states)]
    dims += [("category", i, c) for i, c in enumerate(cats)]
    dims += [("payment_type", i, p) for i, p in enumerate(ptypes)]

    meta = {"raw": cube["raw"], "cleaning": cube["cleaning"], "translation": _translation()}
    return {"orders": order_rows, "items": item_rows, "payments": payment_rows, "dims": dims}, meta


def _seed_into(con, rows, meta):
    with con.cursor() as cur:
        cur.execute("TRUNCATE " + ", ".join(TABLES))
        cur.executemany("INSERT INTO olist_order_fact (month, state, orders, payments, delivered, "
                        "delivery_days_sum, late, reviews, review_sum) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        rows["orders"])
        cur.executemany("INSERT INTO olist_item_fact (month, state, category, revenue, freight, items, orders) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s)", rows["items"])
        cur.executemany("INSERT INTO olist_payment_fact (month, state, payment_type, value, n) "
                        "VALUES (%s,%s,%s,%s,%s)", rows["payments"])
        cur.executemany("INSERT INTO olist_dimension (kind, idx, label) VALUES (%s,%s,%s)", rows["dims"])
        cur.executemany("INSERT INTO olist_meta (key, value) VALUES (%s, %s::jsonb)",
                        [(k, json.dumps(v)) for k, v in meta.items()])


def seed():
    init()
    rows, meta = _build_rows()

    def run():
        con = _connect()
        try:
            _seed_into(con, rows, meta)
            con.commit()
        finally:
            con.close()

    _retry(run)
    return {k: len(v) for k, v in rows.items()}


def ensure_seeded():
    """A fresh database fills itself once, under a lock so two cold starts cannot race."""
    if is_seeded():
        return False
    rows, meta = _build_rows()

    def run():
        con = _connect()
        try:
            con.execute("SELECT pg_advisory_lock(%s)", (918273648,))
            try:
                if con.execute("SELECT count(*)::int AS n FROM olist_order_fact").fetchone()["n"]:
                    return False
                _seed_into(con, rows, meta)
                con.commit()
                return True
            finally:
                con.execute("SELECT pg_advisory_unlock(%s)", (918273648,))
                con.commit()
        finally:
            con.close()

    return _retry(run)


def _rows(con, sql, args=None):
    with con.cursor() as cur:
        cur.execute(sql, args or ())
        return cur.fetchall()


def dimensions():
    """Months, states, categories and payment types, in the order the cube published them."""
    init()

    def run():
        con = _connect()
        try:
            out = {}
            for kind in ("month", "state", "category", "payment_type"):
                out[kind] = [r["label"] for r in
                             _rows(con, "SELECT label FROM olist_dimension WHERE kind = %s ORDER BY idx", (kind,))]
            return out
        finally:
            con.close()

    return _retry(run)


def raw_and_cleaning():
    init()

    def run():
        con = _connect()
        try:
            meta = {r["key"]: r["value"] for r in _rows(con, "SELECT key, value FROM olist_meta")}
            return meta.get("raw", {}), meta.get("cleaning", {}), meta.get("translation", {})
        finally:
            con.close()

    return _retry(run)


def _window(months_from, months_to, state=None):
    """The filter the page sends: a month window, optionally one state."""
    conds = ["month >= %s", "month <= %s"]
    args = [months_from, months_to]
    if state:
        conds.append("state = %s")
        args.append(state)
    return " AND ".join(conds), args


def aggregate(months_from, months_to, state=None):
    """The dashboard's numbers for a month window and an optional state, by SQL."""
    init()
    where, args = _window(months_from, months_to, state)

    def run():
        con = _connect()
        try:
            kpi = _rows(con, """SELECT coalesce(sum(orders),0)::int AS orders,
                                       coalesce(sum(payments),0) AS payments,
                                       coalesce(sum(delivered),0)::int AS delivered,
                                       coalesce(sum(delivery_days_sum),0) AS delivery_days_sum,
                                       coalesce(sum(late),0)::int AS late,
                                       coalesce(sum(reviews),0)::int AS reviews,
                                       coalesce(sum(review_sum),0) AS review_sum
                                  FROM olist_order_fact WHERE """ + where, args)[0]
            items = _rows(con, """SELECT coalesce(sum(revenue),0) AS revenue,
                                         coalesce(sum(freight),0) AS freight,
                                         coalesce(sum(items),0)::int AS items
                                    FROM olist_item_fact WHERE """ + where, args)[0]

            monthly = _rows(con, """WITH o AS (SELECT month, sum(orders) AS orders, sum(late) AS late,
                                                      sum(delivered) AS delivered
                                                 FROM olist_order_fact WHERE """ + where + """ GROUP BY month),
                                          f AS (SELECT month, sum(revenue) AS revenue
                                                  FROM olist_item_fact WHERE """ + where + """ GROUP BY month)
                                   SELECT o.month, o.orders::int AS orders, o.late::int AS late,
                                          o.delivered::int AS delivered, coalesce(f.revenue,0) AS revenue
                                     FROM o LEFT JOIN f USING (month) ORDER BY o.month""", args + args)

            states = _rows(con, """WITH o AS (SELECT state, sum(orders) AS orders, sum(late) AS late,
                                                     sum(delivered) AS delivered
                                                FROM olist_order_fact WHERE """ + where + """ GROUP BY state),
                                         f AS (SELECT state, sum(revenue) AS revenue
                                                 FROM olist_item_fact WHERE """ + where + """ GROUP BY state)
                                  SELECT o.state, o.orders::int AS orders, o.late::int AS late,
                                         o.delivered::int AS delivered, coalesce(f.revenue,0) AS revenue
                                    FROM o LEFT JOIN f USING (state)""", args + args)

            categories = _rows(con, """SELECT category, sum(revenue) AS revenue, sum(items)::int AS items
                                         FROM olist_item_fact WHERE """ + where + """
                                     GROUP BY category ORDER BY sum(revenue) DESC""", args)

            payments = _rows(con, """SELECT payment_type, sum(value) AS value
                                       FROM olist_payment_fact WHERE """ + where + """
                                   GROUP BY payment_type ORDER BY sum(value) DESC""", args)
            return {"kpi": kpi, "items": items, "monthly": monthly, "states": states,
                    "categories": categories, "payments": payments}
        finally:
            con.close()

    return _retry(run)


def state_totals():
    """All-time orders and item revenue per state, for the note cards."""
    init()

    def run():
        con = _connect()
        try:
            rows = _rows(con, """WITH o AS (SELECT state, sum(orders)::int AS orders
                                             FROM olist_order_fact GROUP BY state),
                                      f AS (SELECT state, sum(revenue) AS revenue
                                              FROM olist_item_fact GROUP BY state)
                               SELECT o.state, o.orders, coalesce(f.revenue,0) AS revenue
                                 FROM o LEFT JOIN f USING (state)""")
            return {r["state"]: {"orders": r["orders"], "revenue": float(r["revenue"])} for r in rows}
        finally:
            con.close()

    return _retry(run)
