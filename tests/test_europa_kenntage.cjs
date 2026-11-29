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
