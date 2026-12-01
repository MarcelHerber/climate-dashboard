const assert=require("node:assert/strict");const {defs,event,accumulate,fresh,datesBetween,value}=require("../europa_kenntage.js");
const F={tx:0,tn:1,tx_anom:2};
for(const [kind,d] of Object.entries(defs)){if(!d[1])continue;const s={kind,field:d[1],op:d[2],threshold:d[3]},row=[0,0];row[F[s.field]]=s.threshold*10;assert.equal(event(row,F,s),s.op==="ge"||s.op==="le");row[F[s.field]]=null;assert.equal(event(row,F,s),null);}
assert.equal(event([10,-10],F,{kind:"thaw"}),true);assert.equal(event([0,-10],F,{kind:"thaw"}),false);assert.equal(event([10,null],F,{kind:"thaw"}),null);
assert.equal(event([0,0,100],F,{kind:"anomaly",field:"tx_anom",op:"ge",threshold:10}),true);
const st=fresh();[true,true,null,true,false,true,true,true].forEach((v,i)=>accumulate(st,v,"2026-01-0"+(i+1)));assert.equal(st.valid,7);assert.equal(st.count,6);assert.equal(st.longest,3);assert.equal(st.first,"2026-01-01");assert.equal(st.last,"2026-01-08");assert.equal(value(st,"pct"),600/7);assert.equal(datesBetween("2024-02-28","2024-03-01").length,3);console.log("Kenntage: Grenzwerte, fehlende Werte, Serien, Schaltjahr OK.");

