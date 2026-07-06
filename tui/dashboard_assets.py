"""Static CSS + JS for the HTML dashboard, kept out of dashboard.py so the Python
there stays about data → document structure. No build step, no dependency: the
JS draws every chart as inline SVG from the embedded payload."""

CSS = r"""
:root {
  --plane:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e;
  --muted:#898781; --grid:#e1e0d9; --axis:#c3c2b7; --good:#006300;
  --border:rgba(11,11,11,0.10); --band:rgba(11,11,11,0.04);
  --val:#2a78d6; --spend:#eb6834;
  --radius:14px; --sans:system-ui,-apple-system,"Segoe UI",sans-serif;
}
:root[data-theme=dark], :root:not([data-theme=light]) {}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme=light]) {
    --plane:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink2:#c3c2b7;
    --muted:#898781; --grid:#2c2c2a; --axis:#383835; --good:#0ca30c;
    --border:rgba(255,255,255,0.10); --band:rgba(255,255,255,0.05);
    --val:#3987e5; --spend:#d95926;
  }
}
:root[data-theme=dark] {
  --plane:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink2:#c3c2b7;
  --muted:#898781; --grid:#2c2c2a; --axis:#383835; --good:#0ca30c;
  --border:rgba(255,255,255,0.10); --band:rgba(255,255,255,0.05);
  --val:#3987e5; --spend:#d95926;
}
* { box-sizing:border-box; }
body { margin:0; background:var(--plane); color:var(--ink);
  font-family:var(--sans); line-height:1.5; -webkit-font-smoothing:antialiased; }
.wrap { max-width:1080px; margin:0 auto; padding:32px 24px 64px; }
a { color:inherit; }
header { display:flex; justify-content:space-between; align-items:baseline;
  gap:16px; flex-wrap:wrap; margin-bottom:4px; }
h1 { font-size:20px; font-weight:600; margin:0; letter-spacing:-0.01em; }
.sub { color:var(--ink2); font-size:13px; margin:2px 0 0; }
.coverage { color:var(--muted); font-size:12px; margin:10px 0 24px;
  font-variant-numeric:tabular-nums; }
.coverage .warn { color:var(--spend); }

.hero { display:grid; grid-template-columns:minmax(220px,1fr) 2fr; gap:16px;
  margin-bottom:16px; }
@media (max-width:720px){ .hero{ grid-template-columns:1fr; } }
.card { background:var(--surface); border:1px solid var(--border);
  border-radius:var(--radius); padding:20px; }
.hero-num { font-size:52px; font-weight:600; letter-spacing:-0.02em; line-height:1;
  margin:6px 0 8px; color:var(--good); }
.hero-num.neg { color:var(--spend); }
.hero-lbl { color:var(--ink2); font-size:13px; }
.hero-note { color:var(--muted); font-size:12px; margin-top:10px; }
.tiles { display:grid; grid-template-columns:repeat(4,1fr); gap:1px;
  background:var(--border); border:1px solid var(--border);
  border-radius:var(--radius); overflow:hidden; }
@media (max-width:720px){ .tiles{ grid-template-columns:repeat(2,1fr); } }
.tile { background:var(--surface); padding:16px 18px; }
.tile .v { font-size:26px; font-weight:600; letter-spacing:-0.01em; }
.tile .l { color:var(--ink2); font-size:12px; margin-top:2px; }
.tile .s { color:var(--muted); font-size:11px; margin-top:4px; }

.controls { display:flex; gap:12px; align-items:center; margin:24px 0 18px;
  flex-wrap:wrap; }
.seg { display:inline-flex; background:var(--surface); border:1px solid var(--border);
  border-radius:10px; padding:3px; }
.seg button { appearance:none; border:0; background:transparent; color:var(--ink2);
  font:inherit; font-size:13px; padding:6px 16px; border-radius:7px; cursor:pointer; }
.seg button[aria-pressed=true] { background:var(--band); color:var(--ink);
  font-weight:600; box-shadow:inset 0 0 0 1px var(--border); }
.spacer { flex:1; }
.ghost { appearance:none; border:1px solid var(--border); background:var(--surface);
  color:var(--ink2); font:inherit; font-size:12px; padding:6px 12px; border-radius:8px;
  cursor:pointer; }

.chart { margin-bottom:16px; position:relative; }
.chart h2 { font-size:15px; font-weight:600; margin:0; }
.chart .desc { color:var(--ink2); font-size:12.5px; margin:2px 0 12px; }
.legend { display:flex; gap:16px; flex-wrap:wrap; margin:0 0 8px; }
.legend .item { display:inline-flex; align-items:center; gap:7px;
  color:var(--ink2); font-size:12px; }
.legend .key { width:14px; height:3px; border-radius:2px; flex:none; }
.legend .key.dot { width:9px; height:9px; border-radius:2px; }
svg.plot { width:100%; height:auto; display:block; overflow:visible; }
.plot text { font-family:var(--sans); }

.tip { position:absolute; pointer-events:none; z-index:5; min-width:150px;
  background:var(--surface); border:1px solid var(--border); border-radius:10px;
  padding:9px 11px; font-size:12px; box-shadow:0 6px 24px rgba(0,0,0,0.14);
  opacity:0; transition:opacity .08s; }
.tip .k { color:var(--ink2); font-size:11px; margin-bottom:6px;
  font-variant-numeric:tabular-nums; }
.tip .row { display:flex; align-items:center; gap:8px; margin-top:3px; }
.tip .row .key { width:12px; height:3px; border-radius:2px; flex:none; }
.tip .row .nm { color:var(--ink2); flex:1; white-space:nowrap; }
.tip .row .vv { font-weight:600; font-variant-numeric:tabular-nums;
  margin-left:auto; padding-left:10px; }
.tip .tot { border-top:1px solid var(--border); margin-top:6px; padding-top:5px;
  display:flex; justify-content:space-between; font-weight:600; }

details.data { margin-top:10px; }
details.data summary { color:var(--muted); font-size:12px; cursor:pointer;
  list-style:none; }
details.data summary::-webkit-details-marker { display:none; }
details.data summary::before { content:"▸ "; }
details.data[open] summary::before { content:"▾ "; }
.tbl-scroll { overflow-x:auto; margin-top:8px; }
table.data { border-collapse:collapse; font-size:12px; width:100%;
  font-variant-numeric:tabular-nums; }
table.data th, table.data td { padding:4px 10px; text-align:right;
  border-bottom:1px solid var(--grid); white-space:nowrap; }
table.data th:first-child, table.data td:first-child { text-align:left; }
table.data thead th { color:var(--ink2); font-weight:600; position:sticky; top:0;
  background:var(--surface); }

table.prov { border-collapse:collapse; width:100%; font-size:13px;
  font-variant-numeric:tabular-nums; }
table.prov th, table.prov td { padding:8px 12px; text-align:right;
  border-bottom:1px solid var(--grid); }
table.prov th:first-child, table.prov td:first-child { text-align:left; }
table.prov thead th { color:var(--ink2); font-weight:600; }
table.prov .name { display:inline-flex; align-items:center; gap:8px; }
table.prov .swatch { width:10px; height:10px; border-radius:3px; flex:none; }
table.prov .pos { color:var(--good); }
table.prov tfoot td { font-weight:600; border-top:2px solid var(--axis);
  border-bottom:0; }

.flagged { margin-top:20px; display:flex; flex-direction:column; gap:8px; }
.flag { display:flex; gap:10px; align-items:baseline; font-size:12.5px;
  color:var(--ink2); }
.flag .tag { color:var(--spend); font-weight:600; flex:none; }
footer { margin-top:32px; color:var(--muted); font-size:11.5px; line-height:1.6; }
"""

