"""Build the static mirror of the Olist dashboard for GitHub Pages.

The app is canonical; this exists so the design has a URL no build limit can block. It reads the
same cube the API reads (data/cube.json), inlines it, and shims fetch() so tabs, drill, the year
pills, the language switch and the motion all work with no server.

    python scripts/build_static.py --out /tmp/static/olist.html
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUBE = os.path.join(ROOT, "data", "cube.json")
LIVE = "https://olist-marketplace-sales-dashboard.vercel.app"

BANNER = """
<div style="position:relative;z-index:5;background:linear-gradient(90deg,rgba(244,124,45,.16),rgba(54,155,131,.12));
  border-bottom:1px solid rgba(236,207,117,.35);padding:9px 22px;font:12.5px/1.5 'Segoe UI',Tahoma,sans-serif;color:#eccf75;
  display:flex;gap:14px;flex-wrap:wrap;align-items:center;justify-content:space-between">
  <span><b>Static snapshot</b> of the live dashboard, built %(when)s from the same cube.
  Every control works; the numbers do not change because nothing is being written.</span>
  <a href="%(live)s/dashboard" style="color:#f47c2d;text-decoration:none;border-bottom:1px dotted rgba(244,124,45,.6)">Open the API-backed version &rarr;</a>
</div>
"""

SHIM = r"""
<script>
window.SNAPSHOT = %(snapshot)s;
(function(){
  var D = window.SNAPSHOT;
  var MONTHS = D.months, STATES = D.states, CATS = D.cats, PTYPES = D.ptypes;
  var ORD = D.orders, ITEM = D.items, PAY = D.pay;
  function idx(list, v){ return list.indexOf(v); }
  function monthIdx(m){ return idx(MONTHS, m); }

  function agg(f){
    // orders, delivered, late come from the order cube; revenue from the item cube
    var o = {orders:0, delivered:0, late:0, revenue:0, payments:0};
    function out(m){
      if(f.frm && MONTHS[m] < f.frm) return true;
      if(f.to && MONTHS[m] > f.to) return true;
      return false;
    }
    ORD.forEach(function(r){
      if(out(r[0])) return;
      if(f.state && STATES[r[1]] !== f.state) return;
      if(f.month && MONTHS[r[0]] !== f.month) return;
      o.orders += r[2]; o.payments += r[3]; o.delivered += r[4]; o.late += r[5];
    });
    ITEM.forEach(function(r){
      if(out(r[0])) return;
      if(f.state && STATES[r[1]] !== f.state) return;
      if(f.month && MONTHS[r[0]] !== f.month) return;
      if(f.category && CATS[r[2]] !== f.category) return;
      o.revenue += r[3];
    });
    if(f.payment){
      var p = 0;
      PAY.forEach(function(r){
        if(out(r[0])) return;
        if(PTYPES[r[2]] !== f.payment) return;
        if(f.state && STATES[r[1]] !== f.state) return;
        if(f.month && MONTHS[r[0]] !== f.month) return;
        p += r[3];
      });
      o.payments = p;
    }
    o.delivered_pct = o.orders ? Math.round(o.delivered / o.orders * 10000)/100 : 0;
    o.late_rate = o.orders ? Math.round(o.late / o.orders * 10000)/100 : 0;
    o.aov = o.orders ? Math.round(o.revenue / o.orders * 100)/100 : 0;
    o.revenue = Math.round(o.revenue * 100)/100;
    return o;
  }
  var ALL = agg({});
  var BASELINE_LATE = ALL.late_rate;

  function win(p){
    var from = (p.frm && MONTHS.indexOf(p.frm) >= 0) ? p.frm : MONTHS[0];
    var to = (p.to && MONTHS.indexOf(p.to) >= 0) ? p.to : MONTHS[MONTHS.length-1];
    if(MONTHS.indexOf(from) > MONTHS.indexOf(to)){ var t = from; from = to; to = t; }
    return {from: from, to: to, span: MONTHS.indexOf(to) - MONTHS.indexOf(from) + 1};
  }
  function summary(p){
    var w = win(p);
    var f = {state:p.state, category:p.category, month:p.month, payment:p.payment, frm:w.from, to:w.to};
    var a = agg(f);
    a.baseline_late = BASELINE_LATE;
    var i0 = MONTHS.indexOf(w.from), i1 = MONTHS.indexOf(w.to), prev = null;
    if(i0 - w.span >= 0){
      var pf = Object.assign({}, f, {frm: MONTHS[i0-w.span], to: MONTHS[i1-w.span]});
      var b = agg(pf);
      prev = {from: MONTHS[i0-w.span], to: MONTHS[i1-w.span], revenue: b.revenue, orders: b.orders,
              delivered_pct: b.delivered_pct};
    }
    return {from: w.from, to: w.to, span: w.span,
            label: (w.from === w.to ? w.from : w.from + " to " + w.to),
            kpis: a, previous: prev};
  }
  function group(f, by){
    var keys, label = function(k){ return k; }, labelAr = function(k){ return k; };
    if(by === "state"){ keys = STATES; }
    else if(by === "category"){ keys = CATS; }
    else if(by === "month"){ keys = MONTHS; }
    else { keys = PTYPES; }
    var out = keys.map(function(k){
      var g = {}; g[by] = k;
      var a = agg(Object.assign({}, f, g));
      return {key:k, label_en:label(k), label_ar:labelAr(k), revenue:a.revenue, orders:a.orders,
              delivered:a.delivered, delivered_pct:a.delivered_pct, late_rate:a.late_rate, aov:a.aov};
    }).filter(function(r){ return r.orders > 0 || r.revenue > 0; })
      .sort(function(a,b){ return b.revenue - a.revenue; });
    var total = out.reduce(function(s,r){ return s + r.revenue; }, 0);
    out.forEach(function(r){ r.share_pct = total ? Math.round(r.revenue/total*10000)/100 : 0; });
    return out;
  }
  function breakdown(f, by, limit){
    var rows = group(f, by);
    if(rows.length > limit){
      var head = rows.slice(0, limit-1), tail = rows.slice(limit-1);
      var t = tail.reduce(function(a,r){ return {revenue:a.revenue+r.revenue, orders:a.orders+r.orders,
        delivered:a.delivered+r.delivered, late_rate:0, delivered_pct:0, share_pct:0}; }, {revenue:0,orders:0,delivered:0});
      t.key="__other__"; t.label_en="Other"; t.label_ar="أخرى";
      t.delivered_pct = t.orders ? Math.round(t.delivered/t.orders*10000)/100 : 0;
      var tt = rows.reduce(function(s,r){ return s + r.revenue; }, 0);
      t.share_pct = tt ? Math.round(t.revenue/tt*10000)/100 : 0;
      head.push(t); rows = head;
    }
    return rows;
  }
  function trend(f){
    return MONTHS.filter(function(m){ return !f.month || m === f.month; }).map(function(m){
      var a = agg(Object.assign({}, f, {month:m}));
      return {period:m, revenue:a.revenue, orders:a.orders, delivered:a.delivered, delivered_pct:a.delivered_pct};
    }).filter(function(r){ return r.orders > 0; });
  }
  function params(url){
    var q = url.split("?")[1] || "", out = {};
    q.split("&").forEach(function(kv){ if(!kv) return; var p = kv.split("=");
      out[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || ""); });
    return out;
  }
  function answer(url){
    var path = url.split("?")[0], p = params(url);
    var f = {state:p.state, category:p.category, month:p.month, payment:p.payment};
    if(path.indexOf("/api/dash/meta") === 0){
      return {source: {name: "Olist Brazilian e-commerce, public dataset", rows: ALL.orders},
              months: MONTHS, states: STATES, categories: CATS, payments: PTYPES,
              years: Array.from(new Set(MONTHS.map(function(m){ return Number(m.slice(0,4)); }))).sort(),
              totals: {orders: ALL.orders, revenue: ALL.revenue, delivered: ALL.delivered}};
    }
    if(path.indexOf("/api/dash/summary") === 0) return summary(f);
    if(path.indexOf("/api/dash/children") === 0){
      var byc = p.by || "state", limc = Number(p.limit) || 8;
      var w = win(p);
      var fc = {state:p.state, category:p.category, month:p.month, payment:p.payment, frm:w.from, to:w.to};
      delete fc[byc];
      var listc = group(fc, byc);
      var i0 = MONTHS.indexOf(w.from), i1 = MONTHS.indexOf(w.to), before = {};
      if(i0 - w.span >= 0){
        var pfc = Object.assign({}, fc, {frm: MONTHS[i0-w.span], to: MONTHS[i1-w.span]});
        group(pfc, byc).forEach(function(r){ before[r.key] = r.revenue; });
      }
      listc.forEach(function(r){
        var pv = before[r.key];
        r.prev_revenue = (pv === undefined ? null : pv);
        r.growth_pct = (pv ? Math.round((r.revenue - pv) / pv * 10000)/100 : null);
      });
      if(listc.length > limc){
        var hc = listc.slice(0, limc-1), tc = listc.slice(limc-1);
        var aggT = tc.reduce(function(a,r){ return {revenue:a.revenue+r.revenue, orders:a.orders+r.orders,
          delivered:a.delivered+r.delivered}; }, {revenue:0,orders:0,delivered:0});
        aggT.key = "__other__"; aggT.label_en = "Other"; aggT.label_ar = "أخرى";
        aggT.delivered_pct = aggT.orders ? Math.round(aggT.delivered/aggT.orders*10000)/100 : null;
        var tot = listc.reduce(function(s2,r){ return s2 + r.revenue; }, 0);
        aggT.share_pct = tot ? Math.round(aggT.revenue/tot*10000)/100 : 0;
        aggT.growth_pct = null; aggT.prev_revenue = null;
        hc.push(aggT); listc = hc;
      }
      return {by: byc, from: w.from, to: w.to, rows: listc};
    }
    if(path.indexOf("/api/dash/breakdown") === 0) return {by: p.by || "state", rows: breakdown(f, p.by || "state", Number(p.limit) || 9)};
    if(path.indexOf("/api/dash/trend") === 0) return {rows: trend(f)};
    return {};
  }
  var real = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = function(url, opts){
    var u = String(url);
    if(u.indexOf("/api/dash/") === 0){
      return Promise.resolve(new Response(JSON.stringify(answer(u)), {status:200, headers:{"content-type":"application/json"}}));
    }
    return real ? real(url, opts) : Promise.reject(new Error("offline"));
  };
})();
</script>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--page", default=os.path.join(ROOT, "app", "dashboard_ui.py"))
    args = ap.parse_args()

    cube = json.load(open(CUBE, encoding="utf-8"))
    snapshot = {
        "months": cube["months"], "states": cube["states"], "cats": cube["cats"], "ptypes": cube["ptypes"],
        "orders": cube["cube"], "items": cube["items"], "pay": cube["pay"],
        "built": "2026-12-30",
    }
    # keep the payload lean: round money to two decimals, drop the review columns nobody reads
    snapshot["orders"] = [[r[0], r[1], r[2], round(r[3], 2), r[4], r[6]] for r in cube["cube"]]
    snapshot["items"] = [[r[0], r[1], r[2], round(r[3], 2), round(r[4], 2), r[5], r[6]] for r in cube["items"]]
    snapshot["pay"] = [[r[0], r[1], r[2], round(r[3], 2)] for r in cube["pay"]]

    import sys
    sys.path.insert(0, ROOT)
    from app.dashboard_ui import PAGE

    page = PAGE
    page = page.replace('href="/status"', 'href="%s/status"' % LIVE)
    page = page.replace('href="/"', 'href="%s/"' % LIVE)
    page = page.replace('href="/api/dash/powerbi/fact_orders.csv"', 'href="%s/api/dash/powerbi/fact_orders.csv"' % LIVE)
    page = page.replace("<body>", "<body>" + BANNER % {"when": snapshot["built"], "live": LIVE} + SHIM % {
        "snapshot": json.dumps(snapshot, separators=(",", ":"))}, 1)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(page)
    print("wrote %s (%.0f KB, %d order rows, %d item rows)" % (
        args.out, os.path.getsize(args.out) / 1024, len(snapshot["orders"]), len(snapshot["items"])))


if __name__ == "__main__":
    main()
