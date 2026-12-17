/* Rekordübersicht · Oberfläche. Logik in rekorduebersicht_core.js. */
(function(){
"use strict";
async function readRecordData(file){
 const path="data/rekorduebersicht/"+file;
 const urls=[path,path+"?retry="+Date.now(),
  "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/main/"+path];
 let failure;
 for(const url of urls){
  try{
   const res=await fetch(url,{cache:"no-store",referrerPolicy:"no-referrer"});
   if(!res.ok)throw new Error("HTTP "+res.status);
   const data=await res.json();
   if(file==="index.json" ? data?.years?.some(e=>Number.isInteger(e.year)&&e.year===data.latest)
     : data?.year+".json"===file&&Array.isArray(data.rows))return data;
   throw new Error("ungültige Daten");
  }catch(err){failure=err;}
 }
 throw new Error(file+": "+failure.message);
}
if(typeof window==="undefined"){module.exports=readRecordData;return;}
const core=window.RecordOverview;
const $=id=>document.getElementById(id);

const NARROW=window.matchMedia?.("(max-width:650px)").matches;
const PAGE=NARROW?{station:20,land:40}:{station:50,land:150};
const THEME_CLASS={warm:"ro-warm",kalt:"ro-cold",nass:"ro-wet",trocken:"ro-dry",sonne:"ro-sun",truebe:"ro-dull",schnee:"ro-snow",wind:"ro-wind",druck:"ro-press"};
let index=null,doc=null,rows=[],shown={};

function el(tag,attrs,children){
 const n=document.createElement(tag);
 for(const [k,v] of Object.entries(attrs||{})){if(k==="text")n.textContent=v;else if(k==="class")n.className=v;else if(v!==undefined&&v!==null)n.setAttribute(k,v);}
 for(const c of [].concat(children||[]))if(c!==null&&c!==undefined)n.append(c);
 return n;
}
function option(value,label){const o=document.createElement("option");o.value=value;o.textContent=label;return o;}
function params(){return new URLSearchParams(location.search);}
function filters(){
 return {area:$("area").value,month:+$("month").value||0,level:$("level").value,cat:$("cat").value,theme:$("theme").value,
  minYears:+$("minYears").value||0,ranks:$("ranks").checked,ties:$("ties").checked,running:$("running").checked,prelim:$("prelim").checked};
}
function writeUrl(){
 const f=filters(),q=new URLSearchParams();
 if(doc&&index&&doc.year!==index.latest)q.set("jahr",doc.year);
 if(f.area)q.set("gebiet",f.area);if(f.month)q.set("monat",f.month);if(f.level)q.set("ebene",f.level);
 if(f.cat)q.set("rubrik",f.cat);if(f.theme)q.set("thema",f.theme);if(f.minYears!==30)q.set("min",f.minYears);
 if(f.ranks)q.set("plaetze","1");if(!f.ties)q.set("gleich","0");if(!f.running)q.set("laufend","0");if(!f.prelim)q.set("vorl","0");
 if($("sort").value!=="date")q.set("sort",$("sort").value);
 const s=q.toString();history.replaceState(null,"",location.pathname+(s?"?"+s:""));
}
function setupControls(){
 const p=params();
 const area=$("area");area.replaceChildren(option("","Alle Gebiete"),option("Deutschland","Deutschland (Gesamtgebiet)"));
 (doc.states||[]).forEach(s=>area.append(option(s,s)));
 const month=$("month");month.replaceChildren(option("0","Alle Monate"));core.MONTHS.forEach((m,i)=>month.append(option(String(i+1),m)));
 const cat=$("cat");cat.replaceChildren(option("","Alle Rubriken"));Object.entries(core.CATEGORIES).forEach(([k,v])=>cat.append(option(k,v)));
 const theme=$("theme");theme.replaceChildren(option("","Alle Themen"));Object.entries(core.THEMES).forEach(([k,v])=>theme.append(option(k,v)));
 const set=(id,key,ok)=>{const v=p.get(key);if(v!==null&&(!ok||ok(v)))$(id).value=v;};
 set("area","gebiet",v=>v==="Deutschland"||(doc.states||[]).includes(v));
 set("month","monat",v=>/^(\d|1[0-2])$/.test(v));
 set("level","ebene",v=>v==="land"||v==="station");
 set("cat","rubrik",v=>v in core.CATEGORIES);
 set("theme","thema",v=>v in core.THEMES);
 set("minYears","min",v=>["10","30","50","70"].includes(v));
 set("sort","sort",v=>["date","margin","area"].includes(v));
 $("ranks").checked=p.get("plaetze")==="1";
 $("ties").checked=p.get("gleich")!=="0";
 $("running").checked=p.get("laufend")!=="0";
 $("prelim").checked=p.get("vorl")!=="0";
}
function renderStand(){
 const box=$("stand");box.replaceChildren();
 for(const [key,s] of Object.entries(doc.sources||{})){
  const cls=s.status==="ok"?"ok":s.status==="pending"?"pending":"warn";
  const label=s.status==="ok"?"aktuell":s.status==="pending"?"ausstehend":s.status==="carried"?"letzter gültiger Stand":"fehlt";
  box.append(el("li",{class:"ro-src ro-"+cls,title:s.note||""},[el("a",{href:s.page||"#",text:s.label}),el("span",{text:" · Stand "+(s.data_through?core.germanDate(s.data_through):"–")+" · "+label}),s.note&&s.status!=="ok"?el("small",{text:" – "+s.note}):null]));
 }
}
function kpi(value,label,detail){return el("div",{class:"rl-kpi"},[el("strong",{text:value}),el("small",{text:label+(detail?" · "+detail:"")})]);}
function renderKpis(list){
 const c=core.counts(doc,list),b=c.bySection;
 const fmt=n=>(n||0).toLocaleString("de-DE");
 $("kpis").replaceChildren(
  kpi(fmt(c.land),"Gebietsrekorde","Länder und Deutschland"),
  kpi(fmt(c.station),"Stationsrekorde",fmt(c.stationCount)+" Stationen"),
  kpi(fmt(b.gm),"Gebietsmittel","Monat, Jahreszeit, Jahr"),
  kpi(fmt(b.kenntage),"Kenntage","Gebietsmittel und Stationen"),
  kpi(fmt(b.abs),"Stations-Allzeitrekorde","Tmax/Tmin"),
  kpi(fmt(c.byCat.kalendertag),"Kalendertagsrekorde","Stationen und Flächenmittel"));
}
function renderMatrix(){
 const f=filters();
 const base=core.filterRows(doc,rows,f,{month:true});
 const m=core.monthMatrix(doc,base);
 const max=Math.max(1,...Object.values(m).flatMap(a=>a.slice(1)));
 const head=el("tr",{},[el("th",{text:"Abschnitt"}),...core.MONTHS.map((name,i)=>{
  const b=el("button",{type:"button",class:"ro-mbtn"+(f.month===i+1?" active":""),title:"Nur "+name+" anzeigen",text:name.slice(0,3)});
  b.addEventListener("click",()=>{$("month").value=String(f.month===i+1?0:i+1);update(true);});
  return el("th",{},b);}),el("th",{text:"ohne Monat"})]);
 const body=core.SECTIONS.filter(s=>m[s.id].some(Boolean)).map(s=>el("tr",{},[el("th",{text:s.title}),...m[s.id].slice(1).map((n,i)=>{
  const a=n?0.12+0.6*Math.sqrt(n/max):0;
  return el("td",{class:"ro-cell"+(f.month===i+1?" active":""),style:n?"background:rgba(25,94,151,"+a.toFixed(2)+");color:"+(a>0.45?"#fff":"inherit"):null,text:n?n.toLocaleString("de-DE"):""});
 }),el("td",{class:"ro-cell",text:m[s.id][0]?m[s.id][0].toLocaleString("de-DE"):""})]));
 $("matrix").replaceChildren(el("thead",{},head),el("tbody",{},body));
}
function rowEl(r,station){
 const m=doc.metrics[r.metric]||{};
 const status=core.statusList(r);
 return el("tr",{},[
  el("td",{"data-label":"Zeitraum",text:core.periodText(doc,r)}),
  el("td",{"data-label":station?"Station":"Gebiet",text:core.whereText(doc,r)}),
  el("td",{"data-label":"Rekord",text:core.recordText(doc,r)}),
  el("td",{"data-label":"Wert",class:"ro-num "+(THEME_CLASS[m.theme]||""),text:core.valueText(doc,r)}),
  el("td",{"data-label":"Bisher",class:"ro-prev",text:core.prevText(doc,r)}),
  el("td",{"data-label":"Hinweis",class:status.length?"":"ro-none"},status.map(s=>el("span",{class:"ro-badge ro-b-"+s.split(" ")[0].toLowerCase().replace("ä","ae"),text:s})))
 ]);
}
function renderSections(list){
 const f=filters(),sort=$("sort").value,box=$("sections");box.replaceChildren();
 for(const sec of core.SECTIONS){
  const all=list.filter(r=>core.sectionOf(r)===sec);
  const sorted=core.sortRows(doc,all,sec.station&&sort==="date"?"date":sort);
  const head=el("div",{class:"rl-heading"},[el("h2",{text:sec.title+" · "+all.length.toLocaleString("de-DE")}),el("p",{text:sec.intro})]);
  const panel=el("section",{class:"rl-panel",id:"sec-"+sec.id},head);
  const srcs=sec.srcs.map(s=>doc.sources[s]).filter(Boolean);
  const pending=srcs.filter(s=>s.status==="pending"||s.status==="missing"||s.status==="carried");
  pending.forEach(s=>panel.append(el("p",{class:"rl-meta",text:s.label+": "+(s.note||s.status)})));
  if(sec.station&&f.area==="Deutschland"){panel.append(el("p",{class:"ro-empty",text:"Stationsrekorde gehören zu einem Bundesland: Bitte ein Bundesland oder „Alle Gebiete“ wählen."}));box.append(panel);continue;}
  if(f.level&&(f.level==="station")!==!!sec.station)continue;
  if(!all.length){panel.append(el("p",{class:"ro-empty",text:"Keine Rekorde für die gewählten Filter."}));box.append(panel);continue;}
  if(sec.station){
   const by=new Map();all.forEach(r=>by.set(r.where,(by.get(r.where)||0)+1));
   const top=[...by.entries()].sort((a,b)=>b[1]-a[1]).slice(0,8);
   panel.append(el("p",{class:"ro-summary",text:all.length.toLocaleString("de-DE")+" Rekorde an "+by.size.toLocaleString("de-DE")+" Stationen · am häufigsten: "+top.map(([sid,n])=>core.stationText(doc,sid)+" ("+n+")").join(", ")}));
  }
  const limit=shown[sec.id]||(sec.station?PAGE.station:PAGE.land);
  const table=el("table",{},[el("thead",{},el("tr",{},["Datum / Zeitraum",sec.station?"Station":"Gebiet","Rekord","Wert","Bisheriger Rekord","Hinweis"].map(t=>el("th",{text:t})))),el("tbody",{},sorted.slice(0,limit).map(r=>rowEl(r,sec.station)))]);
  panel.append(el("div",{class:"rl-table-scroll ro-table"},table));
  if(sorted.length>limit){
   const more=el("button",{type:"button",class:"ro-more",text:"Weitere "+Math.min(sorted.length-limit,limit).toLocaleString("de-DE")+" anzeigen ("+limit.toLocaleString("de-DE")+" von "+sorted.length.toLocaleString("de-DE")+" sichtbar)"});
   more.addEventListener("click",()=>{shown[sec.id]=limit*2;update(false);document.getElementById("sec-"+sec.id)?.scrollIntoView({block:"start"});});
   panel.append(more);
  }
  box.append(panel);
 }
}
function update(resetPaging){
 if(!doc)return;
 if(resetPaging)shown={};
 writeUrl();
 const f=filters(),list=core.filterRows(doc,rows,f);
 $("status").textContent=list.length.toLocaleString("de-DE")+" Einträge · "+core.filterText(doc,f);
 renderKpis(list);renderMatrix();renderSections(list);
 $("txt").disabled=$("csv").disabled=!list.length;
}
function slug(){
 const f=filters(),parts=["rekorduebersicht",doc.year,f.area||"alle"];
 if(f.month)parts.push(core.MONTHS[f.month-1]);
 return parts.join("_").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^A-Za-z0-9_-]+/g,"-");
}
function download(text,name,type){
 const url=URL.createObjectURL(new Blob([text],{type}));
 const a=el("a",{href:url,download:name});document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(url),2000);
}
async function loadYear(year){
 $("status").textContent="Rekorde "+year+" werden geladen …";
 doc=await readRecordData(year+".json");rows=core.decode(doc);shown={};
 $("title").textContent="Rekordübersicht "+doc.year;
 document.title="Rekordübersicht "+doc.year+" · Climate Dashboard Deutschland";
 setupControls();renderStand();update(true);
}
async function init(){
 $("year").replaceChildren(option("","Lädt …"));$("year").disabled=true;
 ["area","month","level","cat","theme","minYears","sort","ranks","ties","running","prelim"].forEach(id=>$(id).addEventListener("change",()=>update(true)));
 $("txt").addEventListener("click",()=>{const list=core.sortRows(doc,core.filterRows(doc,rows,filters()),"date");download(core.textSummary(doc,list,filters()),slug()+".txt","text/plain;charset=utf-8");});
 $("csv").addEventListener("click",()=>{const list=core.sortRows(doc,core.filterRows(doc,rows,filters()),"date");download(core.csv(doc,list),slug()+".csv","text/csv;charset=utf-8");});
 $("reset").addEventListener("click",()=>{if(!doc)return;history.replaceState(null,"",location.pathname+(doc&&index&&doc.year!==index.latest?"?jahr="+doc.year:""));setupControls();update(true);});
 try{
  index=await readRecordData("index.json");
  const years=(index.years||[]).map(e=>e.year);
  const year=$("year");year.disabled=false;year.replaceChildren(...years.map(y=>option(String(y),String(y))));
  const wanted=+params().get("jahr");
  year.value=String(years.includes(wanted)?wanted:index.latest);
  year.addEventListener("change",()=>{const q=new URLSearchParams(location.search);q.set("jahr",year.value);history.replaceState(null,"",location.pathname+"?"+q);loadYear(+year.value).catch(fail);});
  await loadYear(+year.value);
 }catch(err){fail(err);}
}
function fail(err){
 if(!index)$("year").replaceChildren(option("","Nicht verfügbar"));
 $("status").textContent="Die Rekordübersicht konnte nicht geladen werden ("+(err&&err.message||err)+"). ";
 const retry=document.createElement("button");
 retry.type="button";retry.textContent="Erneut versuchen";
 retry.addEventListener("click",()=>location.reload());$("status").append(retry);
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
