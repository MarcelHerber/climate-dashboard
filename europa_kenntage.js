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
if(typeof module!=="undefined"&&module.exports){module.exports={defs,event,accumulate,fresh,datesBetween,value};return;}
const $=id=>document.getElementById(id);
const fmt=x=>Number(x).toLocaleString("de-DE",{maximumFractionDigits:1});
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const base="europe_anomaly/";let idx,stations,F,map,layer,results=[],lastSpec=null,markers=new Map(),seq=0;
const colors=["#e5e7eb","#c6dbef","#91b7df","#5b8bc7","#3764a6","#173b79","#522b80"];
async function read(url){const r=await fetch(url);if(!r.ok)throw Error("HTTP "+r.status+" · "+url.split("?")[0]);const a=new Uint8Array(await r.arrayBuffer());if(a[0]===31&&a[1]===139)return JSON.parse(await new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream("gzip"))).text());return JSON.parse(new TextDecoder().decode(a));}
function status(s){$("ktStatus").textContent=s;}
function spec(){
 const kind=$("ktKind").value,d=defs[kind],an=kind==="anomaly",custom=an||kind==="custom";
 const p=custom?$("ktParam").value:d[1],threshold=custom?$("ktThreshold").valueAsNumber:d[3];
 if(custom&&!finite(threshold))throw Error("Bitte gültige Schwelle angeben.");
 const op=custom?$("ktOp").value:d[2],field=an?p+"_anom":p,ref=$("ktRef").value;
 return {kind,field,op,threshold,ref,start:$("ktStart").value,end:$("ktEnd").value,country:$("ktCountry").value,min:+$("ktCoverage").value,label:custom?p.toUpperCase()+" "+(an?"Anomalie ":"")+({ge:"≥",le:"≤",lt:"<",gt:">"}[op])+" "+fmt(threshold)+(an?" K":" °C"):d[0]};
}
function controls(){const c=["custom","anomaly"].includes($("ktKind").value);for(const n of ["Param","Op","Threshold"])$("kt"+n+"Wrap").hidden=!c;$("ktRef").disabled=$("ktKind").value!=="anomaly";}
function period(){
 const p=$("ktPeriod").value, end=idx.data_through||idx.default_date, min=idx.year+"-01-01";let start=min;
 if(p==="custom")return;
 if(p==="month")start=end.slice(0,7)+"-01";
 if(p==="7"||p==="30")start=datePlus(end,1-Number(p));
 if(p==="season"){const m=+end.slice(5,7);start=m===12?idx.year+"-12-01":m<3?min:idx.year+"-"+String(m<6?3:m<9?6:9).padStart(2,"0")+"-01";}
 $("ktStart").value=start<min?min:start;$("ktEnd").value=end;
}
async function calculate(){
 const revision=++seq;let s;
 try{
 s=spec();if(!s.start||!s.end||s.start>s.end||s.start<idx.year+"-01-01"||s.end>(idx.latest_date_any||idx.data_through))throw Error("Bitte einen gültigen Zeitraum innerhalb des verfügbaren Datenjahres wählen.");
 const dates=datesBetween(s.start,s.end),states=stations.map(fresh),version=encodeURIComponent(idx.generated_at),needRef=s.kind==="anomaly"&&s.ref!==idx.default_reference;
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
 loaded.forEach((rows,i)=>{const by=new Map((rows||[]).map(r=>[r[F.idx],r]));states.forEach((st,j)=>accumulate(st,event(by.get(j),F,s),batch[i]));});
 status("Verarbeitet: "+Math.min(pos+8,dates.length)+" / "+dates.length+" Tage");
 }
 results=states.map((st,i)=>({...st,station:stations[i],coverage:st.valid/dates.length})).filter(x=>x.valid>0&&x.coverage>=s.min&&(!s.country||x.station.country===s.country));
 lastSpec={...s,n:dates.length,errors};render();
 status(results.length+" Stationen · "+dates.length+" Kalendertage"+(errors.length?" · "+errors.length+" nicht lesbare Tages-/Referenzdateien (als fehlend behandelt)":""));
 }catch(e){status(e.message);}finally{if(revision===seq)$("ktRun").disabled=false;}
}
function render(){
 if(!lastSpec)return;const s=lastSpec,mode=$("ktView").value,isDate=mode==="first"||mode==="last", max=mode==="pct"?100:s.n;
 const get=x=>value(x,mode),score=x=>isDate?(get(x)?datesBetween(s.start,get(x)).length:0):get(x);
 const color=x=>colors[Math.min(6,Math.ceil(6*score(x)/Math.max(1,max)))];
 layer.clearLayers();markers.clear();$("ktTitle").textContent=s.label+" · "+s.start+" bis "+s.end;
 $("ktLegend").innerHTML=colors.map((c,i)=>'<span><i style="background:'+c+'"></i>'+esc(isDate?(i===0?"Kein Ereignis":datePlus(s.start,Math.max(0,Math.ceil((i-1)*max/6)-1))+"–"+datePlus(s.start,Math.max(0,Math.ceil(i*max/6)-1))):i===0?"0":"> "+fmt((i-1)*max/6)+" – "+fmt(i*max/6))+'</span>').join("");
 const detail=x=>x.station.name+" · "+x.count+" Tage · "+fmt(x.coverage*100)+" % Datenabdeckung · längste Serie "+x.longest+" · erstes "+(x.first||"–")+" · letztes "+(x.last||"–");
 results.forEach(x=>{const st=x.station;if(!finite(st.lat)||!finite(st.lon))return;const marker=root.L.circleMarker([st.lat,st.lon],{radius:4.5,weight:.7,color:"#26313a",fillColor:color(x),fillOpacity:.94}).addTo(layer).bindTooltip(esc(detail(x)));marker.on("click",()=>{$("ktDetail").textContent=detail(x);});markers.set(st.i,marker);});
 $("ktSummary").textContent=results.length+" Stationen mit ausreichender Abdeckung · "+results.filter(x=>x.count>0).length+" mit mindestens einem Ereignis";
 const sorted=[...results].sort((a,b)=>score(b)-score(a)||b.coverage-a.coverage);
 const shown=x=>isDate?(get(x)||"–"):fmt(get(x));
 $("ktStations").innerHTML='<table><thead><tr><th>Station</th><th>Land</th><th>Auswahlwert</th><th>Tage</th><th>Gültig</th><th>Abdeckung</th><th>Serie</th></tr></thead><tbody>'+sorted.slice(0,100).map(x=>'<tr><td><button data-st="'+x.station.i+'">'+esc(x.station.name)+'</button></td><td>'+esc(x.station.country)+'</td><td>'+shown(x)+'</td><td>'+x.count+'</td><td>'+x.valid+'</td><td>'+fmt(100*x.coverage)+' %</td><td>'+x.longest+'</td></tr>').join("")+'</tbody></table>';
 const groups=new Map();for(const x of results){const k=x.station.country,g=groups.get(k)||{n:0,count:0,pct:0,valid:0};g.n++;g.count+=x.count;g.pct+=100*x.count/x.valid;g.valid+=x.valid;groups.set(k,g);}
 $("ktCountries").innerHTML='<table><thead><tr><th>Land (Stationscode)</th><th>Stationen</th><th>Ø Tage</th><th>Ø Anteil (%)</th><th>Ø gültige Tage</th></tr></thead><tbody>'+[...groups].sort((a,b)=>b[1].count/b[1].n-a[1].count/a[1].n).map(([k,g])=>'<tr><td>'+esc(k)+'</td><td>'+g.n+'</td><td>'+fmt(g.count/g.n)+'</td><td>'+fmt(g.pct/g.n)+'</td><td>'+fmt(g.valid/g.n)+'</td></tr>').join("")+'</tbody></table>';
 $("ktCsv").disabled=!results.length;
}
function csv(){const quote=v=>'"'+String(v??"").replace(/"/g,'""')+'"';const s=lastSpec;const rows=[["station","land","lat","lon","kriterium","referenz","von","bis","kalendertage","gueltig","anzahl","anteil_prozent","laengste_serie","erstes","letztes"],...results.map(x=>[x.station.name,x.station.country,x.station.lat,x.station.lon,s.label,s.kind==="anomaly"?s.ref:"",s.start,s.end,s.n,x.valid,x.count,(100*x.count/x.valid).toFixed(2),x.longest,x.first,x.last])];const url=URL.createObjectURL(new Blob(["\ufeff"+rows.map(r=>r.map(quote).join(";")).join("\n")],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="europa_kenntage_"+s.start+"_"+s.end+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
async function init(){
 try{
 idx=await read(base+"index.json?v="+Date.now());if(!idx.ready||idx.synthetic)throw Error("Kein echter Stationsdatenexport verfügbar.");
 F=Object.fromEntries(idx.fields.map((k,i)=>[k,i]));
 const p=await read(base+"stations.json.gz?v="+encodeURIComponent(idx.stations_id));if(p.stations_id!==idx.stations_id)throw Error("Stationsindex stimmt nicht überein.");
 const f=Object.fromEntries(p.fields.map((k,i)=>[k,i]));stations=p.stations.map((r,i)=>({i,name:r[f.name],country:r[f.country],lat:r[f.lat],lon:r[f.lon]}));
 $("ktKind").replaceChildren(...Object.entries(defs).map(([k,v])=>new Option(v[0],k)));
 $("ktCountry").replaceChildren(new Option("Alle Länder",""),...[...new Set(stations.map(x=>x.country))].sort().map(k=>new Option(k,k)));
 $("ktRef").replaceChildren(...idx.references.map(r=>new Option(r.label,r.key)));$("ktRef").value=idx.default_reference;
 for(const n of ["ktStart","ktEnd"]){$(n).min=idx.year+"-01-01";$(n).max=idx.latest_date_any||idx.data_through;}
 $("ktData").textContent=stations.length+" Stationen im Export · Datenjahr "+idx.year+" · Datenstand "+idx.data_through+(idx.complete?"":" · Quellenabdeckung unvollständig");
 await root.ensureEuropeStationLeaflet();map=root.L.map("ktMap",{preferCanvas:true}).fitBounds([[34,-12],[71,34]]);root.attachEuropeStationBasemap(map);layer=root.L.layerGroup().addTo(map);
 $("ktKind").onchange=controls;$("ktPeriod").onchange=period;for(const n of ["ktStart","ktEnd"])$(n).onchange=()=>{$("ktPeriod").value="custom";};
 $("ktRun").onclick=calculate;$("ktView").onchange=render;$("ktCsv").onclick=csv;
 $("ktStations").onclick=e=>{const btn=e.target.closest("button[data-st]");if(btn){const m=markers.get(+btn.dataset.st);if(m){map.setView(m.getLatLng(),Math.max(map.getZoom(),7));m.fire("click");m.openTooltip();}}};
 controls();period();$("ktRun").disabled=false;await calculate();
 }catch(e){status("Kenntagemonitor: "+e.message);}
}
init();
})(typeof window==="undefined"?globalThis:window);