// ---- Stationsdiagramme (Jahresverlauf, kumulierte Anzahl, Balken pro Jahr)
const K=require("../europa_kenntage.js");
const ys=d=>[...d.matchAll(/[ML]([\d.]+) ([\d.]+)/g)].map(m=>[+m[1],+m[2]]);
assert.deepEqual(K.niceTicks(0,1,5),[0,.2,.4,.6,.8,1]);
{const t=K.niceTicks(-3.2,34.1,5);assert.ok(t[0]<=-3.2&&t[t.length-1]>=34.1);assert.ok(t.every((v,i)=>i===0||v>t[i-1]));assert.ok(t.every(v=>Number.isInteger(v)));}
assert.ok(K.niceTicks(5,5,5).length>=3);
assert.equal(K.pathWithGaps([0,1,2,3],[10,null,20,30]),"M0.0 10.0M2.0 20.0L3.0 30.0");
assert.deepEqual(K.isolatedPoints([1,null,2,3,null,4]),[0,5]);
assert.equal(K.daysInYear(2024),366);assert.equal(K.daysInYear(1900),365);assert.equal(K.daysInYear(2000),366);
assert.equal(K.dayOfYear("2026-11-26"),330);assert.equal(K.dayOfYear("2024-12-31"),366);assert.equal(K.dayOfYear("2026-01-01"),1);
const D=["2026-07-01","2026-07-02","2026-07-03","2026-07-04","2026-07-05"],V=[24,31.5,null,36,29],H=[false,true,null,true,false];
{
 const m=K.courseModel({dates:D,series:[{key:"tx",label:"Tmax",vals:V}],hits:H,threshold:{value:30,label:"≥ 30 °C",side:"above"}});
 assert.deepEqual([m.counts.days,m.counts.valid,m.counts.hits,m.counts.missing],[5,4,2,1]);
 assert.equal(m.hits.length,2);assert.equal(m.missing.length,1);assert.equal(m.missing[0].i,2);
 assert.equal((m.series[0].d.match(/M/g)||[]).length,2,"fehlender Tag trennt den Linienzug");
 const p=ys(m.series[0].d);assert.ok(p.every(([x,y])=>x>=m.fr.x0-.1&&x<=m.fr.x1+.1&&y>=m.fr.y0-.1&&y<=m.fr.y1+.1));
 assert.ok(m.threshold.y<m.yTicks.find(t=>t.v===20).y,"höhere Werte liegen weiter oben");
 assert.ok(m.zone&&m.zone.h>0&&Math.abs(m.zone.y+m.zone.h-m.threshold.y)<.01,"Zone liegt oberhalb der Schwelle");
 const svg=K.svgLines(m,'Test <"&>',"°C");
 assert.equal((svg.match(/class="kt-hit"/g)||[]).length,2);assert.ok(svg.includes('class="kt-threshold"'));assert.ok(svg.includes('class="kt-missing-band"'));
 assert.ok(!svg.includes('<"&>')&&svg.includes("&lt;&quot;&amp;&gt;"),"aria-label wird maskiert");
 const below=K.courseModel({dates:D,series:[{key:"tn",label:"Tmin",vals:[-1,-2,null,3,4]}],hits:[true,true,null,false,false],threshold:{value:0,label:"< 0 °C",side:"below"}});
 assert.ok(Math.abs(below.zone.y-below.threshold.y)<.01&&Math.abs(below.zone.y+below.zone.h-below.fr.y1)<.01,"Zone liegt unterhalb der Schwelle");
 assert.equal(K.courseModel({dates:D,series:[{key:"tx",label:"Tmax",vals:[null,null,null,null,null]}],hits:[null,null,null,null,null]}).empty,true);
 assert.equal(K.svgLines(K.courseModel({dates:D,series:[{key:"tx",label:"x",vals:[null,null,null,null,null]}],hits:[null,null,null,null,null]}),"a","°C"),"");
 const one=K.courseModel({dates:["2026-01-01"],series:[{key:"tx",label:"Tmax",vals:[5]}],hits:[false]});assert.equal(one.series[0].dots.length,1,"einzelner Tag erscheint als Punkt");
 const th=K.courseModel({dates:D,series:[{key:"tn",label:"Tmin",vals:[-2,-1,0,1,2]},{key:"tx",label:"Tmax",vals:[3,2,4,5,6]}],hits:[true,false,false,false,false],zero:true});
 assert.ok(th.zeroY!==null&&th.series.length===2,"Frostwechsel: Nulllinie und zwei Reihen");
}
{
 const m=K.cumModel({dates:D,hits:[true,true,null,false,true],label:"kum"});
 assert.deepEqual(m.cum,[1,2,2,2,3]);assert.equal(m.counts.hits,3);assert.equal(m.missing.length,1);
 const p=ys(m.series[0].d);assert.ok(p.every((q,i)=>i===0||q[1]<=p[i-1][1]+1e-6),"kumulierte Linie fällt in Pixeln nie");
 assert.equal(K.cumModel({dates:D,hits:[null,null,null,null,null],label:"k"}).empty,true);
}
{ // Ticks bleiben bei schmaler Zeichenfläche lesbar
 const months=[];for(let d=Date.UTC(2026,0,1);d<=Date.UTC(2026,10,26);d+=864e5)months.push(new Date(d).toISOString().slice(0,10));
 const X=w=>i=>w*i/(months.length-1);
 const wide=K.xTicksFor(months,X(900),900),narrow=K.xTicksFor(months,X(240),240);
 assert.equal(wide.length,11);assert.ok(narrow.length<wide.length&&narrow.every((t,i)=>i===0||t.x-narrow[i-1].x>=34));
 const few=K.xTicksFor(D,i=>i*100,400);assert.ok(few.length>=2&&few.length<=5);
}
assert.equal(K.familyOf("hot",defs),"x");assert.equal(K.familyOf("frost",defs),"n");assert.equal(K.familyOf("tropical",defs),"n");assert.equal(K.familyOf("thaw",defs),"b");
assert.equal(K.familyOf("custom",defs),null);assert.equal(K.familyOf("anomaly",defs),null);assert.equal(K.familyOf("gibtsnicht",defs),null);
// Historie: gültige und kaputte Einträge
const FAMS=["x","n","b"];
const good=()=>({y0:2019,vx:[365,366,300],vn:[360,366,0],vb:[360,366,0],c:[[10,20,5],[3,4,0],[0,1,0]]});
assert.equal(K.validHistoryEntry(good(),FAMS),true);
const bad=(f)=>{const e=good();f(e);return K.validHistoryEntry(e,FAMS);};
assert.equal(bad(e=>{e.vx[0]=366;}),false,"mehr gültige Tage als das Jahr hat (2019)");
assert.equal(bad(e=>{e.vx[1]=367;}),false);
assert.equal(bad(e=>{e.c[0][0]=-1;}),false);assert.equal(bad(e=>{e.c[0][0]=1.5;}),false);
assert.equal(bad(e=>{e.c[0][2]=301;}),false,"mehr Ereignistage als gültige Tmax-Tage");
assert.equal(bad(e=>{e.c[1][0]=361;}),false,"mehr Ereignistage als gültige Tmin-Tage");
assert.equal(bad(e=>{e.vb[0]=361;}),false,"beide Werte gültig kann nicht häufiger sein als einer");
assert.equal(bad(e=>{e.vn.pop();}),false);assert.equal(bad(e=>{e.c[2].push(0);}),false);assert.equal(bad(e=>{e.c.pop();}),false);
assert.equal(bad(e=>{e.y0="2019";}),false);assert.equal(bad(e=>{e.vx[0]=null;}),false);
assert.equal(K.validHistoryEntry(null,FAMS),false);assert.equal(K.validHistoryEntry(good(),["x","n","?"]),false);
assert.equal(K.validCurrentEntry({vx:100,vn:100,vb:99,c:[7,0,1]},FAMS,100),true);
assert.equal(K.validCurrentEntry({vx:101,vn:100,vb:99,c:[7,0,1]},FAMS,100),false,"mehr Tage als seit 1. Januar vergangen");
assert.equal(K.validCurrentEntry({vx:100,vn:100,vb:99,c:[101,0,1]},FAMS,100),false);
assert.equal(K.validCurrentEntry({vx:50,vn:100,vb:50,c:[51,0,0]},FAMS,100),false,"Ereignisse > gültige Tmax-Tage");
// Balken: Schaltjahr, Lückenregel, laufendes Jahr
{
 const e={y0:2019,vx:[365,366,300,250,0],vn:[365,366,300,250,0],vb:[365,366,300,250,0],c:[[10,20,5,40,0]]};
 const rows=K.barsModel({entry:e,kindIndex:0,family:"x",current:{year:2024,vx:100,vn:100,vb:100,c:[7]},through:"2024-04-09"});
 assert.deepEqual(rows.map(r=>r.year),[2019,2020,2021,2022,2023,2024]);
 assert.equal(rows[1].days,366);assert.equal(rows[0].days,365);
 assert.deepEqual(rows.map(r=>r.low),[false,false,false,true,false,false],"300/365 = 82 % reicht, 250/365 = 68 % ist lückenhaft");
 assert.deepEqual(rows.map(r=>r.none),[false,false,false,false,true,false],"ein Jahr ohne gültigen Tag ist keine Messung, nicht lückenhaft");
 assert.deepEqual(rows.map(r=>r.partial),[false,false,false,false,false,true]);
 assert.equal(rows[5].days,100,"laufendes Jahr: Abdeckung relativ zu den bisher vergangenen Tagen (9. April 2024 = Tag 100)");
 assert.equal(rows[5].cov,1);
 const sm=K.barsSummary(rows);
 assert.equal(sm.first,2019);assert.equal(sm.years,5,"Jahre mit Messung");assert.equal(sm.max.year,2020,"Maximum nur aus ausreichend gültigen Jahren: 2022 (40 Tage, lückenhaft) zählt nicht");
 assert.equal(sm.low,1);assert.equal(sm.none,1);assert.equal(sm.partial.year,2024);
 const tn=K.barsModel({entry:{y0:2020,vx:[366],vn:[200],vb:[200],c:[[1],[2]]},kindIndex:1,family:"n"});
 assert.equal(tn[0].valid,200,"Familie n nutzt die gültigen Tmin-Tage");assert.equal(tn[0].low,true);
 const svg=K.svgBars(rows,"Balken","Tage");
 assert.equal((svg.match(/class="kt-bar kt-bar-low"/g)||[]).length,1);assert.ok(svg.includes('fill="url(#ktHatch)"'));
 assert.equal((svg.match(/kt-bar-partial/g)||[]).length,1);assert.equal((svg.match(/class="kt-none"/g)||[]).length,1);
 assert.ok(svg.includes("2022: 40 Tage bei 250 von 365 gültigen Tagen (68 %) · lückenhaft"));assert.ok(svg.includes("2023: keine Messung"));
 assert.ok(svg.includes("2024: 7 Tage bei 100 von 100 bisher möglichen gültigen Tagen (100 %) · Jahr läuft noch"));
 const bars=[...svg.matchAll(/<rect class="kt-bar[^"]*" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/g)].map(m=>m.slice(1).map(Number));
 assert.equal(bars.length,5);assert.ok(bars.every(([x,y,w,h])=>w>0&&h>=0&&y+h<=300-46+.15&&y>=16-.15),"Balken liegen im Zeichenbereich");
 assert.ok(bars[3][3]>bars[1][3]&&bars[1][3]>bars[0][3]&&bars[0][3]>bars[2][3],"Balkenhöhe folgt der Anzahl (40 > 20 > 10 > 5)");
 assert.ok(Math.abs(bars[3][3]-238)<.06&&Math.abs(bars[1][3]-119)<.06&&Math.abs(bars[0][3]-59.5)<.06,"Balkenhöhe passt zur Achse (Spitze der Skala = 40 Tage)");
 const ticks40=[...svg.matchAll(/<text class="kt-tick" x="[\d.]+" y="([\d.]+)" text-anchor="end">([\d,]+)<\/text>/g)].map(m=>[+m[1],+m[2].replace(",",".")]);
 const yOf=v=>ticks40.find(t=>t[1]===v)[0]-4;
 assert.ok(Math.abs(bars[1][1]-yOf(20))<.2&&Math.abs(bars[3][1]-yOf(40))<.2,"Balkenoberkante liegt auf der passenden Achsenmarke");
 const many=[];for(let y=1900;y<=2025;y++)many.push({year:y,count:y%40,valid:365,days:365,cov:1,partial:false,none:false,low:false});
 const labels=[...K.svgBars(many,"x","Tage").matchAll(/<text class="kt-tick" x="([\d.]+)" y="\d+" text-anchor="middle">(\d{4})<\/text>/g)].map(m=>[+m[1],+m[2]]);
 assert.ok(labels.length>=6&&labels.every((l,i)=>i===0||l[0]-labels[i-1][0]>=30),"Jahresmarken mit Mindestabstand");assert.equal(labels[labels.length-1][1],2025,"letztes Jahr ist beschriftet");
 assert.equal(K.svgBars([], "x","Tage"),"");
}
{ // Teilweise fehlende Werte, Schwelle außerhalb der Daten, Balkenhöhe gegen die Achse
 const th=K.courseModel({dates:D,series:[{key:"tn",label:"Tmin",vals:[-2,-1,-3,1,2]},{key:"tx",label:"Tmax",vals:[3,null,4,5,6]}],hits:[true,null,true,false,false],zero:true});
 assert.equal(th.hits.length,2,"Tag mit nur einem Wert ist kein Ereignis und bekommt keine Markierung");assert.deepEqual(th.hits.map(h=>h.i),[0,2]);assert.equal(th.missing.length,1);
 const lowData=K.courseModel({dates:D,series:[{key:"tx",label:"Tmax",vals:[10,12,11,9,8]}],hits:[false,false,false,false,false],threshold:{value:30,label:"≥ 30 °C",side:"above"}});
 assert.ok(lowData.threshold.y>=lowData.fr.y0&&lowData.threshold.y<=lowData.fr.y1,"Schwelle über allen Daten liegt trotzdem im Bild");
 assert.ok(lowData.yTicks.some(t=>t.v>=30),"Skala reicht bis zur Schwelle");
 const highData=K.courseModel({dates:D,series:[{key:"tx",label:"Tmax",vals:[40,42,41,39,38]}],hits:[true,true,true,true,true],threshold:{value:30,label:"≥ 30 °C",side:"above"}});
 assert.ok(highData.threshold.y<=highData.fr.y1&&highData.threshold.y>=highData.fr.y0&&highData.yTicks.some(t=>t.v<=30),"Schwelle unter allen Daten liegt im Bild");
 const rows=[37,18].map((c,i)=>({year:2000+i,count:c,valid:365,days:365,cov:1,partial:false,none:false,low:false}));
 const svg=K.svgBars(rows,"x","Tage");
 const hs=[...svg.matchAll(/<rect class="kt-bar" x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)"/g)].map(m=>+m[1]);
 assert.ok(Math.abs(hs[0]-238*37/40)<.06&&Math.abs(hs[1]-238*18/40)<.06,"Höhe = Anzahl / Spitze der Achse (40), nicht / Maximum (37)");
}
console.log("Kenntage-Stationsdiagramme: Linien, Lücken, Zonen, kumuliert, Balken, Historie-Prüfung OK.");

{ // Klimamittel, Trend und provisorischer Jahresrang
 const rows=Array.from({length:71},(_,i)=>({year:1951+i,count:10+i,valid:365,days:365,cov:1,partial:false,none:false,low:false}));
 rows.push({year:2026,count:60,valid:300,days:300,cov:1,partial:true,none:false,low:false});
 let cs=K.climateStats(rows);
 assert.deepEqual(cs.refs.map(r=>r.mean),[24.5,34.5,44.5,54.5,64.5]);
 assert.ok(Math.abs(cs.trend.perDecade-10)<1e-8);
 assert.equal(cs.rank.rank,21);
 assert.equal(cs.rank.total,72);
 rows.slice(0,7).forEach(r=>r.low=true);
 cs=K.climateStats(rows);
 assert.equal(cs.refs[0].mean,null);
 assert.equal(cs.refs[0].years,23);
 assert.equal(cs.refs[1].mean,34.5);
 rows[70].provisional=true;
 assert.equal(K.barsSummary(rows).max.year,2020);
 const svg=K.svgBars(rows,"Klimavergleich","Tage",{overlays:[{v0:25,v1:25,color:"#d33a2c",label:"Klimamittel 1991–2020"}]});
 assert.ok(svg.includes('stroke="#d33a2c"')&&svg.includes("Klimamittel 1991–2020"));
}
console.log("Kenntage: Referenzen, Trend, Rang, vorläufige Jahre und Vergleichslinien OK.");

// ---- Länderansicht: ein Tag zählt, wenn mindestens eine Station die Schwelle erreicht
{
 const C=K,STD=Object.keys(K.defs).filter(k=>k!=="custom"&&k!=="anomaly");
 // Schwellenvorgaben
 for(const kind of STD){const sp=C.countrySpec(kind,null,K.defs),d=K.defs[kind];assert.ok(sp,kind);assert.equal(sp.kind,kind);assert.equal(sp.label,d[0]);if(kind!=="thaw"){assert.equal(sp.field,d[1]);assert.equal(sp.op,d[2]);assert.equal(sp.threshold,d[3]);}}
 assert.equal(C.countrySpec("anomaly",null,K.defs),null,"Anomalien gibt es für Länder nicht");
 assert.equal(C.countrySpec("custom",{param:"tm",op:"ge",threshold:20},K.defs),null,"Tmean wird nicht pro Land gespeichert");
 for(const bad of [null,{param:"tx",op:"xx",threshold:20},{param:"tx",op:"ge",threshold:NaN},{param:"tx",op:"ge",threshold:101},{param:"tx",op:"ge",threshold:null}])assert.equal(C.countrySpec("custom",bad,K.defs),null,JSON.stringify(bad));
 {const lb=C.countrySpec("custom",{param:"tn",op:"le",threshold:-12.5},K.defs).label;assert.ok(lb.startsWith("Tmin ≤ ")&&lb.endsWith("12,5 °C"),lb);}
 // Reihenwahl: ≥/> liest das Tagesmaximum, ≤/< das Tagesminimum
 assert.deepEqual(C.countrySelector(C.countrySpec("hot",null,K.defs)),{series:"tx_max",family:"x",op:"ge",t:300});
 assert.deepEqual(C.countrySelector(C.countrySpec("frost",null,K.defs)),{series:"tn_min",family:"n",op:"lt",t:0});
 assert.deepEqual(C.countrySelector(C.countrySpec("ice",null,K.defs)),{series:"tx_min",family:"x",op:"lt",t:0});
 assert.deepEqual(C.countrySelector(C.countrySpec("tropical",null,K.defs)),{series:"tn_max",family:"n",op:"ge",t:200});
 assert.deepEqual(C.countrySelector(C.countrySpec("thaw",null,K.defs)),{series:"thaw",family:"b"});
 assert.deepEqual(C.countrySelector(C.countrySpec("custom",{param:"tx",op:"gt",threshold:33.3},K.defs)),{series:"tx_max",family:"x",op:"gt",t:333});
 assert.deepEqual(C.countrySelector(C.countrySpec("custom",{param:"tn",op:"lt",threshold:-7.5},K.defs)),{series:"tn_min",family:"n",op:"lt",t:-75});
 assert.equal(C.countrySelector(null),null);
 for(const s of C.COUNTRY_SERIES)assert.ok(typeof s==="string");
 assert.deepEqual(C.COUNTRY_SERIES,["tx_max","tx_min","tn_max","tn_min","thaw"]);
}
{ // Zählung gegen eine Brute-Force-Rechnung über mehrere Stationen, für jeden vordefinierten Kenntag und freie Schwellen
 let seed=7;const rnd=()=>(seed=(seed*1103515245+12345)%2147483648)/2147483648;
 const nst=4,days=365,st=Array.from({length:nst},()=>Array.from({length:days},()=>({tx:rnd()<.12?null:Math.round(rnd()*520-120),tn:rnd()<.12?null:Math.round(rnd()*500-250)})));
 const ext=(f,pick)=>Array.from({length:days},(_,d)=>{const v=st.map(s=>s[d][f]).filter(x=>x!==null);return v.length?pick(...v):null;});
 const series={tx_max:ext("tx",Math.max),tx_min:ext("tx",Math.min),tn_max:ext("tn",Math.max),tn_min:ext("tn",Math.min),
  thaw:Array.from({length:days},(_,d)=>{const b=st.map(s=>s[d]).filter(x=>x.tx!==null&&x.tn!==null);return b.length?+b.some(x=>x.tn<0&&x.tx>0):null;})};
 const specs=[...Object.keys(K.defs).filter(k=>k!=="custom"&&k!=="anomaly").map(k=>K.countrySpec(k,null,K.defs))];
 for(const param of ["tx","tn"])for(const op of ["ge","gt","le","lt"])for(const threshold of [-10,0,0.5,12.5,30,31.7])specs.push(K.countrySpec("custom",{param,op,threshold},K.defs));
 for(const sp of specs){
  const sel=K.countrySelector(sp),got=K.countDays(series[sel.series],sel);
  let count=0,valid=0;
  for(let d=0;d<days;d++){
   if(sp.kind==="thaw"){const b=st.map(s=>s[d]).filter(x=>x.tx!==null&&x.tn!==null);if(b.length){valid++;count+=b.some(x=>x.tn<0&&x.tx>0);}continue;}
   const vals=st.map(s=>s[d][sp.field]).filter(x=>x!==null);
   if(!vals.length)continue;
   valid++;count+=vals.some(v=>K.event([v],{x:0},{kind:sp.kind,field:"x",op:sp.op,threshold:sp.threshold}));
  }
  assert.deepEqual(got,{count,valid},sp.label);
 }
 // Randwerte: ≥ trifft die Schwelle, > nicht; ≤ trifft, < nicht
 assert.deepEqual(K.countDays([300,299,null,301],{series:"tx_max",op:"ge",t:300}),{count:2,valid:3});
 assert.deepEqual(K.countDays([300,299,null,301],{series:"tx_max",op:"gt",t:300}),{count:1,valid:3});
 assert.deepEqual(K.countDays([-50,-49,null],{series:"tn_min",op:"le",t:-50}),{count:1,valid:2});
 assert.deepEqual(K.countDays([-50,-49,null],{series:"tn_min",op:"lt",t:-50}),{count:0,valid:2});
 assert.deepEqual(K.countDays([null,null],{series:"tx_max",op:"ge",t:0}),{count:0,valid:0},"fehlende Tage sind kein Nicht-Ereignis");
 assert.deepEqual(K.countDays([1,0,null,1],{series:"thaw"}),{count:2,valid:3});
}
const yearsArr=(y0,y1,f)=>{const out=[];for(let y=y0;y<=y1;y++)out.push(f(y,K.daysInYear(y)));return out;};
function metaFor(y0,last,o={}){
 const L=last-y0+1,z=v=>Array.from({length:L},()=>v),days=(t)=>K.daysInYear(y0+t);
 return {source:"dwd_de",y0,stations_total:o.total??6,stations_history:o.hist??5,provisional:o.prov||[],
  nx:z(o.nx??4),nn:z(o.nn??4),nb:z(o.nb??3),gx:z(o.gx??3),gn:z(o.gn??3),gb:z(o.gb??2),
  dx:Array.from({length:L},(_,t)=>o.dx??days(t)),dn:Array.from({length:L},(_,t)=>o.dn??days(t)),db:Array.from({length:L},(_,t)=>o.db??days(t))};
}
{ // Prüfung der Übersicht, der Reihendateien und des laufenden Jahres
 const last=2025,ok=metaFor(2000,last);
 assert.equal(K.validCountryMeta(ok,last),true);
 const bad=(f,why)=>{const m=JSON.parse(JSON.stringify(ok));f(m);assert.equal(K.validCountryMeta(m,last),false,why);};
 bad(m=>{m.nx.pop();},"Länge");bad(m=>{m.nx[3]=1.5;},"ganze Zahl");bad(m=>{m.nx[3]=-1;},"negativ");bad(m=>{m.dx[0]=367;},"mehr gültige Tage als das Jahr hat");
 bad(m=>{m.gx[2]=m.nx[2]+1;},"gut > irgendeine");bad(m=>{m.nx[2]=m.stations_history+1;m.gx[2]=0;},"mehr Stationen als Mitglieder");bad(m=>{m.nb[1]=Math.min(m.nx[1],m.nn[1])+1;},"beide > min");
 bad(m=>{m.db[1]=Math.min(m.dx[1],m.dn[1])+1;},"beide Tage > min");bad(m=>{m.nx[4]=0;m.gx[4]=0;m.nb[4]=0;m.gb[4]=0;},"Tage ohne Station (nur diese Regel verletzt)");bad(m=>{m.dn[4]=0;m.db[4]=0;},"Station ohne Tage (nur diese Regel verletzt)");bad(m=>{m.db[4]=0;},"beide-Stationen ohne beide-Tage");bad(m=>{m.nb[4]=0;m.gb[4]=0;},"beide-Tage ohne beide-Stationen");
 bad(m=>{m.nx.push(4);},"zu lange Reihe");bad(m=>{for(const k of ["nx","nn","nb","gx","gn","gb","dx","dn","db"])m[k].push(0);},"alle Reihen um ein Jahr zu lang");
 assert.equal(K.validCountryMeta(metaFor(2026,2025),2025),false,"Beginn nach dem letzten Jahr, leere Reihen");assert.equal(K.validCountryMeta(metaFor(2025,2025),2025),true,"genau ein Jahr ist gültig");
 bad(m=>{m.stations_history=7;},"Verlauf > Verzeichnis");bad(m=>{m.provisional=[1990];},"vorläufiges Jahr außerhalb");bad(m=>{m.source=3;},"Quelle");bad(m=>{m.y0=2030;},"y0 nach Stichtag");bad(m=>{m.y0=1500;},"y0 unplausibel");
 assert.equal(K.validCountryMeta(null,last),false);assert.equal(K.validCountryMeta([],last),false);
 const L=last-2000+1,entry=ok,mk=(name,val)=>({format:1,stations_id:"s1",country:"DE",series:name,y0:2000,last_year:last,years:yearsArr(2000,last,(y,n)=>Array.from({length:n},()=>val))});
 const o={stationsId:"s1",lastYear:last};
 for(const name of ["tx_max","tx_min","tn_max","tn_min"])assert.equal(K.validCountrySeries(mk(name,250),entry,"DE",name,o),true,name);
 assert.equal(K.validCountrySeries(mk("thaw",1),entry,"DE","thaw",o),true);
 const badSeries=(name,f,why)=>{const s=mk(name,250);f(s);assert.equal(K.validCountrySeries(s,entry,"DE",name,o),false,why);};
 badSeries("tx_max",s=>{s.stations_id="x";},"Stationsindex");badSeries("tx_max",s=>{s.country="FR";},"Land");badSeries("tx_max",s=>{s.series="tx_min";},"Reihe");
 badSeries("tx_max",s=>{s.y0=1999;},"Anfangsjahr");badSeries("tx_max",s=>{s.last_year=2024;},"Endjahr");badSeries("tx_max",s=>{s.years.pop();},"Jahreszahl");
 badSeries("tx_max",s=>{s.years[3].pop();},"Tageszahl");badSeries("tx_max",s=>{s.years[4][5]=1500.5;},"Dezimalwert");badSeries("tx_max",s=>{s.years[4][5]=1501;},"Wertgrenze");
 badSeries("tx_max",s=>{s.years[4][5]=null;},"gültige Tage passen nicht zur Übersicht");badSeries("tx_max",s=>{s.years[4][5]="25";},"Text");
 badSeries("thaw",s=>{s.years[2][2]=2;},"Frostwechsel nur 0/1");badSeries("tn_min",s=>{s.years[0]=null;},"Jahr kein Array");
 assert.equal(K.validCountrySeries(null,entry,"DE","tx_max",o),false);
 badSeries("tx_max",s=>{s.years.push(Array.from({length:365},()=>250));},"ein Jahr zu viel");
 { // Jahreslänge einzeln: Schaltjahr 2024 mit 365 statt 366 Werten bei passender Zahl gültiger Tage
  const e2=JSON.parse(JSON.stringify(entry));e2.dx[24]=365;
  const s2=mk("tx_max",250);s2.years[24].pop();assert.equal(K.validCountrySeries(s2,e2,"DE","tx_max",o),false,"365 Werte im Schaltjahr");
  const s3=mk("tx_max",250);s3.years[24][5]=null;assert.equal(K.validCountrySeries(s3,e2,"DE","tx_max",o),true,"366 Werte, einer fehlend, passt zur Übersicht");
 }
 // Das Jahr 2024 hat 366 Werte
 assert.equal(mk("tx_max",1).years[24].length,366);
 const cur=(el,over={})=>({stations_total:6,nx:4,nn:4,nb:3,gx:3,gn:3,gb:2,
  tx_max:Array.from({length:el},(_,i)=>i%7===0?null:250),tx_min:Array.from({length:el},(_,i)=>i%7===0?null:100),
  tn_max:Array.from({length:el},(_,i)=>i%5===0?null:150),tn_min:Array.from({length:el},(_,i)=>i%5===0?null:-50),
  thaw:Array.from({length:el},(_,i)=>i%5===0||i%7===0?null:i%2),...over});
 assert.equal(K.validCountryCurrent(cur(30),30),true);
 assert.equal(K.validCountryCurrent(cur(30),31),false,"Länge passt nicht zum Datenstand");
 for(const [over,why] of [[{nx:7},"mehr Stationen als im Verzeichnis"],[{gx:5},"gut > irgendeine"],[{nb:5},"beide > min"],[{tx_max:cur(30).tx_max.map((v,i)=>i===1?1501:v)},"Wertgrenze"],[{thaw:cur(30).thaw.map((v,i)=>i===1?3:v)},"Frostwechsel"],[{tx_min:cur(30).tx_min.map((v,i)=>i===1?null:v)},"Max/Min gültige Tage verschieden"],[{nx:0,gx:0},"Tage ohne Station"],[{nx:0,gx:0,nb:0,gb:0},"Tmax-Tage ohne Tmax-Station (nur diese Regel verletzt)"],[{tx_max:cur(30).tx_max.map(()=>null),tx_min:cur(30).tx_min.map(()=>null),thaw:cur(30).thaw.map(()=>null)},"Stationen ohne gültige Tage"],[{tx_max:cur(30).tx_max.map((v,i)=>i%2?null:250),tx_min:cur(30).tx_min.map((v,i)=>i%2?null:100),tn_max:cur(30).tn_max.map(()=>150),tn_min:cur(30).tn_min.map(()=>-50),thaw:cur(30).thaw.map(()=>1)},"Frostwechsel-Tage mehr als Tmax-Tage"],[{tn_max:null},"Reihe fehlt"],[{stations_total:-1},"negativ"]])
  assert.equal(K.validCountryCurrent(cur(30,over),30),false,why);
 assert.equal(K.validCountryCurrent(null,30),false);
}
{ // Jahreszeilen: Modus A/B, laufendes Jahr, Lücken, vorläufig, Stationsbasis
 const last=2025,y0=2020,hot=K.countrySelector(K.countrySpec("hot",null,K.defs));
 const meta=metaFor(y0,last,{prov:[2024]});
 meta.nx=[1,2,5,8,10,12];meta.gx=[0,1,3,6,9,11];meta.dx=[0,250,365,366,365,365];meta.nn=meta.nx.slice();meta.gn=meta.gx.slice();meta.dn=meta.dx.slice();meta.nb=meta.nx.map(v=>Math.min(v,1));meta.gb=meta.nb.map(()=>0);meta.db=meta.dx.map(v=>Math.min(v,1));
 meta.stations_history=12;meta.stations_total=14;
 const years=yearsArr(y0,last,(y,n)=>Array.from({length:n},(_,d)=>y===2020?null:y===2021?(d<250?(d%10===0?310:250):null):(d%20===0?310:250)));
 const current={stations_total:14,nx:11,nn:11,nb:5,gx:10,gn:10,gb:2,tx_max:Array.from({length:100},(_,i)=>i<50?(i%2?320:200):null),tx_min:Array.from({length:100},(_,i)=>i<50?100:null),tn_max:[],tn_min:[],thaw:[]};
 const base={entry:meta,years,sel:hot,lastYear:last,current,currentYear:2026,through:"2026-04-10",useGood:false,minStations:0};
 let r=K.countryRows(base);
 assert.deepEqual(r.rows.map(x=>x.year),[2020,2021,2022,2023,2024,2025,2026]);assert.equal(r.hidden.length,0);
 const by=Object.fromEntries(r.rows.map(x=>[x.year,x]));
 assert.equal(by[2020].none,true,"Jahr ohne Messung wird als fehlend geführt");assert.equal(by[2020].valid,0);
 assert.equal(by[2021].low,true,"250 von 365 Tagen sind lückenhaft");assert.equal(by[2021].count,25);assert.equal(by[2021].valid,250);
 assert.equal(by[2022].low,false);assert.equal(by[2022].count,19,"365 Tage, jeder 20. Tag ab Tag 0");assert.equal(by[2022].days,365);
 assert.equal(by[2024].provisional,true);assert.equal(by[2023].provisional,false);assert.equal(by[2023].days,365);assert.equal(by[2024].days,366);
 assert.equal(by[2026].partial,true);assert.equal(by[2026].count,25);assert.equal(by[2026].valid,50);assert.equal(by[2026].days,100,"bis 10.04.2026 sind 100 Tage vergangen");
 assert.deepEqual([by[2022].any,by[2022].good,by[2022].stations],[5,3,5]);assert.deepEqual([by[2026].any,by[2026].good],[11,10]);
 // Stationsbasis "mit ≥ 80 % der Tage"
 r=K.countryRows({...base,useGood:true});assert.deepEqual(r.rows.map(x=>x.stations),[0,1,3,6,9,11,10]);
 // Modus B
 r=K.countryRows({...base,minStations:5});assert.deepEqual(r.rows.map(x=>x.year),[2022,2023,2024,2025,2026]);assert.deepEqual(r.hidden.map(x=>x.year),[2020,2021]);
 r=K.countryRows({...base,minStations:5,useGood:true});assert.deepEqual(r.rows.map(x=>x.year),[2023,2024,2025,2026]);assert.deepEqual(r.hidden.map(x=>x.year),[2020,2021,2022]);
 r=K.countryRows({...base,minStations:11});assert.deepEqual(r.rows.map(x=>x.year),[2025,2026],"auch das laufende Jahr unterliegt der Mindestzahl");
 r=K.countryRows({...base,minStations:99});assert.equal(r.rows.length,0);assert.equal(r.hidden.length,7);
 // ohne Länderhistorie nur das laufende Jahr, ohne laufendes Jahr nur die Historie
 r=K.countryRows({...base,entry:null,years:null});assert.deepEqual(r.rows.map(x=>x.year),[2026]);
 r=K.countryRows({...base,current:null});assert.deepEqual(r.rows.map(x=>x.year),[2020,2021,2022,2023,2024,2025]);
 // Zeilen laufen durch Klimastatistik und Balkendiagramm ohne Sonderbehandlung
 const cs=K.climateStats(K.countryRows(base).rows);assert.equal(cs.refs.length,5);assert.ok(cs.refs.every(x=>x.mean===null),"zu wenige volle Jahre für ein Klimamittel");assert.equal(cs.trend,null);assert.equal(cs.rank,null,"das laufende Jahr hat nur 50 von 100 Tagen Messung und wird nicht eingereiht");
 // Einzeljahr: Jahre außerhalb liefern null
 assert.equal(K.countryYearRow({...base,year:2019}),null);assert.equal(K.countryYearRow({...base,year:2026,current:null}),null);
 // Frostwechsel nutzt die Stationszahlen nb/gb
 const th=K.countrySelector(K.countrySpec("thaw",null,K.defs));
 assert.deepEqual([K.countryYearRow({...base,sel:th,years:years.map(y=>y.map(()=>1)),year:2023}).any,K.countryYearRow({...base,sel:th,years:years.map(y=>y.map(()=>1)),year:2023}).good],[1,0]);
}
{ // Rangliste
 const last=2025,hot=K.countrySelector(K.countrySpec("hot",null,K.defs));
 const mkEntry=(y0,nx,gx)=>{const m=metaFor(y0,last);m.nx=m.nx.map(()=>nx);m.gx=m.gx.map(()=>gx);m.stations_history=Math.max(nx,6);m.stations_total=Math.max(nx,6);return m;};
 const mkYears=(y0,fn)=>yearsArr(y0,last,(y,n)=>Array.from({length:n},(_,d)=>fn(y,d)));
 const items=[
  {cc:"DE",entry:mkEntry(1990,40,35),years:mkYears(1990,(y,d)=>d<10?310:250)},
  {cc:"FR",entry:mkEntry(1990,200,180),years:mkYears(1990,(y,d)=>d<30?310:250)},
  {cc:"NL",entry:mkEntry(1990,3,2),years:mkYears(1990,(y,d)=>d<30?310:250)},
  {cc:"IT",entry:mkEntry(2010,2,1),years:mkYears(2010,()=>250)},
  {cc:"ES",error:"Länderdatei nicht lesbar: HTTP 404"},
  {cc:"PL",entry:mkEntry(2022,5,5),years:mkYears(2022,()=>250)},
 ];
 const mk=(o={})=>({year:2000,items,sel:hot,lastYear:last,currentYear:2026,through:"2026-04-10",useGood:false,minStations:0,...o});
 let r=K.rankYear(mk());
 assert.deepEqual(r.ranked.map(x=>x.cc),["FR","NL","DE"],"nach Ereignistagen absteigend, bei Gleichstand nach Abdeckung dann Name");
 assert.deepEqual(r.ranked.map(x=>x.count),[30,30,10]);
 assert.deepEqual(r.missing.map(x=>x.cc).sort(),["ES","IT","PL"]);assert.ok(r.missing.find(x=>x.cc==="ES").reason.includes("nicht lesbar"));assert.ok(r.missing.find(x=>x.cc==="PL").reason.includes("keine Messung in 2000"));assert.ok(r.missing.find(x=>x.cc==="IT").reason.includes("keine Messung in 2000"),"Land beginnt erst 2010");
 r=K.rankYear(mk({minStations:5}));assert.deepEqual(r.ranked.map(x=>x.cc),["FR","DE"]);assert.deepEqual(r.below.map(x=>x.cc),["NL"]);
 r=K.rankYear(mk({minStations:36,useGood:true}));assert.deepEqual(r.ranked.map(x=>x.cc),["FR"],"35 gut abgedeckte Stationen reichen für 36 nicht");assert.deepEqual(r.below.map(x=>x.cc),["NL","DE"],"auch die ausgeschlossenen Länder nach Ereignistagen");
 r=K.rankYear(mk({minStations:36}));assert.deepEqual(r.ranked.map(x=>x.cc),["FR","DE"],"40 Stationen mit Messwert reichen");
 r=K.rankYear(mk({year:2026,items:items.map(it=>({...it,current:it.cc==="DE"?{stations_total:6,nx:6,nn:6,nb:6,gx:6,gn:6,gb:6,tx_max:[310,310,250],tx_min:[100,100,100],tn_max:[],tn_min:[],thaw:[]}:null}))}));
 assert.deepEqual(r.ranked.map(x=>x.cc),["DE"]);assert.equal(r.ranked[0].partial,true);assert.equal(r.ranked[0].days,100);assert.equal(r.missing.length,5,"Länder ohne Wert im laufenden Jahr stehen in der Liste");assert.ok(r.missing.some(x=>x.cc==="ES"&&x.reason.includes("nicht lesbar")),"Ladefehler bleiben sichtbar");
 assert.equal(K.rankYear(mk({year:1980})).ranked.length,0);assert.equal(K.rankYear(mk({year:1980})).missing.length,6);assert.equal(K.rankYear(mk({year:2010})).ranked.length,4,"IT beginnt 2010");
 assert.equal(K.rankYear(mk({year:2025})).ranked.find(x=>x.cc==="PL").cc,"PL");
}
{ // Diagramme: Aufbau, Ränder, Escape, keine NaN
 const mkRow=(year,count,o={})=>({year,count,valid:365,days:365,cov:1,partial:false,none:false,low:false,provisional:false,any:10,good:8,stations:10,...o});
 const rows=[mkRow(2018,10),mkRow(2019,0,{none:true,valid:0,cov:0,any:0,good:0}),mkRow(2020,40,{low:true,valid:200,cov:200/365}),mkRow(2021,20,{provisional:true}),mkRow(2022,5,{partial:true,days:100,valid:100})];
 const svg=K.svgCountryChart(rows,"Test & <b>","x".length?{W:720,H1:230,H2:150,overlays:[{v0:12,v1:12,color:"#d33a2c",label:"Klimamittel <1>"}],minStations:6}:{}),viewH=380;
 assert.ok(svg.startsWith('<svg class="kt-svg" viewBox="0 0 720 '+viewH+'"'),svg.slice(0,80));
 assert.ok(!svg.includes("NaN")&&!svg.includes("undefined")&&!svg.includes("Infinity"));
 assert.ok(svg.includes('aria-label="Test &amp; &lt;b&gt;"')&&svg.includes("Klimamittel &lt;1&gt;"));
 assert.equal((svg.match(/<rect class="kt-bar[^"]*"/g)||[]).length,4,"vier Jahre mit Messung, ein Jahr ohne");
 assert.equal((svg.match(/class="kt-none"/g)||[]).length,1,"Jahr ohne Messung als Marke");
 assert.equal((svg.match(/kt-cbar-low/g)||[]).length,1);assert.ok(svg.includes('fill="url(#ktcHatch)"')&&svg.includes('id="ktcHatch"'));
 assert.equal((svg.match(/kt-bar-partial/g)||[]).length,2,"laufendes und vorläufiges Jahr gestrichelt");
 assert.ok(svg.includes("Mindestzahl 6"),"Linie der Mindestzahl");assert.ok(!K.svgCountryChart(rows,"x",{W:720,H1:230,H2:150}).includes("Mindestzahl"));
 // Balkenhöhe = Anzahl / Spitze der Achse
 const h=[...svg.matchAll(/<rect class="kt-bar(?: [^"]*)?" x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)"/g)].map(m=>+m[1]);
 assert.equal(h.length,4);assert.ok(h[1]>h[2]&&h[2]>h[0]&&h[0]>h[3]&&h[3]>0,"Höhen folgen den Zahlen 40>20>10>5: "+h.join(","));
 assert.ok(Math.abs(h[1]/h[0]-4)<.02&&Math.abs(h[2]/h[0]-2)<.02&&Math.abs(h[3]/h[0]-.5)<.02,"Höhe ist proportional zur Anzahl: "+h.join(","));
 // alle Koordinaten liegen in der Zeichenfläche
 for(const m of svg.matchAll(/<rect class="kt-(?:bar|sbar)[^"]*" x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"/g)){const [x,y,w,hh]=m.slice(1).map(Number);assert.ok(x>=47&&x+w<=720-13,"x "+x);assert.ok(y>=0&&y+hh<=380.01,"y "+y);}
 // Stationsfeld: hell = mit Messwert, dunkel = davon gut abgedeckt
 assert.equal((svg.match(/class="kt-sbar"/g)||[]).length,4);assert.equal((svg.match(/class="kt-sbar-good"/g)||[]).length,4);
 assert.equal(K.svgCountryChart([],"x",{}),"");
 // viele Jahre bleiben lesbar: Jahresmarken mit Mindestabstand
 const many=Array.from({length:245},(_,i)=>mkRow(1781+i,i%30));
 const big=K.svgCountryChart(many,"viele",{W:720,H1:230,H2:150});const ticks=[...big.matchAll(/<text class="kt-tick" x="([\d.]+)" y="[\d.]+" text-anchor="middle">(\d{4})<\/text>/g)].map(m=>+m[1]);
 assert.ok(ticks.length>=5&&ticks.every((x,i)=>i===0||x-ticks[i-1]>=29.9),"Jahresmarken mit Abstand: "+ticks.join(","));
 // Rangliste
 const rk=[{...mkRow(2022,30),cc:"FR"},{...mkRow(2022,12,{low:true,cov:.6,valid:219}),cc:"DE"},{...mkRow(2022,0),cc:"XX<"}];
 const rs=K.svgRank(rk,"Rang & x",{W:720});
 assert.ok(rs.includes("Frankreich")&&rs.includes("Deutschland")&&rs.includes("XX&lt;")&&rs.includes('aria-label="Rang &amp; x"'));
 assert.ok(!rs.includes("NaN")&&!rs.includes("undefined"));assert.equal((rs.match(/<rect class="kt-bar/g)||[]).length,3);assert.equal((rs.match(/kt-cbar-low/g)||[]).length,1);
 const w=[...rs.matchAll(/<rect class="kt-bar[^"]*" x="[\d.]+" y="[\d.]+" width="([\d.]+)"/g)].map(m=>+m[1]);assert.ok(w[0]>w[1]&&w[1]>w[2]&&w[2]===0);
 assert.equal(K.svgRank([],"x",{}),"");
}
{ // jedes Land des Exports hat einen lesbaren Namen
 const codes="AM AU BE BK BO BU CH CZ DE DK EI EN ES FI FR GG GR HR HU IC IT JN LG LH LO LU MD MJ MK NL NO PL PO RI RO RS SE SI TU UK UP".split(" ");
 for(const c of codes){assert.ok(K.COUNTRY_NAMES[c],c);assert.notEqual(K.countryName(c),c,c);}
 assert.equal(K.countryName("ZZ"),"ZZ");assert.equal(codes.length,41);
}
{ // Rangfolge bei Gleichstand, Länder ohne Messung, Achsenspitze, Stationsfeld, Mindestzahl-Linie, Ränder
 const last=2025,hot=K.countrySelector(K.countrySpec("hot",null,K.defs));
 const mkEntry=(y0)=>{const m=metaFor(y0,last);m.stations_history=m.stations_total=20;return m;};
 const mkYears=(y0,fn)=>yearsArr(y0,last,(y,n)=>Array.from({length:n},(_,d)=>fn(y,d)));
 const base={year:2000,sel:hot,lastYear:last,currentYear:2026,through:"2026-04-10",useGood:false,minStations:0};
 // gleiche Ereignistage: höhere Abdeckung zuerst, auch wenn der Name später im Alphabet steht (Deutschland vor Frankreich)
 let r=K.rankYear({...base,items:[{cc:"DE",entry:mkEntry(1990),years:mkYears(1990,(y,d)=>d<100?(d<10?310:250):null)},{cc:"FR",entry:mkEntry(1990),years:mkYears(1990,(y,d)=>d<10?310:250)},{cc:"BE",entry:mkEntry(1990),years:mkYears(1990,(y,d)=>d<10?310:250)}]});
 assert.deepEqual(r.ranked.map(x=>x.count),[10,10,10]);assert.deepEqual(r.ranked.map(x=>x.cc),["BE","FR","DE"],"Abdeckung vor Name: BE und FR ganzjährig, DE nur 100 Tage");
 // Land mit Eintrag, aber ohne einen einzigen Messtag im Jahr: fehlend, nicht 0 Ereignistage
 r=K.rankYear({...base,items:[{cc:"NL",entry:mkEntry(1990),years:mkYears(1990,(y)=>y===2000?null:250)},{cc:"DE",entry:mkEntry(1990),years:mkYears(1990,()=>250)}]});
 assert.deepEqual(r.ranked.map(x=>x.cc),["DE"]);assert.deepEqual(r.missing.map(x=>x.cc),["NL"]);assert.ok(r.missing[0].reason.includes("keine Messung in 2000"));
 // Achsenspitze: Balkenhöhe = Anzahl / oberste Marke der Achse, nicht / Maximum
 const mkRow=(year,count,o={})=>({year,count,valid:365,days:365,cov:1,partial:false,none:false,low:false,provisional:false,any:10,good:8,stations:10,...o});
 const dims={W:720,H1:230,H2:150},bh=svg=>[...svg.matchAll(/<rect class="kt-bar[^"]*" x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)"/g)].map(m=>+m[1]);
 const A=K.svgCountryChart([mkRow(2020,40),mkRow(2021,20)],"a",dims),B=K.svgCountryChart([mkRow(2020,37),mkRow(2021,18)],"b",dims);
 assert.ok(Math.abs(bh(B)[0]/bh(A)[0]-37/40)<.01,"37 von 40: "+bh(A)+" | "+bh(B));assert.ok(Math.abs(bh(B)[1]/bh(A)[0]-18/40)<.01);
 // Stationsfeld: dunkler Teil = Stationen mit ≥ 80 % der Tage, Höhe gegen die Stationszahl
 const pairs=[...A.matchAll(/<rect class="kt-sbar" x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)"\/><rect class="kt-sbar-good" x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)"/g)].map(m=>[+m[1],+m[2]]);
 assert.equal(pairs.length,2);for(const [all,good] of pairs)assert.ok(Math.abs(good/all-.8)<.01,"8 von 10 Stationen: "+all+" "+good);
 // Mindestzahl-Linie bleibt im Stationsfeld, auch wenn sie über der größten Stationszahl liegt
 const T=K.svgCountryChart([mkRow(2020,5),mkRow(2021,6)],"t",{...dims,minStations:50}),ty=+/class="kt-threshold" x1="[\d.]+" x2="[\d.]+" y1="([\d.]+)"/.exec(T)[1];
 assert.ok(ty>=251.5&&ty<=380,"Linie der Mindestzahl 50 im Stationsfeld: y="+ty);
 // Rangliste: Länge gegen oberste Marke, Beschriftung rechts nie über den Rand
 const rk=(count,any)=>({...mkRow(2022,count,{any}),cc:"FR"}),RA=K.svgRank([rk(100,10),{...rk(50,10),cc:"DE"}],"a",{W:720}),RB=K.svgRank([rk(93,100),{...rk(46,100),cc:"DE"}],"b",{W:720});
 const rw=svg=>[...svg.matchAll(/<rect class="kt-bar[^"]*" x="[\d.]+" y="[\d.]+" width="([\d.]+)"/g)].map(m=>+m[1]);
 assert.ok(Math.abs(rw(RB)[0]/rw(RA)[0]-.93)<.01,"93 von 100: "+rw(RA)+" | "+rw(RB));
 for(const svg of [RA,RB])for(const m of svg.matchAll(/<text class="kt-tick kt-rank-val" x="([\d.]+)" y="[\d.]+">([^<]+)<\/text>/g))assert.ok(+m[1]+6.4*m[2].length<=720.5,"Beschriftung '"+m[2]+"' endet bei "+(+m[1]+6.4*m[2].length));
 // lange Ländernamen werden auf schmalen Bildschirmen gekürzt statt abgeschnitten
 const narrow=K.svgRank([{...mkRow(2022,5),cc:"BK"}],"n",{W:300});assert.ok(narrow.includes("…")&&!narrow.includes("Bosnien und Herzegowina</text>"),"gekürzt");assert.ok(narrow.includes("<title>Bosnien und Herzegowina:"),"voller Name bleibt im Tooltip");
 assert.ok(!K.svgRank([{...mkRow(2022,5),cc:"BK"}],"n",{W:720}).includes("…"),"breit: nicht gekürzt");
}
 console.log("Kenntage-Länderansicht: Schwellen, Zählung, Prüfungen, Modus A/B, Rangliste, Diagramme OK.");
