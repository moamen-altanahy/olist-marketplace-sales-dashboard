"""Olist Brazilian e-commerce marketplace -> cubes for the sales dashboard.
Source: Olist, 'Brazilian E-Commerce Public Dataset by Olist' (Kaggle), CC BY-NC-SA 4.0, ~100k real orders 2016-2018.
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"""
import json, sys, os
import pandas as pd
D = sys.argv[1] if len(sys.argv) > 1 else "../olist"

def load(d):
    o = pd.read_csv(f"{d}/olist_orders_dataset.csv", parse_dates=["order_purchase_timestamp","order_delivered_customer_date","order_estimated_delivery_date"])
    it = pd.read_csv(f"{d}/olist_order_items_dataset.csv")
    pay = pd.read_csv(f"{d}/olist_order_payments_dataset.csv")
    cu = pd.read_csv(f"{d}/olist_customers_dataset.csv", usecols=["customer_id","customer_state"])
    pr = pd.read_csv(f"{d}/olist_products_dataset.csv", usecols=["product_id","product_category_name"])
    rv = pd.read_csv(f"{d}/olist_order_reviews_dataset.csv", usecols=["order_id","review_score"])
    tr = pd.read_csv(f"{d}/cat.csv") if os.path.exists(f"{d}/cat.csv") else pd.read_csv("data/product_category_name_translation.csv")
    return o, it, pay, cu, pr, rv, tr

def build(d):
    o, it, pay, cu, pr, rv, tr = load(d)
    log = {"orders_raw": int(len(o)), "status": o.order_status.value_counts().to_dict()}
    o = o[~o.order_status.isin(["canceled", "unavailable"])].copy()          # keep orders that really sold
    log["orders_kept"] = int(len(o))
    o["m"] = o.order_purchase_timestamp.dt.strftime("%Y-%m")
    o = o.merge(cu, on="customer_id")
    # months with full data only (the dataset has a few stray orders in 2016 and a thin tail in late 2018)
    mc = o.groupby("m").size(); months = [m for m in sorted(mc.index) if m >= "2017-01" and m <= "2018-08"]
    log["months"] = [months[0], months[-1]]; log["orders_outside_window"] = int((~o.m.isin(months)).sum())
    o = o[o.m.isin(months)]
    pv = pay.groupby("order_id").payment_value.sum().rename("pay")
    o = o.merge(pv, on="order_id", how="left").merge(rv.groupby("order_id").review_score.mean().rename("rev"), on="order_id", how="left")
    o["deliv"] = (o.order_delivered_customer_date - o.order_purchase_timestamp).dt.total_seconds() / 86400
    o["late"] = (o.order_delivered_customer_date > o.order_estimated_delivery_date).where(o.order_delivered_customer_date.notna())
    states = sorted(o.customer_state.unique())
    cube = o.groupby(["m", "customer_state"]).agg(orders=("order_id", "nunique"), pay=("pay", "sum"), deliv_n=("deliv", "count"), deliv_sum=("deliv", "sum"), late=("late", "sum"), rev_n=("rev", "count"), rev_sum=("rev", "sum")).reset_index()
    cube_rows = [[months.index(r.m), states.index(r.customer_state), int(r.orders), round(float(r.pay), 2), int(r.deliv_n), round(float(r.deliv_sum), 1), int(r.late), int(r.rev_n), round(float(r.rev_sum), 1)] for r in cube.itertuples()]
    # item level: category x state x month
    it = it.merge(o[["order_id", "m", "customer_state"]], on="order_id").merge(pr, on="product_id", how="left").merge(tr, on="product_category_name", how="left")
    it["cat"] = it.product_category_name_english.fillna(it.product_category_name).fillna("unknown")
    cats = list(it.groupby("cat").price.sum().sort_values(ascending=False).index)
    ig = it.groupby(["m", "customer_state", "cat"]).agg(rev=("price", "sum"), fr=("freight_value", "sum"), items=("order_item_id", "count"), orders=("order_id", "nunique")).reset_index()
    item_rows = [[months.index(r.m), states.index(r.customer_state), cats.index(r.cat), round(float(r.rev), 2), round(float(r.fr), 2), int(r.items), int(r.orders)] for r in ig.itertuples()]
    # payments by type x state x month
    p = pay.merge(o[["order_id", "m", "customer_state"]], on="order_id")
    pg = p.groupby(["m", "customer_state", "payment_type"]).agg(v=("payment_value", "sum"), n=("order_id", "nunique")).reset_index()
    ptypes = sorted(pg.payment_type.unique())
    pay_rows = [[months.index(r.m), states.index(r.customer_state), ptypes.index(r.payment_type), round(float(r.v), 2), int(r.n)] for r in pg.itertuples()]
    raw = {"orders": int(o.order_id.nunique()), "items": int(len(it)), "items_revenue": round(float(it.price.sum()), 2), "freight": round(float(it.freight_value.sum()), 2), "payments": round(float(o.pay.sum()), 2), "customers_states": len(states), "categories": len(cats)}
    return {"months": months, "states": states, "cats": cats, "ptypes": ptypes, "cube": cube_rows, "items": item_rows, "pay": pay_rows, "raw": raw, "cleaning": log}

if __name__ == "__main__":
    out = build(D)
    for p in ("data/cube.json", "docs/data/cube.json"): json.dump(out, open(p, "w"), separators=(",", ":"))
    print(out["raw"], out["cleaning"], len(out["cube"]), len(out["items"]), len(out["pay"]))
