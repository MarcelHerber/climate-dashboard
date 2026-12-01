/* Current-year European threshold analysis, using the existing daily station export. */
(function(root){
"use strict";
const defs={
 frost:["Frosttag (Tmin < 0 °C)","tn","lt",0],
 moderate:["Mäßiger Frost (Tmin ≤ −5 °C)","tn","le",-5],
 severe:["Strenger Frost (Tmin ≤ −10 °C)","tn","le",-10],
 extremefrost:["Sehr strenger Frost (Tmin ≤ −20 °C)","tn","le",-20],
 ice:["Eistag (Tmax < 0 °C)","tx","lt",0],
 cold:["Kalter Tag (Tmax < 10 °C)","tx","lt",10],
 warm:["Warmer Tag (Tmax ≥ 20 °C)","tx","ge",20],
 summer:["Sommertag (Tmax ≥ 25 °C)","tx","ge",25],
 hot:["Heißer Tag (Tmax ≥ 30 °C)","tx","ge",30],
 veryhot:["Große Hitze (Tmax ≥ 35 °C)","tx","ge",35],
 extremehot:["Extreme Hitze (Tmax ≥ 40 °C)","tx","ge",40],
 tropical:["Tropennacht (Tmin ≥ 20 °C)","tn","ge",20],
 verywarmnight:["Sehr warme Nacht (Tmin ≥ 25 °C)","tn","ge",25],
 thaw:["Frostwechseltag (Tmin < 0 und Tmax > 0 °C)"],
 custom:["Freie Temperaturschwelle (°C)"], anomaly:["Freie Anomalieschwelle (K)"]
};
const finite=v=>typeof v==="number"&&Number.isFinite(v);
function compare(v,op,t){return op==="ge"?v>=t:op==="le"?v<=t:op==="gt"?v>t:v<t;}
function event(row,F,s){
 if(!row)return null;
 if(s.kind==="thaw"){const a=row[F.tn],b=row[F.tx];return finite(a)&&finite(b)?a<0&&b>0:null;}
 const v=row[F[s.field]];
 return finite(v)?compare(v,s.op,s.threshold*10):null;
}
function accumulate(state,hit,iso){
 if(hit===null){state.streak=0;return;}
 state.valid++;
 if(hit){state.count++;state.streak++;state.longest=Math.max(state.longest,state.streak);state.first??=iso;state.last=iso;}else state.streak=0;
}
function fresh(){return {valid:0,count:0,streak:0,longest:0,first:null,last:null};}
const datePlus=(iso,n)=>new Date(Date.parse(iso+"T00:00:00Z")+n*86400000).toISOString().slice(0,10);
function datesBetween(a,b){const out=[];for(let d=a;d<=b;d=datePlus(d,1)){out.push(d);if(out.length>366)throw Error("Zeitraum überschreitet das Datenjahr.");}return out;}
const value=(s,mode)=>mode==="pct"?100*s.count/s.valid:s[mode];
// ---- Stationsdiagramme: reine Funktionen ohne DOM (getestet in tests/test_europa_kenntage.cjs)
const NA=-32768,BAR_MIN_COVERAGE=.8;
const MONTHS=["Jan","Feb","Mär","Apr","Mai","Jun","Jul","Aug","Sep","Okt","Nov","Dez"];
const dmy=iso=>iso.slice(8,10)+"."+iso.slice(5,7)+".";
const isLeap=y=>y%4===0&&(y%100!==0||y%400===0);
const daysInYear=y=>isLeap(y)?366:365;
const dayOfYear=iso=>Math.round((Date.parse(iso+"T00:00:00Z")-Date.parse(iso.slice(0,4)+"-01-01T00:00:00Z"))/86400000)+1;
const num1=x=>Number(x).toLocaleString("de-DE",{maximumFractionDigits:1});
const escText=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function niceTicks(lo,hi,target){
 if(!(hi>lo)){const c=Number.isFinite(lo)?lo:0;lo=c-1;hi=c+1;}
 const raw=(hi-lo)/Math.max(1,target||5),p=Math.pow(10,Math.floor(Math.log10(raw))),f=raw/p;
 const step=(f<=1?1:f<=2?2:f<=5?5:10)*p,a=Math.floor(lo/step+1e-9)*step,b=Math.ceil(hi/step-1e-9)*step,out=[];
 for(let v=a;v<=b+step*1e-9;v+=step)out.push(+(Math.round(v/step)*step).toFixed(9));
 return out;
}
function pathWithGaps(xs,ys){
 let d="",pen=false;
 for(let i=0;i<xs.length;i++){const y=ys[i];if(y===null||y===undefined||!Number.isFinite(y)){pen=false;continue;}d+=(pen?"L":"M")+xs[i].toFixed(1)+" "+y.toFixed(1);pen=true;}
 return d;
}
function isolatedPoints(ys){
 const ok=i=>i>=0&&i<ys.length&&ys[i]!==null&&ys[i]!==undefined&&Number.isFinite(ys[i]),out=[];
 for(let i=0;i<ys.length;i++)if(ok(i)&&!ok(i-1)&&!ok(i+1))out.push(i);
 return out;
}
function xTicksFor(dates,X,iw){
 const n=dates.length,out=[],room=iw||600;
 if(n===0)return out;
 if(n>62){
  for(let i=0;i<n;i++)if(dates[i].slice(8,10)==="01"){const t={i,x:X(i),label:MONTHS[+dates[i].slice(5,7)-1]},last=out[out.length-1];if(!last||t.x-last.x>=34)out.push(t);}
  return out;
 }
 const step=Math.max(1,Math.ceil(n/Math.max(2,Math.floor(room/62))));
 for(let i=0;i<n;i+=step)out.push({i,x:X(i),label:dmy(dates[i])});
 if(n>1&&(n-1)%step>Math.ceil(step/2))out.push({i:n-1,x:X(n-1),label:dmy(dates[n-1])});
 return out;
}
const LAYOUT={W:720,H:300,l:48,r:14,t:16,b:46};
function frame(o){
 const W=o.W||LAYOUT.W,H=o.H||LAYOUT.H,m={l:LAYOUT.l,r:LAYOUT.r,t:LAYOUT.t,b:LAYOUT.b};
 return {W,H,m,x0:m.l,x1:W-m.r,y0:m.t,y1:H-m.b,iw:W-m.l-m.r,ih:H-m.t-m.b};
}
// Tageswerte einer Station mit Schwelle. series: [{key,label,vals:[°C|null]}], hits: [true|false|null].
function courseModel(o){
 const fr=frame(o),n=o.dates.length,all=[];
 for(const s of o.series)for(const v of s.vals)if(v!==null&&Number.isFinite(v))all.push(v);
 const counts={days:n,valid:o.hits.filter(h=>h!==null).length,hits:o.hits.filter(h=>h===true).length,missing:o.hits.filter(h=>h===null).length};
 if(!all.length)return {empty:true,fr,counts};
 const extra=[];if(o.threshold)extra.push(o.threshold.value);if(o.zero)extra.push(0);
 let lo=Math.min(...all,...extra),hi=Math.max(...all,...extra);const pad=((hi-lo)||2)*.06;lo-=pad;hi+=pad;
 const ticks=niceTicks(lo,hi,5);lo=Math.min(lo,ticks[0]);hi=Math.max(hi,ticks[ticks.length-1]);
 const X=i=>fr.x0+(n>1?fr.iw*i/(n-1):fr.iw/2),Y=v=>fr.y0+fr.ih*(1-(v-lo)/(hi-lo)),xs=o.dates.map((_,i)=>X(i));
 const series=o.series.map(s=>{const ys=s.vals.map(v=>v===null||!Number.isFinite(v)?null:Y(v));return {key:s.key,label:s.label,d:pathWithGaps(xs,ys),dots:isolatedPoints(ys).map(i=>({x:xs[i],y:ys[i]}))};});
 const main=o.series[o.hitSeries||0],hits=[];
 o.hits.forEach((h,i)=>{if(h===true&&main&&main.vals[i]!==null&&Number.isFinite(main.vals[i]))hits.push({i,x:xs[i],y:Y(main.vals[i])});});
 const missing=[];o.hits.forEach((h,i)=>{if(h===null)missing.push({i,x:xs[i]});});
 let zone=null;
 if(o.threshold&&o.threshold.side){const ty=Y(o.threshold.value);zone=o.threshold.side==="above"?{y:fr.y0,h:Math.max(0,ty-fr.y0)}:{y:ty,h:Math.max(0,fr.y1-ty)};}
 return {empty:false,fr,counts,yTicks:ticks.map(v=>({v,y:Y(v),label:num1(v)})),xTicks:xTicksFor(o.dates,X,fr.iw),series,hits,missing,
  threshold:o.threshold?{y:Y(o.threshold.value),label:o.threshold.label}:null,zeroY:o.zero?Y(0):null,zone};
}
// Kumulierte Anzahl der Ereignistage. Tage ohne Messung lassen den Stand unverändert und werden als fehlend markiert.
function cumModel(o){
 const fr=frame(o),n=o.dates.length,cum=[];let c=0;
 for(const h of o.hits){if(h===true)c++;cum.push(c);}
 const counts={days:n,valid:o.hits.filter(h=>h!==null).length,hits:c,missing:o.hits.filter(h=>h===null).length};
 if(!counts.valid)return {empty:true,fr,counts,cum};
 const ticks=niceTicks(0,Math.max(1,c),5),top=ticks[ticks.length-1];
 const X=i=>fr.x0+(n>1?fr.iw*i/(n-1):fr.iw/2),Y=v=>fr.y0+fr.ih*(1-v/top);
 let d="M"+X(0).toFixed(1)+" "+Y(cum[0]).toFixed(1);
 for(let i=1;i<n;i++)if(cum[i]!==cum[i-1])d+="L"+X(i).toFixed(1)+" "+Y(cum[i-1]).toFixed(1)+"L"+X(i).toFixed(1)+" "+Y(cum[i]).toFixed(1);
 d+="L"+X(n-1).toFixed(1)+" "+Y(cum[n-1]).toFixed(1);
 const missing=[];o.hits.forEach((h,i)=>{if(h===null)missing.push({i,x:X(i)});});
 return {empty:false,fr,counts,cum,yTicks:ticks.map(v=>({v,y:Y(v),label:num1(v)})),xTicks:xTicksFor(o.dates,X,fr.iw),series:[{key:"cum",label:o.label,d,dots:[]}],hits:[],missing,threshold:null,zeroY:null,zone:null};
}
function familyOf(kind,defsMap){
 if(kind==="thaw")return "b";
 const d=defsMap[kind];
 return d&&d[1]==="tx"?"x":d&&d[1]==="tn"?"n":null;
}
// Struktur eines Stationseintrags der Jahreshistorie prüfen (Länge, ganze Zahlen, Anzahl <= gültige Tage).
function validHistoryEntry(e,fams){
 if(!e||typeof e!=="object"||!Number.isInteger(e.y0)||!Array.isArray(e.vx)||!Array.isArray(e.vn)||!Array.isArray(e.vb)||!Array.isArray(e.c)||e.c.length!==fams.length||fams.some(f=>!["x","n","b"].includes(f)))return false;
 const L=e.vx.length;
 if(e.vn.length!==L||e.vb.length!==L||L<1)return false;
 const ok=a=>a.every(v=>Number.isInteger(v)&&v>=0);
 if(!ok(e.vx)||!ok(e.vn)||!ok(e.vb))return false;
 for(const col of e.c)if(!Array.isArray(col)||col.length!==L||!ok(col))return false;
 for(let t=0;t<L;t++){
  const days=daysInYear(e.y0+t);
  if(e.vx[t]>days||e.vn[t]>days||e.vb[t]>days||e.vb[t]>Math.min(e.vx[t],e.vn[t]))return false;
  for(let k=0;k<fams.length;k++)if(e.c[k][t]>e["v"+fams[k]][t])return false;   // Ereignistage <= gültige Tage der jeweiligen Messgröße
 }
 return true;
}
// Werte des laufenden Jahres: ganze Zahlen, nie mehr als die seit 1. Januar vergangenen Tage, Anzahl <= gültige Tage.
function validCurrentEntry(e,fams,elapsed){
 if(!e||typeof e!=="object"||!Array.isArray(e.c)||e.c.length!==fams.length||fams.some(f=>!["x","n","b"].includes(f)))return false;
 const ok=v=>Number.isInteger(v)&&v>=0&&v<=elapsed;
 return ok(e.vx)&&ok(e.vn)&&ok(e.vb)&&e.vb<=Math.min(e.vx,e.vn)&&e.c.every((v,k)=>ok(v)&&v<=e["v"+fams[k]]);
}
// Jahreszeilen für das Balkendiagramm. entry: Historie bis lastYear, current: laufendes Jahr bis through.
function barsModel(o){
 const e=o.entry,fam="v"+o.family,rows=[],minCov=o.minCoverage??BAR_MIN_COVERAGE;
 const push=(year,count,valid,days,partial)=>{const cov=days?valid/days:0;rows.push({year,count,valid,days,cov,partial,none:valid===0,low:valid>0&&cov<minCov});};
 for(let t=0;t<e.vx.length;t++)push(e.y0+t,e.c[o.kindIndex][t],e[fam][t],daysInYear(e.y0+t),false);
 if(o.current){
  const cu=o.current,elapsed=dayOfYear(o.through);
  push(cu.year,cu.c[o.kindIndex],cu[fam],Math.max(1,elapsed),true);
 }
 return rows;
}
function barsSummary(rows){
 const full=rows.filter(r=>!r.partial&&!r.provisional&&!r.none&&!r.low),max=full.reduce((m,r)=>!m||r.count>m.count?r:m,null);
 return {first:rows.length?rows[0].year:null,years:rows.filter(r=>!r.none).length,max,low:rows.filter(r=>r.low).length,none:rows.filter(r=>r.none).length,partial:rows.find(r=>r.partial)||null};
}
function svgAxes(md,aria){
 const f=md.fr;return '<svg class="kt-svg" viewBox="0 0 '+f.W+' '+f.H+'" role="img" aria-label="'+escText(aria)+'">'+axesBody(md);
}
function axesBody(md){
 const f=md.fr;let s="";
 for(const t of md.yTicks)s+='<line class="kt-grid" x1="'+f.x0+'" x2="'+f.x1+'" y1="'+t.y.toFixed(1)+'" y2="'+t.y.toFixed(1)+'"/><text class="kt-tick" x="'+(f.x0-6)+'" y="'+(t.y+4).toFixed(1)+'" text-anchor="end">'+escText(t.label)+'</text>';
 s+='<line class="kt-axis" x1="'+f.x0+'" x2="'+f.x1+'" y1="'+f.y1+'" y2="'+f.y1+'"/>';
 for(const t of md.xTicks)s+='<line class="kt-axis" x1="'+t.x.toFixed(1)+'" x2="'+t.x.toFixed(1)+'" y1="'+f.y1+'" y2="'+(f.y1+4)+'"/><text class="kt-tick" x="'+t.x.toFixed(1)+'" y="'+(f.y1+17)+'" text-anchor="middle">'+escText(t.label)+'</text>';
 return s;
}
function svgLines(md,aria,unit){
 if(md.empty)return "";
 const f=md.fr;let s=svgAxes(md,aria);
 s+='<text class="kt-unit" x="'+f.x0+'" y="10">'+escText(unit)+'</text>';
 if(md.zone&&md.zone.h>0)s+='<rect class="kt-zone" x="'+f.x0+'" y="'+md.zone.y.toFixed(1)+'" width="'+f.iw+'" height="'+md.zone.h.toFixed(1)+'"/>';
 if(md.zeroY!==null)s+='<line class="kt-zero" x1="'+f.x0+'" x2="'+f.x1+'" y1="'+md.zeroY.toFixed(1)+'" y2="'+md.zeroY.toFixed(1)+'"/>';
 if(md.threshold)s+='<line class="kt-threshold" x1="'+f.x0+'" x2="'+f.x1+'" y1="'+md.threshold.y.toFixed(1)+'" y2="'+md.threshold.y.toFixed(1)+'"/><text class="kt-threshold-label" x="'+f.x1+'" y="'+(md.threshold.y-4).toFixed(1)+'" text-anchor="end">'+escText(md.threshold.label)+'</text>';
 for(const l of md.series){s+='<path class="kt-line kt-s-'+escText(l.key)+'" d="'+l.d+'"/>';for(const p of l.dots)s+='<circle class="kt-dot kt-s-'+escText(l.key)+'" cx="'+p.x.toFixed(1)+'" cy="'+p.y.toFixed(1)+'" r="2"/>';}
 for(const h of md.hits)s+='<circle class="kt-hit" cx="'+h.x.toFixed(1)+'" cy="'+h.y.toFixed(1)+'" r="3.2"/>';
 if(md.missing.length){s+='<rect class="kt-missing-band" x="'+f.x0+'" y="'+(f.y1-7)+'" width="'+f.iw+'" height="7"/>';for(const m of md.missing)s+='<line class="kt-missing" x1="'+m.x.toFixed(1)+'" x2="'+m.x.toFixed(1)+'" y1="'+(f.y1-7)+'" y2="'+f.y1+'"/>';}
 return s+'</svg>';
}
function svgBars(rows,aria,unit,dims){
 const f=frame(dims||{}),n=rows.length;
 if(!n)return "";
 const overlays=dims?.overlays||[],maxCount=Math.max(1,...rows.map(r=>r.count),...overlays.flatMap(o=>[o.v0,o.v1])),ticks=niceTicks(0,maxCount,5),top=ticks[ticks.length-1];
 const slot=f.iw/n,bw=Math.max(1.5,Math.min(26,slot*.78)),Y=v=>f.y0+f.ih*(1-v/top),X=i=>f.x0+slot*i+slot/2;
 const md={fr:f,yTicks:ticks.map(v=>({v,y:Y(v),label:num1(v)})),xTicks:[]};
 const every=n<=14?1:n<=40?5:10,cand=[];
 rows.forEach((r,i)=>{if(r.year%every===0||i===0||i===n-1)cand.push({i,x:X(i),label:String(r.year)});});
 for(const c of cand){                                  // Mindestabstand 30 px; das letzte Jahr verdrängt eine zu nahe Marke
  const last=md.xTicks[md.xTicks.length-1];
  if(!last||c.x-last.x>=30)md.xTicks.push(c);
  else if(c.i===n-1)md.xTicks[md.xTicks.length-1]=c;
 }
 let s=svgAxes(md,aria)+'<defs><pattern id="ktHatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" class="kt-hatch-bg"/><line x1="0" y1="0" x2="0" y2="5" class="kt-hatch-line" stroke-width="2"/></pattern></defs>';
 s+='<text class="kt-unit" x="'+f.x0+'" y="10">'+escText(unit)+'</text>';
 rows.forEach((r,i)=>{
  const title=r.year+": "+(r.none?"keine Messung":r.count+" Tage bei "+r.valid+" von "+r.days+" "+(r.partial?"bisher möglichen ":"")+"gültigen Tagen ("+Math.round(100*r.cov)+" %)"+(r.low?" · lückenhaft":"")+(r.partial?" · Jahr läuft noch":"")+(r.provisional?" · vorläufiger Jahresabschluss":""));
  if(r.none){s+='<g><title>'+escText(title)+'</title><line class="kt-none" x1="'+(X(i)-bw/2).toFixed(1)+'" x2="'+(X(i)+bw/2).toFixed(1)+'" y1="'+(f.y1-2)+'" y2="'+(f.y1-2)+'"/></g>';return;}
  const h=Math.max(r.count>0?1:0,f.ih*r.count/top),cls="kt-bar"+(r.low?" kt-bar-low":"")+((r.partial||r.provisional)?" kt-bar-partial":"");
  s+='<g><title>'+escText(title)+'</title><rect class="'+cls+'" x="'+(X(i)-bw/2).toFixed(1)+'" y="'+(f.y1-h).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+h.toFixed(1)+'"'+(r.low?' fill="url(#ktHatch)"':'')+'/></g>';
 });
 for(const o of overlays){const y0=Y(o.v0),y1=Y(o.v1);const x0=o.start===undefined?f.x0:X(rows.findIndex(r=>r.year===o.start)),x1=o.end===undefined?f.x1:X(rows.findIndex(r=>r.year===o.end));s+='<line x1="'+x0.toFixed(1)+'" y1="'+y0.toFixed(1)+'" x2="'+x1.toFixed(1)+'" y2="'+y1.toFixed(1)+'" stroke="'+escText(o.color)+'" stroke-width="1.6" stroke-dasharray="'+(o.trend?"5 3":"8 4")+'"><title>'+escText(o.label)+'</title></line>';}
 return s+'</svg>';
}

const REF_STARTS=[1951,1961,1971,1981,1991],REF_COLORS=["#8064a2","#de8b31","#239b77","#bc547e","#d33a2c"];
function climateStats(rows){
 const full=rows.filter(r=>!r.partial&&!r.provisional&&!r.none&&!r.low);
 const refs=REF_STARTS.map((a,i)=>{const r=full.filter(v=>v.year>=a&&v.year<a+30);return {start:a,label:a+"–"+(a+29),years:r.length,mean:r.length>=24?r.reduce((s,v)=>s+v.count,0)/r.length:null,color:REF_COLORS[i]};});
 let trend=null;
 if(full.length>=20&&full.at(-1).year-full[0].year>=29){
  const n=full.length,ax=full.reduce((s,r)=>s+r.year,0)/n,ay=full.reduce((s,r)=>s+r.count,0)/n;
  const den=full.reduce((s,r)=>s+(r.year-ax)**2,0),slope=full.reduce((s,r)=>s+(r.year-ax)*(r.count-ay),0)/den,start=full[0].year,end=full.at(-1).year;
  trend={perDecade:slope*10,v0:Math.max(0,ay+slope*(start-ax)),v1:Math.max(0,ay+slope*(end-ax)),start,end,n};
 }
 const cur=rows.find(r=>r.partial&&!r.none&&!r.low),rank=cur&&full.length?{rank:1+full.filter(r=>r.count>cur.count).length,total:full.length+1}:null;
 return {refs,trend,rank};
}

// ---- Länderansicht: reine Funktionen ohne DOM (getestet in tests/test_europa_kenntage.cjs)
// Ein Tag zählt für ein Land, sobald mindestens eine Station die Schwelle erreicht. Dafür liegen je Land und Tag
// die höchsten/niedrigsten Tmax/Tmin aller Stationen vor (Zehntelgrad) sowie ein Frostwechsel-Merker; die Quellen werden nie gemischt.
const COUNTRY_SERIES=["tx_max","tx_min","tn_max","tn_min","thaw"],VALUE_LIMIT=1500;
const COUNTRY_NAMES={AJ:"Aserbaidschan",AL:"Albanien",AM:"Armenien",AU:"Österreich",BE:"Belgien",BK:"Bosnien und Herzegowina",BO:"Belarus",BU:"Bulgarien",CH:"Schweiz",CY:"Zypern",CZ:"Tschechien",DE:"Deutschland",DK:"Dänemark",EI:"Irland",EN:"Estland",ES:"Spanien",FI:"Finnland",FR:"Frankreich",GG:"Georgien",GI:"Gibraltar",GR:"Griechenland",HR:"Kroatien",HU:"Ungarn",IC:"Island",IT:"Italien",JN:"Jan Mayen",LG:"Lettland",LH:"Litauen",LO:"Slowakei",LU:"Luxemburg",MD:"Moldau",MJ:"Montenegro",MK:"Nordmazedonien",MT:"Malta",NL:"Niederlande",NO:"Norwegen",PL:"Polen",PO:"Portugal",RI:"Serbien",RO:"Rumänien",RS:"Russland",SE:"Schweden",SI:"Slowenien",TU:"Türkei",UK:"Vereinigtes Königreich",UP:"Ukraine"};
const countryName=c=>COUNTRY_NAMES[c]||c;
const CMP_SYM={ge:"≥",le:"≤",gt:">",lt:"<"};
const STATION_KEYS={x:["nx","gx"],n:["nn","gn"],b:["nb","gb"]},DAYS_KEY={x:"dx",n:"dn",b:"db"};
// Schwellenvorgabe -> {kind,label,field,op,threshold}; null, wenn für Länder nicht definiert (Tmean, Anomalien).
function countrySpec(kind,custom,defsMap){
 if(kind==="thaw")return {kind,label:defsMap.thaw[0],field:null,op:null,threshold:null};
 if(kind==="custom"){
  if(!custom||(custom.param!=="tx"&&custom.param!=="tn")||!["ge","gt","le","lt"].includes(custom.op)||!finite(custom.threshold)||Math.abs(custom.threshold)>100)return null;
  return {kind,label:(custom.param==="tx"?"Tmax ":"Tmin ")+CMP_SYM[custom.op]+" "+num1(custom.threshold)+" °C",field:custom.param,op:custom.op,threshold:custom.threshold};
 }
 const d=defsMap[kind];
 return d&&(d[1]==="tx"||d[1]==="tn")?{kind,label:d[0],field:d[1],op:d[2],threshold:d[3]}:null;
}
// Gespeicherte Reihe und Vergleich: "mindestens eine Station ≥ Schwelle" liest das Tagesmaximum, "≤/< Schwelle" das Tagesminimum.
function countrySelector(spec){
 if(!spec)return null;
 if(spec.kind==="thaw")return {series:"thaw",family:"b"};
 const up=spec.op==="ge"||spec.op==="gt";
 return {series:spec.field+(up?"_max":"_min"),family:spec.field==="tx"?"x":"n",op:spec.op,t:spec.threshold*10};
}
// Ereignistage und gültige Tage einer Jahresreihe (null = an keiner Station gemessen, wird nicht als Nicht-Ereignis gezählt).
function countDays(values,sel){
 let valid=0,count=0;
 for(const v of values){
  if(v===null)continue;
  valid++;
  if(sel.series==="thaw"){if(v===1)count++;}else if(compare(v,sel.op,sel.t))count++;
 }
 return {count,valid};
}
// Übersicht eines Landes (countries.json.gz): Längen, ganze Zahlen, Stationszahlen und gültige Tage in sich stimmig.
function validCountryMeta(e,lastYear){
 if(!e||typeof e!=="object"||typeof e.source!=="string"||!Number.isInteger(e.y0)||e.y0<1700||e.y0>lastYear)return false;
 const L=lastYear-e.y0+1,int=v=>Number.isInteger(v)&&v>=0;
 if(!int(e.stations_total)||!int(e.stations_history)||e.stations_history>e.stations_total||!Array.isArray(e.provisional)||!e.provisional.every(y=>Number.isInteger(y)&&y>=e.y0&&y<=lastYear))return false;
 for(const k of ["nx","nn","nb","gx","gn","gb","dx","dn","db"])if(!Array.isArray(e[k])||e[k].length!==L||!e[k].every(int))return false;
 for(let t=0;t<L;t++){
  const days=daysInYear(e.y0+t);
  if(e.dx[t]>days||e.dn[t]>days||e.db[t]>days||e.db[t]>Math.min(e.dx[t],e.dn[t]))return false;
  for(const [a,g] of Object.values(STATION_KEYS))if(e[a][t]>e.stations_history||e[g][t]>e[a][t])return false;
  if(e.nb[t]>Math.min(e.nx[t],e.nn[t]))return false;
  if((e.dx[t]>0)!==(e.nx[t]>0)||(e.dn[t]>0)!==(e.nn[t]>0)||(e.db[t]>0)!==(e.nb[t]>0))return false;
 }
 return true;
}
// Eine Reihendatei {CC}.{reihe}.json.gz gegen Index, Land, Reihe und die gültigen Tage der Übersicht prüfen.
function validCountrySeries(file,entry,cc,name,o){
 if(!file||file.format!==1||file.stations_id!==o.stationsId||file.country!==cc||file.series!==name||file.y0!==entry.y0||file.last_year!==o.lastYear||!Array.isArray(file.years))return false;
 const L=o.lastYear-entry.y0+1,key=DAYS_KEY[name==="thaw"?"b":name.slice(0,2)==="tx"?"x":"n"];
 if(file.years.length!==L)return false;
 for(let t=0;t<L;t++){
  const a=file.years[t];
  if(!Array.isArray(a)||a.length!==daysInYear(entry.y0+t))return false;
  let n=0;
  for(const v of a){
   if(v===null)continue;
   n++;
   if(!Number.isInteger(v)||(name==="thaw"?v!==0&&v!==1:Math.abs(v)>VALUE_LIMIT))return false;
  }
  if(n!==entry[key][t])return false;
 }
 return true;
}
// Laufendes Jahr eines Landes: Reihen bis zum Datenstand, Stationszahlen nicht größer als das Stationsverzeichnis.
function validCountryCurrent(c,elapsed){
 if(!c||typeof c!=="object")return false;
 const int=v=>Number.isInteger(v)&&v>=0;
 if(!int(c.stations_total))return false;
 for(const k of ["nx","nn","nb","gx","gn","gb"])if(!int(c[k])||c[k]>c.stations_total)return false;
 if(c.gx>c.nx||c.gn>c.nn||c.gb>c.nb||c.nb>Math.min(c.nx,c.nn))return false;
 const valid={};
 for(const name of COUNTRY_SERIES){
  const a=c[name];
  if(!Array.isArray(a)||a.length!==elapsed)return false;
  let n=0;
  for(const v of a){
   if(v===null)continue;
   n++;
   if(!Number.isInteger(v)||(name==="thaw"?v!==0&&v!==1:Math.abs(v)>VALUE_LIMIT))return false;
  }
  valid[name]=n;
 }
 if(valid.tx_max!==valid.tx_min||valid.tn_max!==valid.tn_min||valid.thaw>Math.min(valid.tx_max,valid.tn_max))return false;
 return (valid.tx_max>0)===(c.nx>0)&&(valid.tn_max>0)===(c.nn>0)&&(valid.thaw>0)===(c.nb>0);
}
// Jahreszeile eines Landes (kompatibel zu svgBars/climateStats). any/good: Stationen mit Messwert / mit ≥ 80 % der Tage.
function countryYearRow(o){
 const [anyK,goodK]=STATION_KEYS[o.sel.family];
 const mk=(year,count,valid,days,partial,any,good,provisional)=>{const cov=days?valid/days:0;return {year,count,valid,days,cov,partial,none:valid===0,low:valid>0&&cov<BAR_MIN_COVERAGE,provisional,any,good,stations:o.useGood?good:any};};
 if(o.current&&o.year===o.currentYear){
  const c=countDays(o.current[o.sel.series],o.sel);
  return mk(o.year,c.count,c.valid,Math.max(1,dayOfYear(o.through)),true,o.current[anyK],o.current[goodK],false);
 }
 if(!o.entry||!o.years||o.year<o.entry.y0||o.year>o.lastYear)return null;
 const t=o.year-o.entry.y0,c=countDays(o.years[t],o.sel);
 return mk(o.year,c.count,c.valid,daysInYear(o.year),false,o.entry[anyK][t],o.entry[goodK][t],o.entry.provisional.includes(o.year));
}
// Alle Jahre eines Landes. Modus B (minStations>0) blendet Jahre mit weniger Stationen aus und meldet sie in hidden.
function countryRows(o){
 const rows=[],hidden=[],years=[];
 if(o.entry)for(let y=o.entry.y0;y<=o.lastYear;y++)years.push(y);
 if(o.current)years.push(o.currentYear);
 for(const year of years){
  const r=countryYearRow({...o,year});
  if(!r)continue;
  if(o.minStations>0&&r.stations<o.minStations)hidden.push(r);else rows.push(r);
 }
 return {rows,hidden};
}
// Rangliste aller Länder in einem Jahr. items: [{cc,entry,years,current,error}], Länder ohne Wert stehen in missing, nie stillschweigend weg.
function rankYear(o){
 const ranked=[],below=[],missing=[];
 for(const it of o.items){
  if(it.error){missing.push({cc:it.cc,reason:it.error});continue;}
  const r=countryYearRow({...o,entry:it.entry,years:it.years,current:it.current});
  if(!r||r.valid===0){missing.push({cc:it.cc,reason:"keine Messung in "+o.year});continue;}
  r.cc=it.cc;
  if(o.minStations>0&&r.stations<o.minStations)below.push(r);else ranked.push(r);
 }
 const order=(a,b)=>b.count-a.count||b.cov-a.cov||countryName(a.cc).localeCompare(countryName(b.cc),"de");
 ranked.sort(order);below.sort(order);
 return {ranked,below,missing};
}
// Zwei Felder in einer SVG: Ereignistage je Jahr (oben) und Stationszahl je Jahr (unten), gleiche Jahresachse.
function svgCountryChart(rows,aria,dims){
 const n=rows.length;
 if(!n)return "";
 const W=dims.W||LAYOUT.W,H1=dims.H1||230,H2=dims.H2||150,L=LAYOUT,x0=L.l,x1=W-L.r,iw=x1-x0,overlays=dims.overlays||[],minN=dims.minStations||0;
 const f1={W,H:H1+H2,x0,x1,y0:L.t,y1:H1-6,iw,ih:H1-6-L.t},f2={W,H:H1+H2,x0,x1,y0:H1+22,y1:H1+H2-L.b,iw,ih:H1+H2-L.b-H1-22};
 const maxCount=Math.max(1,...rows.map(r=>r.count),...overlays.flatMap(o=>[o.v0,o.v1])),t1=niceTicks(0,maxCount,5),top1=t1[t1.length-1];
 const maxSt=Math.max(1,minN,...rows.map(r=>r.any)),t2=niceTicks(0,maxSt,3),top2=t2[t2.length-1];
 const slot=iw/n,bw=Math.max(1.5,Math.min(26,slot*.78)),X=i=>x0+slot*i+slot/2,Y1=v=>f1.y0+f1.ih*(1-v/top1),Y2=v=>f2.y0+f2.ih*(1-v/top2);
 const every=n<=14?1:n<=40?5:10,xt=[];
 rows.forEach((r,i)=>{if(r.year%every===0||i===0||i===n-1){const c={i,x:X(i),label:String(r.year)},last=xt[xt.length-1];if(!last||c.x-last.x>=30)xt.push(c);else if(i===n-1)xt[xt.length-1]=c;}});
 const md1={fr:f1,yTicks:t1.map(v=>({v,y:Y1(v),label:num1(v)})),xTicks:[]},md2={fr:f2,yTicks:t2.map(v=>({v,y:Y2(v),label:num1(v)})),xTicks:xt};
 let s='<svg class="kt-svg" viewBox="0 0 '+W+' '+(H1+H2)+'" role="img" aria-label="'+escText(aria)+'">'+axesBody(md1)+axesBody(md2);
 s+='<defs><pattern id="ktcHatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" class="kt-hatch-bg"/><line x1="0" y1="0" x2="0" y2="5" class="kt-hatch-line" stroke-width="2"/></pattern></defs>';
 s+='<text class="kt-unit" x="'+x0+'" y="10">Tage mit Ereignis im Land</text><text class="kt-unit" x="'+x0+'" y="'+(H1+14)+'">Stationen im Land</text>';
 rows.forEach((r,i)=>{
  const title=r.year+": "+(r.none?"keine Messung im Land":r.count+" Tage bei "+r.valid+" von "+r.days+" "+(r.partial?"bisher möglichen ":"")+"Tagen mit Messung ("+Math.round(100*r.cov)+" %)"+(r.low?" · lückenhaft":"")+(r.partial?" · Jahr läuft noch":"")+(r.provisional?" · vorläufiger Jahresabschluss":""))+" · "+r.any+" Stationen mit Messwert, davon "+r.good+" mit mindestens "+Math.round(100*BAR_MIN_COVERAGE)+" % der Tage";
  const x=(X(i)-bw/2).toFixed(1),w=bw.toFixed(1);
  if(r.none)s+='<g><title>'+escText(title)+'</title><line class="kt-none" x1="'+x+'" x2="'+(X(i)+bw/2).toFixed(1)+'" y1="'+(f1.y1-2)+'" y2="'+(f1.y1-2)+'"/></g>';
  else{
   const h=Math.max(r.count>0?1:0,f1.ih*r.count/top1),cls="kt-bar"+(r.low?" kt-cbar-low":"")+((r.partial||r.provisional)?" kt-bar-partial":"");
   s+='<g><title>'+escText(title)+'</title><rect class="'+cls+'" x="'+x+'" y="'+(f1.y1-h).toFixed(1)+'" width="'+w+'" height="'+h.toFixed(1)+'"'+(r.low?' fill="url(#ktcHatch)"':'')+'/></g>';
  }
  const ha=f2.ih*r.any/top2,hg=f2.ih*r.good/top2;
  if(r.any>0)s+='<g><title>'+escText(title)+'</title><rect class="kt-sbar" x="'+x+'" y="'+(f2.y1-ha).toFixed(1)+'" width="'+w+'" height="'+ha.toFixed(1)+'"/>'+(r.good>0?'<rect class="kt-sbar-good" x="'+x+'" y="'+(f2.y1-hg).toFixed(1)+'" width="'+w+'" height="'+hg.toFixed(1)+'"/>':'')+'</g>';
 });
 for(const o of overlays){const y0=Y1(o.v0),y1=Y1(o.v1),xa=o.start===undefined?x0:X(rows.findIndex(r=>r.year===o.start)),xb=o.end===undefined?x1:X(rows.findIndex(r=>r.year===o.end));s+='<line x1="'+xa.toFixed(1)+'" y1="'+y0.toFixed(1)+'" x2="'+xb.toFixed(1)+'" y2="'+y1.toFixed(1)+'" stroke="'+escText(o.color)+'" stroke-width="1.6" stroke-dasharray="'+(o.trend?"5 3":"8 4")+'"><title>'+escText(o.label)+'</title></line>';}
 if(minN>0){const y=Y2(minN);s+='<line class="kt-threshold" x1="'+x0+'" x2="'+x1+'" y1="'+y.toFixed(1)+'" y2="'+y.toFixed(1)+'"/><text class="kt-threshold-label" x="'+x1+'" y="'+(y-4).toFixed(1)+'" text-anchor="end">Mindestzahl '+minN+'</text>';}
 return s+'</svg>';
}
// Waagerechte Rangliste eines Jahres. items: Zeilen aus rankYear().ranked
function svgRank(items,aria,dims){
 const n=items.length;
 if(!n)return "";
 const W=dims.W||LAYOUT.W,left=Math.min(190,Math.round(W*.34)),right=Math.ceil(6.4*Math.max(...items.map(r=>(r.count+" · "+r.any+" St.").length)))+14,rh=22,top=22,bottom=34,H=top+n*rh+bottom,x0=left,x1=W-right,iw=x1-x0,maxChars=Math.max(6,Math.floor((left-10)/6)),shown=name=>name.length>maxChars?name.slice(0,maxChars-1)+"…":name;
 const maxCount=Math.max(1,...items.map(r=>r.count)),ticks=niceTicks(0,maxCount,5),topV=ticks[ticks.length-1],X=v=>x0+iw*v/topV;
 let s='<svg class="kt-svg" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+escText(aria)+'">';
 s+='<defs><pattern id="ktcHatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" class="kt-hatch-bg"/><line x1="0" y1="0" x2="0" y2="5" class="kt-hatch-line" stroke-width="2"/></pattern></defs>';
 for(const v of ticks){const x=X(v).toFixed(1);s+='<line class="kt-grid" x1="'+x+'" x2="'+x+'" y1="'+top+'" y2="'+(top+n*rh)+'"/><text class="kt-tick" x="'+x+'" y="'+(top+n*rh+16)+'" text-anchor="middle">'+escText(num1(v))+'</text>';}
 s+='<text class="kt-unit" x="'+x0+'" y="12">Tage mit Ereignis im Land</text>';
 items.forEach((r,i)=>{
  const y=top+i*rh,bw=Math.max(r.count>0?1:0,X(r.count)-x0),cls="kt-bar"+(r.low?" kt-cbar-low":"")+((r.partial||r.provisional)?" kt-bar-partial":"");
  const title=countryName(r.cc)+": "+r.count+" Tage bei "+r.valid+" von "+r.days+" Tagen mit Messung ("+Math.round(100*r.cov)+" %)"+(r.low?" · lückenhaft":"")+(r.partial?" · Jahr läuft noch":"")+(r.provisional?" · vorläufiger Jahresabschluss":"")+" · "+r.any+" Stationen mit Messwert";
  s+='<g><title>'+escText(title)+'</title><text class="kt-tick" x="'+(x0-6)+'" y="'+(y+14)+'" text-anchor="end">'+escText(shown(countryName(r.cc)))+'</text><rect class="'+cls+'" x="'+x0+'" y="'+(y+3)+'" width="'+bw.toFixed(1)+'" height="'+(rh-6)+'"'+(r.low?' fill="url(#ktcHatch)"':'')+'/><text class="kt-tick kt-rank-val" x="'+(x0+bw+5).toFixed(1)+'" y="'+(y+14)+'">'+escText(r.count+" · "+r.any+" St.")+'</text></g>';
 });
 s+='<line class="kt-axis" x1="'+x0+'" x2="'+x0+'" y1="'+top+'" y2="'+(top+n*rh)+'"/>';
 return s+'</svg>';
}
if(typeof module!=="undefined"&&module.exports){module.exports={defs,event,accumulate,fresh,datesBetween,value,niceTicks,pathWithGaps,isolatedPoints,xTicksFor,courseModel,cumModel,familyOf,validHistoryEntry,validCurrentEntry,barsModel,barsSummary,svgLines,svgBars,daysInYear,dayOfYear,BAR_MIN_COVERAGE,NA,climateStats,COUNTRY_SERIES,COUNTRY_NAMES,countryName,countrySpec,countrySelector,countDays,validCountryMeta,validCountrySeries,validCountryCurrent,countryYearRow,countryRows,rankYear,svgCountryChart,svgRank};return;}
const $=id=>document.getElementById(id);
const fmt=x=>Number(x).toLocaleString("de-DE",{maximumFractionDigits:1});
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const base="europe_anomaly/";let idx,stations,F,map,layer,results=[],lastSpec=null,markers=new Map(),seq=0;
const colors=["#e5e7eb","#c6dbef","#91b7df","#5b8bc7","#3764a6","#173b79","#522b80"];
async function read(url){const r=await fetch(url);if(!r.ok)throw Error("HTTP "+r.status+" · "+url.split("?")[0]);const a=new Uint8Array(await r.arrayBuffer());if(a[0]===31&&a[1]===139)return JSON.parse(await new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream("gzip"))).text());return JSON.parse(new TextDecoder().decode(a));}
function status(s){$("ktStatus").textContent=s;}
// ---- Stationsdetail: Jahresverlauf aus der laufenden Auswertung, Balken aus der Jahreshistorie des Exports
const KT_FIELD={tx:"Tmax",tn:"Tmin",tm:"Tmean (berechnet)",tx_anom:"Tmax-Anomalie",tn_anom:"Tmin-Anomalie",tm_anom:"Tmean-Anomalie (berechnet)"};
const OPSYM={ge:"≥",le:"≤",gt:">",lt:"<"};
let recorded=null,selected=null,hist={state:"idle"},historyPromise=null,chartSeq=0;
const chartDims=()=>{const w=Math.max(300,Math.min(980,Math.round(($("ktChartBox").clientWidth||720))));return {W:w,H:Math.round(Math.max(230,Math.min(360,w*.42)))};};
const sourceLabel=st=>{const s=Number.isInteger(st.source)?(idx.sources||[])[st.source]:null;return s&&s.label?s.label:"unbekannte Quelle";};
function showStation(x,reveal){
 selected=x.station.i;const st=x.station;
 const chart=$("ktChart");for(const o of chart.options)o.disabled=!!lastSpec.historical&&o.value!=="years";if(lastSpec.historical)chart.value="years";
 $("ktStation").hidden=false;
 $("ktStationTitle").textContent=st.name+" · "+st.country;
 $("ktStationMeta").textContent="Quelle: "+sourceLabel(st)+" · "+x.count+" Ereignistage bei "+x.valid+" gültigen Tagen ("+fmt(x.coverage*100)+" % Abdeckung) · längste Serie "+(x.longest??"–")+" · erstes "+(x.first||"–")+" · letztes "+(x.last||"–");
 drawChart();
 if(reveal){const el=$("ktStation"),r=el.getBoundingClientRect();if(r.top<0||r.bottom>innerHeight)el.scrollIntoView({block:"nearest",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});}
}
function closeStation(){selected=null;chartSeq++;$("ktStation").hidden=true;}
function legendItem(cls,text){return '<span><i class="kt-sw '+cls+'"></i>'+esc(text)+'</span>';}
function setChart(svg,legend,note,table){
 $("ktChartBox").innerHTML=svg;$("ktChartLegend").innerHTML=legend;$("ktChartNote").textContent=note;
 $("ktChartTable").innerHTML=table||"";$("ktChartTableBox").hidden=!table;
 $("ktChartDownloads").hidden=!svg;$("ktChartExportStatus").textContent="";
}
async function loadHistory(){
 if(historyPromise)return historyPromise;
 if(hist.state!=="idle")return;
 historyPromise=(async()=>{
 const k=idx.kenntage;
 if(!k||typeof k!=="object"||!k.history){hist={state:"absent"};return;}
 hist={state:"loading"};
 try{
  const v=encodeURIComponent(idx.generated_at);
  const h=await read(base+k.history+"?v="+v);
  if(h.synthetic)throw Error("Die Jahreshistorie enthält Beispieldaten und wird nicht angezeigt.");
  if(h.format!==1||h.stations_id!==idx.stations_id||!Array.isArray(h.indicators)||!h.stations||h.last_year!==idx.year-1||new Set(h.indicators).size!==h.indicators.length)throw Error("Die Jahreshistorie passt nicht zum Stationsindex.");
  let cur=null;
  if(k.current){
   cur=await read(base+k.current+"?v="+v);
   if(cur.synthetic)throw Error("Die Jahreshistorie enthält Beispieldaten und wird nicht angezeigt.");
   if(cur.format!==1||cur.stations_id!==idx.stations_id||cur.year!==idx.year||cur.through!==idx.data_through||JSON.stringify(cur.indicators)!==JSON.stringify(h.indicators)||!cur.stations)throw Error("Die Werte des laufenden Jahres passen nicht zum Stationsindex.");
  }
  hist={state:"ready",h,cur};
 }catch(e){hist={state:"error",error:e.message};}
 })();return historyPromise;
}
function courseData(j){
 const n=recorded.n,vals=recorded.vals.map(a=>{const out=new Array(n);for(let d=0;d<n;d++){const v=a[j*n+d];out[d]=v===NA?null:v/10;}return out;});
 const hits=new Array(n);for(let d=0;d<n;d++){const h=recorded.hit[j*n+d];hits[d]=h<0?null:h===1;}
 return {vals,hits};
}
function tableRows(head,rows){return '<table><thead><tr>'+head.map(h=>'<th scope="col">'+esc(h)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((c,i)=>(i===0?'<th scope="row">':'<td>')+esc(c)+(i===0?'</th>':'</td>')).join("")+'</tr>').join("")+'</tbody></table>';}
async function drawChart(){
 const token=++chartSeq,s=lastSpec,j=selected,mode=$("ktChart").value;
 if(j===null||!s)return;
 $("ktYear").hidden=true;$("ktHistoricalOptions").hidden=mode!=="years";
 if(mode==="years"){await drawYears(token);return;}
 if(!recorded||recorded.spec!==s){setChart("","","Auswertung läuft …","");return;}
 const {vals,hits}=courseData(j),dates=recorded.dates,unit=s.kind==="anomaly"?"K":"°C",st=stations[j];
 const partial=s.start!==idx.year+"-01-01"||s.end!==idx.data_through;
 $("ktYear").hidden=!partial;
 const dims=chartDims(),model0={dates,hits};let md,aria,legend,rows,head;
 if(mode==="cum"){
  md=cumModel({...model0,...dims,label:"Kumulierte Ereignistage"});
  aria=s.label+" · "+st.name+": kumulierte Ereignistage von "+s.start+" bis "+s.end;
  legend=legendItem("kt-sw-cum","Kumulierte Ereignistage")+(md.counts.missing?legendItem("kt-sw-missing","Tag ohne Messwert"):"");
  rows=dates.map((d,i)=>[d,String(md.cum?md.cum[i]:0),hits[i]===null?"kein Messwert":hits[i]?"Ereignistag":"kein Ereignis"]);head=["Datum","kumuliert","Ereignis"];
 }else{
  const fields=recorded.fields,series=fields.map((f,k)=>({key:f.slice(0,2),label:KT_FIELD[f]||f,vals:vals[k]}));
  const thr=s.kind==="thaw"?null:{value:s.threshold,label:OPSYM[s.op]+" "+fmt(s.threshold)+" "+unit,side:s.op==="ge"||s.op==="gt"?"above":"below"};
  md=courseModel({dates,series,hits,...dims,threshold:thr,zero:s.kind==="thaw"||s.kind==="anomaly"});
  aria=s.label+" · "+st.name+": Tageswerte von "+s.start+" bis "+s.end;
  legend=series.map(l=>legendItem("kt-sw-"+l.key,l.label)).join("")+(thr?legendItem("kt-sw-threshold","Schwelle "+thr.label):"")+legendItem("kt-sw-hit","Ereignistag")+(md.counts.missing?legendItem("kt-sw-missing","Tag ohne Messwert"):"");
  rows=dates.map((d,i)=>[d,...vals.map(v=>v[i]===null?"–":num1(v[i])),hits[i]===null?"kein Messwert":hits[i]?"Ereignistag":"kein Ereignis"]);
  head=["Datum",...series.map(l=>l.label+" ("+unit+")"),"Ereignis"];
 }
 const c=md.counts;
 const note="Auswertungszeitraum "+s.start+" bis "+s.end+" · "+c.hits+" Ereignistage bei "+c.valid+" gültigen von "+c.days+" Tagen"+(c.missing?" · "+c.missing+" Tage ohne Messwert (graue Marken am unteren Rand, nicht als Nicht-Ereignis gewertet)":"")+(partial?" · Für den Verlauf des ganzen Jahres den Zeitraum „Jahr bis Datenstand“ laden.":"");
 if(md.empty){setChart("","",note+" · In diesem Zeitraum liegt für die Station kein Messwert vor.","");return;}
 const svg=mode==="cum"?svgLines(md,aria,"Tage"):svgLines(md,aria,unit);
 setChart(svg,legend,note,tableRows(head,rows));
}
async function drawYears(token){
 const s=lastSpec,j=selected,st=stations[j],fam=familyOf(s.kind,defs);
 if(!fam){setChart("","","Für freie Schwellen und Anomalien gibt es keine Jahreshistorie. Bitte einen der vordefinierten Kenntage wählen.","");return;}
 setChart("","","Jahreshistorie wird geladen …","");
 await loadHistory();
 if(token!==chartSeq)return;
 if(hist.state==="absent"){setChart("","","Die Jahreshistorie seit Messbeginn ist im veröffentlichten Export noch nicht enthalten. Es wird nichts aus anderen Quellen ergänzt.","");return;}
 if(hist.state==="error"){setChart("","","Jahreshistorie nicht lesbar: "+hist.error,"");return;}
 const h=hist.h,ki=h.indicators.indexOf(s.kind),fams=h.indicators.map(k=>familyOf(k,defs));
 if(fams.some(f=>f===null)){setChart("","","Die Jahreshistorie enthält unbekannte Kenntage und wird nicht angezeigt.","");return;}
 if(ki<0){setChart("","","Für diesen Kenntag liegt keine Jahreshistorie vor.","");return;}
 const entry=h.stations[String(j)];
 if(!entry){setChart("","","Für diese Station liegt keine Jahreshistorie vor ("+sourceLabel(st)+").","");return;}
 if(!validHistoryEntry(entry,fams)||entry.y0+entry.vx.length-1!==h.last_year){setChart("","","Die Jahreshistorie dieser Station ist inkonsistent und wird nicht angezeigt.","");return;}
 const through=idx.data_through,elapsed=dayOfYear(through);
 let cur=null,curNote="";
 if(hist.cur){
  const ce=hist.cur.stations[String(j)];
  if(!ce)curNote=" · Für "+idx.year+" liegen für diese Station keine Werte vor.";
  else if(!validCurrentEntry(ce,fams,elapsed))curNote=" · Die Werte für "+idx.year+" sind inkonsistent und werden nicht angezeigt.";
  else cur={year:idx.year,vx:ce.vx,vn:ce.vn,vb:ce.vb,c:ce.c};
 }else curNote=" · Die Werte für "+idx.year+" fehlen im Export.";
 const gap=idx.year-1-h.last_year;
 const rows=barsModel({entry,kindIndex:ki,family:fam,current:cur,through,minCoverage:BAR_MIN_COVERAGE});
 const sourceKey=idx.sources[st.source]?.key,provisional=h.provisional_by_source?.[sourceKey]||[];
 rows.forEach(r=>{r.provisional=provisional.includes(r.year);});
 const sm=barsSummary(rows),label=defs[s.kind][0],stats=climateStats(rows),choice=$("ktClimateRef").value,overlays=[];
 for(const r of stats.refs)if((choice==="all"||choice===String(r.start))&&r.mean!==null)overlays.push({v0:r.mean,v1:r.mean,color:r.color,label:r.label+": "+num1(r.mean)+" Tage ("+r.years+" Jahre)"});
 if($("ktTrend").checked&&stats.trend)overlays.push({...stats.trend,color:"#8054a3",trend:true,label:"Trend: "+num1(stats.trend.perDecade)+" Tage/Dekade ("+stats.trend.n+" Jahre)"});
 const aria=label+" · "+st.name+": Ereignistage pro Jahr "+rows[0].year+" bis "+rows[rows.length-1].year;
 const legend=legendItem("kt-sw-bar","Jahr mit mindestens "+Math.round(100*BAR_MIN_COVERAGE)+" % gültigen Tagen")+legendItem("kt-sw-bar-low","lückenhaftes Jahr: Anzahl ist nur ein Mindestwert")+(sm.partial?legendItem("kt-sw-bar-partial","laufendes Jahr bis "+dmy(through)):"")+(sm.none?legendItem("kt-sw-none","keine Messung"):"");
 const note="Seit "+sm.first+" · "+sm.years+" Jahre mit Messung"+(sm.max?" · Maximum "+sm.max.count+" Tage ("+sm.max.year+", nur Jahre mit ausreichend gültigen Tagen)":"")+(sm.low?" · "+sm.low+" lückenhafte Jahre (schraffiert)":"")+(sm.partial?" · "+idx.year+" bis "+dmy(through)+": "+sm.partial.count+" Tage":"")+curNote+(gap>0?" · Achtung: Die Historie reicht nur bis "+h.last_year+", die Jahre danach fehlen noch.":"");
 const table=tableRows(["Jahr","Ereignistage","gültige Tage","Abdeckung","Hinweis"],rows.map(r=>[String(r.year),r.none?"–":String(r.count),String(r.valid),Math.round(100*r.cov)+" %",r.none?"keine Messung":[r.low?"lückenhaft":"",r.partial?"Jahr läuft noch":"",r.provisional?"vorläufiger Abschluss":""].filter(Boolean).join(", ")]));
 const extraLegend=overlays.map(o=>'<span><i class="kt-sw" style="border-top:2px dashed '+o.color+'"></i>'+esc(o.label)+'</span>').join("");
 const omitted=stats.refs.filter(r=>(choice==="all"||choice===String(r.start))&&r.mean===null).map(r=>r.label+" ("+r.years+"/30 Jahre)");
 const rankNote=stats.rank?" · Vorläufig höchstens Rang "+stats.rank.rank+" von "+stats.rank.total+" im Vergleich mit abgeschlossenen Jahreswerten; kein stichtagsgleicher Rang.":"";
 const extraNote=(omitted.length?" · Kein Klimamittel für "+omitted.join(", ")+" (mindestens 24 ausreichend vollständige Jahre nötig).":"")+(provisional.length?" · Vorläufige Jahresabschlüsse zählen nicht für Maximum, Klimamittel und Trend.":"")+rankNote;
 setChart(svgBars(rows,aria,"Tage",{...chartDims(),overlays}),legend+extraLegend,note+extraNote,table);
}
function spec(){
 const kind=$("ktKind").value,d=defs[kind],an=kind==="anomaly",custom=an||kind==="custom";
 const p=custom?$("ktParam").value:d[1],threshold=custom?$("ktThreshold").valueAsNumber:d[3];
 if(custom&&!finite(threshold))throw Error("Bitte gültige Schwelle angeben.");
 const op=custom?$("ktOp").value:d[2],field=an?p+"_anom":p,ref=$("ktRef").value;
 return {kind,field,op,threshold,ref,start:$("ktStart").value,end:$("ktEnd").value,country:$("ktCountry").value,min:+$("ktCoverage").value,label:custom?p.toUpperCase()+" "+(an?"Anomalie ":"")+({ge:"≥",le:"≤",lt:"<",gt:">"}[op])+" "+fmt(threshold)+(an?" K":" °C"):d[0]};
}
function controls(){const c=["custom","anomaly"].includes($("ktKind").value);for(const n of ["Param","Op","Threshold"])$("kt"+n+"Wrap").hidden=!c;$("ktRef").disabled=$("ktKind").value!=="anomaly";}
function period(){
 if(historicalSelected())return;
 const p=$("ktPeriod").value, end=idx.data_through||idx.default_date, min=idx.year+"-01-01";let start=min;
 if(p==="custom")return;
 if(p==="month")start=end.slice(0,7)+"-01";
 if(p==="7"||p==="30")start=datePlus(end,1-Number(p));
 if(p==="season"){const m=+end.slice(5,7);start=m===12?idx.year+"-12-01":m<3?min:idx.year+"-"+String(m<6?3:m<9?6:9).padStart(2,"0")+"-01";}
 $("ktStart").value=start<min?min:start;$("ktEnd").value=end;
}
function historicalSelected(){return $("ktMapYear")?.value&&+$("ktMapYear").value!==idx.year;}
function updateYearControls(){
 const historical=!!historicalSelected();
 for(const n of ["ktPeriod","ktStart","ktEnd"])$(n).disabled=historical;
 for(const o of $("ktKind").options)o.disabled=historical&&!familyOf(o.value,defs);
 if(historical&&!familyOf($("ktKind").value,defs))$("ktKind").value="frost";
 for(const o of $("ktView").options)o.disabled=historical&&!["count","pct"].includes(o.value);
 if(historical&&!["count","pct"].includes($("ktView").value))$("ktView").value="count";
 controls();if(!historical)period();
}
async function calculateHistorical(revision){
 $("ktRun").disabled=true;status("Historische Jahreszahlen werden geladen …");
 try{
  const year=+$("ktMapYear").value,kind=$("ktKind").value,fam=familyOf(kind,defs),country=$("ktCountry").value,min=+$("ktCoverage").value;
  await loadHistory();if(revision!==seq)return;
  if(hist.state!=="ready")throw Error("Historische Jahressummen sind nicht verfügbar.");
  const h=hist.h,ki=h.indicators.indexOf(kind),fams=h.indicators.map(k=>familyOf(k,defs)),n=daysInYear(year);
  if(!fam||ki<0||fams.some(f=>!f)||year>h.last_year)throw Error("Kenntag oder Jahr nicht in der Historie enthalten.");
  const next=[];
  for(const st of stations){
   if(country&&st.country!==country)continue;
   const e=h.stations[String(st.i)],p=e?year-e.y0:-1;
   if(p<0||!validHistoryEntry(e,fams)||p>=e.vx.length||e.y0+e.vx.length-1!==h.last_year)continue;
   const valid=e["v"+fam][p],count=e.c[ki][p],coverage=valid/n;
   if(!valid||coverage<min)continue;
   next.push({station:st,valid,count,coverage,longest:null,first:null,last:null});
  }
  recorded=null;results=next;lastSpec={kind,label:defs[kind][0],country,min,ref:"",start:year+"-01-01",end:year+"-12-31",n,historical:true};
  render();status(results.length+" Stationen · "+year+" · nur Stationen des aktuellen Exportverzeichnisses; historische Lücken bleiben fehlend.");
 }catch(e){if(revision===seq)status(e.message);}finally{if(revision===seq)$("ktRun").disabled=false;}
}
async function calculate(){
 const revision=++seq;if(historicalSelected())return calculateHistorical(revision);let s,started=false;
 try{
 s=spec();if(!s.start||!s.end||s.start>s.end||s.start<idx.year+"-01-01"||s.end>(idx.latest_date_any||idx.data_through))throw Error("Bitte einen gültigen Zeitraum innerhalb des verfügbaren Datenjahres wählen.");
 const dates=datesBetween(s.start,s.end),states=stations.map(fresh),version=encodeURIComponent(idx.generated_at),needRef=s.kind==="anomaly"&&s.ref!==idx.default_reference;
 const nS=stations.length,nD=dates.length,recFields=s.kind==="thaw"?["tn","tx"]:[s.field],rec={dates,n:nD,fields:recFields,vals:recFields.map(()=>new Int16Array(nS*nD).fill(NA)),hit:new Int8Array(nS*nD).fill(-1)};
 recorded=null;started=true;if(selected!==null)drawChart();
 const errors=[];$("ktRun").disabled=true;$("ktCsv").disabled=true;results=[];layer.clearLayers();$("ktStations").textContent="";$("ktCountries").textContent="";$("ktSummary").textContent="";$("ktLegend").textContent="";$("ktDetail").textContent="Auswertung läuft …";
 for(let pos=0;pos<dates.length;pos+=8){
 const batch=dates.slice(pos,pos+8);
 const loaded=await Promise.all(batch.map(async iso=>{
  const md=iso.slice(5);if(!Object.hasOwn(idx.day_station_counts,md))return null;
  try{
   const d=await read(base+"calendar/"+md+".json.gz?v="+version);
   if(d.stations_id!==idx.stations_id||d.date!==iso||!Array.isArray(d.rows))throw Error("Tagesdatei passt nicht zum Index");
   if(!needRef)return d.rows;
   const r=await read(base+"calendar_ref/"+s.ref+"/"+md+".json.gz?v="+version);
   if(r.stations_id!==idx.stations_id||r.date!==iso||r.ref!==s.ref)throw Error("Referenzdatei passt nicht zum Index");
   const by=new Map(r.rows.map(x=>[x[0],x]));
   return d.rows.map(row=>{const out=row.slice(),v=by.get(row[F.idx]);for(const [k,i] of [["tx_anom",1],["tn_anom",2],["tm_anom",3]])out[F[k]]=v?.[i]??null;return out;});
  }catch(e){errors.push(iso+": "+e.message);return null;}
 }));
 if(revision!==seq)return;
 loaded.forEach((rows,i)=>{const by=new Map((rows||[]).map(r=>[r[F.idx],r])),d=pos+i;states.forEach((st,j)=>{const row=by.get(j),h=event(row,F,s),o=j*nD+d;accumulate(st,h,batch[i]);rec.hit[o]=h===null?-1:h?1:0;for(let k=0;k<recFields.length;k++){const v=row?row[F[recFields[k]]]:null;rec.vals[k][o]=finite(v)?Math.max(-32767,Math.min(32767,Math.round(v))):NA;}});});
 status("Verarbeitet: "+Math.min(pos+8,dates.length)+" / "+dates.length+" Tage");
 }
 results=states.map((st,i)=>({...st,station:stations[i],coverage:st.valid/dates.length})).filter(x=>x.valid>0&&x.coverage>=s.min&&(!s.country||x.station.country===s.country));
 lastSpec={...s,n:dates.length,errors};rec.spec=lastSpec;recorded=rec;render();
 status(results.length+" Stationen · "+dates.length+" Kalendertage"+(errors.length?" · "+errors.length+" nicht lesbare Tages-/Referenzdateien (als fehlend behandelt)":""));
 }catch(e){status(e.message);if(revision===seq&&(started||!recorded)){recorded=null;closeStation();}}finally{if(revision===seq)$("ktRun").disabled=false;}
}
function render(){
 if(!lastSpec)return;const s=lastSpec,requested=$("ktView").value,mode=s.historical&&!["count","pct"].includes(requested)?"count":requested,isDate=mode==="first"||mode==="last", max=mode==="pct"?100:s.n;
 const get=x=>value(x,mode),score=x=>isDate?(get(x)?datesBetween(s.start,get(x)).length:0):get(x);
 const color=x=>colors[Math.min(6,Math.ceil(6*score(x)/Math.max(1,max)))];
 layer.clearLayers();markers.clear();$("ktTitle").textContent=s.label+" · "+s.start+" bis "+s.end;
 $("ktLegend").innerHTML=colors.map((c,i)=>'<span><i style="background:'+c+'"></i>'+esc(isDate?(i===0?"Kein Ereignis":datePlus(s.start,Math.max(0,Math.ceil((i-1)*max/6)-1))+"–"+datePlus(s.start,Math.max(0,Math.ceil(i*max/6)-1))):i===0?"0":"> "+fmt((i-1)*max/6)+" – "+fmt(i*max/6))+'</span>').join("");
 const detail=x=>x.station.name+" · "+x.count+" Tage · "+fmt(x.coverage*100)+" % Datenabdeckung · längste Serie "+(x.longest??"–")+" · erstes "+(x.first||"–")+" · letztes "+(x.last||"–");
 results.forEach(x=>{const st=x.station;if(!finite(st.lat)||!finite(st.lon))return;const marker=root.L.circleMarker([st.lat,st.lon],{radius:4.5,weight:.7,color:"#26313a",fillColor:color(x),fillOpacity:.94}).addTo(layer).bindTooltip(esc(detail(x)));marker.on("click",()=>{$("ktDetail").textContent=detail(x);showStation(x,true);});markers.set(st.i,marker);});
 $("ktSummary").textContent=results.length+" Stationen mit ausreichender Abdeckung · "+results.filter(x=>x.count>0).length+" mit mindestens einem Ereignis";
 const sorted=[...results].sort((a,b)=>score(b)-score(a)||b.coverage-a.coverage);
 const shown=x=>isDate?(get(x)||"–"):fmt(get(x));
 $("ktStations").innerHTML='<table><thead><tr><th>Station</th><th>Land</th><th>Auswahlwert</th><th>Tage</th><th>Gültig</th><th>Abdeckung</th><th>Serie</th></tr></thead><tbody>'+sorted.slice(0,100).map(x=>'<tr><td><button data-st="'+x.station.i+'">'+esc(x.station.name)+'</button></td><td>'+esc(x.station.country)+'</td><td>'+shown(x)+'</td><td>'+x.count+'</td><td>'+x.valid+'</td><td>'+fmt(100*x.coverage)+' %</td><td>'+(x.longest??"–")+'</td></tr>').join("")+'</tbody></table>';
 const groups=new Map();for(const x of results){const k=x.station.country,g=groups.get(k)||{n:0,count:0,pct:0,valid:0};g.n++;g.count+=x.count;g.pct+=100*x.count/x.valid;g.valid+=x.valid;groups.set(k,g);}
 $("ktCountries").innerHTML='<table><thead><tr><th>Land (Stationscode)</th><th>Stationen</th><th>Ø Tage</th><th>Ø Anteil (%)</th><th>Ø gültige Tage</th></tr></thead><tbody>'+[...groups].sort((a,b)=>b[1].count/b[1].n-a[1].count/a[1].n).map(([k,g])=>'<tr><td>'+esc(k)+'</td><td>'+g.n+'</td><td>'+fmt(g.count/g.n)+'</td><td>'+fmt(g.pct/g.n)+'</td><td>'+fmt(g.valid/g.n)+'</td></tr>').join("")+'</tbody></table>';
 $("ktCsv").disabled=!results.length;
 const cur=selected===null?null:results.find(r=>r.station.i===selected);cur?showStation(cur,false):closeStation();
}

