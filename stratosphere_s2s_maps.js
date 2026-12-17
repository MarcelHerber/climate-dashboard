/* ECMWF-S2S-Polarwirbelkarten · 10 hPa Temperaturanomalie und Geopotenzial, Tag 0–46.
   Bilder und Kennzahlen aus dem Daten-Branch stratosphere-s2s-maps-data. */
(function(root){
"use strict";
const BASE="https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/stratosphere-s2s-maps-data/maps/";
const DAYS=47;
const WD=["So","Mo","Di","Mi","Do","Fr","Sa"];
const num=(v,d)=>Number(v).toLocaleString("de-DE",{minimumFractionDigits:d,maximumFractionDigits:d});
function dateDE(iso){return /^\d{4}-\d\d-\d\d/.test(iso||"")?iso.slice(8,10)+"."+iso.slice(5,7)+"."+iso.slice(0,4):"–";}
function weekday(iso){return WD[new Date(iso.slice(0,10)+"T00:00:00Z").getUTCDay()];}
function validIndex(index){
 if(!index||!Array.isArray(index.runs))return [];
 return index.runs.filter(r=>r&&/^\d{4}-\d\d-\d\dT00:00:00Z$/.test(r.cycle_utc||"")&&/^\d{8}\/$/.test(r.path||"")&&
  r.path.slice(0,8)===r.cycle_utc.slice(0,10).replace(/-/g,"")).sort((a,b)=>b.cycle_utc.localeCompare(a.cycle_utc));
}
function validRun(run,entry){
 if(!run||run.schema!==1||run.cycle_utc!==entry.cycle_utc||!Array.isArray(run.days)||run.days.length!==DAYS)return false;
 const start=Date.parse(run.cycle_utc);
 return run.days.every((d,i)=>d&&d.day===i&&d.step_h===24*i&&/^t10_anom_d\d\d\.png$/.test(d.image||"")&&
  Date.parse(d.valid+"T00:00:00Z")===start+i*86400000&&Number.isFinite(d.polar_cap_anomaly_k));
}
function imageUrl(entry,day){return BASE+entry.path+day.image+"?v="+entry.cycle_utc.slice(0,10);}
function caption(run,i){
 const d=run.days[i];
 const parts=["Tag "+d.day+" · gültig "+weekday(d.valid)+" "+dateDE(d.valid)+" 00 UTC",
  "Polkappe 60–90° N "+(d.polar_cap_anomaly_k>0?"+":"")+num(d.polar_cap_anomaly_k,1)+" K"];
 if(Number.isFinite(d.u60_mean_ms))parts.push("U60N-Mittel "+num(d.u60_mean_ms,1)+" m/s");
 if(d.vortex_low&&Number.isFinite(d.vortex_low.dam)){
  const lon=d.vortex_low.lon;
  parts.push("Wirbelzentrum "+Math.round(d.vortex_low.dam)+" dam bei "+num(d.vortex_low.lat,1)+"° N, "+num(Math.abs(lon),1)+"° "+(lon<0?"W":"O"));
 }
 return parts;
}
function runLabel(entry){return "Lauf "+dateDE(entry.cycle_utc)+" 00 UTC";}
const core={BASE,DAYS,dateDE,weekday,validIndex,validRun,imageUrl,caption,runLabel};
if(typeof module!=="undefined"&&module.exports){module.exports=core;return;}
root.StratoS2SMaps=core;
if(typeof document==="undefined")return;

const $=id=>document.getElementById(id);
const QUICK=[0,5,10,15,20,25,30,35,40,46];
let runs=[],entry=null,run=null,day=0,timer=null,token=0;
const cache=new Map();
function preload(i){
 if(!run||i<0||i>=DAYS)return;
 const url=imageUrl(entry,run.days[i]);
 if(!cache.has(url)){const img=new Image();img.decoding="async";img.src=url;cache.set(url,img);}
}
function show(i){
 if(!run)return;
 day=Math.max(0,Math.min(DAYS-1,i));
 const d=run.days[day],url=imageUrl(entry,d),img=$("s2sImage");
 $("s2sDay").value=String(day);
 $("s2sDayLabel").textContent="Tag "+day+" · "+dateDE(d.valid);
 $("s2sFacts").replaceChildren(...caption(run,day).map(t=>{const s=document.createElement("span");s.textContent=t;return s;}));
 img.alt="ECMWF S2S, 10 hPa: Temperaturanomalie und Geopotenzial, Tag "+day+", gültig "+dateDE(d.valid);
 img.src=url;img.hidden=false;$("s2sPlaceholder").hidden=true;
 $("s2sOpen").href=url;$("s2sOpen").removeAttribute("aria-disabled");
 document.querySelectorAll("#s2sQuick button").forEach(b=>b.classList.toggle("active",+b.dataset.day===day));
 preload(day+1);preload(day+2);preload(day-1);
}
function stop(){if(timer){clearInterval(timer);timer=null;}$("s2sPlay").textContent="▶ Abspielen";$("s2sPlay").setAttribute("aria-pressed","false");}
function play(){
 if(timer){stop();return;}
 if(!run)return;
 for(let i=0;i<DAYS;i++)preload(i);
 if(day>=DAYS-1)show(0);
 $("s2sPlay").textContent="❚❚ Anhalten";$("s2sPlay").setAttribute("aria-pressed","true");
 timer=setInterval(()=>{if(day>=DAYS-1){stop();return;}show(day+1);},650);
}
function fail(message){
 stop();run=null;
 $("s2sStatus").textContent=message;
 $("s2sImage").hidden=true;$("s2sPlaceholder").hidden=false;
 $("s2sFacts").replaceChildren();
 $("s2sOpen").removeAttribute("href");$("s2sOpen").setAttribute("aria-disabled","true");
 ["s2sPrev","s2sNext","s2sPlay","s2sDay"].forEach(id=>$(id).disabled=true);
}
async function loadRun(e){
 const my=++token;stop();
 $("s2sStatus").textContent="Lade "+runLabel(e)+" …";
 try{
  const res=await fetch(BASE+e.path+"run.json?v="+Date.now(),{cache:"no-store"});
  if(!res.ok)throw Error("Laufdaten nicht verfügbar (HTTP "+res.status+")");
  const data=await res.json();
  if(my!==token)return;
  if(!validRun(data,e))throw Error("Laufdaten unvollständig oder ungültig");
  entry=e;run=data;
  ["s2sPrev","s2sNext","s2sPlay","s2sDay"].forEach(id=>$(id).disabled=false);
  const age=Math.floor((Date.now()-Date.parse(e.cycle_utc))/86400000);
  $("s2sStatus").textContent=runLabel(e)+" · 101 Mitglieder · Tag 0 bis 46 · Lauf "+age+" Tage alt (S2S-Freigabe nach etwa 48 Stunden)";
  show(Math.min(day,DAYS-1));
 }catch(err){if(my===token)fail(err.message+". Die übrige Stratosphärenseite bleibt nutzbar.");}
}
async function init(){
 const quick=$("s2sQuick");
 QUICK.forEach(d=>{const b=document.createElement("button");b.type="button";b.className="s2s-chip";b.dataset.day=d;b.textContent="T"+d;b.title="Tag "+d;b.addEventListener("click",()=>{stop();show(d);});quick.append(b);});
 $("s2sDay").addEventListener("input",e=>{stop();show(+e.target.value);});
 $("s2sPrev").addEventListener("click",()=>{stop();show(day-1);});
 $("s2sNext").addEventListener("click",()=>{stop();show(day+1);});
 $("s2sPlay").addEventListener("click",play);
 $("s2sRun").addEventListener("change",e=>{const r=runs.find(x=>x.cycle_utc===e.target.value);if(r)loadRun(r);});
 $("s2sPolarMapsCard").addEventListener("keydown",e=>{
  if(e.target.tagName==="SELECT"||e.target.type==="range")return;
  if(e.key==="ArrowRight"){stop();show(day+1);e.preventDefault();}
  if(e.key==="ArrowLeft"){stop();show(day-1);e.preventDefault();}
 });
 try{
  const res=await fetch(BASE+"index.json?v="+Date.now(),{cache:"no-store"});
  if(!res.ok)throw Error("Noch keine Prognosekarten veröffentlicht (HTTP "+res.status+")");
  runs=validIndex(await res.json());
  if(!runs.length)throw Error("Noch keine gültigen Prognosekarten");
  const select=$("s2sRun");
  select.replaceChildren(...runs.map(r=>{const o=document.createElement("option");o.value=r.cycle_utc;o.textContent=runLabel(r);return o;}));
  select.disabled=runs.length<2;
  day=30;
  await loadRun(runs[0]);
 }catch(err){fail(err.message+". Die ERA5-Referenz wird beim ersten Lauf einmalig aufgebaut.");}
}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})(typeof globalThis!=="undefined"?globalThis:this);
