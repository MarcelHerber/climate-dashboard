// Protected, same-origin broadcast studio. The worker serves the HTML only after authentication.
export function sendegrafikenPage() {
  return String.raw`<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow,noarchive"><title>Sendegrafiken · Climate Dashboard</title><style>:root{color-scheme:dark;font:16px system-ui;background:#0b1828;color:#edf5fc}
*{box-sizing:border-box}
body{margin:0}
header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:18px 4%;background:#13263b;border-bottom:1px solid #344d64}
nav{display:flex;gap:16px;flex-wrap:wrap;align-items:center}
a{color:#a7d6fa}
main{max-width:1450px;margin:auto;padding:28px 4%}
h1{margin:6px 0}
p{color:#c2d5e5;line-height:1.5}
.toolbar{display:flex;flex-wrap:wrap;align-items:end;gap:14px;padding:18px;background:#172b40;border:1px solid #344d64;border-radius:12px}
label{display:flex;flex-direction:column;gap:7px;font-size:13px;font-weight:650}
select,input,button{font:inherit;color:#f4f8fc;background:#0e2032;border:1px solid #4d6980;border-radius:7px;padding:10px}
input{width:100px}
button{background:#245b81;font-weight:700;cursor:pointer}
button:disabled{opacity:.45;cursor:default}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(520px,100%),1fr));gap:20px;margin-top:20px}
.card{background:#13263b;border:1px solid #344d64;border-radius:12px;padding:12px}
canvas{width:100%;height:auto;display:block;margin:10px 0}
h2{font-size:19px;margin:6px 0}
.status{min-height:1.7em;font-size:14px;color:#b8d5ee}
.actions{display:flex;align-items:end;flex-wrap:wrap;gap:12px;margin:15px 0}
small{color:#a5bdd0}
@media(max-width:600px){header{flex-wrap:wrap}
main{padding:18px 12px}
}
label,.card{min-width:0}
select,label,button{max-width:100%}
select{overflow:hidden;text-overflow:ellipsis}
#parameter{border-color:#75bfdf;font-weight:700}
#description{max-width:85ch}
.status{overflow-wrap:anywhere}
button:not(:disabled):hover{background:#336f9b}
.axis-controls{gap:9px}
.card canvas{aspect-ratio:16/9}
[hidden]{display:none!important}
.year-controls{display:flex;align-items:end;gap:12px;flex-wrap:wrap}
.year-controls label{max-width:100%}
#month{font-weight:700}
</style></head>
<body>
<header><strong>CLIMATE DASHBOARD · PRIVAT</strong>
<nav><a href="/">Alpenwetter</a><a href="/wolkenlabor">Wolkenlabor</a><form action="/logout" method="POST">
<button>Abmelden</button></form></nav></header>
<main>
<h1>Sendegrafiken · Monats- und Jahresbilanz</h1>
<p id="description"></p>
<div class="toolbar">
<label>Messgröße<select id="parameter"><option value="temp">Temperatur</option><option value="rain">Niederschlag</option><option value="sun">Sonnenschein</option></select></label>
<label>Sendung<select id="group"></select></label>
<label>Gebiet<select id="area"></select></label>
<label>Zeitraum<select id="month"><option value="year">Ganzes Jahr</option></select></label>
<label id="yearField">Jahr<input id="year" type="number" min="1991"></label>
<label id="reviewField" hidden>Jahr<input type="number" value="2026" readonly aria-label="Jahresrückblick 2026"></label>
<label id="barRangeField" hidden>Jahresbalken<select id="barRange"><option value="all">Seit Messbeginn</option><option value="custom">Eigenes Startjahr</option></select></label>
<label id="firstField">Startjahr<input id="first" type="number" min="1881" value="1991"></label>
<label>Referenzperiode<select id="reference"><option value="1991-2020">1991–2020</option><option value="1961-1990">1961–1990</option></select></label>
<label>Historischer Vergleich<select id="metric"><option value="anomaly">Abweichung</option><option value="absolute">Absolute Temperatur</option></select></label>
<button id="reload">Daten aktualisieren</button></div>
<p id="status" class="status" role="status">Daten werden geladen …</p>
<div class="actions">
<label>PNG-Auflösung<select id="resolution"><option value="1920">Full-HD · 1920 × 1080</option><option value="3840">4K · 3840 × 2160</option></select></label>
<label>Differenzflächen<select id="differenceFill"><option value="on">Rot / Blau</option><option value="off">Ohne Füllung</option></select></label>
<label>Hintergrund<select id="background"><option value="auto">Automatisch (Verlauf hell)</option><option value="light">Hell</option><option value="dark">Dunkel</option><option value="transparent">Transparent</option></select></label>
<label>ZIP-Format<select id="batchFormat"><option value="svg">SVG (Ebenen)</option><option value="pdf">PDF (Vektor)</option><option value="png">PNG</option><option value="all">SVG + PDF + PNG</option></select></label>
<label>Sammeldownload<select id="batchScope"><option value="group">Ausgewählte Sendung</option><option value="all">Alle sechs Sendungen</option><option value="states-monthly">Alle 16 Bundesländer · nur Monatsabweichungen</option></select></label>
<button id="zip" disabled>ZIP herunterladen</button></div>
<div class="charts">
<section class="card">
<h2 id="barTitle">1 · Historischer Vergleich</h2>
<div class="actions axis-controls" aria-label="Achsen einstellen">
<label>Y-Achse · Schritt<select id="barAxisYStep"></select></label>
<label>Y-Achse · Minimum<input id="barAxisYMin" type="number" step="0.5" placeholder="Auto"></label>
<label>Y-Achse · Maximum<input id="barAxisYMax" type="number" step="0.5" placeholder="Auto"></label>
<label>X-Achse · Beschriftung<select id="barAxisXStep"><option value="auto">Automatisch</option><option value="1">Jedes Jahr</option><option value="2">Alle 2 Jahre</option><option value="5" selected>Alle 5 Jahre</option><option value="10">Alle 10 Jahre</option><option value="20">Alle 20 Jahre</option></select></label>
<button id="barAxisAxisReset" type="button">Achsen zurücksetzen</button></div>
<p class="status" id="barAxisAxisStatus" role="status"></p>
<canvas id="bars" aria-label="Historische Monatswerte"></canvas>
<button id="barDownload" disabled>PNG</button>
<button id="barSvg" disabled>SVG (Ebenen)</button>
<button id="barPdf" disabled>PDF (Vektor)</button></section>
<section class="card">
<h2 id="curveTitle">2 · Monatsverlauf</h2>
<div class="year-controls" id="yearControls" hidden>
<label>Auflösung<select id="yearStep"><option value="monthly">Monatswerte</option><option value="daily">Tageswerte · HYRAS</option></select></label>
</div>
<p id="dailyStatus" class="status"></p>
<canvas id="daily" aria-label="Tagesverlauf mit Klimamittel und GEFS-Prognose"></canvas>
<button id="dailyDownload" disabled>PNG</button>
<button id="dailySvg" disabled>SVG (Ebenen)</button>
<button id="dailyPdf" disabled>PDF (Vektor)</button></section>
<section class="card" style="grid-column:1/-1">
<h2>3 · Fortlaufende Monatsabweichungen</h2>
<div class="actions">
<label>Zeitraum<select id="chronRange"><option value="12">Letzte 12 Monate</option><option value="24">Letzte 24 Monate</option><option value="36">Letzte 36 Monate</option><option value="recent" selected>Seit Januar 2021</option><option value="all">Seit Archivbeginn</option><option value="custom">Eigenes Startjahr</option></select></label>
<label>Startjahr<input id="chronStart" type="number" min="1881" value="2021" disabled></label>
<label>Letzter Monat<select id="chronEnd"><option value="current">Aktueller Monat</option><option value="chosen">Oben gewählter Monat</option></select></label></div>
<div class="actions axis-controls" aria-label="Achsen einstellen">
<label>Y-Achse · Schritt<select id="chronAxisYStep"></select></label>
<label>Y-Achse · Minimum<input id="chronAxisYMin" type="number" step="0.5" placeholder="Auto"></label>
<label>Y-Achse · Maximum<input id="chronAxisYMax" type="number" step="0.5" placeholder="Auto"></label>
<label>X-Achse · Beschriftung<select id="chronAxisXStep"><option value="auto" selected>Automatisch</option><option value="1">Jedes Jahr</option><option value="2">Alle 2 Jahre</option><option value="5">Alle 5 Jahre</option><option value="10">Alle 10 Jahre</option><option value="20">Alle 20 Jahre</option></select></label>
<button id="chronAxisAxisReset" type="button">Achsen zurücksetzen</button></div>
<p class="status" id="chronAxisAxisStatus" role="status"></p>
<p id="chronStatus" class="status"></p>
<canvas id="chron" aria-label="Fortlaufende Monatsabweichungen"></canvas>
<button id="chronDownload" disabled>PNG</button>
<button id="chronSvg" disabled>SVG (Ebenen)</button>
<button id="chronPdf" disabled>PDF (Vektor)</button></section></div>
<p>
<small>Die gewählte Referenzperiode gilt für alle Grafiken und Downloads. Die Schraffur kennzeichnet vorläufige Werte. Monatsprognosen setzen vollständige Mess- und Prognosereihen bis Monatsende voraus. Berlin und Brandenburg verwenden im Archiv das gemeinsame DWD-Gebietsmittel, im Tagesverlauf eine flächengewichtete Näherung. Für Berlin, Bremen und Hamburg werden nur eigenständige Reihen verwendet. Beim Sonnenschein stehen dort Gebietswerte ab November 2026 zur Verfügung. Lücken bleiben offen. SVG enthält benannte Ebenen, PDF editierbare Vektorobjekte.</small></p></main>
<script>
function combineRbb(observations,climate,outlook){
  const area="Brandenburg/Berlin", a="Brandenburg",b="Berlin",w=29654,v=892;
  const finite=x=>typeof x==="number"&&Number.isFinite(x);
  const mix=(x,y)=>finite(x)&&finite(y)?(x*w+y*v)/(w+v):null;
  const arr=(x,y)=>Array.isArray(x)&&Array.isArray(y)?x.map((z,i)=>mix(z,y[i])):[];
  let obs=observations,clim=climate,fc=outlook;
  if(observations?.regions?.[a]&&observations?.regions?.[b])obs={...observations,regions:{...observations.regions,[area]:arr(observations.regions[a],observations.regions[b])}};
  if(climate?.regions?.[a]&&climate?.regions?.[b])clim={...climate,regions:{...climate.regions,[area]:Object.fromEntries(Object.entries(climate.regions[a]).map(([k,x])=>[k,mix(x,climate.regions[b][k])]))}};
  const x=outlook?.regions?.[a]?.periods?.month||outlook?.regions?.[a],y=outlook?.regions?.[b]?.periods?.month||outlook?.regions?.[b],g=x?.models?.gefs,h=y?.models?.gefs;
  if(x&&y&&x.observed_through&&x.observed_through===y.observed_through&&g&&h&&(g.run||g.retrieved_at)&&(g.run||g.retrieved_at)===(h.run||h.retrieved_at)&&g.forecast_from===h.forecast_from&&g.forecast_through&&h.forecast_through){
    const region={observed_through:x.observed_through,observed_running:arr(x.observed_running,y.observed_running),models:{gefs:{...g,forecast_through:g.forecast_through<h.forecast_through?g.forecast_through:h.forecast_through,stats:{mean:arr(g.stats?.mean,h.stats?.mean)}}}};
    fc={...outlook,regions:{...outlook.regions,[area]:region}};
  }
  return {observations:obs,climate:clim,outlook:fc};
}


const PARAMETERS = {
  temp: {name:"Temperatur", id:"tmean", unit:"°C", deltaUnit:"°C", daily:"HYRAS",
    positive:"Wärmer", negative:"Kälter", colors:["#e76b59","#64b4ef"], fill:"Rot / Blau",
    summary:"Monatsmittel", curve:"Temperaturverlauf", since:1881},
  rain: {name:"Niederschlag", id:"precipitation", unit:"l/m²", deltaUnit:"%", daily:"HYRAS",
    positive:"Zu nass", negative:"Zu trocken", colors:["#3fbd82","#c18957"], fill:"Grün / Braun",
    summary:"Monatssumme", curve:"Niederschlagssumme", since:1881},
  sun: {name:"Sonnenschein", id:"sunshine", unit:"h", deltaUnit:"%", daily:"DUETT",
    positive:"Sonniger", negative:"Sonnenärmer", colors:["#f5c34c","#819bc0"], fill:"Gold / Blaugrau",
    summary:"Sonnenstunden", curve:"Sonnenscheindauer", since:1951}
};
const isCity = area => ["Berlin","Hamburg","Bremen"].includes(area);
const pad = n => String(n).padStart(2,"0");
const monthKey = (y,m) => y+"-"+pad(m);
const monthAt = i => monthKey(Math.floor(i/12),i%12+1);
const validValue = (p,v) => Number.isFinite(v) && (p==="temp" || v>=0);
function anomaly(p,v,n) {
  if (!validValue(p,v) || !validValue(p,n) || (p!=="temp" && n===0)) return null;
  const delta = p==="temp" ? v-n : 100*(v-n)/n;
  return Math.abs(delta)<1e-8 ? 0 : delta;
}
function running(values) {
  let total=0;
  // A missing day invalidates all later totals, even when observations resume.
  return values.map(v => total = Number.isFinite(total) && Number.isFinite(v) ? total+v : null);
}
const referenceLabel = period => period.replace("-","–");
const referenceStart = period => Number(period.slice(0,4));
function dailyReference(p,data,reference="1991-2020") {
  const period=p==="temp"?data?.reference:data?.reference_period;
  if (period!==reference) throw Error("Tagesreferenz "+referenceLabel(reference)+" fehlt oder ist falsch");
  if (p==="temp") return data;
  const regions={}, totals={};
  for (const [month,entry] of Object.entries(data.months||{})) {
    const unit=p==="rain"?"mm":"h";
    for (const [region,series] of Object.entries(entry.regions||{})) {
      const byDay=regions[region]??={};
      const normals=totals[region]??={};
      normals[month]=series["official_month_total_"+unit];
      const values=series["daily_"+unit];
      entry.dates.forEach((day,i)=>{ byDay[day]=values?.[i]; });
    }
  }
  return {regions,totals};
}
function monthSeries(p,area,history,climate,observations,outlook,reference="1991-2020") {
  const start=referenceStart(reference);
  if (area==="Brandenburg/Berlin") ({observations,climate,outlook}=combineRbb(observations,climate,outlook));
  const byMonth=new Map(), byDay=new Map(), spec=PARAMETERS[p];
  for (const r of history) {
    if ((r.area||"Deutschland")===area && /^\d{4}-(0[1-9]|1[0-2])$/.test(r.date) && validValue(p,r[p])) byMonth.set(r.date,r[p]);
  }
  for (let i=0;i<(observations?.dates?.length||0);i++) {
    const v=observations.regions?.[area]?.[i];
    if (validValue(p,v)) byDay.set(observations.dates[i],v);
  }
  const normals=Array.from({length:12},(_,i)=>{
    // The DWD monthly table has no separate city-state rows. For sunshine,
    // use each city's official grid normal, never its parent region.
    if (isCity(area) && p==="sun") return climate?.totals?.[area]?.[pad(i+1)]??null;
    const values=Array.from({length:30},(_,j)=>byMonth.get(monthKey(start+j,i+1)));
    return values.every(Number.isFinite) ? values.reduce((x,y)=>x+y,0)/30 : null;
  });
  const source=isCity(area)?(p==="sun"?"DWD DUETT · ab Nov. 2026":"DWD HYRAS"):"DWD-Gebietsmittel";
  return {p,area,spec,byMonth,byDay,normals,climate,outlook,source,reference};
}
function monthDetail(series,year,month) {
  const {p,area,spec,byMonth,byDay,normals,climate,outlook,source}=series;
  const key=monthKey(year,month), count=new Date(Date.UTC(year,month,0)).getUTCDate();
  const dates=Array.from({length:count},(_,i)=>key+"-"+pad(i+1));
  const readings=dates.map(d=>byDay.get(d)??null);
  const reference=dates.map(d=>climate?.regions?.[area]?.[d.slice(5)]).map(v=>validValue(p,v)?v:null);
  const temp=p==="temp", obs=temp?readings:running(readings), clim=temp?reference:running(reference);
  const finite=Number.isFinite;
  let cut=-1;
  while (cut+1<count && finite(readings[cut+1])) cut++;
  const contiguous=readings.slice(cut+1).every(v=>v===null);
  const model=outlook?.regions?.[area]?.periods?.month||outlook?.regions?.[area];
  const g=model?.models?.gefs, axis=outlook?.periods?.month?.dates||outlook?.dates;
  const mcut=dates.indexOf(model?.observed_through), run=g?.run||g?.retrieved_at;
  const age=Date.now()-Date.parse(run||"");
  const fc=dates.map(()=>null);
  if (contiguous && cut>=0 && cut<count-1 && mcut>=0 && mcut<=cut &&
      Array.isArray(axis) && axis.length===count && axis.every((day,i)=>day===dates[i]) &&
      g?.forecast_from && g.forecast_from<=dates[mcut+1] && g.forecast_through &&
      age>=-3600000 && age<=48*3600000) {
    // GEFS publishes running means or totals. Rebase increments on newer
    // measurements so no overlapping forecast day is counted twice.
    for (let i=cut+1;i<count;i++) {
      const prev=i-1===mcut ? model.observed_running?.[i-1] : g.stats?.mean?.[i-1];
      const next=g.stats?.mean?.[i];
      if (!validValue(p,prev) || !validValue(p,next) || dates[i]>g.forecast_through) break;
      if (!temp && next<prev) break;
      fc[i]=temp ? (i+1)*next-i*prev : (i===cut+1?obs[cut]:fc[i-1])+(next-prev);
    }
  }
  const combined=obs.map((v,i)=>v??fc[i]);
  const complete=contiguous && cut>=0 && combined.every(finite);
  const official=byMonth.get(key), normal=normals[month-1];
  const value=official??(complete?(temp?combined.reduce((a,b)=>a+b,0)/count:combined.at(-1)):null);
  // City-state monthly archives are derived from complete daily data as well.
  // Finished, fully observed city months must not be hatched as forecasts.
  const provisional=!finite(official) && finite(value) && (!isCity(area) || fc.some(finite));
  return {reference:series.reference,area,p,spec,source,year,month,dates,obs,clim,fc,cut,complete,value,normal,provisional,
    run,hasForecast:fc.some(finite),gap:!contiguous};
}


function historical(series,year,month,first) {
  const d=monthDetail(series,year,month);
  const bars=Array.from({length:year-first+1},(_,i)=>({
    year:first+i,value:first+i===year?d.value:series.byMonth.get(monthKey(first+i,month))??null,
    provisional:first+i===year && d.provisional
  }));
  let rankText="";
  if (d.p==="temp" && Number.isFinite(d.value)) {
    for (let y=year-1;y>=1881;y--) {
      const past=series.byMonth.get(monthKey(y,month));
      if (!Number.isFinite(past)) break;
      if (past<=d.value) {
        rankText=y===year-1?"Vorjahr mindestens ebenso kalt":"Kältester "+MONTHS[month-1]+" seit "+y;
        break;
      }
    }
  }
  return {...d,bars,rankText,historicMissing:bars.filter(b=>b.year<year && !Number.isFinite(b.value)).length};
}
// Same aggregation as the regional dashboard. Never normalize a partial year
// by treating missing months as zero, including February in leap years.
function yearValue(p,year,values) {
  if (values.length!==12 || !Array.from(values).every(v=>validValue(p,v))) return null;
  if (p!=="temp") return values.reduce((a,b)=>a+b,0);
  let weighted=0,days=0;
  values.forEach((v,i)=>{
    const count=new Date(Date.UTC(year,i+1,0)).getUTCDate();
    weighted+=count*v;
    days+=count;
  });
  return weighted/days;
}

function yearReview(series,year,first,step="monthly") {
  const {p,area,spec,source,byMonth,normals}=series;
  const finite=Number.isFinite, temp=p==="temp";
  const months=Array.from({length:12},(_,i)=>monthDetail(series,year,i+1));
  const totals=new Map();
  for (const y of new Set([...byMonth.keys()].map(date=>Number(date.slice(0,4))))) {
    if (y>=year) continue;
    const values=Array.from({length:12},(_,i)=>byMonth.get(monthKey(y,i+1)));
    const total=yearValue(p,y,values);
    if (finite(total)) totals.set(y,total);
  }
  const refStart=referenceStart(series.reference);
  const ref=Array.from({length:30},(_,i)=>totals.get(refStart+i));
  const normal=ref.every(finite)?ref.reduce((a,b)=>a+b,0)/30:null;
  const values=months.map(d=>d.value);
  const value=yearValue(p,year,values);
  const forecastMonth=months.find(d=>d.provisional && d.hasForecast);
  const provisional=finite(value) && months.some(d=>d.provisional);
  const start=Math.max(first,Math.min(year,...totals.keys()));
  const bars=Array.from({length:year-start+1},(_,i)=>({
    year:start+i, value:start+i===year?value:totals.get(start+i)??null,
    provisional:start+i===year && provisional
  }));
  const common={
    reference:series.reference,area,p,spec,year,source,wholeYear:true,bars,value,normal,provisional,
    historicMissing:bars.filter(b=>b.year<year&&!finite(b.value)).length,
    missingMonths:months.filter(d=>!finite(d.value)).map(d=>MONTHS[d.month-1]),
    annualForecast:finite(value) && !!forecastMonth,
    annualLabel:temp?"Jahresmittel":p==="rain"?"Jahresniederschlag":"Sonnenstunden im Jahr"
  };
  if (step==="daily" && p!=="sun") {
    // This view is a separate, homogeneous HYRAS series. Its unadjusted daily
    // values can differ from the DWD monthly table used in the annual bars.
    const dates=months.flatMap(d=>d.dates);
    const raw=dates.map(date=>series.byDay.get(date)??null);
    const ref=dates.map(date=>series.climate?.regions?.[area]?.[date.slice(5)]).map(v=>validValue(p,v)?v:null);
    const obs=temp?raw:running(raw),clim=temp?ref:running(ref);
    const fc=dates.map(()=>null);
    const cut=obs.findLastIndex(finite);
    const next=months.find(d=>d.dates[d.cut]===dates[cut] && d.hasForecast && d.provisional);
    if (cut>=0 && next && obs.slice(0,cut+1).every(finite)) {
      for (let i=next.cut+1;i<next.fc.length && finite(next.fc[i]);i++) {
        const index=cut+i-next.cut;
        fc[index]=temp?next.fc[i]:obs[cut]+next.fc[i]-next.obs[next.cut];
      }
    }
    return {...common,monthlyPoints:false,obs,clim,fc,dates,cut,hasForecast:fc.some(finite),
      run:next?.run,gap:obs.slice(0,cut+1).some(v=>!finite(v)) || raw.slice(cut+1).some(finite)};
  }
  // Months are plotted at month end, including for sunshine before DUETT.
  // Never synthesize daily sunshine from monthly totals.
  const dates=months.map(d=>d.dates.at(-1));
  const curve=temp?values:running(values);
  const clim=temp?normals:running(normals);
  const obs=curve.map((v,i)=>months[i]===forecastMonth?null:v);
  const fc=curve.map((v,i)=>months[i]===forecastMonth?v:null);
  const cut=obs.findLastIndex(finite);
  return {...common,monthlyPoints:true,dates,obs,clim,fc,cut,
    gap:obs.slice(0,cut+1).some(v=>!finite(v)),hasForecast:fc.some(finite),
    forecastFrom:forecastMonth?.dates[forecastMonth.cut+1],observedThrough:forecastMonth?.dates[forecastMonth.cut],run:forecastMonth?.run};
}

function chronological(series,year,month,range,custom) {
  const {p,area,spec,source,byMonth,normals}=series;
  const last=monthKey(year,month), end=year*12+month-1;
  let start;
  if (["12","24","36"].includes(range)) start=end-Number(range)+1;
  else if (range==="all") {
    const first=[...byMonth.keys()].sort()[0];
    start=first ? Number(first.slice(0,4))*12+Number(first.slice(5))-1 :
      isCity(area)&&p==="sun" ? 2026*12+10 : end;
  } else start=(range==="recent"?2021:custom)*12;
  const bars=[];
  for (let i=start;i<=end;i++) {
    const date=monthAt(i), y=Math.floor(i/12), m=i%12+1;
    let value=byMonth.get(date)??null, provisional=false, forecast=false;
    if (value===null && y===year) {
      const d=monthDetail(series,y,m);
      value=d.value;
      provisional=d.provisional;
      forecast=provisional && d.hasForecast;
    }
    const normal=normals[m-1];
    bars.push({date,value,normal,delta:anomaly(p,value,normal),provisional,forecast});
  }
  return {reference:series.reference,p,spec,area,year,month,source,bars,firstKey:bars[0]?.date??null,last,
    missing:bars.filter(b=>!Number.isFinite(b.delta)).length,
    normalMissing:normals.filter(n=>!Number.isFinite(n)||(p!=="temp" && !n)).length};
}
const MONTHS=["Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"];

(function sendegrafikenClient(){
  "use strict";
  const $=id=>document.getElementById(id);
  const months=MONTHS, reviewYear=2026;
  const isReview=()=>$("month").value==="year";
  const groups={"RBB":["Brandenburg/Berlin"],"NDR":["Niedersachsen"],"BW":["Baden-Württemberg"],"RP":["Rheinland-Pfalz"],"WDR":["Nordrhein-Westfalen"],"Wetter vor acht":["Deutschland"],"Alle Bundesländer":["Baden-Württemberg","Bayern","Berlin","Brandenburg","Bremen","Hamburg","Hessen","Mecklenburg-Vorpommern","Niedersachsen","Nordrhein-Westfalen","Rheinland-Pfalz","Saarland","Sachsen","Sachsen-Anhalt","Schleswig-Holstein","Thüringen","Deutschland"]};
  const now=new Date(), parts=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Berlin",year:"numeric",month:"numeric"}).formatToParts(now), cy=+parts.find(x=>x.type==="year").value,cm=+parts.find(x=>x.type==="month").value;
  const finite=v=>typeof v==="number"&&Number.isFinite(v), fmt=(v,n=1)=>finite(v)?v.toLocaleString("de-DE",{minimumFractionDigits:n,maximumFractionDigits:n}):"–";
  const date=d=>d?d.slice(8)+"."+d.slice(5,7)+".":"–";
  const option=(select,value,label)=>select.add(new Option(label,value));
  Object.keys(groups).forEach(g=>option($("group"),g,g));$("group").value="Wetter vor acht";
  months.forEach((m,i)=>option($("month"),i+1,m));$("month").value=cm;
  $("year").value=cy;$("year").max=cy;$("first").max=cy;$("chronStart").max=cy;
  function areaOptions(){const old=$("area").value;$("area").replaceChildren();groups[$("group").value].forEach(a=>option($("area"),a,a==="Brandenburg/Berlin"?"Berlin und Brandenburg":a==="Bremen"?"Bremen (Land)":a));if(groups[$("group").value].includes(old))$("area").value=old;}
  areaOptions();


  const cache=new Map(), cityCache=new Map();
  let revision=0, busy=false, state=null;
  function get(kind,p,year,reference) {
    const query=new URLSearchParams({parameter:kind==="history"?"temp":p});
    if (year) query.set("year",year);
    if (kind==="climate") query.set("reference",reference);
    const path="/api/sendegrafiken/"+kind+"?"+query;
    if (!cache.has(path)) cache.set(path,(async()=>{
      const r=await fetch(path,{cache:"no-store"});
      if (!r.ok) throw Error(kind+" HTTP "+r.status);
      const data=await r.json();
      if (kind==="history") {
        if (!Array.isArray(data)) throw Error("Ungültiges Monatsarchiv");
      } else {
        if (data.parameter!==PARAMETERS[p].id && !(kind==="outlook" && p==="temp" && !data.parameter)) throw Error("Falsche Messgröße");
        if (year && data.year!==year) throw Error("Falsches Messjahr");
      }
      return kind==="climate"?dailyReference(p,data,reference):data;
    })().catch(e=>{cache.delete(path); throw e;}));
    return cache.get(path);
  }
  function inputs(){
    const p=$("parameter").value, wholeYear=isReview(), y=wholeYear?reviewYear:+$("year").value;
    const m=wholeYear?12:+$("month").value;
    const first=wholeYear && $("barRange").value==="all" ? PARAMETERS[p].since : +$("first").value;
    const range=$("chronRange").value, custom=+$("chronStart").value;
    const current=$("chronEnd").value==="current";
    const endY=current?cy:y, endM=current?cm:m;
    if (!Number.isInteger(y)||y<1991||y>cy||!Number.isInteger(first)||first<1881||first>y||m<1||m>12)
      throw Error("Bitte gültige Jahre und einen Monat auswählen.");
    if (range==="custom" && (!Number.isInteger(custom)||custom<1881||custom>endY))
      throw Error("Bitte ein gültiges Startjahr für die Monatsabweichungen wählen.");
    return {p,y,m,first,range,custom,endY,endM,wholeYear,reference:$("reference").value};
  }
  async function cityYears(s) {
    const {p,first,endY,endM,range,custom}=s;
    const start=range==="all"?1951:range==="custom"?custom:range==="recent"?2021:Math.floor((endY*12+endM-Number(range))/12);
    const earliest=p==="sun"?2026:Math.max(1951,Math.min(start,first,referenceStart(s.reference)));
    const key=y=>p+":"+y;
    const years=[], pending=[];
    for (let y=earliest;y<cy;y++) {
      years.push(y);
      if (!cityCache.has(key(y))) pending.push(y);
    }
    for (let i=0;i<pending.length;i+=24) {
      const tasks=[];
      for(let j=i;j<Math.min(pending.length,i+24);j+=8) {
        const part=pending.slice(j,j+8);
        tasks.push((async()=>{
          const response=await fetch("/api/sendegrafiken/city-months?parameter="+p+"&years="+part.join(","),{cache:"no-store"});
          if(!response.ok) throw Error("Stadtstaatenarchiv HTTP "+response.status);
          const data=await response.json();
          for(const [year,rows] of Object.entries(data.years)) cityCache.set(key(year),rows);
        })());
      }
      await Promise.all(tasks);
    }
    return years.flatMap(y=>cityCache.get(key(y))||[]);
  }
  function seriesFor(area,year) {
    const s=state;
    return monthSeries(s.p,area,isCity(area)?s.cities:s.history,s.climate,s.annual[year],s.outlook,s.reference);
  }
  function model(area=$("area").value){
    const {y,m,first}=state;
    const series=seriesFor(area,y);
    if (state.wholeYear) return yearReview(series,y,first,$("yearStep").value);
    return historical(series,y,m,first);
  }
  function chronModel(area=$("area").value){
    const {endY,endM,range,custom}=state;
    return chronological(seriesFor(area,endY),endY,endM,range,custom);
  }
  function unitFor(prefix){
    const spec=PARAMETERS[$("parameter").value];
    return prefix==="barAxis" && $("metric").value==="absolute"?spec.unit:spec.deltaUnit;
  }
  function resetAxis(prefix,full=true) {
    const temp=$("parameter").value==="temp", select=$(prefix+"YStep");
    select.replaceChildren();
    option(select,"auto","Automatisch");
    const steps=temp?[.5,1,2,2.5,5]:[1,2,5,10,20,25,50,100,200,250,500];
    for(const step of steps) option(select,step,fmt(step,step%1?1:0)+" "+unitFor(prefix));
    select.value=temp?"1":"auto";
    for(const suffix of ["YMin","YMax"]) $(prefix+suffix).value="";
    if(full) $(prefix+"XStep").value=prefix==="barAxis" && !isReview()?"5":"auto";
  }
  function updatePeriod() {
    const p=$("parameter").value, spec=PARAMETERS[p], annual=isReview();
    const period=referenceLabel($("reference").value);
    $("yearField").hidden=annual;
    $("reviewField").hidden=!annual;
    $("barRangeField").hidden=!annual;
    $("firstField").hidden=annual && $("barRange").value==="all";
    $("yearControls").hidden=!annual || p==="sun";
    $("barTitle").textContent=annual?"1 · Jahresvergleich":"1 · Historischer Vergleich";
    $("curveTitle").textContent=annual?"2 · Jahresverlauf "+reviewYear:"2 · Monatsverlauf";
    $("chronEnd").options[1].textContent=annual?"Dezember "+reviewYear:"Oben gewählter Monat";
    $("metric").options[0].textContent="Abweichung "+period+" ("+spec.deltaUnit+")";
    const absolute=annual?(p==="temp"?"Jahresmittel":"Jahressumme"):spec.summary;
    $("metric").options[1].textContent=absolute+" ("+spec.unit+")";
    $("differenceFill").options[0].textContent=spec.fill;
    $("description").textContent=annual
      ? spec.name+" · Ein Balken pro Kalenderjahr im Vergleich zu "+period+". "+
        (p==="temp"?"Die Monatsmittel werden nach Kalendertagen gewichtet.":"Die Jahresbilanz ist die Summe der zwölf Monatswerte.")+
        " Schraffierte Balken zeigen vorläufige Werte."
      : spec.name+" · Abweichungen vom jeweiligen Monatsmittel "+period+". "+
        (p==="temp"?"Der Verlauf zeigt die Tagesmittel.":"Der Verlauf zeigt die auflaufende Summe in "+(p==="rain"?"l/m².":"Stunden."))+
        " Vorläufige Monatswerte erscheinen erst, wenn Messwerte und eine aktuelle GEFS-Prognose den Monat vollständig abdecken.";
  }
  function setParameter() {
    updatePeriod();
    if (!$("chronRange").dataset.chosen) $("chronRange").value=$("parameter").value==="temp"?"recent":"12";
    resetAxis("barAxis"); resetAxis("chronAxis");
  }
  const signed=(v,n=1)=>(v>0?"+":"")+fmt(v,n);
  const prettyMonth=key=>key?months[Number(key.slice(5))-1].slice(0,3)+" "+key.slice(0,4):"";
  function axisText(ax,unit) {
    return "Y-Achse "+fmt(ax.min,ax.min%1?1:0)+" bis "+fmt(ax.max,ax.max%1?1:0)+" "+unit+
      " · Schritt "+fmt(ax.step,ax.step%1?1:0)+" "+unit+(ax.croppedZero?" · Achse ohne Nullpunkt":"");
  }
  function colors(d,light) {
    if (light && d.p==="sun") return ["#d39803","#58779f"];
    if (light && d.p==="rain") return ["#148055","#9d5c2d"];
    return d.spec.colors;
  }

function vectorPen(){
  const groups=new Map();let path=[],dash=[];
  const c={group:"Hintergrund",globalAlpha:1,fillStyle:"#000000",strokeStyle:"#000000",lineWidth:1,font:"400 32px Arial",textAlign:"left",
    scale(){},setLineDash(v){dash=v.slice();},beginPath(){path=[];},moveTo(x,y){path.push({op:"m",c:[x,y]});},lineTo(x,y){path.push({op:"l",c:[x,y]});},
    arc(x,y,r){path=[{op:"circle",c:[x,y,r]}];},closePath(){},
    stroke(){if(path.length>1)add({kind:"path",points:path.slice(),stroke:c.strokeStyle,width:c.lineWidth,dash:dash.slice()});},
    fill(){if(path.length===1&&path[0].op==="circle")add({kind:"circle",p:path[0].c,fill:c.fillStyle});else if(path.length>=3&&path.every(p=>p.op==="m"||p.op==="l"))add({kind:"polygon",points:path.map(p=>p.c.slice()),fill:c.fillStyle,opacity:c.globalAlpha});},
    fillRect(x,y,w,h){add({kind:"rect",p:[x,y,w,h],fill:c.fillStyle});},
    strokeRect(x,y,w,h){add({kind:"rect",p:[x,y,w,h],stroke:c.strokeStyle,width:c.lineWidth});},
    fillText(text,x,y){const m=c.font.match(/(\d+)\s+([\d.]+)px/);add({kind:"text",text,x,y,fill:c.fillStyle,size:+(m?.[2]||32),weight:+(m?.[1]||400),align:c.textAlign});}
  };
  function add(item){if(!groups.has(c.group))groups.set(c.group,[]);groups.get(c.group).push(item);}
  return {pen:c,groups};
}
function sceneSvg(scene){
  const esc=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const n=x=>Math.round(x*1000)/1000;
  function item(o){
    if(o.kind==="text")return '<text x="'+n(o.x)+'" y="'+n(o.y)+'" fill="'+o.fill+'" font-family="Arial, sans-serif" font-size="'+o.size+'" font-weight="'+o.weight+'" text-anchor="'+({left:"start",right:"end",center:"middle"}[o.align]||"start")+'">'+esc(o.text)+'</text>';
    if(o.kind==="path")return '<path d="'+o.points.map(p=>(p.op==="m"?"M":"L")+" "+p.c.map(n).join(" ")).join(" ")+'" fill="none" stroke="'+o.stroke+'" stroke-width="'+o.width+'" stroke-linejoin="round"'+(o.dash.length?' stroke-dasharray="'+o.dash.join(" ")+'"':"")+'/>';
    if(o.kind==="polygon")return '<polygon points="'+o.points.map(p=>p.map(n).join(",")).join(" ")+'" fill="'+o.fill+'" fill-opacity="'+(o.opacity??1)+'"/>';
    if(o.kind==="rect")return '<rect x="'+n(o.p[0])+'" y="'+n(o.p[1])+'" width="'+n(o.p[2])+'" height="'+n(o.p[3])+'" fill="'+(o.fill||"none")+'" stroke="'+(o.stroke||"none")+'" stroke-width="'+(o.width||1)+'"/>';
    if(o.kind==="circle")return '<circle cx="'+n(o.p[0])+'" cy="'+n(o.p[1])+'" r="'+n(o.p[2])+'" fill="'+o.fill+'"/>';
    return "";
  }
  return '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="1920" height="1080" viewBox="0 0 1920 1080"><desc>Editierbare Vektorobjekte; kein Rasterbild.</desc>'+[...scene.groups].map(([label,items],i)=>'<g id="layer-'+i+'-'+esc(label.toLowerCase().replace(/[^a-z0-9-]+/g,"-"))+'" inkscape:groupmode="layer" inkscape:label="'+esc(label)+'"><title>'+esc(label)+'</title>'+items.map(item).join("")+'</g>').join("")+'</svg>';
}
function scenePdf(scene,jsPDF){
  const p=new jsPDF({orientation:"landscape",unit:"pt",format:[1920,1080],compress:true});
  p.setLineJoin("round");
  const rgb=color=>[1,3,5].map(i=>parseInt(color.slice(i,i+2),16));
  for(const items of scene.groups.values())for(const o of items){
    if(o.kind==="text"){p.setTextColor(...rgb(o.fill));p.setFont("helvetica",o.weight>=600?"bold":"normal");p.setFontSize(o.size);p.text(o.text,o.x,o.y,{align:o.align});}
    if(o.kind==="rect"){if(o.fill)p.setFillColor(...rgb(o.fill));if(o.stroke){p.setDrawColor(...rgb(o.stroke));p.setLineWidth(o.width||1);}p.rect(...o.p,o.fill&&o.stroke?"FD":o.fill?"F":"S");}
    if(o.kind==="polygon"){const alpha=o.opacity??1;p.saveGraphicsState();if(alpha!==1)p.setGState(new p.GState({opacity:alpha}));p.setFillColor(...rgb(o.fill));p.path(o.points.map((xy,i)=>({op:i?"l":"m",c:xy})).concat([{op:"h",c:[]}])).fill();p.restoreGraphicsState();}
    if(o.kind==="circle"){p.setFillColor(...rgb(o.fill));p.circle(...o.p,"F");}
    if(o.kind==="path"){p.setDrawColor(...rgb(o.stroke));p.setLineWidth(o.width);p.setLineDashPattern(o.dash,0);p.path(o.points).stroke();p.setLineDashPattern([],0);}
  }
  return p.output("blob");
}
let pdfPromise=null;
function ensurePdf(){
 if(window.jspdf?.jsPDF)return Promise.resolve(window.jspdf.jsPDF);
 if(!pdfPromise)pdfPromise=(async()=>{const r=await fetch("/api/sendegrafiken/pdf-library",{cache:"no-store"});if(!r.ok)throw Error("PDF-Bibliothek nicht verfügbar");const script=document.createElement("script");script.textContent=await r.text();document.head.appendChild(script);if(!window.jspdf?.jsPDF)throw Error("PDF-Bibliothek konnte nicht initialisiert werden");return window.jspdf.jsPDF;})().finally(()=>{pdfPromise=null;});
 return pdfPromise;
}
async function exportBlob(d,k,format){
 if(format==="png")return png(d,k);
 const scene=vectorPen();if(!chart({},d,k,1920,scene))throw Error("Keine vollständigen Grafikdaten: "+d.area+" "+k);
 if(format==="svg")return new Blob([sceneSvg(scene)],{type:"image/svg+xml;charset=utf-8"});
 return scenePdf(scene,await ensurePdf());
}

function differenceAreas(values,reference){
  const valid=x=>typeof x==="number"&&Number.isFinite(x);
  const runs=[];let run=null;
  function flush(){if(run){runs.push({sign:run.sign,points:[...run.upper,...run.lower.slice().reverse()]});run=null;}}
  function add(sign,a,b){
    if(!sign||b.x<=a.x){return;}
    if(!run||run.sign!==sign||Math.abs(run.upper.at(-1)[0]-a.x)>1e-8){flush();run={sign,upper:[[a.x,a.v]],lower:[[a.x,a.r]]};}
    run.upper.push([b.x,b.v]);run.lower.push([b.x,b.r]);
  }
  for(let i=0;i<values.length-1;i++){
    const v0=values[i],v1=values[i+1],r0=reference[i],r1=reference[i+1];
    if(![v0,v1,r0,r1].every(valid)){flush();continue;}
    const a={x:i,v:v0,r:r0},b={x:i+1,v:v1,r:r1},d0=v0-r0,d1=v1-r1;
    if(d0===0&&d1===0){flush();continue;}
    if(d0*d1<0){
      const t=d0/(d0-d1),r=r0+(r1-r0)*t,mid={x:i+t,v:r,r};
      add(Math.sign(d0),a,mid);flush();add(Math.sign(d1),mid,b);
    }else add(Math.sign(d0||d1),a,b);
  }
  flush();return runs;
}
function axisSpec(values,settings,{symmetric=false,absolute=false}={}){
 const valid=values.filter(Number.isFinite);if(!valid.length)throw Error("Keine gültigen Achsendaten.");
 const lo=Math.min(...valid),hi=Math.max(...valid);
 const parse=v=>v===""||v==null?null:Number(v);
 const lower=parse(settings.min),upper=parse(settings.max);
 if([lower,upper].some(v=>v!==null&&!Number.isFinite(v)))throw Error("Bitte gültige Y-Achsengrenzen eingeben.");
 if(lower!==null&&upper!==null&&lower>=upper)throw Error("Y-Minimum muss kleiner als Y-Maximum sein.");
 if(lower!==null&&lower>lo+1e-8||upper!==null&&upper<hi-1e-8)throw Error("Y-Achsengrenzen würden Balken abschneiden. Bitte Bereich erweitern.");
 if(!absolute&&(lower!==null&&lower>0||upper!==null&&upper<0))throw Error("Bei Abweichungen muss die Y-Achse den Nullpunkt enthalten.");
 let low=Math.min(0,lo),high=Math.max(0,hi);
 if(symmetric&&lower===null&&upper===null){const l=Math.max(2,Math.abs(low),Math.abs(high));low=-l;high=l;}
 const span=Math.max(1,high-low),rough=span/7;
 const step=settings.step==="auto"?([.5,1,2,2.5,5,10,20,25,50,100,200,250,500,1000].find(n=>n>=rough)||1000):Number(settings.step);
 if(![.5,1,2,2.5,5,10,20,25,50,100,200,250,500,1000].includes(step))throw Error("Ungültiges Y-Achsenintervall.");
 let min=lower??Math.floor(low/step)*step,max=upper??Math.ceil(high/step)*step;
 if(min===max){if(lower===null&&!absolute)min-=step;if(upper===null)max+=step;}
 if(min>=max||lo<min-1e-8||hi>max+1e-8)throw Error("Ungültiger Y-Achsenbereich.");
 if((max-min)/step>30)throw Error("Zu viele Y-Achsenmarken. Bitte ein größeres Intervall wählen.");
 const ticks=[];for(let i=Math.ceil((min-1e-8)/step);ticks.length<32 && i*step<=max+1e-8;i++)ticks.push(+((i*step).toFixed(6)));
 return {min,max,step,ticks,baseline:Math.max(min,Math.min(max,0)),croppedZero:min>0||max<0};
}
function yearLabels(bars,setting,chron=false){
 const n=bars.length,years=chron?n/12:n;
 const interval=setting==="auto"?(years<=12?1:years<=25?2:years<=55?5:years<=100?10:20):Number(setting);
 const ids=[];for(let i=0;i<n;i++){
  const year=chron?Number(bars[i].date.slice(0,4)):bars[i].year;
  if(chron ? (i===0 || (year%interval===0 && bars[i].date.endsWith("-01") && i*1620/n>=86)) : (i===0||i===n-1||year%interval===0))ids.push(i);
 }
 // Fit dense year labels with a smaller font, using two rows if necessary.
 const width=1628/n;
 if (!chron && interval>1) {
   for(let j=ids.length-2;j>0;j--) {
     if ((ids[j]-ids[0])*width<84 || (ids.at(-1)-ids[j])*width<84) ids.splice(j,1);
   }
 }
 const spacing=ids.length>1?Math.min(...ids.slice(1).map((v,i)=>(v-ids[i])*width)):1670;
 const font=Math.max(12,Math.min(30,Math.floor(spacing/2.65)));
 return {ids:new Set(ids),font,stagger:spacing<font*2.65,interval};
}
function readAxis(prefix){return {step:$(prefix+"YStep").value,min:$(prefix+"YMin").value,max:$(prefix+"YMax").value,x:$(prefix+"XStep").value};}
function showAxis(prefix,msg){const el=$(prefix+"AxisStatus");if(el)el.textContent=msg;}


  function chart(canvas,d,kind,width,scene=null) {
    canvas.width=width;
    canvas.height=width*9/16;
    const c=scene?scene.pen:canvas.getContext("2d");
    c.scale(width/1920,width/1920);
    c.lineJoin="round";
    const chron=kind==="chron", daily=kind==="daily", temp=d.p==="temp";
    const absolute=kind==="bars" && $("metric").value==="absolute";
    const mode=$("background").value, transparent=mode==="transparent";
    const light=mode==="light" || (daily && (mode==="auto"||transparent));
    const bg=light?"#ffffff":"#12283d", fg=light?"#17283b":"#f5f8fc", muted=light?"#475569":"#b9cddd";
    const [positive,negative]=colors(d,light);
    const period=referenceLabel(d.reference);
    const {spec}=d, unit=daily||absolute?spec.unit:spec.deltaUnit;
    const L=temp?138:172,R=1800,T=265,B=chron?806:832;
    const annual=!!d.wholeYear, monthly=!!d.monthlyPoints;
    const month=annual?"Jahr":months[d.month-1], label=month+" "+d.year, area=d.area==="Brandenburg/Berlin"?"Berlin und Brandenburg":d.area==="Bremen"?"Land Bremen":d.area;
    if (canvas.style) canvas.style.backgroundColor=transparent?bg:"";
    function txt(s,x,y,size=34,color=fg,align="left",weight=500) {
      c.fillStyle=color;c.font=weight+" "+size+"px Arial,sans-serif";
      c.textAlign=align;c.textBaseline="alphabetic";c.fillText(String(s),x,y);
    }
    function line(x1,y1,x2,y2,color=muted,w=2,dash=[]) {
      c.beginPath();c.setLineDash(dash);c.strokeStyle=color;c.lineWidth=w;
      c.moveTo(x1,y1);c.lineTo(x2,y2);c.stroke();c.setLineDash([]);
    }
    function message(s) { txt(s,960,548,38,muted,"center"); return false; }
    function legend(x,y) {
      c.group="Legende";
      c.fillStyle=positive;c.fillRect(x,y-25,33,26);txt(spec.positive,x+46,y,34);
      c.fillStyle=negative;c.fillRect(x+253,y-25,33,26);txt(spec.negative,x+299,y,34);
    }
    c.group="Hintergrund";
    if(!transparent){c.fillStyle=bg;c.fillRect(0,0,1920,1080);}
    c.group="Titel";
    txt(area.toUpperCase(),100,102,area.length>22?56:64,fg,"left",700);
    const title=chron ? spec.name+" · "+prettyMonth(d.firstKey)+" – "+prettyMonth(d.last)
      : annual ? (daily ? spec.name+" · Jahresverlauf "+d.year
        : spec.name+" · "+(d.bars[0].year===d.year?d.year:d.bars[0].year+"–"+d.year))
      : daily ? label+" · "+spec.curve : spec.name+" im "+month+" · "+d.bars[0].year+"–"+d.year;
    txt(title,100,170,54,fg,"left",600);
    const subtitle=daily && annual ? (temp?(monthly?"Monatsmittel":"Tagesmittel"):
      monthly?"Summe seit 1. Januar, jeweils zum Monatsende":"Kumuliert ab 1. Januar")+" ("+unit+")"
      : daily ? (temp?"Tagesmittel":"Kumuliert ab Monatsbeginn")+" ("+unit+")"
      : absolute ? (d.annualLabel||spec.summary)+" ("+unit+")"+(finite(d.normal)?" · Mittel "+period+" gestrichelt":"")
      : "Abweichung vom "+(chron?"jeweiligen Monatsmittel":annual?"Jahresmittel":month+"mittel")+" "+period+" ("+unit+")";
    txt(subtitle,100,224,32,muted);
    const prefix=chron?"chronAxis":"barAxis";
    if (!daily) showAxis(prefix,"");
    if (annual && (daily?!d.obs.some(finite):!d.bars.some(b=>finite(b.value)))) {
      return message(d.p==="sun" && isCity(d.area)?"Keine vollständigen Sonnenjahre · DUETT erst ab November 2026":
        daily?"Keine vollständige Reihe ab Jahresbeginn":"Keine vollständigen Jahreswerte im Zeitraum");
    }
    if (daily && !d.obs.some(finite)) return message(d.p==="sun"?"Keine DUETT-Tageswerte für diesen Monat":"Keine HYRAS-Tageswerte für diesen Monat");
    if (kind==="bars" && !absolute && !finite(anomaly(d.p,d.normal,d.normal))) return message("Klimamittel "+period+" fehlt oder ist nicht verwendbar");
    const values=daily?[...d.obs,...d.clim,...d.fc]:d.bars.map(b=>chron?b.delta:absolute?b.value:anomaly(d.p,b.value,d.normal));
    const valid=values.filter(finite);
    if (!valid.length) return message("Keine vollständigen Monatswerte mit passender Referenz");
    let ax;
    const settings=daily ? {step:"auto"} : readAxis(prefix);
    try {
      ax=axisSpec(valid,settings,{absolute:daily||absolute,symmetric:chron&&temp});
      if(!daily) showAxis(prefix,axisText(ax,unit));
    } catch(e) {
      if(!daily) showAxis(prefix,e.message);
      return message(e.message);
    }
    const {min,max,ticks,step}=ax, Y=v=>B-(v-min)/(max-min)*(B-T);
    for(const v of ticks) {
      const y=Y(v);
      c.group=v===0?"Null-Linie":"Gitternetz";
      line(L,y,R,y,v===0?(light?"#8394a5":"#dce8f3"):(light?"#d9e1e9":"#405970"),v===0?3:1.5);
      const value=(!daily&&!absolute&&v>0?"+":"")+fmt(v,step%1?1:0)+(temp?"°":unit==="%"?" %":"");
      c.group="Achsen und Beschriftungen";
      txt(value,L-17,y+10,value.length>6?27:30,muted,"right");
    }
    if (!daily) {
      const n=d.bars.length,dx=(R-L)/n,bw=Math.min(145,dx*(n>240?.94:.78)),zero=Y(ax.baseline);
      const byMonth=chron && n<=36 && settings.x==="auto", labels=yearLabels(d.bars,settings.x,chron);
      let labelIndex=0;
      const X=i=>L+(i+.5)*dx;
      const latest=d.bars.at(-1), segments=[];
      d.bars.forEach((b,i)=>{
        const x=X(i),v=values[i],key=chron?b.date:b.year;
        if (chron && byMonth) {
          if (!i || b.date.endsWith("-01")) segments.push({start:i,year:b.date.slice(0,4)});
          if(i && b.date.endsWith("-01")) {
            c.group="Jahresgrenzen";
            line(x-dx/2,T,x-dx/2,B+42,muted,1.3,[5,6]);
          }
        }
        if (finite(v) && v!==ax.baseline) {
          const y=Math.min(zero,Y(v)),h=Math.abs(zero-Y(v));
          c.group=(b.provisional?"Vorläufiger Balken ":"Balken ")+key;
          const sign=absolute?anomaly(d.p,b.value,d.normal):v;
          c.fillStyle=sign<0?negative:sign>0?positive:"#a6bace";
          c.fillRect(x-bw/2,y,bw,h);
          if(b.provisional) {
            c.group="Schraffur "+key;
            const left=x-bw/2,right=x+bw/2;
            for(let j=left-h;j<=right;j+=Math.max(4,Math.min(16,bw))) {
              const lo=Math.max(0,left-j),hi=Math.min(h,right-j);
              if(hi>lo) line(j+lo,y+h-lo,j+hi,y+h-hi,"#ffffff",Math.min(3,bw*.55));
            }
          }
        } else if(!finite(v) && dx>=20) {
          c.group="Datenlücken";txt("×",x,zero+9,26,muted,"center",700);
        }
        c.group="Zeitachse";
        if (byMonth) {
          const m=Number(b.date.slice(5))-1;
          if (n<=24 || m%3===0) txt(months[m].slice(0,3),x,B+40,n<=12?32:n<=24?26:27,fg,"center",600);
          else line(x,B+6,x,B+15,muted,2);
        } else if(labels.ids.has(i)) {
          txt(chron?b.date.slice(0,4):b.year,x,B+42+(labels.stagger?(labelIndex++%2)*25:0),labels.font,fg,"center",600);
        }
      });
      segments.forEach((seg,j)=>{
        const end=segments[j+1]?.start??n;
        txt(seg.year,L+(seg.start+end)*dx/2,B+80,end-seg.start===1 && n>24?23:29,muted,"center",600);
      });
      if(absolute && finite(d.normal) && d.normal>=min && d.normal<=max) {
        c.group="Klimamittel";
        line(L,Y(d.normal),R,Y(d.normal),light?"#142f45":"#f9fcff",3,[13,8]);
      }
      const provisional=d.bars.some(b=>b.provisional);
      const forecast=chron?d.bars.some(b=>b.forecast):annual?d.annualForecast:d.provisional && d.hasForecast;
      const source=d.source+(provisional?" · schraffiert = vorläufig"+(isCity(d.area)?"":" ("+spec.daily+")"):"")+
        (forecast?" · "+(chron?prettyMonth(d.last):d.year)+" mit GEFS":"");
      c.group="Quellen und Datenstand";
      const gaps=chron?d.missing:d.historicMissing;
      txt(source+(chron?" · "+n+" Monate":" · Referenz "+period)+(gaps?" · "+gaps+" ohne Wert":""),100,1025,28,muted);
      const delta=chron?latest.delta:anomaly(d.p,d.value,d.normal);
      if (chron) {
        legend(100,955);
        c.group="Aktueller Monatswert";
        txt(label+"  "+(finite(delta)?signed(delta)+" "+unit+(latest.provisional?" · vorläufig":""):"ohne vollständigen Wert"),1800,955,40,fg,"right",700);
      } else {
        if (finite(d.normal)) legend(1260,100);
        c.group="Monatswert und Rekord";
        const decimals=annual && temp?2:1;
        const detail=finite(d.value)?(annual?d.year+"   ":"")+fmt(d.value,decimals)+" "+spec.unit+(finite(delta)?"  ·  "+signed(delta,decimals)+" "+spec.deltaUnit:"")
          :annual?d.year+" noch unvollständig":"Monatswert fehlt";
        txt(detail,100,954,46,fg,"left",700);
        if(d.rankText) txt((d.provisional?"Voraussichtlich ":"")+d.rankText,1800,954,36,fg,"right",700);
        else if(finite(d.normal)) txt("Mittel "+period+"   "+fmt(d.normal,decimals)+" "+spec.unit,1800,954,36,fg,"right",600);
      }
      return true;
    }


    const currentLine="#060d17",climateLine=light?"#64748b":"#f1f3f5";
    const X=i=>L+i*(R-L)/(d.dates.length-1);
    const curveSource=monthly?d.source:"DWD "+spec.daily;
    if(annual && !monthly) {
      c.group="Monatsgrenzen";
      d.dates.forEach((s,i)=>{
        if(i && s.endsWith("-01")) line(X(i),T,X(i),B,light?"#d9e1e9":"#405970",1.3,[5,6]);
      });
    }
    if(d.hasForecast&&d.cut>=0){
      const x=(X(d.cut)+X(d.cut+1))/2;c.group="Prognosebereich";if(!transparent){c.fillStyle=light?"#f1f5f9":"#1d3247";c.fillRect(x,T,R-x,B-T);}
      txt(monthly?months[d.cut+1]+" mit GEFS":"GEFS ab "+date(d.dates[d.cut+1]),R,224,30,muted,"right",600);
    }
    const f=d.fc.slice();if(d.hasForecast&&d.cut>=0)f[d.cut]=d.obs[d.cut];
    if($("differenceFill").value==="on" && d.clim.some(finite)){
      function paintAreas(values,forecast){for(const a of differenceAreas(values,d.clim)){const above=a.sign>0;c.group=(above?spec.positive:spec.negative)+(forecast?" GEFS-Prognose":" "+curveSource+"-Messwerte");c.globalAlpha=forecast?.24:.48;c.fillStyle=above?positive:negative;c.beginPath();a.points.forEach(([i,v],j)=>{if(j)c.lineTo(X(i),Y(v));else c.moveTo(X(i),Y(v));});c.closePath();c.fill();c.globalAlpha=1;}}
      paintAreas(d.obs,false);if(d.hasForecast)paintAreas(f,true);
      legend(1260,99);
    }
    function series(arr,color,w,dash=[]){let points=[];function flush(){if(!points.length)return;c.beginPath();if(points.length===1){c.fillStyle=color;c.arc(points[0][0],points[0][1],w/2,0,Math.PI*2);c.fill();}else{c.strokeStyle=color;c.lineWidth=w;c.setLineDash(dash);c.moveTo(...points[0]);points.slice(1).forEach(p=>c.lineTo(...p));c.stroke();c.setLineDash([]);}points=[];}arr.forEach((v,i)=>{if(finite(v))points.push([X(i),Y(v)]);else flush();});flush();}
    c.group="Klimamittel "+d.reference;series(d.clim,climateLine,5,[16,12]);
    if(!light){c.group="Kontrastkontur "+curveSource;series(d.obs,"#ffffff",13);}
    c.group=curveSource+" Messkurve";series(d.obs,currentLine,8);
    if(d.hasForecast){if(!light){c.group="Kontrastkontur GEFS";series(f,"#ffffff",13,[17,12]);}c.group="GEFS Prognosekurve";series(f,currentLine,8,[17,12]);}
    if(monthly) {
      c.group="Monatswerte";
      d.dates.forEach((s,i)=>{
        const value=d.obs[i]??d.fc[i];
        if(!finite(value))return;
        c.fillStyle=currentLine;c.beginPath();c.arc(X(i),Y(value),8,0,Math.PI*2);c.fill();
        if(finite(d.fc[i])){c.fillStyle="#ffffff";c.beginPath();c.arc(X(i),Y(value),4,0,Math.PI*2);c.fill();}
      });
    }
    c.group="Datumsbeschriftungen";
    d.dates.forEach((s,i)=>{
      if(annual) {
        if(monthly||s.endsWith("-15"))txt(months[Number(s.slice(5,7))-1].slice(0,3),X(i),B+48,31,fg,"center",600);
      } else if(i===0||i===d.dates.length-1||((i+1)%5===0&&i<d.dates.length-3))txt(date(s),X(i),B+48,31,fg,"center",600);
    });
    c.group="Legende";if(!light)line(100,950,175,950,"#ffffff",13);line(100,950,175,950,currentLine,8);txt(monthly?d.year+" · Monatswerte":String(d.year)+" · "+spec.daily,190,962,36);
    if(d.clim.some(finite)){line(590,950,665,950,climateLine,5,[16,12]);txt("Mittel "+period,680,962,36);}
    if(d.hasForecast){if(!light)line(1260,950,1335,950,"#ffffff",13,[17,12]);line(1260,950,1335,950,currentLine,8,[17,12]);txt(monthly?"Monat mit Prognose":"GEFS-Prognose",1350,962,36);}
    c.group="Quellen und Datenstand";
    const source=monthly ? curveSource+(d.hasForecast?" · "+spec.daily+" bis "+date(d.observedThrough):"")
      : curveSource+(d.area==="Brandenburg/Berlin"?" · flächengewichtet":"")+
        (d.cut>=0?" · bis "+date(d.dates[d.cut]):"")+(d.gap?" · Datenlücke":"");
    const ref=!d.clim.some(finite)?" · Referenz fehlt":d.p==="sun"&&!monthly?" · Referenz aus Stationsdaten":"";
    const forecast=d.hasForecast?" · GEFS "+String(d.run).slice(0,16).replace("T"," ")+" UTC":"";
    txt(source+ref+forecast,100,1025,27,muted);
    return true;
  }


  function exportsFor(prefix,ok) {
    for(const suffix of ["Download","Svg","Pdf"]) $(prefix+suffix).disabled=!ok;
  }
  function refresh() {
    if(!state || busy) return;
    const d=model(), ch=chronModel();
    const barsOk=chart($("bars"),d,"bars",1920);
    const dailyOk=chart($("daily"),d,"daily",1920);
    const chronOk=chart($("chron"),ch,"chron",1920);
    for(const key of ["bars","daily","chron"]) $(key).hidden=false;
    const period=referenceLabel(d.reference);
    const climateNormal=finite(d.normal)?"Mittel "+period+" "+fmt(d.normal,d.wholeYear && d.p==="temp"?2:1)+" "+d.spec.unit:"Referenz unvollständig";
    const status=finite(d.value)?(d.annualLabel||d.spec.summary)+" "+fmt(d.value,2)+" "+d.spec.unit+(d.provisional?" (vorläufig)":"")
      :d.wholeYear?"Kein vollständiger Jahreswert für "+d.year:"Kein vollständiger Monatswert";
    $("status").textContent=[...state.notes,status,climateNormal,d.rankText,
      d.wholeYear && barsOk ? "Balken "+d.bars[0].year+"–"+d.year:"",
      d.historicMissing?d.historicMissing+(d.wholeYear?" fehlende Jahreswerte":" Lücken im Monatsarchiv"):""
    ].filter(Boolean).join(" · ");
    if(d.wholeYear) {
      const curve=d.monthlyPoints
        ? (d.p==="temp"?"Mittel je Monat":"Summe bis zum jeweiligen Monatsende")
        : "HYRAS-Tageswerte bis "+date(d.dates[d.cut])+" · HYRAS kann von den DWD-Monatswerten abweichen.";
      $("dailyStatus").textContent=[
        dailyOk?curve:"Kein durchgehender Verlauf ab Januar "+d.year,
        d.p==="sun"?(isCity(d.area)?"DUETT für dieses Gebiet erst ab November 2026":"Sonnenschein auf Monatsbasis"):"",
        d.hasForecast?"GEFS ab "+date(d.monthlyPoints?d.forecastFrom:d.dates[d.cut+1]):"",
        d.missingMonths.length?"Unvollständig für "+d.missingMonths.join(", "):""
      ].filter(Boolean).join(" · ");
    } else $("dailyStatus").textContent=[
      d.cut>=0?d.spec.daily+" bis "+date(d.dates[d.cut])+(d.p!=="temp"?" mit "+fmt(d.obs[d.cut],1)+" "+d.spec.unit:""):
        (d.p==="sun"?"DUETT-Tagesarchiv ab November 2026":"Keine HYRAS-Tageswerte"),
      d.gap?"Lücke im Tagesarchiv":"",
      d.hasForecast?"GEFS-Prognose bis "+date(d.dates[d.fc.findLastIndex(finite)]):"",
      d.p==="sun" && dailyOk && d.clim.some(finite)?"Tagesreferenz aus Stationsdaten, an das DWD-Monatsmittel angepasst":""
    ].filter(Boolean).join(" · ");
    if (dailyOk && !d.clim.some(finite)) $("dailyStatus").textContent+=" · Referenz "+period+" fehlt";
    $("chronStatus").textContent=[ch.source,ch.firstKey?prettyMonth(ch.firstKey)+" – "+prettyMonth(ch.last):"Kein Archiv",
      ch.missing?ch.missing+" fehlende Monatswerte":"Keine Lücken",ch.normalMissing?ch.normalMissing+" Klimamittel fehlen":"",
      ch.bars.length>240?"Für Einzelmonate empfehlen sich SVG/PDF oder ein kürzerer Zeitraum.":""
    ].filter(Boolean).join(" · ");
    exportsFor("bar",barsOk);exportsFor("daily",dailyOk);exportsFor("chron",chronOk);
    $("zip").disabled=false;
  }
  async function load(force=false) {
    const id=++revision;
    state=null;
    if (force) {cache.clear(); cityCache.clear();}
    updatePeriod();
    $("chronStart").disabled=$("chronRange").value!=="custom";
    for (const prefix of ["bar","daily","chron"]) exportsFor(prefix,false);
    $("zip").disabled=true;
    for (const key of ["bars","daily","chron"]) $(key).hidden=true;
    $("status").textContent="Daten werden geladen …";
    $("chronStatus").textContent=$("dailyStatus").textContent="";
    showAxis("barAxis","");showAxis("chronAxis","");
    try {
      const s=inputs(), {p,y,endY}=s, city=isCity($("area").value);
      const years=[...new Set([y,endY])].filter(year=>p!=="sun"||year>=2026);
      const tasks=[get("history",p),get("climate",p,null,s.reference),get("outlook",p),city?cityYears(s):Promise.resolve([]),
        ...years.map(year=>get("observations",p,year))];
      const results=await Promise.allSettled(tasks);
      if(id!==revision) return;
      const [history,climate,outlook,cities,...observations]=results.map(r=>r.status==="fulfilled"?r.value:null);
      const notes=results.filter(r=>r.status==="rejected").map(r=>r.reason.message);
      state={...s,history:history||[],climate,outlook,cities:cities||[],notes,
        annual:Object.fromEntries(years.map((year,i)=>[year,observations[i]]))};
      refresh();
    } catch(e) { if(id===revision){state=null;$("status").textContent=e.message;} }
  }
  const filename=(d,k,format="png")=>"Sendegrafik_"+d.spec.name+"_"+d.area.replaceAll(" ","-").replaceAll("/","-")+"_"+
    (k==="chron"?(d.firstKey||"unbekannt")+"_bis_"+d.last:d.wholeYear?
      (k==="bars"?"Jahre_"+d.bars[0].year+"_bis_"+d.year:"Jahresverlauf_"+d.year+(d.monthlyPoints?"_Monate":"_Tage")):
      monthKey(d.year,d.month))+"_"+k+
    (k==="bars"?"_"+$("metric").value:"")+"_Ref_"+d.reference+"."+format;

  function png(d,k){const canvas=document.createElement("canvas");if(!chart(canvas,d,k,+$("resolution").value))return Promise.reject(Error("Keine vollständigen Grafikdaten: "+d.area+" "+k));return new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error("PNG-Export fehlgeschlagen")),"image/png"));}
  function save(blob,name){const u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),30000);}
  async function download(k,format="png"){try{const d=k==="chron"?chronModel():model(),name=filename(d,k,format),blob=await exportBlob(d,k,format);save(blob,name);}catch(e){$("status").textContent=e.message;}}
  const table=Array.from({length:256},(_,i)=>{let n=i;for(let j=0;j<8;j++)n=n&1?0xedb88320^(n>>>1):n>>>1;return n>>>0;});
  function crc(bytes){let n=0xffffffff;for(const b of bytes)n=table[(n^b)&255]^(n>>>8);return (n^0xffffffff)>>>0;}
  function zipFiles(files){let offset=0,central=[],local=[];const enc=new TextEncoder();
    for(const file of files){const name=enc.encode(file.name),bytes=file.bytes,checksum=crc(bytes),h=new Uint8Array(30+name.length),v=new DataView(h.buffer);v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(6,0x800,true);v.setUint32(14,checksum,true);v.setUint32(18,bytes.length,true);v.setUint32(22,bytes.length,true);v.setUint16(26,name.length,true);h.set(name,30);
      const c=new Uint8Array(46+name.length),d=new DataView(c.buffer);d.setUint32(0,0x02014b50,true);d.setUint16(4,20,true);d.setUint16(6,20,true);d.setUint16(8,0x800,true);d.setUint32(16,checksum,true);d.setUint32(20,bytes.length,true);d.setUint32(24,bytes.length,true);d.setUint16(28,name.length,true);d.setUint32(42,offset,true);c.set(name,46);local.push(h,bytes);central.push(c);offset+=h.length+bytes.length;
    }const end=new Uint8Array(22),e=new DataView(end.buffer);e.setUint32(0,0x06054b50,true);e.setUint16(8,files.length,true);e.setUint16(10,files.length,true);e.setUint32(12,central.reduce((s,c)=>s+c.length,0),true);e.setUint32(16,offset,true);return new Blob([...local,...central,end],{type:"application/zip"});
  }


  async function batch() {
    if (busy||!state) return;
    busy=true;
    const files=[],skipped=[],group=$("group").value,scope=$("batchScope").value;
    const states=scope==="states-monthly";
    const areas=states?groups["Alle Bundesländer"].filter(a=>a!=="Deutschland"):
      scope==="all"?[...new Set(Object.values(groups).slice(0,6).flat())]:groups[group];
    const controls=[...document.querySelectorAll("select,input,button")];
    controls.forEach(e=>e.disabled=true);
    let status;
    try {
      if(areas.some(isCity)) state.cities=await cityYears(state);
      const formats=$("batchFormat").value==="all"?["svg","pdf","png"]:[$("batchFormat").value];
      for(const area of areas) {
        for(const k of (states?["chron"]:["bars","daily","chron"])) {
          const d=k==="chron"?chronModel(area):model(area);
          for(const format of formats) {
            try {
              const blob=await exportBlob(d,k,format);
              files.push({name:filename(d,k,format),bytes:new Uint8Array(await blob.arrayBuffer())});
            } catch(e) {skipped.push(area+" "+k+" "+format+": "+e.message);}
          }
        }
        $("status").textContent=files.length+" Grafiken erstellt …";
      }
      if(!files.length) throw Error("Keine exportierbaren Grafiken");
      status=files.length+" Grafiken im ZIP"+(skipped.length?" · "+skipped.length+" ausgelassen (siehe Textdatei)":"");
      if(skipped.length) files.push({name:"FEHLENDE_GRAFIKEN.txt",bytes:new TextEncoder().encode(skipped.join("\n"))});
      const name=states?"alle-Bundeslaender-Monatsabweichungen":scope==="all"?"alle-Sendungen":group.replaceAll(" ","-");
      save(zipFiles(files),"Sendegrafiken_"+PARAMETERS[state.p].name+"_"+name+"_"+
        (states?monthKey(state.endY,state.endM):state.wholeYear?"Ganzes_Jahr_"+state.y:monthKey(state.y,state.m))+"_Ref_"+state.reference+".zip");
    } catch(e) {status=e.message;}
    finally {
      busy=false;controls.forEach(e=>e.disabled=false);
      $("chronStart").disabled=$("chronRange").value!=="custom";
      refresh();$("status").textContent=status;
    }
  }
  $("group").onchange=()=>{areaOptions();load();};
  $("parameter").onchange=()=>{setParameter();load();};
  $("metric").onchange=()=>{resetAxis("barAxis",false);refresh();};
  $("chronRange").onchange=()=>{$("chronRange").dataset.chosen="1";load();};
  $("month").onchange=()=>{
    if(isReview()!==!!state?.wholeYear) resetAxis("barAxis");
    load();
  };
  $("yearStep").onchange=refresh;
  for(const id of ["area","reference","barRange","first","year","chronStart","chronEnd"]) $(id).onchange=()=>load();
  $("reload").onclick=()=>load(true);
  for(const [prefix,key] of [["bar","bars"],["daily","daily"],["chron","chron"]]) {
    $(prefix+"Download").onclick=()=>download(key);
    $(prefix+"Svg").onclick=()=>download(key,"svg");
    $(prefix+"Pdf").onclick=()=>download(key,"pdf");
  }
  $("background").onchange=refresh;
  $("differenceFill").onchange=refresh;
  $("zip").onclick=batch;
  for(const prefix of ["barAxis","chronAxis"]) {
    for(const suffix of ["YStep","YMin","YMax","XStep"]) $(prefix+suffix).onchange=refresh;
    $(prefix+"AxisReset").onclick=()=>{resetAxis(prefix);refresh();};
  }
  setParameter();load();
})();
</script></body></html>`;
}