function downloadBlob(blob,name){
 const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
const T_STATION={box:"ktChartBox",legend:"ktChartLegend",note:"ktChartNote",table:"ktChartTable",status:"ktChartExportStatus",ready:()=>selected!==null,title:()=>$("ktStationTitle").textContent+" · "+lastSpec.label,name:()=>chartName()};
const T_COUNTRY={box:"ktcChartBox",legend:"ktcChartLegend",note:"ktcChartNote",table:"ktcChartTable",status:"ktcChartExportStatus",ready:()=>!!cLast,title:()=>cLast.title,name:()=>cLast.name};
function chartName(){const name=(stations[selected]?.name||"station").normalize("NFKD").replace(/[^a-zA-Z0-9_-]+/g,"_").slice(0,65);return "kenntage_"+name+"_"+lastSpec.kind+"_"+$("ktChart").value+"_"+lastSpec.start+"_"+lastSpec.end;}
const SVG_NS="http://www.w3.org/2000/svg";
function svgElement(tag,attrs={},text){const el=document.createElementNS(SVG_NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text!==undefined)el.textContent=text;return el;}
function wrapWords(text,n){const lines=[];let line="";for(const word of String(text).split(/\s+/)){if(line&&line.length+word.length+1>n){lines.push(line);line="";}line+=(line?" ":"")+word;}if(line)lines.push(line);return lines;}
function chartLayout(T=T_STATION){
 const svg=$(T.box).querySelector("svg");if(!svg||!T.ready())throw Error("Kein Diagramm verfügbar.");
 const v=svg.viewBox.baseVal,w=v.width,h=v.height,theme=getComputedStyle(document.documentElement),ink=theme.getPropertyValue("--ea-ink").trim()||"#1b3045",bg=theme.getPropertyValue("--ea-card").trim()||"#fff";
 const title=wrapWords(T.title(),Math.max(20,Math.floor(w/8))),notes=wrapWords($(T.legend).innerText.replace(/\s+/g," ").trim()+" · "+$(T.note).textContent,Math.max(25,Math.floor(w/6)));
 const top=12+title.length*17,bottom=12+notes.length*13;
 return {svg,w,h,top,bottom,title,notes,bg,ink,total:h+top+bottom};
}
function standaloneSVG(l){
 const clone=l.svg.cloneNode(true),a=[l.svg,...l.svg.querySelectorAll("*")],b=[clone,...clone.querySelectorAll("*")];
 const styles=["fill","fill-opacity","stroke","stroke-opacity","stroke-width","stroke-dasharray","stroke-linejoin","stroke-linecap","paint-order","opacity","font-family","font-size","font-weight","text-anchor"];
 a.forEach((el,i)=>{const cs=getComputedStyle(el);for(const k of styles){let v=cs.getPropertyValue(k);const hm=k==="fill"?/#(ktc?Hatch)/.exec(v):null;if(hm)v="url(#"+hm[1]+")";if(v)b[i].style.setProperty(k,v);}});
 const outer=svgElement("svg",{width:l.w,height:l.total,viewBox:"0 0 "+l.w+" "+l.total});
 outer.append(svgElement("rect",{width:l.w,height:l.total,fill:l.bg}));
 l.title.forEach((t,i)=>outer.append(svgElement("text",{x:8,y:16+i*17,fill:l.ink,"font-family":"Arial,sans-serif","font-size":13,"font-weight":700},t)));
 clone.setAttribute("x","0");clone.setAttribute("y",l.top);clone.setAttribute("width",l.w);clone.setAttribute("height",l.h);outer.append(clone);
 l.notes.forEach((t,i)=>outer.append(svgElement("text",{x:8,y:l.top+l.h+12+i*13,fill:l.ink,"font-family":"Arial,sans-serif","font-size":10},t)));
 return new XMLSerializer().serializeToString(outer);
}
let pdfLoad=null;
function chartPDFLibrary(){
 if(root.jspdf?.jsPDF)return Promise.resolve(root.jspdf.jsPDF);
 if(!pdfLoad)pdfLoad=new Promise((resolve,reject)=>{const el=document.createElement("script");el.src="vendor/jspdf/4.2.1/dist/jspdf.umd.min.js";el.onload=()=>root.jspdf?.jsPDF?resolve(root.jspdf.jsPDF):reject(Error("PDF-Bibliothek nicht verfügbar."));el.onerror=()=>reject(Error("PDF-Bibliothek konnte nicht geladen werden."));document.head.appendChild(el);}).catch(e=>{pdfLoad=null;throw e;});
 return pdfLoad;
}
function pdfColor(value,bg=[255,255,255],opacity=1){
 const s=String(value).trim();if(!s||s==="none"||s.startsWith("url"))return null;
 let a;
 if(/^#[\da-f]{3}$/i.test(s))a=s.slice(1).split("").map(x=>parseInt(x+x,16));
 else if(/^#[\da-f]{6}$/i.test(s))a=[1,3,5].map(i=>parseInt(s.slice(i,i+2),16));
 else if(/^rgba?\(/i.test(s)){a=s.match(/[\d.]+/g).map(Number);if(a.length>3)opacity*=a[3];}
 else if(s==="black")a=[0,0,0];else if(s==="white")a=[255,255,255];else return null;
 return a.slice(0,3).map((v,i)=>Math.round(v*Math.max(0,Math.min(1,opacity))+bg[i]*(1-Math.max(0,Math.min(1,opacity)))));
}
function pdfText(s){return String(s).replace(/[≥≤−→]/g,c=>({"≥":">=","≤":"<=","−":"-","→":"->"})[c]).replace(/[^\x00-\xff\u2013\u2014\u2022]/g,c=>c.normalize("NFKD").replace(/[\u0300-\u036f]/g,"").replace(/[^\x00-\xff]/g,"?"));}
async function saveVectorPDF(l,name){
 const PDF=await chartPDFLibrary(),doc=new PDF({orientation:l.w>=l.total?"landscape":"portrait",unit:"pt",format:[l.w,l.total],compress:true}),bg=pdfColor(l.bg)||[255,255,255],ink=pdfColor(l.ink,bg)||[0,0,0];
 doc.setFillColor(...bg);doc.rect(0,0,l.w,l.total,"F");doc.setTextColor(...ink);doc.setFont("helvetica","bold");doc.setFontSize(13);l.title.forEach((t,i)=>doc.text(pdfText(t),8,16+i*17));
 const at=(el,k)=>Number(el.getAttribute(k)||0),yy=(el,k)=>at(el,k)+l.top;
 for(const el of l.svg.querySelectorAll("line,rect,circle,path,text")){
  if(el.closest("defs"))continue;
  const cs=getComputedStyle(el),alpha=Number.isFinite(Number(cs.opacity))?Number(cs.opacity):1,stroke=pdfColor(cs.stroke,bg,alpha*Number(cs.strokeOpacity||1)),fill=pdfColor(cs.fill,bg,alpha*Number(cs.fillOpacity||1));
  if(stroke)doc.setDrawColor(...stroke);if(fill)doc.setFillColor(...fill);
  doc.setLineWidth(Math.max(.2,parseFloat(cs.strokeWidth)||1));doc.setLineDashPattern(cs.strokeDasharray==="none"?[]:(cs.strokeDasharray.match(/[\d.]+/g)||[]).map(Number),0);
  const style=stroke&&fill?"FD":stroke?"S":fill?"F":null,tag=el.localName;
  if(tag==="line"&&stroke)doc.line(at(el,"x1"),yy(el,"y1"),at(el,"x2"),yy(el,"y2"));
  if(tag==="rect"){
   const x=at(el,"x"),y=yy(el,"y"),w=at(el,"width"),h=at(el,"height");
   if(/ktc?Hatch/.test(cs.fill)){
    const theme=getComputedStyle(document.documentElement),c1=pdfColor(theme.getPropertyValue("--kt-bar-low"),bg)||[160,180,200],c2=pdfColor(theme.getPropertyValue("--kt-bar"),bg)||[50,100,150];
    doc.setFillColor(...c1);doc.rect(x,y,w,h,"F");doc.setDrawColor(...c2);doc.setLineWidth(.9);doc.setLineDashPattern([],0);
    for(let d=-h;d<=w;d+=5){const x0=Math.max(0,d),x1=Math.min(w,d+h);if(x1>=x0)doc.line(x+x0,y+h-(x0-d),x+x1,y+h-(x1-d));}
    if(stroke){doc.setDrawColor(...stroke);doc.rect(x,y,w,h,"S");}
   }else if(style)doc.rect(x,y,w,h,style);
  }
  if(tag==="circle"&&style)doc.circle(at(el,"cx"),yy(el,"cy"),at(el,"r"),style);
  if(tag==="path"&&stroke){let prev=null;for(const m of (el.getAttribute("d")||"").matchAll(/([ML])(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)/g)){const point=[+m[2],+m[3]+l.top];if(m[1]==="L"&&prev)doc.line(...prev,...point);prev=point;}}
  if(tag==="text"){doc.setTextColor(...(fill||ink));doc.setFont("helvetica",Number(cs.fontWeight)>=600?"bold":"normal");doc.setFontSize(parseFloat(cs.fontSize)||11);const anchor=el.getAttribute("text-anchor")||cs.textAnchor;doc.text(pdfText(el.textContent),at(el,"x"),yy(el,"y"),{align:anchor==="end"?"right":anchor==="middle"?"center":"left"});}
 }
 doc.setLineDashPattern([],0);doc.setFont("helvetica","normal");doc.setTextColor(...ink);doc.setFontSize(10);l.notes.forEach((t,i)=>doc.text(pdfText(t),8,l.top+l.h+12+i*13));
 doc.save(name+".pdf");
}
async function exportChart(kind,T=T_STATION){
 const msg=$(T.status);
 try{
  const l=chartLayout(T),name=T.name();msg.textContent="Export wird erstellt …";
  if(kind==="csv"){
   const q=v=>'"'+v.replace(/"/g,'""')+'"',rows=[...$(T.table).querySelectorAll("tr")].map(r=>[...r.querySelectorAll("th,td")].map(c=>q(c.textContent)).join(";"));
   downloadBlob(new Blob(["\ufeff"+rows.join("\n")],{type:"text/csv;charset=utf-8"}),name+".csv");
  }else if(kind==="pdf")await saveVectorPDF(l,name);
  else{
   const blob=new Blob([standaloneSVG(l)],{type:"image/svg+xml;charset=utf-8"});
   if(kind==="svg")downloadBlob(blob,name+".svg");
   else{
    const url=URL.createObjectURL(blob);
    try{const img=new Image();await new Promise((ok,fail)=>{img.onload=ok;img.onerror=()=>fail(Error("SVG konnte nicht in PNG umgewandelt werden."));img.src=url;});
     const scale=Math.min(3,2400/l.w),canvas=document.createElement("canvas");canvas.width=Math.ceil(l.w*scale);canvas.height=Math.ceil(l.total*scale);const ctx=canvas.getContext("2d");ctx.scale(scale,scale);ctx.drawImage(img,0,0,l.w,l.total);
     const out=await new Promise(ok=>canvas.toBlob(ok,"image/png"));if(!out)throw Error("PNG konnte nicht erstellt werden.");downloadBlob(out,name+".png");
    }finally{URL.revokeObjectURL(url);}
   }
  }
  msg.textContent="Export erstellt.";
 }catch(e){msg.textContent="Exportfehler: "+e.message;}
}

function csv(){const quote=v=>'"'+String(v??"").replace(/"/g,'""')+'"';const s=lastSpec;const rows=[["station","land","lat","lon","kriterium","referenz","von","bis","kalendertage","gueltig","anzahl","anteil_prozent","laengste_serie","erstes","letztes"],...results.map(x=>[x.station.name,x.station.country,x.station.lat,x.station.lon,s.label,s.kind==="anomaly"?s.ref:"",s.start,s.end,s.n,x.valid,x.count,(100*x.count/x.valid).toFixed(2),x.longest,x.first,x.last])];const url=URL.createObjectURL(new Blob(["\ufeff"+rows.map(r=>r.map(quote).join(";")).join("\n")],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="europa_kenntage_"+s.start+"_"+s.end+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
// ---- Länderansicht (DOM): Tage, an denen mindestens eine Station des Landes die Schwelle erreicht
const cs={state:"idle",promise:null,meta:null,countries:{},invalid:{},cur:null,curError:null,curInvalid:{},error:null},cfiles=new Map(),cdata=new Map();
let cseq=0,cLast=null,cLastW=0,cLastView="";
const cPath=p=>{if(typeof p!=="string"||!/^kenntage\/[\w./-]+$/.test(p)||p.includes(".."))throw Error("Ungültiger Pfad im Index.");return p;};
const cVersion=()=>encodeURIComponent(idx.generated_at);
const sourceLabelByKey=key=>{const s=(idx.sources||[]).find(x=>x.key===key);return s&&s.label?s.label:key;};
function loadCountryMeta(){
 if(cs.promise)return cs.promise;
 cs.promise=(async()=>{
  const k=idx.kenntage,c=k&&typeof k==="object"?k.countries:null;
  if(!c||typeof c!=="object"){cs.state="absent";cs.error=k&&typeof k.countries_error==="string"?k.countries_error:null;return;}
  cs.state="loading";
  try{
   const v=cVersion(),m=await read(base+cPath(c.meta)+"?v="+v);
   if(m.synthetic)throw Error("Die Länderauswertung enthält Beispieldaten und wird nicht angezeigt.");
   if(m.format!==1||m.stations_id!==idx.stations_id||m.last_year!==idx.year-1||JSON.stringify(m.series)!==JSON.stringify(COUNTRY_SERIES)||!m.countries||typeof m.countries!=="object")throw Error("Die Länderauswertung passt nicht zum Stationsindex.");
   const countries={},invalid={};
   for(const [cc,e] of Object.entries(m.countries)){if(validCountryMeta(e,m.last_year))countries[cc]=e;else invalid[cc]="inkonsistente Länderübersicht im Export";}
   for(const [cc,reason] of Object.entries(m.skipped&&typeof m.skipped==="object"?m.skipped:{}))if(!countries[cc])invalid[cc]=String(reason);
   let cur=null,curError=null;const curInvalid={};
   try{
    const cu=await read(base+cPath(c.current)+"?v="+v);
    if(cu.synthetic)throw Error("Beispieldaten");
    if(cu.format!==1||cu.stations_id!==idx.stations_id||cu.year!==idx.year||cu.through!==idx.data_through||!cu.countries||typeof cu.countries!=="object")throw Error("passt nicht zum Stationsindex");
    cur={};const elapsed=dayOfYear(idx.data_through);
    for(const [cc,e] of Object.entries(cu.countries)){if(validCountryCurrent(e,elapsed))cur[cc]=e;else curInvalid[cc]="inkonsistente Werte im Export";}
   }catch(e){cur=null;curError=e.message;}
   Object.assign(cs,{meta:m,countries,invalid,cur,curError,curInvalid,state:"ready"});
  }catch(e){cs.state="error";cs.error=e.message;}
 })();
 return cs.promise;
}
function loadCountrySeries(cc,name){
 const key=cc+"."+name;
 if(!cfiles.has(key))cfiles.set(key,(async()=>{
  try{
   const f=await read(base+cPath(idx.kenntage.countries.dir)+cc+"."+name+".json.gz?v="+cVersion());
   if(f.synthetic)throw Error("Beispieldaten werden nicht angezeigt");
   if(!validCountrySeries(f,cs.countries[cc],cc,name,{stationsId:idx.stations_id,lastYear:cs.meta.last_year}))throw Error("Datei passt nicht zur Länderübersicht");
   const r={ok:true,years:f.years};cdata.set(key,r);return r;
  }catch(e){cfiles.delete(key);return {ok:false,error:e.message};}
 })());
 return cfiles.get(key);
}
const cDims=()=>{const w=Math.max(300,Math.min(980,Math.round(($("ktcChartBox").clientWidth||720))));return {W:w,H1:Math.round(Math.max(200,Math.min(320,w*.36))),H2:150};};
function setC(svg,legend,note,table,exportInfo){
 $("ktcChartBox").innerHTML=svg;$("ktcChartLegend").innerHTML=legend;$("ktcChartNote").textContent=note;
 $("ktcChartTable").innerHTML=table||"";$("ktcChartTableBox").hidden=!table;
 $("ktcChartDownloads").hidden=!svg;$("ktcChartExportStatus").textContent="";cLast=svg?exportInfo:null;
}
function cControls(){
 const kind=$("ktcKind").value;
 return {view:$("ktcView").value,kind,custom:kind==="custom"?{param:$("ktcParam").value,op:$("ktcOp").value,threshold:$("ktcThreshold").valueAsNumber}:null,cc:$("ktcCountry").value,mode:$("ktcMode").value,
  n:Math.max(1,Math.floor($("ktcMin").valueAsNumber)||1),basis:$("ktcBasis").value,year:+$("ktcYear").value,ref:$("ktcClimateRef").value,trend:$("ktcTrend").checked};
}
function cVisibility(){
 const view=$("ktcView").value,kind=$("ktcKind").value;
 $("ktcCustomWrap").hidden=kind!=="custom";$("ktcCountryWrap").hidden=view!=="bars";$("ktcYearWrap").hidden=view!=="rank";
 $("ktcMinWrap").hidden=$("ktcMode").value!=="B";$("ktcClimateWrap").hidden=view!=="bars";$("ktcTrendWrap").hidden=view!=="bars";
}
const basisText=b=>b==="good"?"Stationen mit mindestens "+Math.round(100*BAR_MIN_COVERAGE)+" % der Tage":"Stationen mit mindestens einem Messwert";
function cStationHint(entry,extra){
 const parts=[];
 if(entry&&entry.stations_total<5)parts.push("Im Stationsverzeichnis stehen nur "+entry.stations_total+" Stationen; die Zahl der Ereignistage ist dann nur ein Mindestwert für das ganze Land.");
 return parts.join(" ")+(extra||"");
}
async function cBars(token,o,spec,sel){
 const cc=o.cc;
 if(!cc){setC("","","Bitte ein Land wählen.","");return;}
 const entry=cs.countries[cc]||null,curC=cs.cur?cs.cur[cc]||null:null,msgs=[],key=cc+"."+sel.series;
 let years=null;
 if(entry){
  let r=cdata.get(key);
  if(!r){setC("","","Länderdaten werden geladen …","");r=await loadCountrySeries(cc,sel.series);if(token!==cseq)return;}
  if(r.ok)years=r.years;else msgs.push("Die Länderdatei ist nicht lesbar ("+r.error+"); es wird nichts aus anderen Quellen ergänzt.");
 }else msgs.push("Für "+countryName(cc)+" liegt keine Länderhistorie vor"+(cs.invalid[cc]?" ("+cs.invalid[cc]+")":"")+"; es wird nichts aus anderen Quellen ergänzt.");
 if(!cs.cur)msgs.push(cs.curError?"Die Werte für "+idx.year+" sind nicht lesbar ("+cs.curError+").":"Die Werte für "+idx.year+" fehlen im Export.");
 else if(!curC)msgs.push("Für "+idx.year+" liegen für "+countryName(cc)+" keine"+(cs.curInvalid[cc]?" gültigen ("+cs.curInvalid[cc]+")":"")+" Werte vor.");
 const minN=o.mode==="B"?o.n:0;
 const {rows,hidden}=countryRows({entry,years,sel,lastYear:cs.meta.last_year,current:curC,currentYear:idx.year,through:idx.data_through,useGood:o.basis==="good",minStations:minN});
 if(!rows.length){setC("","",msgs.join(" ")+(hidden.length?" Alle "+hidden.length+" Jahre haben weniger als "+minN+" Stationen ("+basisText(o.basis)+"); Modus A zeigt sie trotzdem.":" Es liegen keine Werte vor."),"");return;}
 const sm=barsSummary(rows),stats=climateStats(rows),overlays=[];
 for(const r of stats.refs)if((o.ref==="all"||o.ref===String(r.start))&&r.mean!==null)overlays.push({v0:r.mean,v1:r.mean,color:r.color,label:r.label+": "+num1(r.mean)+" Tage ("+r.years+" Jahre)"});
 if(o.trend&&stats.trend)overlays.push({...stats.trend,color:"#8054a3",trend:true,label:"Trend: "+num1(stats.trend.perDecade)+" Tage/Dekade ("+stats.trend.n+" Jahre)"});
 const title=countryName(cc)+" ("+cc+") · "+spec.label,first=rows[0].year,lastRow=rows[rows.length-1];
 const aria=title+": Tage mit Ereignis an mindestens einer Station je Jahr "+first+" bis "+lastRow.year+" und Stationszahl";
 const legend=legendItem("kt-sw-bar","Jahr mit Messung an mindestens "+Math.round(100*BAR_MIN_COVERAGE)+" % der Tage")+legendItem("kt-sw-bar-low","lückenhaftes Jahr: nur ein Mindestwert")+(sm.partial?legendItem("kt-sw-bar-partial","laufendes Jahr bis "+dmy(idx.data_through)):"")+(sm.none?legendItem("kt-sw-none","keine Messung im Land"):"")
  +legendItem("kt-sw-sbar",basisText("any"))+legendItem("kt-sw-sgood","davon "+basisText("good").replace("Stationen mit ",""))+(minN?legendItem("kt-sw-threshold","Mindestzahl "+minN+" Stationen"):"")
  +overlays.map(x=>'<span><i class="kt-sw" style="border-top:2px dashed '+x.color+'"></i>'+esc(x.label)+'</span>').join("");
 const hiddenText=hidden.length?" · "+hidden.length+" Jahre mit weniger als "+minN+" Stationen ("+basisText(o.basis)+") ausgeblendet: "+(hidden.length>6?hidden[0].year+"–"+hidden[hidden.length-1].year:hidden.map(h=>h.year).join(", "))+".":"";
 const omitted=stats.refs.filter(r=>(o.ref==="all"||o.ref===String(r.start))&&r.mean===null).map(r=>r.label+" ("+r.years+"/30 Jahre)");
 const provisional=rows.some(r=>r.provisional&&!r.partial);
 const note=(entry?"Quelle: "+sourceLabelByKey(entry.source)+" · ":"")+"Seit "+sm.first+" · "+sm.years+" Jahre mit Messung im Land"+(sm.max?" · Maximum "+sm.max.count+" Tage ("+sm.max.year+", nur Jahre mit ausreichend vielen Tagen mit Messung)":"")+(sm.low?" · "+sm.low+" lückenhafte Jahre (schraffiert)":"")+(sm.partial?" · "+idx.year+" bis "+dmy(idx.data_through)+": "+sm.partial.count+" Tage":"")
  +" · Stationen "+lastRow.year+": "+lastRow.any+" mit Messwert, davon "+lastRow.good+" mit mindestens "+Math.round(100*BAR_MIN_COVERAGE)+" % der Tage"+(entry?" (Stationsverzeichnis: "+entry.stations_total+", davon mit Historie: "+entry.stations_history+")":"")+"."
  +hiddenText+" "+cStationHint(entry,"")+(msgs.length?" "+msgs.join(" "):"")+(omitted.length?" Kein Klimamittel für "+omitted.join(", ")+" (mindestens 24 ausreichend vollständige Jahre nötig).":"")+(provisional?" Vorläufige Jahresabschlüsse zählen nicht für Maximum, Klimamittel und Trend.":"")
  +" Die Ereignistage hängen von der Stationszahl ab: je mehr Stationen, desto eher erreicht irgendeine die Schwelle. Es zählen nur Stationen des aktuellen Stationsverzeichnisses.";
 const table=tableRows(["Jahr","Ereignistage","Tage mit Messung","Abdeckung","Stationen mit Messwert","davon ≥ "+Math.round(100*BAR_MIN_COVERAGE)+" % der Tage","Hinweis"],rows.map(r=>[String(r.year),r.none?"–":String(r.count),String(r.valid),Math.round(100*r.cov)+" %",String(r.any),String(r.good),r.none?"keine Messung im Land":[r.low?"lückenhaft":"",r.partial?"Jahr läuft noch":"",r.provisional?"vorläufiger Abschluss":""].filter(Boolean).join(", ")]));
 const name="kenntage_land_"+cc+"_"+spec.kind+"_"+(spec.kind==="custom"?[spec.field,spec.op,spec.threshold].join("").replace(/[^\w-]+/g,"_"):"")+"_jahre";
 setC(svgCountryChart(rows,aria,{...cDims(),overlays,minStations:minN}),legend,note,table,{title,name});
}
async function cRank(token,o,spec,sel){
 const year=o.year,list=[...new Set([...Object.keys(cs.countries),...Object.keys(cs.invalid),...Object.keys(cs.cur||{})])].sort((a,b)=>countryName(a).localeCompare(countryName(b),"de"));
 const need=year!==idx.year,loaded=new Map(),queue=need?list.filter(cc=>cs.countries[cc]):[];let done=0;
 const total=queue.length;
 if(total&&!queue.every(cc=>cdata.has(cc+"."+sel.series)))setC("","","Länderdaten werden geladen … 0 / "+total,"");
 const work=async()=>{while(queue.length){const cc=queue.shift(),r=cdata.get(cc+"."+sel.series)||await loadCountrySeries(cc,sel.series);loaded.set(cc,r);done++;if(token===cseq&&done<total)$("ktcChartNote").textContent="Länderdaten werden geladen … "+done+" / "+total;if(token!==cseq)return;}};
 await Promise.all(Array.from({length:Math.min(6,total)},work));
 if(token!==cseq)return;
 const items=list.map(cc=>{
  if(!need){const reason=cs.cur?null:(cs.curError?"Werte für "+idx.year+" nicht lesbar ("+cs.curError+")":"Werte für "+idx.year+" fehlen im Export");return {cc,current:cs.cur?cs.cur[cc]||null:null,error:reason};}
  const entry=cs.countries[cc];
  if(!entry)return {cc,error:"keine Länderhistorie"+(cs.invalid[cc]?" ("+cs.invalid[cc]+")":"")};
  const r=loaded.get(cc);
  return r&&r.ok?{cc,entry,years:r.years}:{cc,error:"Länderdatei nicht lesbar ("+(r?r.error:"nicht geladen")+")"};
 });
 const minN=o.mode==="B"?o.n:0,res=rankYear({year,items,sel,lastYear:cs.meta.last_year,currentYear:idx.year,through:idx.data_through,useGood:o.basis==="good",minStations:minN});
 for(const m of res.missing)if(cs.invalid[m.cc]&&!m.reason.includes(cs.invalid[m.cc])&&need===false)m.reason+=" · "+countryName(m.cc)+": "+cs.invalid[m.cc];
 const title="Länder im Jahr "+year+" · "+spec.label;
 if(!res.ranked.length&&!res.below.length){setC("","","Für "+year+" liegt in keinem Land ein Wert vor. "+res.missing.map(m=>countryName(m.cc)+": "+m.reason).join("; "),"");return;}
 const aria=title+": Tage mit Ereignis an mindestens einer Station je Land";
 const legend=legendItem("kt-sw-bar","Land mit Messung an mindestens "+Math.round(100*BAR_MIN_COVERAGE)+" % der Tage")+legendItem("kt-sw-bar-low","lückenhaft: nur ein Mindestwert")+(year===idx.year?legendItem("kt-sw-bar-partial","laufendes Jahr bis "+dmy(idx.data_through)):"");
 const src=r=>{const e=cs.countries[r.cc];return e?sourceLabelByKey(e.source):"";};
 const hint=r=>[r.low?"lückenhaft":"",r.partial?"Jahr läuft noch":"",r.provisional?"vorläufiger Abschluss":"",r.any<5?"nur "+r.any+" Station"+(r.any===1?"":"en"):""].filter(Boolean).join(", ");
 const rows=[...res.ranked.map((r,i)=>[String(i+1),r.cc,src(r),String(r.count),String(r.valid),Math.round(100*r.cov)+" %",String(r.any),String(r.good),hint(r)]),
  ...res.below.map(r=>["–",r.cc,src(r),String(r.count),String(r.valid),Math.round(100*r.cov)+" %",String(r.any),String(r.good),"nicht gewertet: weniger als "+minN+" Stationen ("+basisText(o.basis)+")"]),
  ...res.missing.map(m=>["–",m.cc,cs.countries[m.cc]?sourceLabelByKey(cs.countries[m.cc].source):"","–","–","–","–","–",m.reason])];
 const table='<table><thead><tr>'+["Rang","Land","Quelle","Ereignistage","Tage mit Messung","Abdeckung","Stationen mit Messwert","davon ≥ "+Math.round(100*BAR_MIN_COVERAGE)+" %","Hinweis"].map(h=>'<th scope="col">'+esc(h)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr><td>'+esc(r[0])+'</td><td><button type="button" data-cc="'+esc(r[1])+'">'+esc(countryName(r[1]))+'</button></td>'+r.slice(2).map((c,i)=>'<td'+(i===0||i===6?' style="text-align:left"':'')+'>'+esc(c)+'</td>').join("")+'</tr>').join("")+'</tbody></table>';
 const note="Jahr "+year+(year===idx.year?" bis "+dmy(idx.data_through):"")+" · "+res.ranked.length+" Länder gewertet"+(minN?" (mindestens "+minN+" Stationen, "+basisText(o.basis)+")":"")+(res.below.length?" · "+res.below.length+" Länder wegen zu weniger Stationen nicht gewertet: "+res.below.map(r=>countryName(r.cc)).join(", "):"")
  +(res.missing.length?" · "+res.missing.length+" Länder ohne Wert: "+res.missing.map(m=>countryName(m.cc)+" ("+m.reason+")").join("; "):"")+". Jedes Land wird nur aus seiner eigenen Quelle gezählt. Die Zahl der Ereignistage hängt von der Stationszahl ab (siehe Tabelle); Länder mit wenigen Stationen sind nicht direkt vergleichbar.";
 const dims=cDims();
 setC(svgRank(res.ranked,aria,{W:dims.W}),legend,note,table,{title,name:"kenntage_laender_"+year+"_"+spec.kind+(spec.kind==="custom"?"_"+[spec.field,spec.op,spec.threshold].join("").replace(/[^\w-]+/g,"_"):"")});
}
async function cRender(){
 const token=++cseq;
 if(!idx)return;
 cVisibility();
 if(cs.state==="idle"||cs.state==="loading"){setC("","","Länderauswertung wird geladen …","");await loadCountryMeta();if(token!==cseq)return;cPopulate();}
 if(cs.state==="absent"){setC("","","Die Länderauswertung ist im veröffentlichten Export noch nicht enthalten."+(cs.error?" Grund laut Export: "+cs.error+".":"")+" Es wird nichts aus anderen Quellen ergänzt.","");return;}
 if(cs.state==="error"){setC("","","Länderauswertung nicht lesbar: "+cs.error,"");return;}
 const o=cControls(),spec=countrySpec(o.kind,o.custom,defs);
 if(o.view!==cLastView){$("ktcChartTableBox").open=o.view==="rank";cLastView=o.view;}   // Rangliste: Tabelle (mit fehlenden Ländern, Klick auf ein Land) standardmäßig offen
 if(!spec){setC("","",o.kind==="custom"?"Bitte eine gültige Schwelle zwischen −100 und 100 °C angeben (Tmax oder Tmin).":"Für diese Auswahl gibt es keine Länderauswertung.","");return;}
 const sel=countrySelector(spec);
 try{if(o.view==="rank")await cRank(token,o,spec,sel);else await cBars(token,o,spec,sel);}
 catch(e){if(token===cseq)setC("","","Länderauswertung nicht möglich: "+e.message,"");}
}
let cPopulated=false;
function cPopulate(){
 if(cPopulated||cs.state!=="ready")return;
 cPopulated=true;
 const codes=[...new Set([...Object.keys(cs.countries),...Object.keys(cs.invalid),...Object.keys(cs.cur||{}),...stations.map(s=>s.country)])].sort((a,b)=>countryName(a).localeCompare(countryName(b),"de"));
 $("ktcCountry").replaceChildren(...codes.map(cc=>new Option(countryName(cc)+" ("+cc+")"+(cs.countries[cc]?"":" · keine Länderhistorie"),cc)));
 $("ktcCountry").value=codes.includes("DE")?"DE":codes[0];
 const first=Math.min(...Object.values(cs.countries).map(e=>e.y0),idx.year);
 const ys=[];for(let y=idx.year;y>=first;y--)ys.push(new Option(y===idx.year?y+" · laufendes Datenjahr":String(y),String(y)));
 $("ktcYear").replaceChildren(...ys);
}
function initCountries(){
 const kinds=Object.entries(defs).filter(([k])=>k!=="anomaly").map(([k,v])=>new Option(k==="custom"?"Freie Temperaturschwelle (°C)":v[0],k));
 $("ktcKind").replaceChildren(...kinds);$("ktcKind").value="hot";
 for(const id of ["ktcView","ktcKind","ktcParam","ktcOp","ktcThreshold","ktcCountry","ktcYear","ktcMode","ktcMin","ktcBasis","ktcClimateRef","ktcTrend"])$(id).onchange=cRender;
 $("ktcChartTable").onclick=e=>{const b=e.target.closest("button[data-cc]");if(b&&$("ktcCountry").querySelector('option[value="'+b.dataset.cc+'"]')){$("ktcCountry").value=b.dataset.cc;$("ktcView").value="bars";cRender();$("ktcPanel").scrollIntoView({block:"start",behavior:"auto"});}};
 for(const [id,kind] of [["ktcChartPng","png"],["ktcChartPdf","pdf"],["ktcChartSvg","svg"],["ktcChartCsv","csv"]])$(id).onclick=()=>exportChart(kind,T_COUNTRY);
 addEventListener("resize",()=>{const w=$("ktcChartBox").clientWidth;if(w&&Math.abs(w-cLastW)>8&&$("ktcChartBox").querySelector("svg")){cLastW=w;cRender();}});
 return cRender();
}
async function init(){
 try{
 idx=await read(base+"index.json?v="+Date.now());if(!idx.ready||idx.synthetic)throw Error("Kein echter Stationsdatenexport verfügbar.");
 F=Object.fromEntries(idx.fields.map((k,i)=>[k,i]));
 const p=await read(base+"stations.json.gz?v="+encodeURIComponent(idx.stations_id));if(p.stations_id!==idx.stations_id)throw Error("Stationsindex stimmt nicht überein.");
 const f=Object.fromEntries(p.fields.map((k,i)=>[k,i]));stations=p.stations.map((r,i)=>({i,name:r[f.name],country:r[f.country],lat:r[f.lat],lon:r[f.lon],source:r[f.source]}));
 $("ktKind").replaceChildren(...Object.entries(defs).map(([k,v])=>new Option(v[0],k)));
 $("ktCountry").replaceChildren(new Option("Alle Länder",""),...[...new Set(stations.map(x=>x.country))].sort().map(k=>new Option(k,k)));
 $("ktRef").replaceChildren(...idx.references.map(r=>new Option(r.label,r.key)));$("ktRef").value=idx.default_reference;
 for(const n of ["ktStart","ktEnd"]){$(n).min=idx.year+"-01-01";$(n).max=idx.latest_date_any||idx.data_through;}
 $("ktData").textContent=stations.length+" Stationen im Export · Datenjahr "+idx.year+" · Datenstand "+idx.data_through+(idx.complete?"":" · Quellenabdeckung unvollständig");
 await root.ensureEuropeStationLeaflet();map=root.L.map("ktMap",{preferCanvas:true}).fitBounds([[34,-12],[71,34]]);root.attachEuropeStationBasemap(map);layer=root.L.layerGroup().addTo(map);
 $("ktKind").onchange=controls;$("ktPeriod").onchange=period;for(const n of ["ktStart","ktEnd"])$(n).onchange=()=>{$("ktPeriod").value="custom";};
 $("ktRun").onclick=calculate;$("ktView").onchange=render;$("ktCsv").onclick=csv;for(const [id,kind] of [["ktChartPng","png"],["ktChartPdf","pdf"],["ktChartSvg","svg"],["ktChartCsv","csv"]])$(id).onclick=()=>exportChart(kind);
 let lastW=0;addEventListener("resize",()=>{if(selected===null||$("ktStation").hidden)return;const w=$("ktChartBox").clientWidth;if(Math.abs(w-lastW)>8){lastW=w;drawChart();}});
 $("ktChart").onchange=drawChart;$("ktClimateRef").onchange=drawChart;$("ktTrend").onchange=drawChart;$("ktStationClose").onclick=closeStation;$("ktYear").onclick=()=>{$("ktPeriod").value="year";period();calculate();};
 $("ktStations").onclick=e=>{const btn=e.target.closest("button[data-st]");if(btn){const m=markers.get(+btn.dataset.st);if(m){map.setView(m.getLatLng(),Math.max(map.getZoom(),7));m.fire("click");m.openTooltip();}}};
 const yearSelect=$("ktMapYear"),minYear=idx.kenntage?.first_year;
 yearSelect.replaceChildren(new Option(idx.year+" · laufendes Datenjahr",idx.year));
 if(Number.isInteger(minYear)&&minYear>=1700&&minYear<idx.year){for(let y=idx.year-1;y>=minYear;y--)yearSelect.add(new Option(String(y),String(y)));$("ktMapYearWrap").hidden=false;}
 yearSelect.onchange=()=>{updateYearControls();calculate();};
 controls();period();$("ktRun").disabled=false;initCountries().catch(e=>{$("ktcChartNote").textContent="Länderauswertung nicht möglich: "+e.message;});await calculate();
 }catch(e){status("Kenntagemonitor: "+e.message);}
}
init();
})(typeof window==="undefined"?globalThis:window);