JS = r"""
const NS="http://www.w3.org/2000/svg";
const state={ gran:"month" };
const el=(t,a={})=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);return e;};
const q=(s,r=document)=>r.querySelector(s);

const money=x=>{if(Math.abs(x)<0.005)x=0;return (x<0?"-":"")+"$"+Math.abs(x).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});};
const moneyC=x=>{const a=Math.abs(x),s=x<0?"-":"";if(a>=1e6)return s+"$"+(a/1e6).toFixed(1)+"M";if(a>=1e3)return s+"$"+(a/1e3).toFixed(1)+"K";return s+"$"+a.toFixed(a<10?2:0);};
const tokC=x=>{if(x>=1e9)return (x/1e9).toFixed(1)+"B";if(x>=1e6)return (x/1e6).toFixed(1)+"M";if(x>=1e3)return (x/1e3).toFixed(0)+"K";return ""+x;};
const intC=x=>x.toLocaleString();

function mode(){
  const t=document.documentElement.getAttribute("data-theme");
  if(t)return t;
  return matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";
}
const provColor=n=>{const c=DATA.colors[n];return c?c[mode()]:"#898781";};

function niceMax(v){
  if(v<=0)return 1;
  const p=Math.pow(10,Math.floor(Math.log10(v))), n=v/p;
  const step=n<=1?1:n<=2?2:n<=2.5?2.5:n<=5?5:10;
  return step*p;
}
function ticks(max,n=4){const out=[];for(let i=0;i<=n;i++)out.push(max*i/n);return out;}

function roundedTop(x,y,w,h,r){
  r=Math.max(0,Math.min(r,h,w/2));
  if(h<=0)return "";
  return `M${x},${y+h} V${y+r} A${r},${r} 0 0 1 ${x+r},${y} H${x+w-r} A${r},${r} 0 0 1 ${x+w},${y+r} V${y+h} Z`;
}

// Draw a column chart (stacked OR grouped) into `host`, wire hover to `tip`.
function drawColumns(host, tip, cfg){
  host.textContent="";
  const {keys, series, stacked, fmt, fmtAxis}=cfg;
  const W=960,H=380, m={l:66,r:16,t:14,b:44};
  const pw=W-m.l-m.r, ph=H-m.t-m.b, y1=m.t+ph;
  const svg=el("svg",{class:"plot",viewBox:`0 0 ${W} ${H}`,
    preserveAspectRatio:"xMidYMid meet", role:"img"});

  let max=0;
  keys.forEach((_,i)=>{
    if(stacked){let s=0;series.forEach(se=>s+=se.data[i]);max=Math.max(max,s);}
    else series.forEach(se=>max=Math.max(max,se.data[i]));
  });
  max=niceMax(max);
  const Y=v=>y1-(v/max)*ph;

  ticks(max).forEach(tv=>{
    const y=Y(tv);
    svg.appendChild(el("line",{x1:m.l,y1:y,x2:m.l+pw,y2:y,stroke:"var(--grid)","stroke-width":1}));
    const tx=el("text",{x:m.l-10,y:y+4,"text-anchor":"end","font-size":11,fill:"var(--muted)"});
    tx.textContent=fmtAxis(tv); svg.appendChild(tx);
  });
  svg.appendChild(el("line",{x1:m.l,y1:y1,x2:m.l+pw,y2:y1,stroke:"var(--axis)","stroke-width":1}));

  const bw=pw/keys.length;
  const GAP=2;
  const nS=series.length;
  const colW=Math.min(24, bw*0.66);
  const grpW=stacked?colW:Math.min(colW, (bw*0.7-GAP*(nS-1))/nS);

  const xLabelStep=Math.ceil(keys.length/12);
  keys.forEach((k,i)=>{
    const cx=m.l+bw*i+bw/2;
    if(stacked){
      let acc=0, segs=[];
      series.forEach(se=>{ if(se.data[i]>0) segs.push(se); });
      segs.forEach((se,si)=>{
        const v=se.data[i];
        let y0=Y(acc), y2=Y(acc+v); let h=y0-y2;
        // 2px surface gap between touching segments
        const top = si===segs.length-1;
        if(!top){ y2+=0; }
        if(si>0){ h-=GAP; }
        const r=top?4:0;
        svg.appendChild(el("path",{d:roundedTop(cx-colW/2, y2, colW, Math.max(0,h), r),
          fill:provColor(se.name)}));
        acc+=v;
      });
    } else {
      const gx=cx-(nS*grpW+(nS-1)*GAP)/2;
      series.forEach((se,si)=>{
        const v=se.data[i]; const y2=Y(v); const h=y1-y2;
        svg.appendChild(el("path",{d:roundedTop(gx+si*(grpW+GAP), y2, grpW, Math.max(0,h), 4),
          fill:se.color}));
      });
    }
    if(i%xLabelStep===0){
      const tx=el("text",{x:cx,y:y1+18,"text-anchor":"middle","font-size":11,fill:"var(--muted)"});
      tx.textContent=k; svg.appendChild(tx);
    }
  });

  // hover: one transparent band per bucket, tooltip lists every series
  const bandHi=el("rect",{x:0,y:m.t,width:0,height:ph,fill:"var(--band)",opacity:0});
  svg.appendChild(bandHi);
  keys.forEach((k,i)=>{
    const hit=el("rect",{x:m.l+bw*i,y:m.t,width:bw,height:ph,fill:"transparent",
      tabindex:0, role:"button"});
    hit.setAttribute("aria-label", k);
    const show=(ev)=>{
      bandHi.setAttribute("x",m.l+bw*i); bandHi.setAttribute("width",bw);
      bandHi.setAttribute("opacity",1);
      let rows="", tot=0;
      series.forEach(se=>{
        if(stacked && se.data[i]===0) return;
        tot+=se.data[i];
        const c=stacked?provColor(se.name):se.color;
        const r=document.createElement("div"); r.className="row";
        const kk=document.createElement("span"); kk.className="key"; kk.style.background=c;
        const nm=document.createElement("span"); nm.className="nm"; nm.textContent=se.name;
        const vv=document.createElement("span"); vv.className="vv"; vv.textContent=fmt(se.data[i]);
        r.append(kk,nm,vv); rows+="";
        se._node=r;
      });
      tip.textContent="";
      const kd=document.createElement("div"); kd.className="k"; kd.textContent=k; tip.appendChild(kd);
      series.forEach(se=>{ if(!(stacked&&se.data[i]===0)) tip.appendChild(se._node); });
      if(stacked){ const t=document.createElement("div"); t.className="tot";
        const a=document.createElement("span"); a.textContent="Total";
        const b=document.createElement("span"); b.textContent=fmt(tot);
        t.append(a,b); tip.appendChild(t); }
      tip.style.opacity=1;
      const host_r=host.getBoundingClientRect();
      const px=(ev.clientX!==undefined?ev.clientX:host_r.left+host_r.width*((m.l+bw*i+bw/2)/W))-host_r.left;
      const py=(ev.clientY!==undefined?ev.clientY:host_r.top+40)-host_r.top;
      const tw=tip.offsetWidth;
      tip.style.left=Math.max(0,Math.min(px+14, host.clientWidth-tw-4))+"px";
      tip.style.top=Math.max(0,py-10)+"px";
    };
    hit.addEventListener("pointermove",show);
    hit.addEventListener("pointerenter",show);
    hit.addEventListener("focus",show);
    hit.addEventListener("pointerleave",()=>{tip.style.opacity=0;bandHi.setAttribute("opacity",0);});
    hit.addEventListener("blur",()=>{tip.style.opacity=0;bandHi.setAttribute("opacity",0);});
    svg.appendChild(hit);
  });
  host.appendChild(svg);
}

function legend(host, items, dot){
  host.textContent="";
  items.forEach(it=>{
    const s=document.createElement("span"); s.className="item";
    const k=document.createElement("span"); k.className="key"+(dot?" dot":"");
    k.style.background=it.color;
    const t=document.createElement("span"); t.textContent=it.name;
    s.append(k,t); host.appendChild(s);
  });
}

function dataTable(host, keys, series, fmt){
  host.textContent="";
  const wrap=document.createElement("div"); wrap.className="tbl-scroll";
  const tb=document.createElement("table"); tb.className="data";
  const thead=document.createElement("thead"); const htr=document.createElement("tr");
  ["",...keys].forEach(h=>{const th=document.createElement("th");th.textContent=h;htr.appendChild(th);});
  thead.appendChild(htr); tb.appendChild(thead);
  const body=document.createElement("tbody");
  series.forEach(se=>{
    const tr=document.createElement("tr");
    const th=document.createElement("th"); th.textContent=se.name; tr.appendChild(th);
    keys.forEach((_,i)=>{const td=document.createElement("td");td.textContent=se.data[i]?fmt(se.data[i]):"·";tr.appendChild(td);});
    body.appendChild(tr);
  });
  tb.appendChild(body); wrap.appendChild(tb); host.appendChild(wrap);
}

function render(){
  const g=DATA.grans[state.gran];
  const keys=g.keys;

  // 1 — net position (grouped: value vs spend)
  const netSeries=[
    {name:"API-equivalent value", data:g.net.value, color:"var(--val)"},
    {name:"Metered spend", data:g.net.spend, color:"var(--spend)"},
  ];
  drawColumns(q("#chart-net"), q("#tip-net"),
    {keys, series:netSeries, stacked:false, fmt:money, fmtAxis:moneyC});
  legend(q("#leg-net"), [{name:"API-equivalent value",color:"var(--val)"},
    {name:"Metered spend",color:"var(--spend)"}]);
  dataTable(q("#tbl-net"), keys, netSeries, money);

  // provider series (shared roster + colors) for value & tokens
  const provSeries=metric=>DATA.order.map(n=>({name:n, data:g.series[n][metric]}));

  // 2 — value by provider (stacked $)
  const vs=provSeries("value");
  drawColumns(q("#chart-val"), q("#tip-val"),
    {keys, series:vs, stacked:true, fmt:money, fmtAxis:moneyC});
  legend(q("#leg-val"), DATA.order.map(n=>({name:n,color:provColor(n)})), true);
  dataTable(q("#tbl-val"), keys, vs, money);

  // 3 — token usage by provider (stacked tokens)
  const ts=provSeries("tokens");
  drawColumns(q("#chart-tok"), q("#tip-tok"),
    {keys, series:ts, stacked:true, fmt:intC, fmtAxis:tokC});
  legend(q("#leg-tok"), DATA.order.map(n=>({name:n,color:provColor(n)})), true);
  dataTable(q("#tbl-tok"), keys, ts, intC);
}

// granularity control
document.querySelectorAll(".seg button").forEach(b=>{
  b.addEventListener("click",()=>{
    state.gran=b.dataset.gran;
    document.querySelectorAll(".seg button").forEach(x=>x.setAttribute("aria-pressed", x===b));
    render();
  });
});
// theme toggle (auto → light → dark → auto)
q("#theme").addEventListener("click",()=>{
  const cur=document.documentElement.getAttribute("data-theme");
  const next=cur==="light"?"dark":cur==="dark"?null:"light";
  if(next)document.documentElement.setAttribute("data-theme",next);
  else document.documentElement.removeAttribute("data-theme");
  q("#theme").textContent="Theme: "+(next||"auto");
  render();
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change",()=>{
  if(!document.documentElement.getAttribute("data-theme")) render();
});
render();
"""
