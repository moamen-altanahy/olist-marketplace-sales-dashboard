fetch('data/cube.json').then(r=>r.json()).then(D=>{
const $=K.$,M=D.months,brl=v=>'R$'+K.fmt(v),bs=v=>'R$'+K.short(v);
const st={state:K.store.get('state','ALL'),cat:K.store.get('cat','ALL'),from:0,to:M.length-1};
const inR=m=>m>=st.from&&m<=st.to;
const catName=c=>c.replace(/_/g,' ');
function agg(){
 const A={rev:Array(M.length).fill(0),ord:Array(M.length).fill(0),items:0,fr:0,bycat:{},byst:{},bystAll:{}};
 const sOk=s=>st.state==='ALL'||D.states[s]===st.state;
 D.items.forEach(([m,s,c,rev,fr,it,o])=>{if(!inR(m))return;
  const cOk=st.cat==='ALL'||D.cats[c]===st.cat;
  if(sOk(s)){A.bycat[c]=(A.bycat[c]||0)+rev}
  if(cOk){A.byst[s]=A.byst[s]||{rev:0,ord:0};A.byst[s].rev+=rev;A.byst[s].ord+=o}
  if(sOk(s)&&cOk){A.rev[m]+=rev;A.items+=it;A.fr+=fr;if(st.cat!=='ALL')A.ord[m]+=o}});
 if(st.cat==='ALL')D.cube.forEach(([m,s,o])=>{if(inR(m)&&sOk(s))A.ord[m]+=o});
 const Q={n:0,days:0,dn:0,late:0,rn:0,rs:0,mon:M.map(()=>({o:0,dn:0,ds:0,l:0,rn:0,rs:0}))};
 D.cube.forEach(([m,s,o,pay,dn,ds,l,rn,rs])=>{if(!inR(m)||!sOk(s))return;Q.dn+=dn;Q.days+=ds;Q.late+=l;Q.rn+=rn;Q.rs+=rs;const q=Q.mon[m];q.dn+=dn;q.ds+=ds;q.l+=l;q.rn+=rn;q.rs+=rs});
 return{A,Q}}
function head(){
 const f=$('#f-main');f.innerHTML='';
 f.append(K.select([['ALL',{ar:'كل الولايات',en:'All states'}]].concat(D.states.map(s=>[s,s])),st.state,v=>{st.state=v;K.store.set('state',v);all()}));
 f.append(K.select([['ALL',{ar:'كل الفئات',en:'All categories'}]].concat(D.cats.map(c=>[c,catName(c)])),st.cat,v=>{st.cat=v;K.store.set('cat',v);all()}));
 const a=K.select(M.map((m,i)=>[i,m]),st.from,v=>{st.from=Math.min(+v,st.to);all()}),b=K.select(M.map((m,i)=>[i,m]),st.to,v=>{st.to=Math.max(+v,st.from);all()});a.value=st.from;b.value=st.to;f.append(a,b);
}
function body(){
 const {A,Q}=agg(),s=st.from,e=st.to;const lab=M.slice(s,e+1),rev=A.rev.slice(s,e+1),ord=A.ord.slice(s,e+1);
 const R=rev.reduce((a,b)=>a+b,0),O=ord.reduce((a,b)=>a+b,0);
 const k=$('#k-ov');k.innerHTML='';
 [[{ar:'مبيعات المنتجات',en:'Product sales'},brl(R)],[{ar:'طلبات',en:'Orders'},K.fmt(O)],[{ar:'متوسط الطلب',en:'Avg order'},brl(O?R/O:0)],[{ar:'أصناف مباعة',en:'Items sold'},K.fmt(A.items),(K.lang==='ar'?'شحن ':'freight ')+bs(A.fr)]].forEach(a=>k.append(K.kpi(a[0],a[1],a[2])));
 K.line($('#c-month'),lab,[{name:{ar:'مبيعات',en:'Sales'},data:rev,color:'#1e40af'}],{fmt:bs,full:brl});
 const cats=Object.entries(A.bycat).sort((a,b)=>b[1]-a[1]);
 K.bars($('#c-cat'),cats.slice(0,10).map(([c,v])=>({label:catName(D.cats[c]),value:v,color:D.cats[c]===st.cat?'#0d9488':null,onclick:()=>{st.cat=D.cats[c];K.store.set('cat',st.cat);all()}})),{fmt:bs});
 const sts=Object.entries(A.byst).sort((a,b)=>b[1].rev-a[1].rev);
 K.bars($('#c-st'),sts.slice(0,10).map(([i,v])=>({label:D.states[i],value:v.rev,color:D.states[i]===st.state?'#0d9488':null,onclick:()=>{st.state=D.states[i];K.store.set('state',st.state);all()}})),{fmt:bs});
 const tot=sts.reduce((a,[,v])=>a+v.rev,0),sp=(A.byst[D.states.indexOf('SP')]||{rev:0}).rev;
 const best=lab[rev.indexOf(Math.max(...rev))];
 $('#insight').textContent=K.lang==='ar'?`ولاية SP (ساو باولو) لوحدها ${K.pct(tot?sp/tot:0,0)} من المبيعات في الاختيار الحالي. أعلى شهر ${best}. الداتا فيها ${K.fmt(D.raw.orders)} طلب حقيقي من 2017-01 إلى 2018-08.`:`State SP (São Paulo) alone is ${K.pct(tot?sp/tot:0,0)} of sales in the current selection. Peak month ${best}. The data holds ${K.fmt(D.raw.orders)} real orders from 2017-01 to 2018-08.`;
 // states table
 const rows=D.states.map((x,i)=>{const v=A.byst[i]||{rev:0,ord:0};return{state:x,rev:v.rev,ord:v.ord,aov:v.ord?v.rev/v.ord:0,share:tot?v.rev/tot:0}}).filter(r=>r.rev>0);
 K.table($('#t-ge'),[{h:{ar:'الولاية',en:'State'},k:'state'},{h:{ar:'مبيعات (ريال)',en:'Sales R$'},k:'rev',n:1,f:v=>K.fmt(v)},{h:{ar:'طلبات',en:'Orders'},k:'ord',n:1,f:v=>K.fmt(v)},{h:{ar:'متوسط الطلب',en:'Avg order'},k:'aov',n:1,f:v=>K.fmt(v,1)},{h:{ar:'حصة',en:'Share'},k:'share',n:1,f:v=>K.pct(v)}],rows,{sort:1,file:'states.csv',pageSize:14,onrow:r=>{st.state=r.state;K.store.set('state',st.state);all()}});
 // delivery
 const kd=$('#k-de');kd.innerHTML='';
 [[{ar:'متأخر عن الموعد',en:'Late vs promise'},K.pct(Q.dn?Q.late/Q.dn:0)],[{ar:'متوسط أيام التوصيل',en:'Avg delivery days'},K.fmt(Q.dn?Q.days/Q.dn:0,1)],[{ar:'متوسط التقييم',en:'Avg review'},(Q.rn?Q.rs/Q.rn:0).toFixed(2),K.fmt(Q.rn)+(K.lang==='ar'?' تقييم':' reviews')],[{ar:'طلبات تم توصيلها',en:'Delivered orders'},K.fmt(Q.dn)]].forEach(a=>kd.append(K.kpi(a[0],a[1],a[2])));
 const mm=Q.mon.slice(s,e+1);
 K.cols($('#c-late'),lab,[{name:'%',data:mm.map(q=>q.dn?q.l/q.dn:0)}],{fmt:v=>K.pct(v,0),full:v=>K.pct(v,1),colorFn:v=>v>.1?'#dc2626':'#1e40af'});
 K.line($('#c-days'),lab,[{name:{ar:'أيام',en:'Days'},data:mm.map(q=>q.dn?q.ds/q.dn:0),color:'#0d9488'}],{fmt:v=>v.toFixed(0),full:v=>v.toFixed(1),minAuto:1});
 K.line($('#c-rev'),lab,[{name:{ar:'تقييم',en:'Review'},data:mm.map(q=>q.rn?q.rs/q.rn:0),color:'#d97706'}],{fmt:v=>v.toFixed(1),full:v=>v.toFixed(2),minAuto:1});
 // payments
 const PT={credit_card:['بطاقة ائتمان','Credit card'],boleto:['بوليتو (تحويل بنكي)','Boleto (bank slip)'],voucher:['قسيمة','Voucher'],debit_card:['بطاقة خصم','Debit card'],not_defined:['غير محدد','Not defined']};
 const pn=t=>PT[t]?PT[t][K.lang==='ar'?0:1]:t;
 const pv=D.ptypes.map(()=>0),pm=D.ptypes.map(()=>M.map(()=>0));
 D.pay.forEach(([m,s,t,v])=>{if(!inR(m)||(st.state!=='ALL'&&D.states[s]!==st.state))return;pv[t]+=v;pm[t][m]+=v});
 K.bars($('#c-pay'),D.ptypes.map((t,i)=>({label:pn(t),value:pv[i]})).filter(x=>x.value>0).sort((a,b)=>b.value-a.value),{fmt:bs});
 const keep=D.ptypes.map((t,i)=>i).filter(i=>pv[i]>0);const tm=lab.map((_,j)=>keep.reduce((a,i)=>a+pm[i][s+j],0)||1);
 K.line($('#c-payt'),lab,keep.map(i=>({name:pn(D.ptypes[i]),data:lab.map((_,j)=>pm[i][s+j]/tm[j])})),{fmt:v=>K.pct(v,0),full:v=>K.pct(v,1)});
 // categories table
 const crow=Object.entries(A.bycat).map(([c,v])=>({cat:catName(D.cats[c]),rev:v})).sort((a,b)=>b.rev-a.rev);const ct=crow.reduce((a,r)=>a+r.rev,0);crow.forEach(r=>r.share=r.rev/ct);
 K.table($('#t-ca'),[{h:{ar:'الفئة',en:'Category'},k:'cat'},{h:{ar:'مبيعات (ريال)',en:'Sales R$'},k:'rev',n:1,f:v=>K.fmt(v)},{h:{ar:'حصة',en:'Share'},k:'share',n:1,f:v=>K.pct(v,1)}],crow,{sort:1,file:'categories.csv',pageSize:15,onrow:r=>{st.cat=D.cats.find(c=>catName(c)===r.cat);K.store.set('cat',st.cat);all()}});
}
const sub=()=>$('#sub').textContent=K.lang==='ar'?`${K.fmt(D.raw.orders)} طلب حقيقي، ${K.fmt(D.raw.items)} صنف، ${D.raw.categories} فئة. بيانات Olist (البرازيل).`:`${K.fmt(D.raw.orders)} real orders, ${K.fmt(D.raw.items)} items, ${D.raw.categories} categories. Olist (Brazil) data.`;
$('#foot').innerHTML=`<span data-ar="البيانات: Olist Brazilian E-Commerce Public Dataset (Kaggle، رخصة CC BY-NC-SA 4.0). طلبات حقيقية 2017-2018، بدون الطلبات الملغاة. العملة ريال برازيلي. الكود مفتوح." data-en="Data: Olist Brazilian E-Commerce Public Dataset (Kaggle, CC BY-NC-SA 4.0). Real orders 2017-2018, cancelled orders excluded. Currency: Brazilian real. Open code."></span> <a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce">kaggle.com/datasets/olistbr</a>`;
$('#lang').onclick=()=>K.setLang(K.lang==='ar'?'en':'ar');
function all(){K.i18n();$('#lang').textContent=K.lang==='ar'?'English':'العربية';sub();head();body()}
K.onLang(all);all();K.tabs();
});
