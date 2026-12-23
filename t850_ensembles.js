(function(){
"use strict";

const ENSEMBLE_API="https://ensemble-api.open-meteo.com/v1/ensemble";
const DWD_ICON_API="https://api.open-meteo.com/v1/dwd-icon";
const SINGLE_RUN_API="https://single-runs-api.open-meteo.com/v1/forecast";
const GEO="https://geocoding-api.open-meteo.com/v1/search";
const CLIMATE_URLS=[
  "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/t850-climatology/t850_climatology_1991_2020.json",
  "https://cdn.jsdelivr.net/gh/MarcelHerber/climate-dashboard@t850-climatology/t850_climatology_1991_2020.json"
];
const MODELS=[
  {
    key:"ecmwf",label:"ECMWF IFS ENS",api:"ecmwf_ifs025_ensemble",ensembleMeta:"ecmwf_ifs025_ensemble",
    forecastDays:15,mainHours:360,
    mainApi:"ecmwf_ifs025",mainMeta:"ecmwf_ifs025",mainLabel:"IFS Hauptlauf 0,25°",
    canvas:"t850ChartEcmwf",meta:"t850MetaEcmwf",run:"t850RunEcmwf",color:"#2563eb"
  },
  {
    key:"aifs",label:"ECMWF AIFS ENS",api:"ecmwf_aifs025_ensemble",ensembleMeta:"ecmwf_aifs025_ensemble",
    forecastDays:15,mainHours:360,
    mainApi:"ecmwf_aifs025_single",mainMeta:"ecmwf_aifs025_single",mainLabel:"AIFS Hauptlauf 0,25°",
    canvas:"t850ChartAifs",meta:"t850MetaAifs",run:"t850RunAifs",color:"#7c3aed"
  },
  {
    key:"icon",label:"DWD ICON-EU EPS",api:"dwd_icon_eu_eps",ensembleMeta:"dwd_icon_eu_eps",
    mode:"iconFallback",forecastDays:5,mainHours:120,
    mainApi:"icon_eu",mainMeta:"dwd_icon_eu",mainLabel:"ICON-EU Hauptlauf",
    canvas:"t850ChartIcon",meta:"t850MetaIcon",run:"t850RunIcon",color:"#15803d"
  },
  {
    key:"gefs",label:"GFS / GEFS Seamless",api:"ncep_gefs_seamless",ensembleMeta:"ncep_gefs025",
    forecastDays:35,mainHours:384,
    mainApi:"ncep_gfs_seamless",mainMeta:"ncep_gfs025",mainLabel:"GFS Seamless Hauptlauf",
    canvas:"t850ChartGefs",meta:"t850MetaGefs",run:"t850RunGefs",color:"#c2410c"
  }
];
const HOURS=[0,6,12,18];
const PARAMS={
  t850:{key:"t850",label:"Temperatur 850 hPa",short:"T850",api:"temperature_850hPa",kind:"instant",unit:"°C",axis:"T850 [°C]",climate:true,zeroLine:true},
  t850Precip:{key:"t850Precip",label:"Temperatur 850 hPa + Niederschlag 6 h",short:"T850 + RR 6 h",api:"temperature_850hPa",kind:"instant",unit:"°C",axis:"T850 [°C]",climate:true,zeroLine:true,combined:true},
  tmax:{key:"tmax",label:"Tmax 2 m (täglich)",short:"Tmax",api:"temperature_2m",kind:"dailyMax",unit:"°C",axis:"Tmax 2 m [°C]",climate:false,zeroLine:true},
  tmin:{key:"tmin",label:"Tmin 2 m (täglich)",short:"Tmin",api:"temperature_2m",kind:"dailyMin",unit:"°C",axis:"Tmin 2 m [°C]",climate:false,zeroLine:true},
  t2m:{key:"t2m",label:"Temperatur 2 m",short:"T2m",api:"temperature_2m",kind:"instant",unit:"°C",axis:"Temperatur 2 m [°C]",climate:false,zeroLine:true},
  t2mPrecip:{key:"t2mPrecip",label:"Temperatur 2 m + Niederschlag 6 h",short:"T2m + RR 6 h",api:"temperature_2m",kind:"instant",unit:"°C",axis:"Temperatur 2 m [°C]",climate:false,zeroLine:true,combined:true},
  precip6:{key:"precip6",label:"Niederschlag 6 h",short:"RR 6 h",api:"precipitation",kind:"precip6",unit:"mm",axis:"Niederschlag 6 h [mm]",climate:false,zeroLine:false},
  dew2:{key:"dew2",label:"Taupunkt 2 m",short:"Taupunkt 2 m",api:"dew_point_2m",kind:"instant",unit:"°C",axis:"Taupunkt 2 m [°C]",climate:false,zeroLine:true},
  t925:{key:"t925",label:"Temperatur 925 hPa",short:"Temperatur 925 hPa",api:"temperature_925hPa",kind:"instant",unit:"°C",axis:"Temperatur 925 hPa [°C]",climate:false,zeroLine:true},
  t700:{key:"t700",label:"Temperatur 700 hPa",short:"Temperatur 700 hPa",api:"temperature_700hPa",kind:"instant",unit:"°C",axis:"Temperatur 700 hPa [°C]",climate:false,zeroLine:true},
  t500:{key:"t500",label:"Temperatur 500 hPa",short:"Temperatur 500 hPa",api:"temperature_500hPa",kind:"instant",unit:"°C",axis:"Temperatur 500 hPa [°C]",climate:false,zeroLine:true},
  rh2:{key:"rh2",label:"Relative Feuchte 2 m",short:"Relative Feuchte 2 m",api:"relative_humidity_2m",kind:"instant",unit:"%",axis:"Relative Feuchte 2 m [%]",climate:false,zeroLine:false},
  rh850:{key:"rh850",label:"Relative Feuchte 850 hPa",short:"Relative Feuchte 850 hPa",api:"relative_humidity_850hPa",kind:"instant",unit:"%",axis:"Relative Feuchte 850 hPa [%]",climate:false,zeroLine:false},
  precip24:{key:"precip24",label:"Niederschlag 24 h",short:"Niederschlag 24 h",api:"precipitation",kind:"precip24",unit:"mm",axis:"Niederschlag 24 h [mm]",climate:false,zeroLine:false},
  snow:{key:"snow",label:"Neuschnee 6 h",short:"Neuschnee 6 h",api:"snowfall",kind:"sum6",unit:"cm",axis:"Neuschnee 6 h [cm]",climate:false,zeroLine:false},
  snowdepth:{key:"snowdepth",label:"Schneehöhe",short:"Schneehöhe",api:"snow_depth",kind:"instant",unit:"m",axis:"Schneehöhe [m]",climate:false,zeroLine:false},
  clow:{key:"clow",label:"Tiefe Bewölkung",short:"Tiefe Bewölkung",api:"cloud_cover_low",kind:"instant",unit:"%",axis:"Tiefe Bewölkung [%]",climate:false,zeroLine:false},
  cmid:{key:"cmid",label:"Mittelhohe Bewölkung",short:"Mittelhohe Bewölkung",api:"cloud_cover_mid",kind:"instant",unit:"%",axis:"Mittelhohe Bewölkung [%]",climate:false,zeroLine:false},
  chigh:{key:"chigh",label:"Hohe Bewölkung",short:"Hohe Bewölkung",api:"cloud_cover_high",kind:"instant",unit:"%",axis:"Hohe Bewölkung [%]",climate:false,zeroLine:false},
  wind:{key:"wind",label:"Wind 10 m",short:"Wind 10 m",api:"wind_speed_10m",kind:"instant",unit:"km/h",axis:"Wind 10 m [km/h]",climate:false,zeroLine:false},
  gust:{key:"gust",label:"Windböen 10 m",short:"Windböen 10 m",api:"wind_gusts_10m",kind:"instant",unit:"km/h",axis:"Windböen 10 m [km/h]",climate:false,zeroLine:false},
  mslp:{key:"mslp",label:"Luftdruck MSLP",short:"Luftdruck MSLP",api:"pressure_msl",kind:"instant",unit:"hPa",axis:"Luftdruck MSLP [hPa]",climate:false,zeroLine:false},
  z500:{key:"z500",label:"Geopotenzialhöhe 500 hPa",short:"Geopotenzialhöhe 500 hPa",api:"geopotential_height_500hPa",kind:"instant",unit:"m",axis:"Geopotenzialhöhe 500 hPa [m]",climate:false,zeroLine:false},
  cape:{key:"cape",label:"CAPE",short:"CAPE",api:"cape",kind:"instant",unit:"J/kg",axis:"CAPE [J/kg]",climate:false,zeroLine:false},
  cin:{key:"cin",label:"CIN",short:"CIN",api:"convective_inhibition",kind:"instant",unit:"J/kg",axis:"CIN [J/kg]",climate:false,zeroLine:false},
  omega700:{key:"omega700",label:"Vertikalgeschwindigkeit 700 hPa",short:"Vertikalgeschwindigkeit 700 hPa",api:"vertical_velocity_700hPa",kind:"instant",unit:"Pa/s",axis:"Vertikalgeschwindigkeit 700 hPa [Pa/s]",climate:false,zeroLine:false},
  omega500:{key:"omega500",label:"Vertikalgeschwindigkeit 500 hPa",short:"Vertikalgeschwindigkeit 500 hPa",api:"vertical_velocity_500hPa",kind:"instant",unit:"Pa/s",axis:"Vertikalgeschwindigkeit 500 hPa [Pa/s]",climate:false,zeroLine:false},
  precipCum:{key:"precipCum",label:"Niederschlag kumuliert",short:"RR kum.",api:"precipitation",kind:"precipCum",unit:"mm",axis:"Niederschlag kumuliert [mm]",climate:false,zeroLine:false}
};
let mounted=false,charts={},comparison=null,climate=null,climatePromise=null,lastPlace=null,aborter=null,lastResults=[],axisOverrides={};
function getParam(){const key=el("t850ParamSelect")?.value||"t850";return PARAMS[key]||PARAMS.t850;}

function el(id){return document.getElementById(id);}
function finite(v){if(v==null||v==="")return null;v=Number(v);return Number.isFinite(v)?v:null;}
function round(v,d){if(v==null||v==="")return null;v=Number(v);return Number.isFinite(v)?Number(v.toFixed(d==null?2:d)):null;}
function parseUtc(value){
  const text=String(value||"");
  const normalized=/Z$|[+-]\d\d:\d\d$/.test(text)?text:text+"Z";
  return new Date(normalized);
}
function fmtTime(value){
  const d=parseUtc(value); if(Number.isNaN(d.getTime())) return String(value||"");
  return String(d.getUTCDate()).padStart(2,"0")+"."+String(d.getUTCMonth()+1).padStart(2,"0")+". "+String(d.getUTCHours()).padStart(2,"0")+"Z";
}
function fmtRun(value){
  const d=parseUtc(value);if(Number.isNaN(d.getTime()))return "–";
  return String(d.getUTCDate()).padStart(2,"0")+"."+String(d.getUTCMonth()+1).padStart(2,"0")+"."+d.getUTCFullYear()+" · "+String(d.getUTCHours()).padStart(2,"0")+" UTC";
}
function fmtValue(v,param){
  v=Number(v);if(!Number.isFinite(v))return "–";
  return v.toLocaleString("de-DE",{minimumFractionDigits:1,maximumFractionDigits:1})+" "+param.unit;
}
function setStatus(text,type){
  const node=el("t850Status"); if(!node) return;
  node.className="t850-status "+(type||"info"); node.textContent=text||""; node.hidden=!text;
}
function setBusy(busy){
  const b=el("t850LoadButton");
  if(b){b.disabled=busy;b.textContent=busy?"Lade …":"Ensembles laden";}
  ["t850PngDownload","t850PdfDownload","t850SvgDownload"].forEach(function(id){const x=el(id);if(x)x.disabled=busy||!lastPlace;});
}
function setMeta(model,text,type){
  const node=el(model.meta); if(!node)return;
  node.className="t850-model-meta "+(type||"muted");node.textContent=text;
}
function setRun(model,text,type){
  const node=el(model.run);if(!node)return;
  node.className="t850-run-label "+(type||"");node.textContent=text;
}
function placeLabel(p){
  const vals=[p.name,p.admin1,p.country].filter(Boolean);
  return Array.from(new Set(vals)).join(" · ");
}
// OPEN_METEO_BACKOFF_BEGIN
// One page-wide cooldown: concurrent model requests must not independently
// hammer the provider after a rate-limit response.
let openMeteoBlockedUntil=0,openMeteoActive=0,openMeteoNextStart=0;
const openMeteoQueue=[];
const placeCache=new Map();
function abortError(signal){return signal?.reason||new DOMException("Abgebrochen","AbortError");}
function abortableWait(ms,signal){
  return new Promise((resolve,reject)=>{
    if(signal?.aborted){reject(abortError(signal));return;}
    let timer;
    const cleanup=()=>{clearTimeout(timer);signal?.removeEventListener("abort",onAbort);};
    const onAbort=()=>{cleanup();reject(abortError(signal));};
    timer=setTimeout(()=>{cleanup();resolve();},ms);
    signal?.addEventListener("abort",onAbort,{once:true});
  });
}
async function openMeteoSlot(signal){
  if(signal?.aborted)throw abortError(signal);
  if(openMeteoActive<2){openMeteoActive++;return;}
  await new Promise((resolve,reject)=>{
    const ticket={wake:()=>{signal?.removeEventListener("abort",cancel);resolve();}};
    const cancel=()=>{const index=openMeteoQueue.indexOf(ticket);if(index>=0)openMeteoQueue.splice(index,1);reject(abortError(signal));};
    openMeteoQueue.push(ticket);signal?.addEventListener("abort",cancel,{once:true});
  });
}
function releaseOpenMeteoSlot(){
  const next=openMeteoQueue.shift();
  if(next)next.wake();else openMeteoActive--;
}
function openMeteoHttpError(label,status,message=""){
  const e=new Error(label+" HTTP "+status+(message?" · "+message:""));e.status=status;return e;
}
function retryAfterMs(value,now=Date.now()){
  if(!value)return 0;
  if(/^\d+(?:\.\d+)?$/.test(value.trim()))return Number(value)*1000;
  const date=Date.parse(value);return Number.isFinite(date)?Math.max(0,date-now):0;
}
async function fetchOpenMeteo(url,{signal,label="Open-Meteo",timeoutMs=60000,maxAttempts=3}={}){
  for(let attempt=1;attempt<=maxAttempts;attempt++){
    if(signal?.aborted)throw abortError(signal);
    let delay=0;
    await openMeteoSlot(signal);
    try{
      for(;;){
        if(signal?.aborted)throw abortError(signal);
        const cooldown=Math.max(0,openMeteoBlockedUntil-Date.now());
        if(cooldown>120000)throw openMeteoHttpError(label,429,"Stunden-/Tageslimit oder längere Wartefrist; bitte später erneut versuchen.");
        const wait=Math.max(cooldown,openMeteoNextStart-Date.now());
        if(wait<=0)break;
        await abortableWait(wait,signal);
      }
      openMeteoNextStart=Date.now()+500;
      const controller=new AbortController();
      const forward=()=>controller.abort(abortError(signal));
      signal?.addEventListener("abort",forward,{once:true});
      if(signal?.aborted)forward();
      const timer=setTimeout(()=>controller.abort(new DOMException("Zeitlimit","TimeoutError")),timeoutMs);
      try{
        const response=await fetch(url,{signal:controller.signal,cache:"no-store"});
        if(response.ok){
          // Consume the body within the timeout, not just the HTTP headers.
          return await response.json();
        }
        const code=response.status;
        if(code===429){
          let reason="";
          try{const body=await response.json();reason=String(body.reason||body.error||"");}catch(_error){}
          const quota=/daily|per day|day limit|24 hours|hourly|per hour|hour limit|1 hour/i.test(reason);
          const wait=Math.max(65000,retryAfterMs(response.headers.get("Retry-After")),quota?3600000:0);
          openMeteoBlockedUntil=Math.max(openMeteoBlockedUntil,Date.now()+wait);
          if(quota||wait>120000||attempt===maxAttempts)
            throw openMeteoHttpError(label,429,quota?"Stunden-/Tageslimit erreicht; bitte später versuchen.":"API-Limit erreicht; bitte später versuchen.");
          delay=wait;
        }else if(code===408||code>=500){
          if(attempt===maxAttempts)throw openMeteoHttpError(label,code);
          delay=Math.max(1000*2**(attempt-1),retryAfterMs(response.headers.get("Retry-After")));
          if(delay>120000)throw openMeteoHttpError(label,code,"Längere Wartefrist; bitte später versuchen.");
        }else throw openMeteoHttpError(label,code);
      }catch(e){
        if(signal?.aborted)throw abortError(signal);
        if(e.status||!(e.name==="TimeoutError"||e.name==="TypeError"||controller.signal.aborted))throw e;
        if(attempt===maxAttempts)throw new Error(label+" nicht erreichbar (Netzwerk/Zeitlimit).",{cause:e});
        delay=1000*2**(attempt-1);
      }finally{
        clearTimeout(timer);signal?.removeEventListener("abort",forward);
      }
    }finally{releaseOpenMeteoSlot();}
    if(delay)await abortableWait(delay,signal);
  }
  throw new Error(label+" nicht erreichbar.");
}
// OPEN_METEO_BACKOFF_END

async function resolvePlace(q,signal){
  const u=new URL(GEO);
  u.searchParams.set("name",q);u.searchParams.set("count","6");u.searchParams.set("language","de");u.searchParams.set("format","json");
  const key=q.trim().toLocaleLowerCase("de-DE"),cached=placeCache.get(key);
  if(signal?.aborted)throw abortError(signal);
  if(cached&&Date.now()-cached.at<86400000)return cached.place;
  const j=await fetchOpenMeteo(u,{signal,label:"Ortssuche",timeoutMs:20000}),items=Array.isArray(j.results)?j.results:[];
  if(!items.length)throw new Error("Kein Ort für „"+q+"“ gefunden.");
  if(placeCache.size>=100)placeCache.delete(placeCache.keys().next().value);
  placeCache.set(key,{at:Date.now(),place:items[0]});
  return items[0];
}
async function loadClimate(){
  if(climate)return climate;
  if(!climatePromise)climatePromise=(async function(){
    let last=null;
    for(const url of CLIMATE_URLS){
      try{
        const r=await fetch(url+"?v=2",{cache:"force-cache"});if(!r.ok)throw new Error("HTTP "+r.status);
        const j=await r.json();
        if(Number(j.schema_version)!==1||!j.grid||!Array.isArray(j.values))throw new Error("Unerwartetes Format");
        climate=j;return j;
      }catch(e){last=e;console.warn("T850 Klimatologie",url,e);}
    }
    throw last||new Error("Klimatologie nicht verfügbar");
  })().catch(function(e){climatePromise=null;throw e;});
  return climatePromise;
}
function gridPoint(c,lat,lon){
  if(!c||!c.grid)return null;
  const g=c.grid,step=Number(g.step),lat0=Number(g.lat_min),lon0=Number(g.lon_min),nlat=Number(g.nlat),nlon=Number(g.nlon);
  if(![step,lat0,lon0,nlat,nlon].every(Number.isFinite))return null;
  const iy=Math.round((Number(lat)-lat0)/step),ix=Math.round((Number(lon)-lon0)/step);
  if(iy<0||ix<0||iy>=nlat||ix>=nlon)return null;
  return {iy:iy,ix:ix,lat:lat0+iy*step,lon:lon0+ix*step,nlon:nlon};
}
function climateValue(c,p,month,hour){
  const hs=Array.isArray(c.hours)?c.hours:HOURS;
  let hi=hs.findIndex(function(v){return Number(v)===Number(hour);});if(hi<0)hi=0;
  const mi=Math.max(1,Math.min(12,Number(month)))-1;
  return finite(c.values[(((p.iy*p.nlon+p.ix)*12+mi)*hs.length+hi)]);
}
function nearestHour(h){return HOURS.reduce(function(best,v){return Math.abs(v-h)<Math.abs(best-h)?v:best;},HOURS[0]);}
function interpolatedClimate(c,p,iso){
  const d=parseUtc(iso);if(Number.isNaN(d.getTime()))return null;
  const h=nearestHour(d.getUTCHours()),y=d.getUTCFullYear(),m=d.getUTCMonth()+1,anchor=new Date(Date.UTC(y,m-1,15,h));
  let lm,rm,ld,rd;
  if(d<anchor){
    rm=m;rd=anchor;lm=m===1?12:m-1;ld=new Date(Date.UTC(m===1?y-1:y,lm-1,15,h));
  }else{
    lm=m;ld=anchor;rm=m===12?1:m+1;rd=new Date(Date.UTC(m===12?y+1:y,rm-1,15,h));
  }
  const a=climateValue(c,p,lm,h),b=climateValue(c,p,rm,h);
  if(a==null)return b;if(b==null)return a;
  const f=Math.max(0,Math.min(1,(d-ld)/(rd-ld)));return a+(b-a)*f;
}
function climateSeries(c,lat,lon,times){
  const p=gridPoint(c,lat,lon);
  return {point:p,values:p?times.map(function(t){return round(interpolatedClimate(c,p,t),2);}):times.map(function(){return null;})};
}
function pressureKey(hourly){
  const keys=Object.keys(hourly||{});
  return keys.find(function(k){return k==="temperature_850hPa";})||
    keys.find(function(k){return /^temperature_850hPa_/.test(k)&&!/member\d+$/.test(k);})||null;
}
function synopticIndexes(times,maxHours,strict=false){
  const indexed=(times||[]).map(function(t,i){return {t:t,i:i,d:parseUtc(t)};}).filter(function(x){return !Number.isNaN(x.d.getTime());});
  if(!indexed.length)return [];
  const hours=Number(maxHours);
  const limit=Number.isFinite(hours)?indexed[0].d.getTime()+hours*3600000+60000:Infinity;
  let keep=indexed.filter(function(x){return x.d.getTime()<=limit&&HOURS.includes(x.d.getUTCHours())&&x.d.getUTCMinutes()===0&&x.d.getUTCSeconds()===0;});
  if(!strict&&keep.length<5){
    keep=indexed.filter(function(x,idx){return x.d.getTime()<=limit&&idx%6===0;});
  }
  return keep;
}
function hasFiniteSeries(series){return Array.isArray(series)&&series.some(function(v){return Number.isFinite(v);});}


function escapeRegExp(text){return String(text).replace(/[.*+?^$()|[\]\\{}]/g,"\\$&");}
function transformSeries(times,raw,param,maxHours){
  const indexed=(times||[]).map(function(t,i){return {t:t,i:i,d:parseUtc(t)};}).filter(function(x){return !Number.isNaN(x.d.getTime());});
  if(!indexed.length)return {times:[],values:[]};
  const first=indexed[0].d.getTime(),limit=Number.isFinite(Number(maxHours))?first+Number(maxHours)*3600000+60000:Infinity;
  if(param.kind==="dailyMax"||param.kind==="dailyMin"){
    const groups=new Map();
    for(const x of indexed){
      if(x.d.getTime()>limit)break;
      const day=x.t.slice(0,10),value=finite(raw[x.i]);
      if(!groups.has(day))groups.set(day,{values:[],times:[]});
      const group=groups.get(day);group.times.push(x.t);
      if(value!==null)group.values.push(value);
    }
    const dates=[],values=[];
    for(const [day,group] of groups){
      // Exclude incomplete UTC calendar days to avoid misleading Tmax/Tmin.
      if(group.times.length<24||group.values.length<24)continue;
      dates.push(day+"T12:00");values.push(round(param.kind==="dailyMax"?Math.max(...group.values):Math.min(...group.values),2));
    }
    return {times:dates,values:values};
  }
  if(param.kind==="instant"){
    const keep=synopticIndexes(times,maxHours,!!param.combined);
    return {times:keep.map(function(x){return x.t;}),values:keep.map(function(x){return finite(raw[x.i]);})};
  }
  const outTimes=[],outValues=[],rolling=[];let cumulative=0,cumulativeValid=true,previous=null;
  for(const x of indexed){
    if(x.d.getTime()>limit)break;
    const value=finite(raw[x.i]);
    if(param.kind==="precipCum"){if(value==null)cumulativeValid=false;else if(cumulativeValid)cumulative+=Math.max(0,value);}
    if(["precip6","precip24","sum6"].includes(param.kind)){if(previous!==null&&x.d.getTime()-previous!==3600000)rolling.length=0;previous=x.d.getTime();rolling.push(value);const windowSize=param.kind==="precip24"?24:6;if(rolling.length>windowSize)rolling.shift();}
    if(!HOURS.includes(x.d.getUTCHours())||x.d.getUTCMinutes()!==0||x.d.getUTCSeconds()!==0)continue;
    outTimes.push(x.t);
    if(param.kind==="precipCum")outValues.push(cumulativeValid?round(cumulative,2):null);
    else{
      const valid=rolling.length===(param.kind==="precip24"?24:6)&&rolling.every(Number.isFinite);
      outValues.push(valid?round(rolling.reduce(function(s,v){return s+Math.max(0,v);},0),2):null);
    }
  }
  return {times:outTimes,values:outValues};
}
function ensembleFields(param){return param.combined?param.api+","+PARAMS.precip6.api:param.api;}
function parseMemberFields(hourly,times,param,maxHours){
  const read=p=>{
    const controlKey=Array.isArray(hourly[p.api])?p.api:null;
    const re=new RegExp("^"+escapeRegExp(p.api)+"_member(\\d+)$");
    const keys=Object.keys(hourly).map(key=>({key,match:key.match(re)})).filter(item=>item.match&&Array.isArray(hourly[item.key])).sort((a,b)=>Number(a.match[1])-Number(b.match[1]));
    if(!times.length||(!controlKey&&!keys.length))return null;
    const transform=key=>transformSeries(times,hourly[key],p,maxHours);
    const base=transform(controlKey||keys[0].key),control=controlKey?transform(controlKey).values:null;
    const members=keys.map(item=>transform(item.key).values),memberIds=keys.map(item=>Number(item.match[1]));
    const allMembers=(control?[control]:[]).concat(members);
    if(!allMembers.some(hasFiniteSeries))return null;
    return {times:base.times,control,members,memberIds,ensembleCount:allMembers.length,allMembers,param:p};
  };
  const primary=read(param);
  if(!primary)return null;
  if(param.combined){
    const rain=read(PARAMS.precip6);
    if(rain){
      const align=values=>alignSeries({times:rain.times,values},primary.times);
      rain.members=rain.members.map(align);
      rain.control=rain.control?align(rain.control):null;
      rain.times=primary.times;
      rain.allMembers=(rain.control?[rain.control]:[]).concat(rain.members);
    }
    primary.rain=rain&&rain.allMembers.some(hasFiniteSeries)?rain:null;
  }
  return primary;
}
async function fetchMemberEnsemble(model,lat,lon,signal,param){
  const u=new URL(ENSEMBLE_API);
  u.searchParams.set("latitude",Number(lat).toFixed(4));u.searchParams.set("longitude",Number(lon).toFixed(4));
  u.searchParams.set("hourly",ensembleFields(param));u.searchParams.set("models",model.api);
  u.searchParams.set("forecast_days",String(model.forecastDays));u.searchParams.set("timezone","GMT");u.searchParams.set("cell_selection","nearest");
  const j=await fetchOpenMeteo(u,{signal,label:model.label}),h=j.hourly||{},times=Array.isArray(h.time)?h.time:[];
  const parsed=parseMemberFields(h,times,param,model.forecastDays*24);
  if(!parsed)throw new Error(model.label+" liefert aktuell "+param.short+"-Felder ohne gültige Werte.");
  return {model,...parsed};
}
async function fetchIconDeterministicFallback(model,lat,lon,signal,param){
  const u=new URL(DWD_ICON_API);
  u.searchParams.set("latitude",Number(lat).toFixed(4));u.searchParams.set("longitude",Number(lon).toFixed(4));
  u.searchParams.set("hourly",param.api);u.searchParams.set("models","icon_eu");u.searchParams.set("forecast_days",String(model.forecastDays));
  u.searchParams.set("timezone","GMT");u.searchParams.set("cell_selection","nearest");
  const j=await fetchOpenMeteo(u,{signal,label:"ICON-EU Hauptlauf"}),h=j.hourly||{},times=Array.isArray(h.time)?h.time:[],raw=Array.isArray(h[param.api])?h[param.api]:null;
  if(!times.length||!raw)throw new Error("ICON-EU Hauptlauf liefert kein "+param.short+".");
  const transformed=transformSeries(times,raw,param,model.mainHours);
  if(!hasFiniteSeries(transformed.values))throw new Error("ICON-EU Hauptlauf liefert keine gültigen "+param.short+"-Werte.");
  return {model:model,times:transformed.times,control:null,members:[],ensembleCount:0,allMembers:[transformed.values],precomputedStats:{mean:transformed.values,p10:transformed.values,p90:transformed.values},deterministicFallback:true,param:param};
}
async function fetchEnsemble(model,lat,lon,signal,param){
  if(model.mode==="iconFallback"&&param.key==="t850"){
    try{return await fetchMemberEnsemble(model,lat,lon,signal,param);}
    catch(e){if(e.name==="AbortError"||e.status===429||e.cause)throw e;console.warn("ICON-EU EPS T850 nicht verfügbar; Hauptlauf-Fallback wird verwendet.",e);return fetchIconDeterministicFallback(model,lat,lon,signal,param);}
  }
  return fetchMemberEnsemble(model,lat,lon,signal,param);
}

async function fetchModelMeta(domain,signal){
  if(!domain)return null;
  const url="https://api.open-meteo.com/data/"+encodeURIComponent(domain)+"/static/meta.json";
  try{
    const j=await fetchOpenMeteo(url,{signal,label:"Modell-Metadaten",timeoutMs:15000,maxAttempts:2});
    const ts=Number(j.last_run_initialisation_time);
    if(!Number.isFinite(ts))return null;
    return {
      run:new Date(ts*1000).toISOString().slice(0,13)+":00",
      availability:Number(j.last_run_availability_time)||null
    };
  }catch(e){
    if(e.name==="AbortError")throw e;
    console.warn("T850 Metadaten",domain,e);
    return null;
  }
}
async function fetchMainRunForCycle(model,run,lat,lon,signal,param){
  const u=new URL(SINGLE_RUN_API);
  u.searchParams.set("latitude",Number(lat).toFixed(4));u.searchParams.set("longitude",Number(lon).toFixed(4));
  u.searchParams.set("hourly",ensembleFields(param));u.searchParams.set("models",model.mainApi);u.searchParams.set("run",run);
  u.searchParams.set("forecast_hours",String(model.mainHours+1));u.searchParams.set("timezone","GMT");u.searchParams.set("cell_selection","nearest");
  const j=await fetchOpenMeteo(u,{signal,label:"Hauptlauf"}),h=j.hourly||{},times=Array.isArray(h.time)?h.time:[],raw=Array.isArray(h[param.api])?h[param.api]:null;
  if(!times.length||!raw)throw new Error("Hauptlauf ohne "+param.short+".");
  const transformed=transformSeries(times,raw,param,model.mainHours);
  if(!hasFiniteSeries(transformed.values))throw new Error("Hauptlauf ohne gültige "+param.short+"-Werte.");
  const rain=param.combined&&Array.isArray(h.precipitation)?transformSeries(times,h.precipitation,PARAMS.precip6,model.mainHours):null;
  return {run:run,times:transformed.times,values:transformed.values,rain:rain&&hasFiniteSeries(rain.values)?rain:null};
}
function alignSeries(source,targetTimes){
  if(!source||!Array.isArray(source.times)||!Array.isArray(source.values))return targetTimes.map(function(){return null;});
  const map=new Map(source.times.map(function(t,i){return [t,source.values[i]];}));
  return targetTimes.map(function(t){return map.has(t)?map.get(t):null;});
}
function quantile(a,q){
  if(!a.length)return null;if(a.length===1)return a[0];
  const p=(a.length-1)*q,b=Math.floor(p),f=p-b;return a[b+1]!==undefined?a[b]+f*(a[b+1]-a[b]):a[b];
}
function stats(result,rain=false){
  if(result.precomputedStats)return result.precomputedStats;
  const mean=[],p10=[],p25=[],p50=[],p75=[],p90=[],spread=[],prob=[];
  for(let i=0;i<result.times.length;i++){
    const a=result.allMembers.map(function(m){return m[i];}).filter(Number.isFinite).sort(function(x,y){return x-y;});
    if(!a.length){mean.push(null);p10.push(null);p25.push(null);p50.push(null);p75.push(null);p90.push(null);spread.push(null);prob.push(null);continue;}
    mean.push(round(a.reduce(function(s,v){return s+v;},0)/a.length,2));p10.push(round(quantile(a,.1),2));p90.push(round(quantile(a,.9),2));p25.push(round(quantile(a,.25),2));p50.push(round(quantile(a,.5),2));p75.push(round(quantile(a,.75),2));const avg=a.reduce((sum,v)=>sum+v,0)/a.length;spread.push(round(Math.sqrt(a.reduce(function(sum,v){return sum+(v-avg)**2;},0)/a.length),2));const {threshold,above}=thresholdFor(rain);prob.push(round(100*a.filter(function(v){return above?v>=threshold:v<=threshold;}).length/a.length,1));
  }
  return {mean:mean,p10:p10,p25:p25,p50:p50,p75:p75,p90:p90,spread:spread,prob:prob};
}
function positiveParam(param){return param.kind==="spread"||param.kind==="probability"||param.kind.startsWith("precip")||param.kind==="sum6"||["%","cm","km/h","J/kg"].includes(param.unit)&&param.key!=="cin"||param.key==="snowdepth";}
function boundsForValues(values,param){
  const v=values.filter(Number.isFinite);
  if(!v.length)return positiveParam(param)?{min:0,max:1}:{min:-20,max:20};
  if(positiveParam(param)){
    // Auch geringe 6-h-Mengen (z. B. 0,5 bis 5 mm) mit passender
    // Skalierung ab 0 mm darstellen, ohne den Bereich künstlich auf 10 mm zu zwingen.
    const mx=Math.max(...v);
    if(mx<=0)return {min:0,max:1};
    const idealStep=mx*1.1/6,power=Math.pow(10,Math.floor(Math.log10(idealStep)));
    const factors=[1,1.25,1.5,2,2.5,5,10];
    const step=factors.find(function(x){return x*power>=idealStep-1e-12;})*power;
    const top=Math.ceil((mx*1.08+step*0.01)/step)*step;
    return {min:0,max:Number(top.toPrecision(12))};
  }
  const minV=Math.min(...v),maxV=Math.max(...v),span=Math.max(maxV-minV,1e-6),step=Math.pow(10,Math.floor(Math.log10(span/5))),pad=Math.max(step,span*.08);let mn=Math.floor((minV-pad)/step)*step,mx=Math.ceil((maxV+pad)/step)*step;
  if(mx<=mn){mn-=step;mx+=step;}
  return {min:Number(mn.toPrecision(12)),max:Number(mx.toPrecision(12))};
}
function commonBounds(results,param){
  const v=[];
  if(["prob","spread"].includes(displayMetric())){results.forEach(function(r){(metricSeries(r)||[]).forEach(function(x){if(Number.isFinite(x))v.push(x);});});return displayMetric()==="prob"?{min:0,max:100}:boundsForValues(v,metricParam(param));}
  results.forEach(function(r){
    r.allMembers.forEach(function(m){m.forEach(function(x){if(Number.isFinite(x))v.push(x);});});
    if(r.mainAligned)r.mainAligned.forEach(function(x){if(Number.isFinite(x))v.push(x);});
    if(r.climate&&r.climate.values)r.climate.values.forEach(function(x){if(Number.isFinite(x))v.push(x);});
  });
  return boundsForValues(v,param);
}
function comparisonBounds(results,param,lat,lon,c){
  // Die Vergleichsgrafik zeigt nur Ensemble-Mittel (und ggf. die Klimareferenz).
  // Einzelne extreme Member sollen deren Y-Achse nicht unnötig aufspreizen.
  const v=[];
  results.filter(function(r){return !r.deterministicFallback;}).forEach(function(r){
    (metricSeries(r)||[]).forEach(function(x){if(Number.isFinite(x))v.push(x);});
  });
  if(displayMetric()==="members"&&param.climate&&c)climateSeries(c,lat,lon,Array.from(new Set(results.flatMap(function(r){return r.times;})))).values.forEach(function(x){if(Number.isFinite(x))v.push(x);});
  return displayMetric()==="prob"?{min:0,max:100}:boundsForValues(v,metricParam(param));
}
function classicStyle(){return el("t850StyleSelect")?.value==="classic";}
function classicMemberColor(id){
  // Golden-angle hue sequence gives neighbouring Member IDs distinct colours.
  const hue=((Number(id)||0)*137.508)%360,c=.84,x=c*(1-Math.abs((hue/60)%2-1)),m=.12;
  const rgb=hue<60?[c,x,0]:hue<120?[x,c,0]:hue<180?[0,c,x]:hue<240?[0,x,c]:hue<300?[x,0,c]:[c,0,x];
  return "#"+rgb.map(v=>Math.round((v+m)*255).toString(16).padStart(2,"0")).join("");
}
function classicDataset(id,data,rain){
  const color=classicMemberColor(id);
  return {label:"P"+id+(rain?" · RR 6 h":""),data,borderColor:color,backgroundColor:color,borderWidth:.8,borderDash:rain?[2,2]:[],pointRadius:0,tension:0,spanGaps:false,fill:false,yAxisID:rain?"yRain":"y",_memberId:id,_hideLegend:!!rain,order:2};
}
function rainBoundsFor(results,meanOnly){
  const values=[];
  for(const r of results){
    if(!r.rain)continue;
    const series=displayMetric()!=="members"?[metricSeries(r.rain)]:meanOnly?[r.rain.stats.mean]:[...r.rain.allMembers,r.mainRainAligned||[]];
    for(const data of series)for(const v of (data||[]))if(Number.isFinite(v))values.push(v);
  }
  return displayMetric()==="prob"?{min:0,max:100}:boundsForValues(values,rainMetricParam());
}
function classicLegendPosition(){return el("t850PanelSelect")?.value!=="four"&&typeof window!=="undefined"&&window.innerWidth>=1050?"left":"bottom";}
function options(bounds,param,rainBounds,classic=false){
  const light=classic?"#f5f5f5":undefined,grid=classic?"rgba(185,185,185,.24)":undefined;
  const labelColor=classic?{color:light}:{};const axes={
    x:{ticks:{maxRotation:0,autoSkip:true,maxTicksLimit:classic?12:9,font:{size:11},...labelColor},grid:{display:classic,color:grid},...(classic?{border:{color:"#acacac",dash:[4,4]}}:{})},
    y:{min:bounds.min,max:bounds.max,position:"left",title:{display:true,text:param.axis,...labelColor},ticks:{callback:function(v){return v+" "+param.unit;},...labelColor},...(classic?{grid:{color:grid},border:{color:"#acacac",dash:[4,4]}}:{})}
  };
  if(rainBounds)axes.yRain={min:0,max:rainBounds.max,position:"right",title:{display:true,text:rainMetricParam().axis,...labelColor},ticks:{callback:v=>v+" "+rainMetricParam().unit,...labelColor},grid:{drawOnChartArea:false},...(classic?{border:{color:"#acacac"}}:{})};
  return {responsive:true,maintainAspectRatio:false,animation:false,interaction:{mode:classic||rainBounds?"nearest":"index",intersect:false},
    scales:axes,
    plugins:{datalabels:{display:false},legend:{position:classic?classicLegendPosition():"bottom",labels:{boxWidth:classic?16:16,usePointStyle:!classic,padding:classic?6:10,font:{size:classic?10:12},...labelColor,filter:function(item,data){return !data.datasets[item.datasetIndex]?._hideLegend;}},
      onClick:function(event,item,legend){
        const chart=legend.chart,ds=chart.data.datasets[item.datasetIndex];
        if(ds?._memberId!=null&&rainBounds){
          const next=!chart.isDatasetVisible(item.datasetIndex);
          chart.data.datasets.forEach((d,i)=>{if(d._memberId===ds._memberId)chart.setDatasetVisibility(i,next);});
          chart.update();return;
        }
        Chart.defaults.plugins.legend.onClick(event,item,legend);
      }},tooltip:{filter:function(item){return item.dataset._tooltip!==false;},callbacks:{label:function(ctx){return ctx.dataset.label+": "+fmtValue(ctx.parsed.y,ctx.dataset.yAxisID==="yRain"?rainMetricParam():param);}}},zoom:{pan:{enabled:true,mode:"x",modifierKey:"shift"},zoom:{wheel:{enabled:true},pinch:{enabled:true},mode:"x"}}}};
}
const classicBackground={id:"ensembleClassicBackground",beforeDraw(chart){
  const ctx=chart.ctx;ctx.save();ctx.globalCompositeOperation="destination-over";ctx.fillStyle="#000000";
  ctx.fillRect(0,0,chart.width,chart.height);ctx.restore();
}};
function displayMetric(){return el("t850Metric")?.value||"members";}
function thresholdFor(rain=false){
  const id=rain?"t850RainThreshold":"t850Threshold";
  const direction=rain?"t850RainThresholdDirection":"t850ThresholdDirection";
  const raw=el(id)?.value;
  const value=raw==null||String(raw).trim()===""?(rain?5:0):Number(raw);
  return {threshold:Number.isFinite(value)?value:(rain?5:0),above:el(direction)?.value!=="below"};
}
function rainMetricParam(){return metricParam(PARAMS.precip6);}
function temperatureLabel(param=getParam()){return param.api==="temperature_850hPa"?"T850":"T2m";}
function thresholdLabel(rain=false){
  const {threshold,above}=thresholdFor(rain);
  return (rain?"RR 6 h":temperatureLabel())+" "+(above?"≥":"≤")+" "+threshold.toLocaleString("de-DE")+" "+(rain?"mm":"°C");
}
function percentileBands(sets,stat,rain,classic){
  if(!stat)return;
  const axis=rain?"yRain":"y",suffix=rain?" · RR 6 h":"";
  for(const [lo,hi,label,opacity] of [["p10","p90","10.–90. Perzentil",.12],["p25","p75","25.–75. Perzentil",.20]]){
    if(!stat[lo]||!stat[hi])continue;
    const tint=rain?"0,185,235":classic?"220,220,220":"37,99,235";
    const base={label:label+suffix,yAxisID:axis,borderColor:"rgba("+tint+",0)",pointRadius:0,borderWidth:0,_hideLegend:true,_tooltip:false,spanGaps:false,tension:0,order:3};
    const color="rgba("+tint+","+(classic?opacity*.7:opacity)+")";
    sets.push({...base,data:stat[lo],backgroundColor:"transparent",fill:false},
      {...base,data:stat[hi],backgroundColor:color,fill:{target:"-1",above:color,below:color}});
  }
}
function metricParam(param){const metric=displayMetric(),rain=param.key==="precip6",combined=getParam().combined,which=combined?(rain?"RR 6 h · ":temperatureLabel(param)+" · "):"";return metric==="prob"?{...param,unit:"%",axis:which+"Wahrscheinlichkeit [%]",kind:"probability",zeroLine:false}:metric==="spread"?{...param,axis:which+"Standardabweichung ["+param.unit+"]",kind:"spread",zeroLine:false}:param;}
function metricSeries(r){const metric=displayMetric();if(metric==="prob"||metric==="spread")return r.stats[metric];return r.stats.mean;}
function modelChart(r,bounds,param,sharedRain){
  const c=el(r.model.canvas);if(!c)return;if(charts[r.model.key])charts[r.model.key].destroy();
  // Die API kann für das Modellhorizont-Ende nur noch null liefern.
  // Keine leere Zeitachse rechts vom letzten gültigen Member anzeigen.
  let last=-1;
  [...r.allMembers,r.mainAligned||[],r.stats.mean||[],...(r.rain?.allMembers||[]),r.mainRainAligned||[]].forEach(function(arr){
    arr.forEach(function(v,i){if(Number.isFinite(v))last=Math.max(last,i);});
  });
  const validLength=last>=0?last+1:r.times.length;
  const labels=r.times.slice(0,validLength).map(fmtTime),sets=[];
  const metric=displayMetric(),special=metric==="prob"||metric==="spread",classic=classicStyle();
  if(!special&&!r.deterministicFallback)percentileBands(sets,r.stats,false,classic);
  if(!special)r.members.forEach(function(m,i){const id=r.memberIds?.[i]??i+1;sets.push(classic?classicDataset(id,m,false):{label:"Member "+id,data:m,borderColor:"rgba(71,85,105,.20)",backgroundColor:"rgba(71,85,105,0)",borderWidth:1,pointRadius:0,tension:.12,spanGaps:true,_hideLegend:true,_tooltip:false,_memberId:id});});
  if(!special&&r.control&&hasFiniteSeries(r.control))sets.push({label:"Kontrolllauf",data:r.control,borderColor:"#4b5563",backgroundColor:"#4b5563",borderDash:[6,4],borderWidth:2,pointRadius:0,tension:.14,spanGaps:true});
  if(special){if(!r.deterministicFallback)sets.push({label:metric==="prob"?(param.combined?thresholdLabel(false):"Schwellenwert-Wahrscheinlichkeit"):(param.combined?temperatureLabel(param)+" · Spread (σ)":"Ensemble-Spread (σ)"),data:metricSeries(r),borderColor:classic?"#ffffff":r.model.color,borderWidth:3,pointRadius:0,tension:.14});}
  else if(r.deterministicFallback)sets.push({label:"ICON-EU Hauptlauf (EPS-T850 derzeit nicht verfügbar)",data:r.stats.mean,borderColor:"#111827",backgroundColor:"#111827",borderWidth:4,pointRadius:0,tension:.15,spanGaps:true});
  else{sets.push({label:"Ensemble-Mittel",data:r.stats.mean,borderColor:r.model.color,backgroundColor:r.model.color,borderWidth:3,pointRadius:0,tension:.16,spanGaps:true});if(r.mainAligned&&hasFiniteSeries(r.mainAligned))sets.push({label:"Hauptlauf · "+fmtRun(r.main.run),data:r.mainAligned,borderColor:"#111827",backgroundColor:"#111827",borderWidth:4,pointRadius:0,tension:.15,spanGaps:true});}
  if(!special&&param.climate&&r.climate&&hasFiniteSeries(r.climate.values))sets.push({label:"1991–2020 ERA5",data:r.climate.values,borderColor:"#c62828",backgroundColor:"#c62828",borderWidth:4,pointRadius:0,tension:.22,spanGaps:true});
  if(!special&&param.zeroLine)sets.push({label:"0 °C",data:labels.map(function(){return 0;}),borderColor:"rgba(31,41,55,.45)",borderDash:[6,5],borderWidth:1.3,pointRadius:0,_hideLegend:true,_tooltip:false});
  if(param.combined&&r.rain&&special&&!r.deterministicFallback){
    sets.push({label:metric==="prob"?thresholdLabel(true):"RR 6 h · Spread (σ)",data:metricSeries(r.rain),yAxisID:"yRain",borderColor:classic?"#35c8ff":"#008bc9",borderDash:[5,3],borderWidth:3,pointRadius:0,spanGaps:false});
  }
  if(param.combined&&r.rain&&!special){
    percentileBands(sets,r.rain.stats,true,classic);
    r.rain.members.forEach((m,i)=>{
      const id=r.rain.memberIds[i];
      sets.push(classic?{...classicDataset(id,m,true),_hideLegend:!!r.memberIds?.includes(id)}:{label:"Member "+id+" · RR 6 h",data:m,yAxisID:"yRain",borderColor:"rgba(0,125,210,.24)",borderDash:[2,2],borderWidth:1,pointRadius:0,spanGaps:false,_hideLegend:true,_tooltip:false,_memberId:id});
    });
    if(r.rain.control&&hasFiniteSeries(r.rain.control))sets.push({label:"Kontrolllauf · RR 6 h",data:r.rain.control,yAxisID:"yRain",borderColor:classic?"#4b83ff":"#2468b5",borderDash:[2,3],borderWidth:2,pointRadius:0,spanGaps:false});
    sets.push({label:"Ensemble-Mittel · RR 6 h",data:r.rain.stats.mean,yAxisID:"yRain",borderColor:classic?"#ffffff":"#008bc9",borderDash:[5,3],borderWidth:2.5,pointRadius:0,spanGaps:false});
    if(hasFiniteSeries(r.mainRainAligned))sets.push({label:"Hauptlauf · RR 6 h",data:r.mainRainAligned,yAxisID:"yRain",borderColor:classic?"#00e600":"#045e9a",borderDash:[5,3],borderWidth:2.8,pointRadius:0,spanGaps:false});
  }
  if(classic)for(const ds of sets){
    ds.tension=0;ds.spanGaps=false;
    if(ds.label.startsWith("Ensemble-Mittel")){ds.borderColor="#ffffff";ds.backgroundColor="#ffffff";ds.borderWidth=2.6;ds.order=-2;}
    else if(ds.label.startsWith("Hauptlauf")||ds.label.startsWith("ICON-EU Hauptlauf")){ds.borderColor="#00e600";ds.backgroundColor="#00e600";ds.borderWidth=2.9;ds.order=-3;}
    else if(ds.label.startsWith("Kontrolllauf")){ds.borderColor="#367aff";ds.backgroundColor="#367aff";ds.borderWidth=2;ds.order=-1;}
    else if(ds.label==="1991–2020 ERA5"){ds.borderColor="#ff4545";ds.backgroundColor="#ff4545";ds.borderWidth=2.4;ds.order=-1;}
    else if(ds.label==="0 °C"){ds.borderColor="rgba(240,240,240,.55)";ds.order=3;}
  }
  // Alle Kurven an die tatsächlich vorhandenen Zeitstempel anpassen.
  sets.forEach(function(dataset){dataset.data=(dataset.data||[]).slice(0,validLength);});
  charts[r.model.key]=new Chart(c.getContext("2d"),{type:"line",data:{labels:labels,datasets:sets},options:options(bounds,metricParam(param),param.combined?(sharedRain||rainBoundsFor([r],false)):null,classic),plugins:classic?[classicBackground]:[]});
}
function comparisonChart(results,bounds,lat,lon,c,param){
  const canvas=el("t850ComparisonChart");if(!canvas)return;if(comparison)comparison.destroy();
  const set=new Set();results.forEach(function(r){r.times.forEach(function(t){set.add(t);});});const times=Array.from(set).sort(),map=new Map(times.map(function(t,i){return [t,i];})),sets=[];
  results.filter(function(r){return !r.deterministicFallback;}).forEach(function(r){const d=times.map(function(){return null;});r.times.forEach(function(t,i){d[map.get(t)]=metricSeries(r)?.[i]??null;});sets.push({label:r.model.label+(param.combined&&displayMetric()!=="members"?" · "+(displayMetric()==="prob"?thresholdLabel(false):temperatureLabel(param)+" · Spread"):""),data:d,borderColor:r.model.color,backgroundColor:r.model.color,borderWidth:2.6,pointRadius:0,tension:.16,spanGaps:true});});
  if(displayMetric()!=="prob"&&displayMetric()!=="spread"&&param.climate&&c)sets.push({label:"1991–2020 ERA5",data:climateSeries(c,lat,lon,times).values,borderColor:"#c62828",backgroundColor:"#c62828",borderWidth:4,pointRadius:0,tension:.22,spanGaps:true});
  if(displayMetric()!=="prob"&&displayMetric()!=="spread"&&param.zeroLine)sets.push({label:"0 °C",data:times.map(function(){return 0;}),borderColor:"rgba(31,41,55,.45)",borderDash:[6,5],borderWidth:1.3,pointRadius:0,_hideLegend:true,_tooltip:false});
  if(param.combined)results.filter(r=>r.rain&&!r.deterministicFallback).forEach(r=>{
    const d=times.map(()=>null);r.times.forEach((t,i)=>{d[map.get(t)]=metricSeries(r.rain)?.[i]??null;});
    sets.push({label:r.model.label+" · "+(displayMetric()==="prob"?thresholdLabel(true):displayMetric()==="spread"?"RR 6 h · Spread":"RR 6 h"),data:d,yAxisID:"yRain",borderColor:r.model.color,borderDash:[6,3],borderWidth:2.4,pointRadius:0,tension:0,spanGaps:false});
  });
  const classic=classicStyle();if(classic)sets.forEach(d=>{d.tension=0;d.spanGaps=false;if(d.label==="0 °C")d.borderColor="rgba(240,240,240,.55)";});
  comparison=new Chart(canvas.getContext("2d"),{type:"line",data:{labels:times.map(fmtTime),datasets:sets},options:options(bounds,metricParam(param),param.combined?rainBoundsFor(results,true):null,classic),plugins:classic?[classicBackground]:[]});
}
function renderPlace(p,cp,param){
  const n=el("t850ResolvedLocation");if(!n)return;
  n.textContent="";
  const strong=document.createElement("strong");strong.textContent=placeLabel(p);n.appendChild(strong);
  const a=document.createElement("span");a.textContent=Number(p.latitude).toFixed(3)+"°, "+Number(p.longitude).toFixed(3)+"°";n.appendChild(a);
  if(param&&param.climate){
    const b=document.createElement("span");b.textContent=cp?"ERA5-Gitterpunkt "+cp.lat.toFixed(1)+"°, "+cp.lon.toFixed(1)+"°":"ERA5-Klimareferenz außerhalb des derzeitigen Rasters";n.appendChild(b);
  }
}
function applyPanelView(){
  const select=el("t850PanelSelect"),grid=el("t850ModelGrid"),comparisonCard=el("t850ComparisonCard");
  if(!select||!grid)return;
  const value=select.value||"gefs";
  const single=value!=="four";
  grid.classList.toggle("single-model",single);
  grid.querySelectorAll("[data-t850-model]").forEach(function(card){
    card.hidden=single&&card.dataset.t850Model!==value;
  });
  if(comparisonCard)comparisonCard.hidden=single;
  window.setTimeout(function(){
    Object.values(charts).forEach(function(chart){if(chart&&chart.canvas&&chart.canvas.offsetParent!==null){if(classicStyle()){chart.options.plugins.legend.position=classicLegendPosition();chart.update("none");}chart.resize();}});
    if(comparison&&comparison.canvas.offsetParent!==null)comparison.resize();
  },60);
}
async function buildEnsembleResult(model,p,c,signal,param){
  const ensemble=await fetchEnsemble(model,p.latitude,p.longitude,signal,param);ensemble.stats=stats(ensemble);ensemble.main=null;ensemble.mainAligned=ensemble.times.map(function(){return null;});
  if(ensemble.rain)ensemble.rain.stats=stats(ensemble.rain,true);
  ensemble.climate=param.climate?climateSeries(c,p.latitude,p.longitude,ensemble.times):{point:null,values:ensemble.times.map(function(){return null;})};return ensemble;
}
function ensureModelAxisControls(param,shared){
  const precip=positiveParam(param);
  MODELS.forEach(function(model){
    const card=document.querySelector('[data-t850-model="'+model.key+'"]');
    const head=card?.querySelector(".t850-model-head");
    if(!head)return;
    let group=head.querySelector(".t850-model-axis");
    if(!group){
      group=document.createElement("div");group.className="t850-model-axis";
      for(const key of ["min","max"]){
        const wrapper=document.createElement("label");
        wrapper.className="t850-axis-field t850-axis-"+key;
        wrapper.textContent=key==="min"?"Y min":"Y max";
        const input=document.createElement("input");
        input.type="number";input.inputMode="decimal";input.step="any";
        input.placeholder="Auto";input.dataset.bound=key;
        input.setAttribute("aria-label",model.label+" Y "+key);
        input.addEventListener("change",function(){
          const value=String(input.value).trim().replace(",",".");
          if(!axisOverrides[model.key])axisOverrides[model.key]={};
          if(value==="")delete axisOverrides[model.key][key];
          else{
            const parsed=Number(value);
            if(Number.isFinite(parsed))axisOverrides[model.key][key]=parsed;
          }
          if(lastPlace&&lastResults.length)renderAvailableResults(lastResults,lastPlace,climate,getParam());
        });
        wrapper.appendChild(input);group.appendChild(wrapper);
      }
      const note=document.createElement("div");note.className="t850-axis-note";note.setAttribute("role","status");
      group.appendChild(note);head.appendChild(group);
    }
    group.hidden=shared||displayMetric()!=="members";
    const minField=group.querySelector(".t850-axis-min");
    if(minField)minField.hidden=precip;
    group.querySelectorAll("input").forEach(function(input){
      input.value=axisOverrides[model.key]?.[input.dataset.bound]??"";
    });
  });
}
function modelAxisBounds(r,param,sharedBounds){
  if(sharedBounds)return sharedBounds;
  const automatic=commonBounds([r],param),override=axisOverrides[r.model.key]||{};
  if(displayMetric()!=="members")return automatic;
  const precip=param.kind.startsWith("precip");
  const min=(precip||displayMetric()==="prob")?0:Number.isFinite(override.min)?override.min:automatic.min;
  const max=Number.isFinite(override.max)?override.max:automatic.max;
  if(max<=min)return automatic;
  return {min,max};
}
function modelAxisNote(r,param,bounds,shared){
  const group=document.querySelector('[data-t850-model="'+r.model.key+'"] .t850-model-axis');
  const note=group?.querySelector(".t850-axis-note");
  if(!note)return;
  if(shared||displayMetric()!=="members"){note.textContent="";return;}
  const o=axisOverrides[r.model.key]||{};
  if(!Number.isFinite(o.max)&&!Number.isFinite(o.min)){note.textContent="";return;}
  const values=[];
  [...r.allMembers,r.mainAligned||[]].forEach(function(arr){
    arr.forEach(function(v){if(Number.isFinite(v))values.push(v);});
  });
  const outside=values.filter(function(v){return v<bounds.min||v>bounds.max;}).length;
  if(outside){
    const fullMax=Math.max(...values),fullMin=Math.min(...values);
    note.textContent=outside+" Werte außerhalb der Achse (Datenbereich "+fmtValue(fullMin,param)+" bis "+fmtValue(fullMax,param)+").";
    note.classList.add("warn");
  }else{
    note.textContent="";note.classList.remove("warn");
  }
}
function renderAvailableResults(good,p,c,param){
  if(!good.length)return;
  const shared=el("t850YAxisMode")?.value==="shared";
  const sharedBounds=shared?commonBounds(good,param):null;
  const sharedRain=shared&&param.combined?rainBoundsFor(good,false):null;
  ensureModelAxisControls(param,shared);
  good.forEach(function(r){
    // Automatische Y-Skala wird ausschließlich aus diesem Modell berechnet.
    // Optional lassen sich die Grenzen modellweise manuell eingeben.
    const bounds=modelAxisBounds(r,param,sharedBounds);
    modelChart(r,bounds,param,sharedRain);modelAxisNote(r,param,bounds,shared);
  });
  comparisonChart(good,comparisonBounds(good,param,p.latitude,p.longitude,c),p.latitude,p.longitude,c,param);
  renderPlace(p,param.climate?gridPoint(c,p.latitude,p.longitude):null,param);applyPanelView();
}
function updateModelMeta(r,param){
  if(r.deterministicFallback){setMeta(r.model,"EPS-T850 liefert aktuell keine gültigen Werte · zeige ICON-EU Hauptlauf als Fallback · "+fmtTime(r.times[0])+" bis "+fmtTime(r.times[r.times.length-1])+(r.climate&&r.climate.point?" · Klima geladen":""),"warn");return;}
  const controlText=r.control&&hasFiniteSeries(r.control)?"inkl. Kontrolllauf":"ohne separaten Kontrolllauf",climateText=param.climate?(r.climate&&r.climate.point?" · Klima geladen":" · Klima fehlt"):"";
  setMeta(r.model,r.ensembleCount+" ENS · "+controlText+" · "+fmtTime(r.times[0])+" bis "+fmtTime(r.times[r.times.length-1])+" · Horizont "+r.model.forecastDays+" Tage"+climateText+(param.combined?(r.rain?" · RR 6 h geladen":" · RR 6 h nicht verfügbar"):""),param.combined&&!r.rain?"warn":"ok");
}
async function enrichWithRunInfo(r,p,c,good,signal,param){
  const m=r.model;if(r.deterministicFallback){const mainMeta=await fetchModelMeta(m.mainMeta,signal);if(signal.aborted)return;setRun(m,"EPS T850: derzeit nicht verfügbar · Hauptlauf: "+(mainMeta?fmtRun(mainMeta.run)+" · "+m.mainLabel:"neueste verfügbare ICON-EU-Ausgabe"));return;}
  const [ensMeta,mainMeta]=await Promise.all([fetchModelMeta(m.ensembleMeta,signal),fetchModelMeta(m.mainMeta,signal)]);if(signal.aborted)return;
  const ensembleText=ensMeta?fmtRun(ensMeta.run):"neueste verfügbare Ausgabe";setRun(m,"Ensemble: "+ensembleText+" · Hauptlauf wird geladen …");let main=null;
  if(mainMeta&&mainMeta.run){try{main=await fetchMainRunForCycle(m,mainMeta.run,p.latitude,p.longitude,signal,param);}catch(e){if(e.name==="AbortError")throw e;console.warn(m.label+" Hauptlauf",e);}}
  if(signal.aborted)return;r.main=main;r.mainAligned=main?alignSeries(main,r.times):r.times.map(function(){return null;});r.mainRainAligned=main?.rain?alignSeries(main.rain,r.times):null;renderAvailableResults(good,p,c,param);setRun(m,"Ensemble: "+ensembleText+" · Hauptlauf: "+(main?fmtRun(main.run)+" · "+m.mainLabel:"nicht verfügbar"));
}
function updateParameterHeader(param){
  const metric=el("t850Metric");if(metric){
    metric.disabled=false;
    const probability=displayMetric()==="prob";
    for(const id of ["t850Threshold","t850ThresholdDirection"]){const input=el(id);if(input)input.disabled=!probability;}
    const label=el("t850ThresholdLabel");if(label)label.textContent=param.combined?temperatureLabel(param)+"-Schwelle [°C]":"Schwelle ["+param.unit+"]";
    const rainGroup=el("t850RainThresholdGroup");if(rainGroup)rainGroup.hidden=!param.combined||!probability;
  }
  const node=el("ensembleParameterStatus");if(node)node.textContent=param.label+" · 4 Modelle · voller Modellhorizont · Hauptlauf"+(param.combined?" · gestrichelt/punktiert: Niederschlag (rechte Achse)":"")+(param.climate?" · ERA5 1991–2020":"")+" · Y-Achse pro Modell anpassbar";
  const title=el("ensembleComparisonTitle");if(title)title.textContent=(displayMetric()==="prob"?"Modellvergleich · Wahrscheinlichkeit":displayMetric()==="spread"?"Modellvergleich · Spread":"Vergleich der Ensemble-Mittel")+" · "+param.label;
  const climateLegend=el("ensembleClimateLegend");if(climateLegend)climateLegend.hidden=!param.climate||displayMetric()!=="members";
}
async function load(q,opts){
  opts=opts||{};q=String(q||"").trim();if(q.length<2){setStatus("Bitte einen Ort eingeben.","warn");return;}
  const param=getParam();updateParameterHeader(param);if(aborter)aborter.abort();Object.values(charts).forEach(chart=>chart.destroy());charts={};if(comparison)comparison.destroy();comparison=null;aborter=new AbortController();const signal=aborter.signal;lastResults=[];axisOverrides={};
  const panelSelect=el("t850PanelSelect");if(panelSelect&&opts.resetPanel!==false)panelSelect.value="";applyPanelView();setBusy(true);setStatus("Ort wird gesucht; GFS/GEFS "+param.short+" wird zuerst geladen …","info");
  MODELS.forEach(function(m){setRun(m,"Ensemble-Lauf wird bestimmt … · Hauptlauf folgt");setMeta(m,m.key==="gefs"?"GFS/GEFS wird geladen …":"wartet auf GFS-Startansicht …");});
  try{
    const p=await resolvePlace(q,signal);lastPlace=p;const c=param.climate?await loadClimate().catch(function(e){console.warn(e);return null;}):null,good=[],defaultModel=MODELS.find(function(m){return m.key==="gefs";})||MODELS[0];
    try{const first=await buildEnsembleResult(defaultModel,p,c,signal,param);if(signal.aborted)return;good.push(first);lastResults=good;updateModelMeta(first,param);setRun(first.model,"Ensemble: neueste verfügbare Ausgabe · Hauptlauf wird ergänzt …");renderAvailableResults(good,p,c,param);setStatus("GFS/GEFS "+param.short+" ist geladen. ECMWF, AIFS und ICON werden im Hintergrund ergänzt.","ok");setBusy(false);void enrichWithRunInfo(first,p,c,good,signal,param).catch(function(e){if(e.name!=="AbortError")console.warn(first.model.label+" Laufinfo",e);});}
    catch(e){if(e.name==="AbortError")throw e;setRun(defaultModel,"Ensemble derzeit nicht darstellbar");setMeta(defaultModel,e.message,"error");setStatus("GFS/GEFS konnte für "+param.short+" nicht geladen werden; die übrigen Modelle werden trotzdem versucht.","warn");setBusy(false);}
    const others=MODELS.filter(function(m){return m.key!==defaultModel.key;});
    void Promise.allSettled(others.map(async function(m){try{const r=await buildEnsembleResult(m,p,c,signal,param);if(signal.aborted)return;good.push(r);lastResults=good;updateModelMeta(r,param);setRun(r.model,"Ensemble: neueste verfügbare Ausgabe · Hauptlauf wird ergänzt …");renderAvailableResults(good,p,c,param);void enrichWithRunInfo(r,p,c,good,signal,param).catch(function(e){if(e.name!=="AbortError")console.warn(r.model.label+" Laufinfo",e);});}catch(e){if(e.name==="AbortError")throw e;setRun(m,"Ensemble derzeit nicht darstellbar");setMeta(m,e.message,"error");}})).then(function(){
      if(signal.aborted)return;const ensembleCount=good.filter(function(r){return !r.deterministicFallback;}).length,hasIconFallback=good.some(function(r){return r.deterministicFallback;}),missing=MODELS.length-good.length;
      setStatus(ensembleCount+"/4 Ensemblemodelle mit gültigem "+param.short+" geladen"+(hasIconFallback?" · ICON-EU wird bei T850 ersatzweise als Hauptlauf gezeigt":"")+(missing?" · "+missing+" Modell(e) ohne Darstellung":"")+". Standardansicht bleibt GFS; weitere Panels können oben ausgewählt werden.",(hasIconFallback||missing)?"warn":"ok");
    });
  }catch(e){if(e.name!=="AbortError"){console.error("Ensembles",e);setStatus(e.message||String(e),"error");lastPlace=null;}}finally{if(!signal.aborted)setBusy(false);}
}
function resetZoom(){Object.values(charts).forEach(function(c){if(c.resetZoom)c.resetZoom();});if(comparison&&comparison.resetZoom)comparison.resetZoom();}
function filename(ext){
  const view=el("t850PanelSelect")?.value||"gefs",param=getParam();
  return "Ensembles_"+param.key+"_"+view+"_"+String(lastPlace&&lastPlace.name||"Ort").replace(/[^a-z0-9äöüß_-]+/gi,"_")+"."+ext;
}
function exportMetadata(){
  const param=getParam(),metric=displayMetric();
  const view=el("t850PanelSelect")?.value||"gefs";
  const model=MODELS.find(function(m){return m.key===view;});
  const place=lastPlace?placeLabel(lastPlace):String(el("t850LocationInput")?.value||"–").trim();
  const rows=[
    "Ort: "+place,
    "Parameter: "+param.label+" ["+(param.combined?"°C / mm":param.unit)+"]"
  ];
  if(metric==="prob"){
    const value=Number(el("t850Threshold")?.value||0);
    const threshold=Number.isFinite(value)?value.toLocaleString("de-DE",{maximumFractionDigits:3}):"–";
    const comparator=el("t850ThresholdDirection")?.value==="below"?"≤":"≥";
    rows.push("Auswertung: Schwellenwert-Wahrscheinlichkeit");
    rows.push("Schwellenwert: "+(param.combined?thresholdLabel(false):param.label+" "+comparator+" "+threshold+" "+param.unit));
    if(param.combined)rows.push("Schwellenwert: "+thresholdLabel(true)+" · separate Einzelwahrscheinlichkeiten");
  }else if(metric==="spread"){
    rows.push("Auswertung: Ensemble-Spread (Standardabweichung)");
  }else{
    rows.push("Auswertung: "+(classicStyle()?"Classic · farbige Einzelmember, Mittelwert und Perzentile": "Ensemble-Member, Mittelwert und Perzentile")+(param.combined?" · gestrichelt/punktiert: Niederschlag 6 h (rechts)":""));
  }
  rows.push("Ansicht: "+(view==="four"?"4er-Tafel und Modellvergleich":model?.label||"GFS / GEFS"));
  // Match the site-wide PNG/PDF provenance conventions; preserve all plotted
  // member series, their legend and independent model time axes.
  rows.push("Zeitachse: UTC (Z) · exakter Prognosezeitpunkt siehe Diagramm");
  rows.push("Quelle: Open-Meteo Ensemble API / zugrunde liegende Wettermodelle");
  rows.push("Erstellt: "+new Date().toLocaleString("de-DE")+
    " · Climate Dashboard Deutschland · Werte und Einheiten unverändert");
  return rows;
}
function wrapExportLine(ctx,text,maxWidth){
  const words=String(text).split(/\s+/),out=[];
  let line="";
  for(const word of words){
    const candidate=line?line+" "+word:word;
    if(line&&ctx.measureText(candidate).width>maxWidth){
      out.push(line);line=word;
    }else{line=candidate;}
  }
  if(line)out.push(line);
  return out;
}
function withExportHeader(source){
  // Fixed 2x export scale; never derive text size from the mobile viewport.
  const scale=2;
  const padding=20*scale,availableWidth=Math.max(1,source.width-2*padding);
  const measure=document.createElement("canvas").getContext("2d");
  if(!measure)return source;
  measure.font="700 "+(24*scale)+"px Arial, sans-serif";
  const titleLines=wrapExportLine(measure,"Ensemblevorhersage",availableWidth);
  measure.font=(15*scale)+"px Arial, sans-serif";
  const bodyLines=exportMetadata().flatMap(function(row){return wrapExportLine(measure,row,availableWidth);});
  const titleHeight=29*scale,lineHeight=21*scale;
  const headerHeight=Math.ceil(16*scale+titleLines.length*titleHeight+9*scale+bodyLines.length*lineHeight+18*scale);
  const combined=document.createElement("canvas");
  combined.width=source.width;combined.height=source.height+headerHeight;
  const ctx=combined.getContext("2d");
  if(!ctx)return source;
  ctx.fillStyle="#ffffff";ctx.fillRect(0,0,combined.width,combined.height);
  let y=padding;
  ctx.textBaseline="top";ctx.fillStyle="#172033";ctx.font="700 "+(24*scale)+"px Arial, sans-serif";
  titleLines.forEach(function(line){ctx.fillText(line,padding,y);y+=titleHeight;});
  y+=9*scale;ctx.fillStyle="#475569";ctx.font=(15*scale)+"px Arial, sans-serif";
  bodyLines.forEach(function(line){ctx.fillText(line,padding,y);y+=lineHeight;});
  ctx.strokeStyle="#cbd5e1";ctx.lineWidth=Math.max(1,scale);
  ctx.beginPath();ctx.moveTo(padding,headerHeight-8*scale);ctx.lineTo(source.width-padding,headerHeight-8*scale);ctx.stroke();
  ctx.drawImage(source,0,headerHeight);
  return combined;
}
async function exportCanvas(){
  const captured=renderDesktopPng();
  return withExportHeader(captured);
}
// Use the same forecast series as the live chart, but render into fixed-size
// detached canvases; neither viewport, devicePixelRatio nor page CSS is involved.
function pngExportLayout(view){
  const width=1600,pad=20,gap=20;
  if(view!=="four")return {width,height:760,panels:[{key:view,x:pad,y:pad,w:1560,h:720}]};
  const w=(width-2*pad-gap)/2,h=435;
  const panels=MODELS.map((m,i)=>({key:m.key,x:pad+(i%2)*(w+gap),y:pad+Math.floor(i/2)*(h+gap),w,h}));
  panels.push({key:"comparison",x:pad,y:pad+2*(h+gap),w:width-2*pad,h:455});
  return {width,height:panels.at(-1).y+panels.at(-1).h+pad,panels};
}
function pngChartConfig(chart,param,classic,single){
  const copy=chart.data.datasets.map((ds,i)=>({...ds,data:(ds.data||[]).map(v=>v&&typeof v==="object"?{...v}:v),hidden:!chart.isDatasetVisible(i)}));
  const scale=chart.scales;
  const bounds={min:scale.y.min,max:scale.y.max};
  const rainBounds=scale.yRain?{min:scale.yRain.min,max:scale.yRain.max}:null;
  const opts=options(bounds,metricParam(param),rainBounds,classic);
  opts.responsive=false;opts.devicePixelRatio=2;opts.events=[];opts.animation=false;
  opts.plugins.zoom=false;opts.plugins.tooltip=false;
  opts.plugins.legend.position=classic&&single?"left":"bottom";
  // Respect the active zoom and both axis limits without mutating the live chart.
  if(chart.isZoomedOrPanned?.()&&Number.isFinite(scale.x?.min)&&Number.isFinite(scale.x?.max)){
    opts.scales.x.min=scale.x.min;opts.scales.x.max=scale.x.max;
  }
  if(rainBounds)opts.scales.yRain.min=rainBounds.min;
  if(!classic){
    opts.plugins.legend.labels.color="#334155";
    for(const axis of Object.values(opts.scales)){
      axis.ticks={...axis.ticks,color:"#334155"};
      if(axis.title)axis.title={...axis.title,color:"#334155"};
      axis.grid={...axis.grid,color:"rgba(100,116,139,.18)"};
      axis.border={...axis.border,color:"#94a3b8"};
    }
  }
  return {type:"line",data:{labels:[...chart.data.labels],datasets:copy},options:opts,plugins:classic?[classicBackground]:[]};
}
function renderDesktopPng(){
  const view=el("t850PanelSelect")?.value||"gefs",layout=pngExportLayout(view),scale=2,param=getParam(),classic=classicStyle();
  const available=layout.panels.some(p=>(p.key==="comparison"?comparison:charts[p.key])?.data?.datasets?.length);
  if(!available)throw Error("Für die gewählte Ansicht sind noch keine gültigen Ensemblekurven geladen.");
  const out=document.createElement("canvas");out.width=layout.width*scale;out.height=layout.height*scale;
  const ctx=out.getContext("2d");if(!ctx)throw Error("PNG-Zeichenfläche nicht verfügbar.");
  ctx.scale(scale,scale);ctx.fillStyle="#ffffff";ctx.fillRect(0,0,layout.width,layout.height);
  ctx.textBaseline="top";
  for(const p of layout.panels){
    const model=MODELS.find(m=>m.key===p.key),chart=p.key==="comparison"?comparison:charts[p.key];
    const title=model?.label||((displayMetric()==="members"?"Ensemble-Mittel":displayMetric()==="prob"?"Wahrscheinlichkeit":"Spread")+" · Modellvergleich");
    ctx.strokeStyle="#cbd5e1";ctx.lineWidth=1;ctx.strokeRect(p.x,p.y,p.w,p.h);
    ctx.fillStyle="#172033";ctx.font="700 19px Arial, sans-serif";ctx.fillText(title,p.x+12,p.y+10);
    ctx.font="12px Arial, sans-serif";ctx.fillStyle="#475569";
    const lines=model?[el(model.run)?.textContent,el(model.meta)?.textContent].filter(Boolean).flatMap(t=>wrapExportLine(ctx,t,p.w-24)):[];
    lines.forEach((t,i)=>ctx.fillText(t,p.x+12,p.y+35+i*15));
    const header=Math.max(42,42+lines.length*15),cw=p.w-24,ch=p.h-header-12;
    if(!chart?.data?.datasets?.length){ctx.fillText("Keine gültigen Prognosedaten geladen.",p.x+12,p.y+header);continue;}
    const canvas=document.createElement("canvas");canvas.width=cw;canvas.height=ch;
    let rendered;
    try{
      rendered=new Chart(canvas,pngChartConfig(chart,param,classic,view!=="four"));
      ctx.drawImage(canvas,p.x+12,p.y+header,cw,ch);
    }finally{
      rendered?.destroy();
      canvas.width=0;canvas.height=0;
    }
  }
  return out;
}
function saveBlob(blob,name){const u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(u);},1000);}
async function png(){try{const c=await exportCanvas();c.toBlob(function(b){if(b)saveBlob(b,filename("png"));},"image/png");}catch(e){alert("PNG konnte nicht erstellt werden: "+e.message);}}
let t850VectorPromise=null;
function ensureT850Vectors(){
  if(window.T850VectorExport)return Promise.resolve(window.T850VectorExport);
  if(!t850VectorPromise)t850VectorPromise=new Promise(function(resolve,reject){
    const script=document.createElement("script");
    script.src="t850_vector_export.js?v=20261125-combined-metrics-v1";
    script.async=true;
    script.onload=function(){
      if(window.T850VectorExport)resolve(window.T850VectorExport);
      else reject(Error("Vektormodul nicht verfügbar."));
    };
    script.onerror=function(){reject(Error("T850-Vektormodul konnte nicht geladen werden."));};
    document.head.appendChild(script);
  }).catch(function(error){t850VectorPromise=null;throw error;});
  return t850VectorPromise;
}
function vectorScenes(exporter){
  const view=el("t850PanelSelect")?.value||"gefs";
  const options=view==="four"?MODELS.map(function(m){return {key:m.key,title:m.label};}):
    [{key:view,title:MODELS.find(function(m){return m.key===view;})?.label||view}];
  if(view==="four")options.push({key:"comparison",title:(displayMetric()==="members"?"Ensemble-Mittel":displayMetric()==="prob"?"Wahrscheinlichkeit":"Spread")+" · Modellvergleich"});
  const valid=new Set(lastResults.map(function(r){return r.model.key;}));
  const metadata=exportMetadata();
  const scenes=[];
  options.forEach(function(item){
    if(item.key!=="comparison"&&!valid.has(item.key))return;
    const chart=item.key==="comparison"?comparison:charts[item.key];
    if(!chart||!chart.data?.datasets?.length)return;
    try{
      scenes.push(exporter.buildScene(chart,{
        title:item.title,model:item.key,axis:metricParam(getParam()).axis,metadata:metadata,classic:classicStyle(),rightAxis:getParam().combined?rainMetricParam().axis:""
      }));
    }catch(error){console.warn("T850-Vektorexport: ",item.key,error);}
  });
  if(!scenes.length)throw Error("Für die gewählte Ansicht sind noch keine gültigen Ensemblekurven geladen.");
  return scenes;
}
async function pdf(){
  try{
    const exporter=await ensureT850Vectors(),J=window.jspdf?.jsPDF;
    if(!J)throw Error("jsPDF ist nicht geladen.");
    const scenes=vectorScenes(exporter);
    const doc=new J({orientation:"landscape",unit:"mm",format:"a3"});
    scenes.forEach(function(scene,i){
      if(i)doc.addPage("a3","landscape");
      exporter.drawPdf(doc,scene);
    });
    doc.save(filename("pdf"));
  }catch(error){alert("Vektor-PDF konnte nicht erstellt werden: "+error.message);}
}
async function svg(){
  try{
    const exporter=await ensureT850Vectors();
    exporter.saveSvg(vectorScenes(exporter),filename("svg"));
  }catch(error){alert("SVG konnte nicht erstellt werden: "+error.message);}
}
function mount(){
  if(mounted){applyPanelView();setTimeout(function(){Object.values(charts).forEach(function(c){c.resize();});if(comparison)comparison.resize();},40);return;}
  const form=el("t850SearchForm"),input=el("t850LocationInput"),view=el("t850PanelSelect"),paramSelect=el("t850ParamSelect");if(!form||!input)return;mounted=true;
  form.addEventListener("submit",function(e){e.preventDefault();load(input.value,{resetPanel:true});});
  // Offer independently editable vectors without changing the screenshot PNG.
  const pdfButton=el("t850PdfDownload");
  if(pdfButton){
    pdfButton.textContent="PDF (Vektor)";
    pdfButton.title="Echte Vektorpfade; in der 4er-Ansicht eine A3-Seite je verfügbarer Grafik";
    let svgButton=el("t850SvgDownload");
    if(!svgButton){
      svgButton=document.createElement("button");svgButton.id="t850SvgDownload";
      svgButton.type="button";svgButton.textContent="SVG (Vektorebenen)";
      svgButton.title="Benannte Ebenen für jede Kurve; für Illustrator und After Effects geeignet";
      svgButton.disabled=!lastPlace;
      pdfButton.insertAdjacentElement("afterend",svgButton);
    }
    svgButton.addEventListener("click",svg);
  }
  el("t850ResetZoom")?.addEventListener("click",resetZoom);el("t850PngDownload")?.addEventListener("click",png);pdfButton?.addEventListener("click",pdf);view?.addEventListener("change",applyPanelView);
  // Achsenwahl ohne neue API-Abfrage: vorhandene Ensemble-Daten neu zeichnen.
  const viewGroup=view?.closest(".control-group");
  if(viewGroup&&!el("t850YAxisMode")){
    const group=document.createElement("div");group.className="control-group t850-axis-control";
    const label=document.createElement("label");label.htmlFor="t850YAxisMode";label.textContent="Y-Achse";
    const select=document.createElement("select");select.id="t850YAxisMode";
    [{value:"individual",text:"Automatisch je Modell"},{value:"shared",text:"Gleiche Skala für alle"}].forEach(function(item){
      const option=document.createElement("option");option.value=item.value;option.textContent=item.text;select.appendChild(option);
    });
    group.appendChild(label);group.appendChild(select);viewGroup.insertAdjacentElement("afterend",group);
    select.addEventListener("change",function(){
      if(lastPlace&&lastResults.length)renderAvailableResults(lastResults,lastPlace,climate,getParam());
    });
  }
  if(viewGroup&&!el("t850StyleSelect")){
    const group=document.createElement("div");group.className="control-group";group.innerHTML='<label for="t850StyleSelect">Diagrammstil</label><select id="t850StyleSelect"><option value="modern">Modern (Standard)</option><option value="classic">Classic (schwarz · farbige Member)</option></select>';
    viewGroup.insertAdjacentElement("afterend",group);const picker=el("t850StyleSelect");
    try{picker.value=localStorage.getItem("climateDashboardEnsembleStyle")==="classic"?"classic":"modern";}catch(e){}
    picker.addEventListener("change",()=>{try{localStorage.setItem("climateDashboardEnsembleStyle",picker.value);}catch(e){}if(lastPlace&&lastResults.length)renderAvailableResults(lastResults,lastPlace,climate,getParam());});
  }
  if(paramSelect){const original=paramSelect.value;paramSelect.innerHTML="";const groups=new Map();for(const p of Object.values(PARAMS)){const group=["t850","t850Precip","t2m","t2mPrecip","tmax","tmin","dew2","t925","t700","t500"].includes(p.key)?"Temperatur & Taupunkt":["rh2","rh850","clow","cmid","chigh"].includes(p.key)?"Feuchte & Wolken":["precip6","precip24","precipCum","snow","snowdepth"].includes(p.key)?"Niederschlag & Schnee":["wind","gust","mslp","z500"].includes(p.key)?"Wind & Druck":"Konvektion & Dynamik";if(!groups.has(group)){const opt=document.createElement("optgroup");opt.label=group;groups.set(group,opt);paramSelect.appendChild(opt);}const option=document.createElement("option");option.value=p.key;option.textContent=p.label;groups.get(group).appendChild(option);}paramSelect.value=PARAMS[original]?original:"t850";}
  if(!el("t850Metric")){const container=document.createElement("div");container.className="control-group";container.innerHTML='<label for="t850Metric">Ensemble-Auswertung</label><select id="t850Metric"><option value="members">Member & Perzentile</option><option value="spread">Spread (Standardabweichung)</option><option value="prob">Schwellenwert-Wahrscheinlichkeit</option></select><label id="t850ThresholdLabel" for="t850Threshold">Schwelle</label><input type="number" id="t850Threshold" value="0" step="any" style="width:82px"><select id="t850ThresholdDirection" aria-label="Schwellenwert-Richtung"><option value="above">≥</option><option value="below">≤</option></select><div id="t850RainThresholdGroup" hidden><label for="t850RainThreshold">Niederschlagsschwelle [mm/6 h]</label><input type="number" id="t850RainThreshold" value="5" min="0" step="any" style="width:82px"><select id="t850RainThresholdDirection" aria-label="Niederschlagsschwellenwert-Richtung"><option value="above">≥</option><option value="below">≤</option></select></div>';paramSelect.closest(".control-group").insertAdjacentElement("afterend",container);const redraw=function(){const p=getParam();updateParameterHeader(p);lastResults.forEach(function(r){r.stats=stats(r);if(r.rain)r.rain.stats=stats(r.rain,true);});if(lastPlace&&lastResults.length)renderAvailableResults(lastResults,lastPlace,climate,p);};["t850Metric","t850Threshold","t850ThresholdDirection","t850RainThreshold","t850RainThresholdDirection"].forEach(function(id){el(id)?.addEventListener("change",redraw);});}
  paramSelect?.addEventListener("change",function(){updateParameterHeader(getParam());if(String(input.value||"").trim().length>=2)load(input.value,{resetPanel:false});});
  updateParameterHeader(getParam());applyPanelView();setStatus("Ort eingeben und „Ensembles laden“ wählen. Danach wird zuerst GFS/GEFS groß gezeigt; Parameter und weitere Panels kannst du oben wechseln.","info");
}
window.mountT850Ensembles=mount;
document.addEventListener("click",function(e){
  const b=e.target.closest&&e.target.closest(".tab-button");
  if(b&&String(b.getAttribute("onclick")||"").includes("switchTab('t850-ensembles')"))setTimeout(mount,0);
});
function watchPanelActivation(){
  const p=el("t850-ensembles");if(!p)return;
  const activate=function(){if(p.classList.contains("active"))mount();};
  activate();
  const observer=new MutationObserver(activate);
  observer.observe(p,{attributes:true,attributeFilter:["class"]});
}
if(document.readyState==="loading"){
  document.addEventListener("DOMContentLoaded",watchPanelActivation);
}else{
  watchPanelActivation();
}
})();