"""The Olist dashboard page: the same look as the capital one, over the marketplace cube.

Segmented ring gauge (delivered orders against every order), the status sentence beside the brand,
a tree of KPI rows by state, category, month or payment type, and a profile panel with the monthly
columns. English by default, Arabic behind the switch, right-to-left when Arabic. Every figure is a
SQL aggregate behind /api/dash/*; the page ships no data of its own.
"""

PAGE = r"""<!doctype html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Olist marketplace dashboard</title>
<meta name="description" content="Olist marketplace sales by state, category, month and payment type, from 97,910 real orders.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='13' fill='%23001419' stroke='%23eccf75' stroke-width='3'/%3E%3C/svg%3E">
<style>
  :root{
    /* the reference clip's own colours */
    --bg:#001419; --bg2:#002325; --panel:#001217; --panel2:#03292b; --card:#0f3635;
    --line:rgba(54,155,131,.26); --ink:#ffffff; --muted:#837d65; --dim:#5f6f66;
    --gold:#eccf75; --gold2:#f7e6ae; --orange:#f47c2d; --teal:#369b83; --teal2:#43c2a8; --red:#e2725b;
  }
  *{box-sizing:border-box}
  html,body{margin:0;padding:0}
  body{
    background:
      radial-gradient(900px 520px at 12% 8%, rgba(0,50,53,.85), transparent 62%),
      radial-gradient(800px 500px at 92% 90%, rgba(0,45,48,.65), transparent 60%),
      radial-gradient(600px 400px at 70% 0%, rgba(54,155,131,.10), transparent 65%),
      var(--bg);
    color:var(--ink);font-family:"Segoe UI",Tahoma,"Noto Naskh Arabic",system-ui,sans-serif;
    font-variant-numeric:tabular-nums;min-height:100vh;background-attachment:fixed;
  }
  body:before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
    background-image:radial-gradient(rgba(54,155,131,.10) 1px, transparent 1px);background-size:26px 26px;opacity:.5;
    mask-image:radial-gradient(70% 60% at 50% 40%, #000 30%, transparent 100%)}
  .app{position:relative;z-index:1;max-width:1400px;margin:0 auto;padding:20px 22px 30px}
  a{color:inherit;text-decoration:none}
  header.top{display:flex;gap:18px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:4px}
  @media(min-width:1080px){header.top{flex-wrap:nowrap}}
  .brand{display:flex;gap:16px;align-items:center}
  .mark{line-height:.95;font-weight:800;letter-spacing:.12em;font-size:17px;border-inline-end:1px solid rgba(236,207,117,.25);padding-inline-end:16px}
  .mark span{display:block}.mark span:last-child{color:var(--gold)}
  .head .crumb{font-size:11.5px;color:var(--muted);margin-bottom:3px;max-width:330px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .head .status{font-size:19px;font-weight:700;white-space:nowrap}
  .head .status b{color:var(--gold);unicode-bidi:isolate}
  .tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
  @media(min-width:1080px){.tools{flex-wrap:nowrap}}
  .pills{display:inline-flex;background:rgba(0,18,23,.85);border:1px solid var(--line);border-radius:999px;padding:3px;gap:2px}
  .pills button{background:transparent;border:0;color:var(--muted);font:inherit;font-size:11.5px;padding:5px 9px;border-radius:999px;cursor:pointer;transition:.18s}
  .pills button.on{background:linear-gradient(180deg,var(--gold2),var(--gold));color:#1b1305;font-weight:700}
  .search{display:flex;align-items:center;gap:7px;background:rgba(0,18,23,.85);border:1px solid var(--line);border-radius:999px;padding:6px 12px;min-width:130px;max-width:150px}
  .search input{background:transparent;border:0;color:var(--ink);font:inherit;font-size:12px;width:100%;outline:none}
  .search input::placeholder{color:var(--dim)}
  .btn{background:rgba(0,18,23,.85);border:1px solid var(--line);color:var(--muted);font:inherit;font-size:11.5px;padding:6px 11px;border-radius:999px;cursor:pointer}
  .btn:hover{border-color:rgba(236,207,117,.45);color:var(--ink)}
  .lang{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden;background:rgba(0,18,23,.85)}
  .lang button{background:transparent;border:0;color:var(--muted);font:inherit;font-size:12px;padding:6px 11px;cursor:pointer}
  .lang button.on{background:rgba(236,207,117,.16);color:var(--gold2);font-weight:600}
  nav.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:14px 0 12px}
  nav.tabs button{background:transparent;border:1px solid transparent;color:var(--muted);font:inherit;font-size:13px;padding:6px 14px;border-radius:999px;cursor:pointer}
  nav.tabs button.on{background:linear-gradient(180deg,var(--gold2),var(--gold));color:#1b1305;font-weight:700}
  .grid{display:grid;gap:16px;grid-template-columns:minmax(0,1fr)}
  @media(min-width:1080px){.grid{grid-template-columns:minmax(340px,1.28fr) minmax(300px,.98fr) minmax(300px,.94fr);align-items:stretch}}
  .card{background:linear-gradient(180deg,rgba(3,41,43,.55),var(--panel));border:1px solid var(--line);border-radius:16px;padding:16px;box-shadow:0 24px 50px -34px #000}
  .gauge-card{display:flex;flex-direction:column;align-items:center;padding-top:10px}
  .gauge{position:relative;width:100%;max-width:400px;aspect-ratio:1/1}
  .gauge svg{width:100%;height:100%;overflow:visible}
  .gauge-center{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;pointer-events:none}
  .gval{font-size:44px;font-weight:800;letter-spacing:-1.6px;line-height:1}
  .gof{font-size:12px;color:var(--muted);margin-top:6px}
  .gfoot{margin-top:4px;text-align:center}
  .gfoot .amount{font-size:20px;font-weight:800}
  .gfoot .cap{font-size:11.5px;color:var(--muted);margin-top:3px}
  .tree{display:flex;flex-direction:column;gap:9px}
  .node{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 10px;text-align:start;
        background:linear-gradient(180deg,rgba(15,54,53,.92),rgba(6,42,42,.92));border:1px solid var(--line);
        border-radius:10px;padding:6px 11px;cursor:pointer;color:inherit;font:inherit;transition:transform .16s,border-color .16s}
  .node:hover{border-color:rgba(236,207,117,.4);transform:translateY(-1px)}
  .node.sel{border-color:rgba(236,207,117,.75);box-shadow:0 0 0 1px rgba(236,207,117,.25)}
  .node .nlabel{font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .node .npct{font-size:11px;text-align:end;unicode-bidi:isolate}
  .node .nval{font-size:16px;font-weight:700;unicode-bidi:isolate}
  .node .nbar{grid-column:1/3;height:4px;border-radius:4px;background:rgba(95,124,114,.25);overflow:hidden;margin-top:4px}
  .node .nbar i{display:block;height:100%;width:0;border-radius:4px;background:linear-gradient(90deg,var(--orange),var(--gold));transition:width .9s cubic-bezier(.22,1,.36,1)}
  .profile{display:flex;flex-direction:column;gap:10px}
  @media(min-width:1080px){.profile{align-self:stretch}}
  .pcrumb{font-size:11px;color:var(--dim)}
  .ptitle{font-size:15px;font-weight:700;margin:0}
  .pbig{display:flex;align-items:baseline;gap:10px}
  .pbig .v{font-size:38px;font-weight:800;letter-spacing:-1.4px}
  .pbig .u{font-size:11.5px;color:var(--muted)}
  .spark{display:flex;align-items:flex-end;gap:2px;height:26px}
  .spark i{flex:1;background:rgba(95,124,114,.35);border-radius:1px;min-height:3px}
  .spark i.on{background:linear-gradient(180deg,var(--gold),var(--orange))}
  .pnums{display:grid;grid-template-columns:1fr 1fr;gap:8px 10px}
  .pnums b{font-size:15px;display:block;unicode-bidi:isolate}
  .pnums span{font-size:10.5px;color:var(--dim)}
  .pcharthead{display:flex;justify-content:space-between;font-size:10.5px;color:var(--dim)}
  .pcharthead i{font-style:normal;color:var(--gold)}
  svg.pchart{width:100%;height:150px;display:block}
  .ptop{margin-top:auto;border-top:1px solid rgba(26,58,46,.9);padding-top:10px;display:flex;flex-direction:column;gap:6px}
  .ptop h3{margin:0;font-size:10.5px;letter-spacing:.5px;color:var(--dim);text-transform:uppercase}
  .ptop div{display:flex;justify-content:space-between;font-size:11.5px;color:var(--muted)}
  .ptop b{color:var(--ink);unicode-bidi:isolate}
  .pnote{font-size:11.5px;color:var(--muted);line-height:1.65;margin:0}
  footer.foot{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-top:22px;font-size:11px;color:var(--dim)}
  footer.foot .who b{display:block;color:var(--ink);font-size:12.5px}
  footer.foot a{border-bottom:1px dotted var(--line);color:var(--muted)}
  .fade{animation:fade .45s ease both}
  @keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
  .empty{padding:18px;text-align:center;color:var(--dim);font-size:12px}
  @media(max-width:700px){
    .app{padding:12px 10px 20px}
    .head .status{font-size:15px;white-space:normal;line-height:1.25}.head .crumb{font-size:10px;max-width:190px}
    .brand{min-width:0}.head{min-width:0;flex:1 1 auto}
    .mark{font-size:15px;padding-inline-end:10px}.brand{gap:10px}
    .card{padding:12px}.gauge{max-width:238px}.gval{font-size:32px}
    .tree{max-height:330px;overflow:auto;-webkit-overflow-scrolling:touch}
    .node .nval{font-size:15px}.pbig .v{font-size:30px}
  }
  .treecard{align-self:start;max-height:560px;overflow:auto;overscroll-behavior:contain}
  @media(max-width:1079px){.treecard{max-height:none}}
  .treehead{display:flex;justify-content:space-between;align-items:center;font-size:10.5px;color:var(--dim);margin-bottom:4px;gap:10px}
  .treehead .dotBest,.treehead .dotWorst{display:inline-block;width:7px;height:7px;border-radius:50%;margin-inline-end:3px}
  .dotBest{background:#eccf75}
  .dotWorst{background:#f47c2d}
  .treesvg{display:block;width:100%;overflow:visible;transition:opacity .25s}
  .treesvg.skel{opacity:.35}
  .trow{cursor:pointer;transition:opacity .45s ease,transform .45s ease}
  .tnode{fill:#0b2621;stroke:rgba(120,150,138,.20);stroke-width:1;transition:fill .2s,stroke .2s}
  .trow:hover .tnode{fill:#103430;stroke:rgba(232,185,120,.45)}
  .tnode.sel{fill:#123a33;stroke:rgba(244,124,45,.9)}
  .tlab{fill:#eaf3ee;font-size:12.5px;pointer-events:none}
  .tpct{fill:#eccf75;font-size:13px;font-weight:700;pointer-events:none}
  .tsub,.tval{fill:#8ba79d;font-size:10.5px;pointer-events:none}
  .tconn{stroke:rgba(139,167,157,.5);stroke-width:1;fill:none}
  .tcaret{fill:#8ba79d;pointer-events:none}
</style>
</head>
<body>
<div class="app">
  <header class="top">
    <div class="brand">
      <div class="mark"><span>OLIST</span><span>MARKET</span></div>
      <div class="head">
        <div class="crumb" id="crumb">Marketplace sales · Brazil · 2017-2018</div>
        <div class="status" id="statusLine">Loading…</div>
      </div>
    </div>
    <div class="tools">
      <div class="pills" id="fyPills"></div>
      <div class="pills" id="qPills"></div>
      <label class="search"><input id="q" type="search" autocomplete="off" placeholder="Search the tree"><span aria-hidden="true">⌕</span></label>
      <button class="btn" id="replay" type="button">Replay</button>
      <button class="btn" id="reset" type="button">Reset</button>
      <a class="btn" id="export" href="/api/dash/powerbi/fact_orders.csv">Export</a>
      <div class="lang"><button id="lang-en" class="on" type="button">English</button><button id="lang-ar" type="button">عربي</button></div>
    </div>
  </header>

  <nav class="tabs" id="tabs" role="tablist">
    <button type="button" data-tab="state" class="on">State</button>
    <button type="button" data-tab="category">Category</button>
    <button type="button" data-tab="month">Month</button>
    <button type="button" data-tab="payment">Payment</button>
  </nav>

  <main class="grid">
    <section class="card gauge-card">
      <div class="gauge">
        <svg viewBox="0 0 320 320" role="img" aria-labelledby="gtitle">
          <title id="gtitle">Orders delivered against every order</title>
          <defs>
            <linearGradient id="seg" x1="0" y1="1" x2="1" y2="0">
              <stop offset="0%" stop-color="#f47c2d"/><stop offset="60%" stop-color="#eccf75"/><stop offset="100%" stop-color="#f7e6ae"/>
            </linearGradient>
            <radialGradient id="core" cx="50%" cy="45%" r="55%">
              <stop offset="0%" stop-color="#0f3635"/><stop offset="100%" stop-color="#001217"/>
            </radialGradient>
          </defs>
          <g id="ticks"></g><g id="segments"></g>
          <circle cx="160" cy="160" r="86" fill="url(#core)" stroke="rgba(236,207,117,.18)"/>
        </svg>
        <div class="gauge-center">
          <div class="gval"><span id="gv">0</span>%</div>
          <div class="gof" id="gof">delivered</div>
        </div>
      </div>
      <div class="gfoot">
        <div class="amount" id="gAmount">—</div>
        <div class="cap" id="gCap">—</div>
      </div>
    </section>

    <section class="card treecard">
      <div class="treehead" id="treeHead"></div>
      <div class="pcharthead" style="margin-bottom:6px"><span id="lBar">bar: share of revenue</span><span id="lPct">right: delivered %</span></div>
      <svg class="treesvg" id="treeSvg" role="tree" aria-label="Marketplace tree" preserveAspectRatio="xMidYMin meet"></svg>
    </section>

    <aside class="card profile">
      <div class="pcrumb" id="pCrumb">—</div>
      <h2 class="ptitle" id="pTitle">Revenue</h2>
      <div class="pbig"><span class="v" id="pPct">0%</span><span class="u" id="pOf">of all revenue</span></div>
      <div class="spark" id="pSpark"></div>
      <div class="pnums">
        <div><b id="pRevenue">—</b><span id="lRevenue">Revenue</span></div>
        <div><b id="pOrders">—</b><span id="lOrders">Orders</span></div>
        <div><b id="pAov">—</b><span id="lAov">Average order</span></div>
        <div><b id="pLate">—</b><span id="lLate">Late deliveries</span></div>
      </div>
      <div class="pcharthead"><span id="lPeriods">Month by month</span><span><i id="lGold">gold line is the best month</i></span></div>
      <svg class="pchart" id="pChart" viewBox="0 0 300 150" preserveAspectRatio="none" role="img" aria-label="Revenue per month"></svg>
      <div class="ptop" id="pTop"></div>
      <p class="pnote" id="pNote">—</p>
    </aside>
  </main>

  <footer class="foot">
    <div class="who"><b>Moamen Altanahy</b><span id="lRole">Olist marketplace sales · 97,910 real orders</span></div>
    <div><a href="/status" id="lStatus">System status</a> · <a href="/" id="lHome">The app</a> · <a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce" target="_blank" rel="noopener" id="lSource">Source</a></div>
  </footer>
</div>

<script>
(function(){
  "use strict";
  var LANG="en";
  var S={year:null,quarter:null,tab:"state",meta:null,summary:null,trend:[],tree:null,sel:null,filter:""};
  var T={
    en:{crumb:"Marketplace sales · Brazil",delivered:"delivered",revenue:"Revenue",orders:"Orders",aov:"Average order",
        late:"Late deliveries",of:"of all revenue",whole:"Whole marketplace",search:"Search the tree",reset:"Reset",
        replay:"Replay",export:"Export",tabState:"State",tabCategory:"Category",tabMonth:"Month",tabPayment:"Payment",
        periods:"Month by month",gold:"gold line is the best month",largest:"Largest lines",all:"All",other:"Other",
        levels:"Levels",best:"best",worst:"worst",bestIs:"Best line is",worstIs:"weakest is",
        changeOn:"Change on the period before",behind:"Still open",ahead:"Ahead of the period before",
        role:"Olist marketplace sales · 97,910 real orders",status:"System status",home:"The app",source:"Source",
        bar:"bar: share of revenue",right:"right: delivered %"},
    ar:{crumb:"مبيعات السوق · البرازيل",delivered:"تم تسليمها",revenue:"الإيراد",orders:"الطلبات",aov:"متوسط الطلب",
        late:"تسليم متأخر",of:"من إجمالي الإيراد",whole:"كل السوق",search:"ابحث في الشجرة",reset:"إعادة",
        replay:"إعادة العرض",export:"تصدير",tabState:"الولاية",tabCategory:"الفئة",tabMonth:"الشهر",tabPayment:"طريقة الدفع",
        periods:"شهرًا بشهر",gold:"الخط الذهبي هو أفضل شهر",largest:"أكبر البنود",all:"الكل",other:"أخرى",
        levels:"المستويات",best:"الأفضل",worst:"الأضعف",bestIs:"أفضل بند هو",worstIs:"وأضعف بند هو",
        changeOn:"التغير عن الفترة السابقة",behind:"المتبقي",ahead:"أعلى من الفترة السابقة",
        role:"مبيعات سوق Olist · ٩٧٬٩١٠ طلبًا حقيقيًا",status:"حالة النظام",home:"التطبيق",source:"المصدر",
        bar:"الشريط: الحصة من الإيراد",right:"الرقم: نسبة التسليم"}
  };
  function t(k){return (T[LANG]&&T[LANG][k])||k;}
  function el(i){return document.getElementById(i);}
  function money(v){var a=Math.abs(v||0),s=(v<0?"-":"");if(a>=1e6)return s+"R$"+(a/1e6).toFixed(2)+"M";if(a>=1e3)return s+"R$"+(a/1e3).toFixed(0)+"K";return s+"R$"+a.toFixed(0);}
  function pct(v){return (v===null||v===undefined)?"—":(Math.round(v*10)/10)+"%";}
  function num(v){return (v||0).toLocaleString("en-US");}
  function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
  function get(u){return fetch(u,{headers:{accept:"application/json"}}).then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);return r.json();});}

  // ---------- the ring
  var SEGMENTS=40,RING_R=112,TICK_R=152,gaugeBuilt=false,gaugeRaf=null;
  function buildGauge(){ if(gaugeBuilt)return; var tk="",sg="";
    for(var i=0;i<72;i++){var deg=i*5,rad=(deg-90)*Math.PI/180;
      tk+='<line x1="'+(160+TICK_R*Math.cos(rad)).toFixed(1)+'" y1="'+(160+TICK_R*Math.sin(rad)).toFixed(1)+'" x2="'+(160+(TICK_R-7)*Math.cos(rad)).toFixed(1)+'" y2="'+(160+(TICK_R-7)*Math.sin(rad)).toFixed(1)+'" stroke="rgba(139,167,157,.28)"/>';}
    for(var s=0;s<SEGMENTS;s++){var a0=-90+s*(360/SEGMENTS)+1.5,a1=-90+(s+1)*(360/SEGMENTS)-1.5;
      var p0=[160+RING_R*Math.cos(a0*Math.PI/180),160+RING_R*Math.sin(a0*Math.PI/180)];
      var p1=[160+RING_R*Math.cos(a1*Math.PI/180),160+RING_R*Math.sin(a1*Math.PI/180)];
      sg+='<path class="seg" d="M'+p0[0].toFixed(2)+' '+p0[1].toFixed(2)+' A'+RING_R+' '+RING_R+' 0 0 1 '+p1[0].toFixed(2)+' '+p1[1].toFixed(2)+'" stroke="rgba(120,150,138,.16)" stroke-width="20" fill="none"/>';}
    el("ticks").innerHTML=tk;el("segments").innerHTML=sg;gaugeBuilt=true;}
  function setSegments(v){var on=Math.round(SEGMENTS*Math.max(0,Math.min(v,100))/100),s=el("segments").querySelectorAll(".seg");
    for(var i=0;i<s.length;i++){s[i].setAttribute("stroke",i<on?"url(#seg)":"rgba(120,150,138,.16)");}}
  function drawGauge(value){buildGauge();
    if(gaugeRaf)cancelAnimationFrame(gaugeRaf);
    var v=Math.max(0,Math.min(value,100)),from=parseFloat(el("gv").dataset.v||"0")||0,t0=performance.now();
    function step(now){var p=Math.min((now-t0)/900,1),e=1-Math.pow(1-p,3);setSegments(from+(v-from)*e);
      if(p<1)gaugeRaf=requestAnimationFrame(step);}
    gaugeRaf=requestAnimationFrame(step);
    countTo(el("gv"),v,1);}
  function countTo(node,target,dec){if(!node)return;var start=parseFloat(node.dataset.v||"0")||0,t0=performance.now();
    function step(now){var p=Math.min((now-t0)/700,1),e=1-Math.pow(1-p,3),val=start+(target-start)*e;
      node.textContent=val.toFixed(dec);if(p<1)requestAnimationFrame(step);else node.dataset.v=String(target);}
    requestAnimationFrame(step);}
  function animatePct(node,target){if(!node)return;var start=parseFloat(node.dataset.v||"0")||0,t0=performance.now();
    function step(now){var p=Math.min((now-t0)/700,1),e=1-Math.pow(1-p,3),v=start+(target-start)*e;
      node.textContent=(Math.round(v*10)/10)+"%";if(p<1)requestAnimationFrame(step);else node.dataset.v=String(target);}
    requestAnimationFrame(step);}

  // ---------- the period pills: a year and a quarter over the published months
  function monthsOf(){return S.meta?S.meta.months:[];}
  function windowFor(){
    var ms=monthsOf();
    if(!ms.length)return {frm:"",to:""};
    var year=S.year, q=S.quarter;
    var inYear=ms.filter(function(m){return m.slice(0,4)===String(year);});
    if(!inYear.length)return {frm:ms[0],to:ms[ms.length-1]};
    if(!q)return {frm:inYear[0],to:inYear[inYear.length-1]};
    var qs=inYear.filter(function(m){return Math.floor((Number(m.slice(5,7))-1)/3)+1===q;});
    if(!qs.length)return {frm:inYear[0],to:inYear[inYear.length-1]};
    return {frm:qs[0],to:qs[qs.length-1]};
  }
  function windowQs(){
    var w=windowFor(),p=[];
    if(w.frm)p.push("frm="+w.frm);
    if(w.to)p.push("to="+w.to);
    return p.length?"?"+p.join("&"):"";
  }
  function baseQuery(){return windowQs();}

  // ---------- the tree: SVG rows with connector lines, opening in place
  var DIM_ORDER=["state","category","month","payment"],ROWH=46,INDENT=18,PADX=6;
  function dims(){var out=[S.tab];DIM_ORDER.forEach(function(d){if(d!==S.tab)out.push(d);});return out;}
  function nodeId(f){var k=Object.keys(f).sort().map(function(x){return x+":"+f[x];});return k.length?k.join("/"):"root";}
  function makeRoot(){
    var k=S.summary?S.summary.kpis:{orders:0,delivered:0,revenue:0,delivered_pct:0,late_rate:0,aov:0};
    return {id:"root",depth:0,dim:null,key:null,filters:{},label:t("whole"),
      revenue:k.revenue,orders:k.orders,delivered:k.delivered,pct:k.delivered_pct,
      share:100,growth:null,children:null,expanded:true,best:null,worst:null};
  }
  function nodeFromRow(r,depth,dim,filters){
    var f={};Object.keys(filters).forEach(function(x){f[x]=filters[x];});f[dim]=r.key;
    return {id:nodeId(f),depth:depth,dim:dim,key:r.key,filters:f,
      label:(LANG==="ar"?r.label_ar:r.label_en),revenue:r.revenue,orders:r.orders||0,
      pct:(r.delivered_pct===null||r.delivered_pct===undefined)?null:r.delivered_pct,
      share:r.share_pct,growth:(r.growth_pct===undefined?null:r.growth_pct),
      children:null,expanded:false,best:null,worst:null};
  }
  function bestWorst(n){
    var kids=(n.children||[]).filter(function(c){return c.pct!==null&&c.pct!==undefined;});
    if(!kids.length){n.best=null;n.worst=null;return;}
    var s=kids.slice().sort(function(a,b){return b.pct-a.pct;});
    n.best=s[0];n.worst=s[s.length-1];
  }
  function pathLabel(n){var names=[],cur=n;while(cur&&cur.depth>0){names.unshift(cur.label);cur=cur.parent;}return names.length?names.join(" · "):t("whole");}
  function filterQs(n){var p=[];Object.keys(n.filters).forEach(function(k){p.push(k+"="+encodeURIComponent(n.filters[k]));});return p.length?"&"+p.join("&"):"";}
  function loadChildren(n,limit){
    var dim=dims()[n.depth];
    if(!dim)return Promise.resolve([]);
    return get("/api/dash/children"+baseQuery()+"&by="+dim+"&limit="+(limit||8)+filterQs(n)).then(function(res){
      var kids=res.rows.map(function(r){return nodeFromRow(r,n.depth+1,dim,n.filters);});
      kids.forEach(function(k){k.parent=n;});
      n.children=kids;bestWorst(n);return kids;});
  }
  function visibleRows(){
    var all=!!S.filter,rows=[];
    function walk(n){rows.push(n);if((n.expanded||all)&&n.children)n.children.forEach(walk);}
    walk(S.tree.root);
    if(!S.filter)return rows;
    var keep={},needle=S.filter.toLowerCase();
    function mark(n){var hit=n.label.toLowerCase().indexOf(needle)>=0,ch=false;
      (n.children||[]).forEach(function(c){if(mark(c))ch=true;});
      if(hit||ch)keep[n.id]=true;return hit||ch;}
    mark(S.tree.root);
    return rows.filter(function(n){return keep[n.id];});
  }
  function renderTree(animate){
    var svg=el("treeSvg"),host=svg.parentNode;
    var W=Math.max(260,Math.floor(host.clientWidth)-4);
    var rows=visibleRows(),H=rows.length*(ROWH+6)+6;
    svg.setAttribute("viewBox","0 0 "+W+" "+H);svg.setAttribute("width",W);svg.setAttribute("height",H);svg.style.height=H+"px";
    var rtl=(LANG==="ar"),conns=[],body=[],y=4,pos={};
    rows.forEach(function(n){
      var d=Math.min(n.depth,4),w=W-PADX*2-d*INDENT;
      var x=rtl?(W-PADX-w-d*INDENT):(PADX+d*INDENT);
      var sel=(S.sel&&S.sel.id===n.id)?" sel":"";
      var hasKids=n.depth<3&&n.key!=="__other__";
      var lx=rtl?(x+w-12):(x+12),px=rtl?(x+12):(x+w-12);
      var anchor=rtl?"end":"start",anchor2=rtl?"start":"end";
      var right=(n.pct===null||n.pct===undefined)?pct(n.share):pct(n.pct);
      var grow=(n.growth===null||n.growth===undefined)?"—":((n.growth>=0?"+":"")+(Math.round(n.growth*10)/10)+"%");
      var sub=money(n.revenue)+(n.orders?" · "+num(n.orders)+" orders":"");
      var maxChars=Math.max(8,Math.floor((w-108)/6.2));
      var shown=n.label.length>maxChars?n.label.slice(0,maxChars-1)+"…":n.label;
      var badge="";
      if(S.sel&&S.sel.best&&S.sel.best.id===n.id)badge='<circle cx="'+(rtl?x+8:x+w-8)+'" cy="'+(y+9)+'" r="3.4" fill="#eccf75"/>';
      if(S.sel&&S.sel.worst&&S.sel.worst.id===n.id)badge='<circle cx="'+(rtl?x+8:x+w-8)+'" cy="'+(y+9)+'" r="3.4" fill="#f47c2d"/>';
      var caret=hasKids?('<path class="tcaret" d="'+(n.expanded
        ?"M"+(rtl?x+w-14:x+6)+" "+(y+ROWH/2-2)+" l6 6 l-6 6 z"
        :"M"+(rtl?x+w-16:x+6)+" "+(y+ROWH/2-4)+" l6 6 l-6 -6 z")+'"/>'):"";
      var barW=Math.max(0,w-24),barFill=Math.min(Math.max(n.share,0),100)/100*barW;
      body.push('<g class="trow" data-id="'+esc(n.id)+'" style="opacity:0;transform:translateX('+(rtl?'10':'-10')+'px)">'+
        '<rect class="tnode'+sel+'" x="'+x.toFixed(1)+'" y="'+y+'" width="'+w.toFixed(1)+'" height="'+ROWH+'" rx="10"/>'+
        '<text class="tlab" x="'+lx+'" y="'+(y+17)+'" text-anchor="'+anchor+'">'+esc(shown)+'</text>'+
        '<text class="tpct" x="'+px+'" y="'+(y+17)+'" text-anchor="'+anchor2+'">'+right+'</text>'+
        '<text class="tsub" x="'+lx+'" y="'+(y+32)+'" text-anchor="'+anchor+'">'+esc(sub)+'</text>'+
        '<text class="tval" x="'+px+'" y="'+(y+32)+'" text-anchor="'+anchor2+'">'+esc(pct(n.share))+' · '+grow+'</text>'+
        '<rect x="'+(x+12)+'" y="'+(y+38)+'" width="'+barW.toFixed(1)+'" height="3" rx="1.5" fill="rgba(120,150,138,.22)"/>'+
        '<rect x="'+(x+12)+'" y="'+(y+38)+'" width="'+barFill.toFixed(1)+'" height="3" rx="1.5" fill="url(#tbar)"/>'+
        badge+caret+'</g>');
      pos[n.id]={x:x,w:w,y:y,d:d};y+=ROWH+6;
    });
    rows.forEach(function(n){
      if(!(n.expanded||S.filter)||!n.children)return;
      var kids=n.children.filter(function(c){return pos[c.id];});
      if(!kids.length)return;
      var p=pos[n.id],last=pos[kids[kids.length-1].id];
      var cx=rtl?(W-PADX-p.d*INDENT-INDENT/2):(PADX+p.d*INDENT+INDENT/2);
      conns.push('<path class="tconn" d="M'+cx+' '+(p.y+ROWH)+' V'+(last.y+ROWH/2)+'"/>');
      kids.forEach(function(c){var cp=pos[c.id],edge=rtl?(cp.x+cp.w):cp.x;
        conns.push('<path class="tconn" d="M'+cx+' '+(cp.y+ROWH/2)+' H'+edge+'"/>');});
    });
    svg.innerHTML='<defs><linearGradient id="tbar" x1="0" y1="0" x2="1" y2="0">'+
      '<stop offset="0%" stop-color="#f47c2d"/><stop offset="100%" stop-color="#eccf75"/></linearGradient></defs>'+
      conns.join("")+body.join("");
    Array.prototype.forEach.call(svg.querySelectorAll(".trow"),function(g,i){
      g.onclick=function(){pick(g.getAttribute("data-id"));};
      setTimeout(function(){g.style.opacity="1";g.style.transform="translateX(0)";},animate?Math.min(i*34,420)+20:0);
    });
    var head=el("treeHead");
    if(head){var deep=Math.max.apply(null,rows.map(function(n){return n.depth;}));
      head.innerHTML='<span>'+esc(t("levels"))+' '+(deep+1)+'</span><span><i class="dotBest"></i>'+esc(t("best"))+' <i class="dotWorst"></i>'+esc(t("worst"))+'</span>';}
  }
  function pick(id){
    var n=S.tree.index[id];
    if(!n)return;
    S.sel=n;
    if(n.depth<3&&n.key!=="__other__"){
      if(n.children){n.expanded=!n.expanded;renderTree(true);afterPick();}
      else{n.expanded=true;loadChildren(n).then(function(){
        n.children.forEach(function(k){S.tree.index[k.id]=k;});renderTree(true);afterPick();});}
    } else {renderTree(false);afterPick();}
  }
  function afterPick(){renderStatus();loadTrend().then(renderProfile).catch(renderProfile);}

  // ---------- the profile column
  function sentence(n){
    var head=n.label+": "+money(n.revenue)+" revenue, "+pct(n.share)+" "+t("of")+
      (n.pct!==null&&n.pct!==undefined?", "+pct(n.pct)+" "+t("delivered"):"");
    var bw="";
    if(n.best&&n.worst&&n.best.id!==n.worst.id){
      bw=". "+t("bestIs")+" "+n.best.label+" ("+pct(n.best.pct)+" "+t("delivered")+"), "+t("worstIs")+" "+n.worst.label+" ("+pct(n.worst.pct)+")";
    }
    var g=n.growth;
    var gt=(g===null||g===undefined)?"":". "+t("changeOn")+" "+((g>=0?"+":"")+(Math.round(g*10)/10)+"%");
    return head+bw+gt+".";
  }
  function renderProfile(){
    var n=S.sel||S.tree.root;
    el("pCrumb").textContent=pathLabel(n);
    el("pTitle").textContent=t("revenue");
    animatePct(el("pPct"),n.share);
    el("pOf").textContent=t("of");
    el("pRevenue").textContent=money(n.revenue);
    el("pOrders").textContent=num(n.orders);
    el("pAov").textContent=money(n.orders?n.revenue/n.orders:0);
    el("pLate").textContent=pct(n.pct===null||n.pct===undefined?null:100-n.pct);
    drawChart(S.trend);
    var top=(n.children||[]).slice(0,4);
    el("pTop").innerHTML="<h3>"+esc(t("largest"))+"</h3>"+top.map(function(x){
      return "<div><span>"+esc(x.label)+"</span><b>"+money(x.revenue)+" · "+pct(x.share)+"</b></div>";}).join("");
    el("pNote").textContent=sentence(n);
  }
  function drawChart(rows){
    var W=300,H=150,pad=8,base=H-16,top=10,n=Math.max(rows.length,1);
    var max=Math.max.apply(null,rows.map(function(r){return r.revenue;}).concat([1]));
    var step=(W-pad*2)/n,bw=Math.min(20,step*0.66),bars=[],parts=[];
    parts.push('<line x1="'+pad+'" y1="'+top+'" x2="'+(W-pad)+'" y2="'+top+'" stroke="rgba(236,207,117,.35)" stroke-width="1" stroke-dasharray="4 4"/>');
    rows.forEach(function(r,i){
      var h=Math.max(2,(base-top)*r.revenue/max),x=pad+step*i+(step-bw)/2;
      bars.push({x:x,h:h,fill:(i===rows.length-1)?"url(#seg)":"rgba(54,155,131,.65)"});
      parts.push('<text x="'+(x+bw/2).toFixed(1)+'" y="'+(H-3)+'" text-anchor="middle" font-size="7" fill="#5f6f66">'+esc(String(r.period).slice(2))+'</text>');
    });
    el("pChart").innerHTML=parts.join("")+'<g id="pBars"></g>';
    var g=el("pBars"),t0=performance.now();
    (function grow(now){var p=Math.min((now-t0)/800,1),e=1-Math.pow(1-p,3);
      g.innerHTML=bars.map(function(b){var h=Math.max(0.5,b.h*e);
        return '<rect x="'+b.x.toFixed(1)+'" y="'+(base-h).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+h.toFixed(1)+'" rx="2" fill="'+b.fill+'"/>';}).join("");
      if(p<1)requestAnimationFrame(grow);})(t0);
  }
  function renderStatus(){
    var n=S.sel||(S.tree?S.tree.root:null);
    if(!n)return;
    var k=S.summary?S.summary.kpis:null;
    el("statusLine").innerHTML=(n.pct===null||n.pct===undefined)
      ? (money(n.revenue)+" revenue · <b>"+num(n.orders)+"</b> orders · "+pct(n.share)+" "+t("of"))
      : (pct(n.pct)+" "+t("delivered")+" · <b>"+num(n.orders)+"</b> orders · "+money(n.revenue));
    el("gAmount").textContent=num(n.orders)+" orders";
    el("gCap").textContent=t("delivered")+" · "+money(n.revenue)+" revenue";
    el("crumb").textContent=t("crumb")+(S.summary?" · "+S.summary.label:"");
  }
  function loadTrend(){
    var n=S.sel||S.tree.root;
    return get("/api/dash/trend"+baseQuery()+filterQs(n)).then(function(res){S.trend=res.rows;});
  }
  function refresh(animate){
    var q=baseQuery();
    el("treeSvg").classList.add("skel");
    Promise.all([get("/api/dash/summary"+q),get("/api/dash/children"+q+(q?"&":"?")+"by="+S.tab+"&limit=8"),
                 get("/api/dash/trend"+q)]).then(function(r){
      S.summary=r[0];S.trend=r[2].rows;
      S.tree={root:makeRoot(),index:{}};
      var kids=r[1].rows.map(function(x){return nodeFromRow(x,1,S.tab,{});});
      kids.forEach(function(k){k.parent=S.tree.root;S.tree.index[k.id]=k;});
      S.tree.root.children=kids;bestWorst(S.tree.root);
      S.tree.index["root"]=S.tree.root;S.sel=S.tree.root;
      renderStatus();drawGauge(S.summary.kpis.delivered_pct);
      renderTree(animate!==false);renderProfile();
      el("treeSvg").classList.remove("skel");
    }).catch(function(e){el("treeSvg").classList.remove("skel");el("statusLine").textContent=e.message;});
  }
  function replay(){
    el("gv").dataset.v="0";el("gv").textContent="0";
    if(el("pPct")){el("pPct").dataset.v="0";el("pPct").textContent="0%";}
    drawGauge(S.summary?S.summary.kpis.delivered_pct:0);
    renderTree(true);renderProfile();
  }
  function pills(){
    var ms=monthsOf();if(!ms.length)return;
    var years=[];ms.forEach(function(m){var y=m.slice(0,4);if(years.indexOf(y)<0)years.push(y);});
    el("fyPills").innerHTML=years.map(function(y){
      return '<button type="button" data-fy="'+y+'" class="'+(String(S.year)===y?"on":"")+'">'+y+'</button>';}).join("");
    Array.prototype.forEach.call(el("fyPills").querySelectorAll("button"),function(b){
      b.onclick=function(){S.year=b.getAttribute("data-fy");S.quarter=null;S.sel=null;pills();refresh(true);};});
    var qp=el("qPills");
    if(qp){
      var qs=["","1","2","3","4"];
      qp.innerHTML=qs.map(function(x){var on=(S.quarter===null&&x==="")||String(S.quarter)===x;
        return '<button type="button" data-q="'+x+'" class="'+(on?"on":"")+'">'+(x===""?t("all"):"Q"+x)+'</button>';}).join("");
      Array.prototype.forEach.call(qp.querySelectorAll("button"),function(b){
        b.onclick=function(){var v=b.getAttribute("data-q");S.quarter=v===""?null:+v;S.sel=null;pills();refresh(true);};});
    }
  }
  function applyLang(){
    document.documentElement.lang=LANG;
    document.documentElement.dir=(LANG==="ar")?"rtl":"ltr";
    el("gof").textContent=t("delivered");
    el("q").placeholder=t("search");
    el("reset").textContent=t("reset");
    el("replay").textContent=t("replay");
    el("export").textContent=t("export");
    el("lRevenue").textContent=t("revenue");
    el("lOrders").textContent=t("orders");
    el("lAov").textContent=t("aov");
    el("lLate").textContent=t("late");
    el("lPeriods").textContent=t("periods");
    el("lGold").textContent=t("gold");
    el("lBar").textContent=t("bar");
    el("lPct").textContent=t("right");
    el("lRole").textContent=t("role");
    el("lStatus").textContent=t("status");
    el("lHome").textContent=t("home");
    el("lSource").textContent=t("source");
    var labels={state:"tabState",category:"tabCategory",month:"tabMonth",payment:"tabPayment"};
    Array.prototype.forEach.call(document.querySelectorAll("#tabs button"),function(b){b.textContent=t(labels[b.getAttribute("data-tab")]);});
    el("lang-en").classList.toggle("on",LANG==="en");
    el("lang-ar").classList.toggle("on",LANG==="ar");
    if(S.meta)pills();
    if(S.tree){renderStatus();renderTree(false);renderProfile();}
  }
  el("lang-en").onclick=function(){if(LANG!=="en"){LANG="en";applyLang();}};
  el("lang-ar").onclick=function(){if(LANG!=="ar"){LANG="ar";applyLang();}};
  el("replay").onclick=replay;
  Array.prototype.forEach.call(document.querySelectorAll("#tabs button"),function(b){
    b.onclick=function(){S.tab=b.getAttribute("data-tab");S.sel=null;
      Array.prototype.forEach.call(document.querySelectorAll("#tabs button"),function(x){x.classList.toggle("on",x===b);});
      refresh(true);};});
  el("q").addEventListener("input",function(){
    S.filter=this.value.trim();
    if(!S.tree)return;
    if(S.filter&&S.tree.root.children&&S.tree.root.children.length<20){
      var old={};S.tree.root.children.forEach(function(k){old[k.id]=k;});
      loadChildren(S.tree.root,60).then(function(kids){
        kids.forEach(function(k){var before=old[k.id];if(before){k.children=before.children;k.expanded=before.expanded;}S.tree.index[k.id]=k;});
        renderTree(false);});
      return;
    }
    renderTree(false);
  });
  el("reset").onclick=function(){
    S.sel=null;S.filter="";el("q").value="";
    var ms=monthsOf();
    S.year=ms.length?ms[ms.length-1].slice(0,4):null;S.quarter=null;
    pills();refresh(true);
  };
  get("/api/dash/meta").then(function(m){
    S.meta=m;
    var ms=m.months||[];
    S.year=ms.length?ms[ms.length-1].slice(0,4):null;
    S.quarter=null;
    applyLang();pills();refresh(true);
  }).catch(function(e){el("statusLine").textContent=e.message;});
})();
</script>
</body>
</html>
"""
