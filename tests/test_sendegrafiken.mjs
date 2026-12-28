// Run with Node 24, without live data, credentials or browser dependencies.
import assert from "node:assert/strict";
import vm from "node:vm";
import worker from "../alpenwetter-worker/src/index.js";

const env = {ALPENWETTER_PASSWORD:"local-test-only"};
const request = (path,options={}) =>
  worker.fetch(new Request("https://test.example"+path,options),env);
const api = "/api/sendegrafiken/";
for (const key of ["history","climate","observations","outlook","city-months"]) {
  const response = await request(api+key+"?parameter=rain&year=2020");
  assert.equal(response.status,401);
}
assert.doesNotMatch(await (await request("/sendegrafiken")).text(),/id="parameter"/);
const session=await request("/login",{
  method:"POST",body:new URLSearchParams({password:env.ALPENWETTER_PASSWORD,next:"/sendegrafiken"})
});
assert.equal(session.status,303);
assert.equal(session.headers.get("location"),"/sendegrafiken");
const options={headers:{Cookie:session.headers.get("set-cookie").split(";")[0]}};
const html=await (await request("/sendegrafiken",options)).text();
for (const param of ["rain","sun","temp"]) assert.ok(html.includes('value="'+param+'"'));
const script=html.split("<script>")[1].split("</script>")[0];
new vm.Script(script);
const context=vm.createContext({Date});
vm.runInContext(script.split("(function sendegrafikenClient")[0],context);
const {anomaly,monthSeries,dailyReference,monthDetail,historical,chronological}=context;

const origFetch=globalThis.fetch;
const fetched=[];
try {
  globalThis.fetch=async url=>{
    fetched.push(String(url));
    if (url.endsWith("/2000.json")) {
      const dates=Array.from({length:29},(_,i)=>"2000-02-"+String(i+1).padStart(2,"0"));
      return Response.json({year:2000,dates,parameter:"precipitation",
        regions:{Bremen:dates.map(()=>2),Hamburg:dates.map((_,i)=>i===8?null:3)}});
    }
    return Response.json({});
  };
  const proxy=path=>request(api+path,options);
  for (const bad of ["__proto__","constructor","../main","unknown",""]) {
    assert.equal((await proxy("climate?parameter="+bad)).status,400);
  }
  assert.equal((await proxy("observations?parameter=sun&year=1991x")).status,400);
  assert.equal((await proxy("city-months?parameter=rain&years=2000,1900")).status,400);
  for (const bad of ["1960-1990","__proto__","constructor",""]) {
    assert.equal((await proxy("climate?reference="+bad)).status,400);
  }
  assert.equal(fetched.length,0);
  for (const [path,suffix] of [
    ["observations?year=2020","hyras-data/tmean/regions/current_2020.json"],
    ["observations?year=2020&parameter=rain","bundeslaender-data-precipitation/2020.json"],
    ["observations?year=2020&parameter=sun","bundeslaender-data-sunshine/2020.json"],
    ["climate?parameter=temp","hyras-data/tmean/regions/climate_1991_2020.json"],
    ["climate?parameter=temp&reference=1961-1990","hyras-data/tmean/regions/climate_1961_1990.json"],
    ["climate?parameter=rain&reference=1961-1990","state-monthly-reference-1961-1990/daily_precip_reference_1961_1990.json"],
    ["climate?parameter=sun&reference=1961-1990","state-monthly-reference-1961-1990/daily_sun_reference_1961_1990.json"],
    ["climate?parameter=rain","state-monthly-daily-reference/daily_precip_reference_1991_2020.json"],
    ["climate?parameter=sun","state-monthly-daily-sun/daily_sun_reference_1991_2020.json"],
    ["outlook?parameter=rain","state-monthly-precip/state_monthly_precip.json"],
    ["outlook?parameter=sun","state-monthly-sun/state_monthly_sun.json"]
  ]) {
    assert.equal((await proxy(path)).status,200);
    assert.ok(fetched.at(-1).endsWith("/"+suffix));
  }
  const compact=await (await proxy("city-months?parameter=rain&years=2000")).json();
  assert.deepEqual(compact.years[2000],[{area:"Bremen",date:"2000-02",rain:58}]);
} finally { globalThis.fetch=origFetch; }

assert.equal(anomaly("temp",12,10),2);
assert.equal(anomaly("rain",75,50),50);
assert.equal(anomaly("rain",0,50),-100);
assert.equal(anomaly("sun",30,60),-50);
assert.equal(anomaly("sun",2,0),null);
assert.equal(anomaly("rain",null,50),null);
const dates=Array.from({length:29},(_,i)=>"2024-02-"+String(i+1).padStart(2,"0"));
const history=Array.from({length:30},(_,i)=>({area:"Deutschland",date:(1991+i)+"-02",rain:50,sun:100,temp:2}));
for (const p of ["sun","rain","temp"]) {
  const unit=p==="sun"?"h":"mm";
  const values=dates.slice(0,27).map(()=>2);
  const observed={dates,regions:{Deutschland:values}};
  const climate=dailyReference(p,p==="temp"?{reference:"1991-2020",regions:{}}:{reference_period:"1991-2020",months:{"02":{
    dates:dates.map(x=>x.slice(5)),regions:{Deutschland:{["daily_"+unit]:dates.map(()=>3)}}
  }}});
  const gefs={run:new Date().toISOString(),forecast_from:dates[26],forecast_through:dates[28],
    stats:{mean:dates.map((_,i)=>i<26?null:p==="temp"?2:52+(i-25)*5)}};
  const outlook={dates,regions:{Deutschland:{observed_through:dates[25],
    observed_running:dates.map(()=>p==="temp"?2:52),models:{gefs}}}};
  const series=monthSeries(p,"Deutschland",history,climate,observed,outlook);
  const d=historical(series,2024,2,1991);
  assert.equal(d.provisional,true);
  assert.equal(d.value,p==="temp"?2:64); // Measured 54 + two new days of 5 each.
  if(p!=="temp") {
    assert.equal(d.obs[26],54);
    assert.equal(d.clim.at(-1),87);
    assert.equal(d.fc[27],59);
  }
  for(const n of [12,24,36]) {
    const ch=chronological(series,2024,2,String(n));
    assert.equal(ch.bars.length,n);
    assert.equal(ch.firstKey,(2024-n/12)+"-03");
    assert.equal(ch.bars.at(-1).value,d.value);
    assert.equal(ch.bars.at(-1).provisional,true);
    assert.equal(ch.bars[0].delta,null);
  }
  gefs.forecast_through=dates[27];
  assert.equal(monthDetail(series,2024,2).value,null);
  gefs.forecast_through=dates[28];
  gefs.run=new Date(Date.now()-49*3600000).toISOString();
  assert.equal(monthDetail(series,2024,2).value,null);
  gefs.run=new Date().toISOString();
  series.byDay.delete(dates[12]);
  const incomplete=monthDetail(series,2024,2);
  assert.equal(incomplete.hasForecast,false);
  assert.equal(incomplete.value,null);
  if(p!=="temp") assert.equal(incomplete.obs[13],null);
  series.byMonth.set("2024-02",17);
  assert.equal(monthDetail(series,2024,2).value,17);
  assert.equal(monthDetail(series,2024,2).provisional,false);
  assert.equal(monthDetail(monthSeries(p,"Deutschland",history.slice(1)),2024,2).normal,null);
}
const cityClimate=dailyReference("sun",{reference_period:"1991-2020",months:{"02":{
  dates:dates.map(d=>d.slice(5)), regions:{Bremen:{daily_h:dates.map(()=>2),official_month_total_h:50}}
}}});
const city=monthSeries("sun","Bremen",[],cityClimate,{dates,regions:{Bremen:dates.map(()=>2)}});
const cityDetail=monthDetail(city,2024,2);
assert.equal(cityDetail.value,58);
assert.equal(cityDetail.normal,50);
assert.equal(cityDetail.provisional,false);
assert.equal(chronological(city,2024,2,"12").missing,11);
// An annual comparison requires twelve complete months for each bar,
// and thirty complete annual values for the reference.
const {yearValue,yearReview}=context;
assert.match(html,/value="year">Ganzes Jahr/);
assert.match(html,/value="all">Seit Messbeginn/);
assert.equal(yearValue("rain",2026,Array(12).fill(0)),0);
assert.equal(yearValue("sun",2026,Array(11).fill(1)),null);
const feb=Array(12).fill(0);
feb[1]=10;
assert.equal(yearValue("temp",2024,feb),290/366);
assert.equal(yearValue("temp",2026,feb),280/365);
feb[5]=null;
assert.equal(yearValue("temp",2024,feb),null);
const fullYears=(a,b)=>Array.from({length:b-a+1},(_,i)=>
  Array.from({length:12},(_,m)=>({area:"Deutschland",date:(a+i)+"-"+String(m+1).padStart(2,"0"),
    temp:8,rain:50,sun:a+i>=1951?100:null}))).flat();
const archive=fullYears(1881,2026);
const last=archive.at(-1);
last.temp=9;last.rain=0;last.sun=200;
for(const p of ["temp","rain","sun"]) {
  const s=monthSeries(p,"Deutschland",archive);
  const review=yearReview(s,2026,1881);
  assert.equal(review.bars[0].year,p==="sun"?1951:1881);
  assert.equal(review.bars.length,p==="sun"?76:146);
  assert.equal(review.normal,p==="temp"?8:p==="rain"?600:1200);
  assert.equal(review.value,p==="temp"?8+31/365:p==="rain"?550:1300);
  assert.equal(review.bars.at(-1).value,review.value);
  assert.equal(review.obs.length,12);
  assert.equal(review.obs[11],p==="temp"?9:review.value);
  assert.equal(review.provisional,false);
  assert.equal(yearReview(s,2026,2000).bars.length,27);
  s.byMonth.delete("2004-02");
  const gap=yearReview(s,2026,1991);
  assert.equal(gap.normal,null);
  assert.equal(gap.historicMissing,1);
  assert.equal(gap.bars.find(b=>b.year===2004).value,null);
  s.byMonth.delete("2026-03");
  const unfinished=yearReview(s,2026,1991);
  assert.equal(unfinished.value,null);
  if(p!=="temp") assert.equal(unfinished.obs.at(-1),null);
}

// The chart start year does not restrict the normal. Ensure both endpoints
// are included and the daily curve never takes data from another period.
const old="1961-1990";
assert.match(html,/id="reference".*1991–2020.*1961–1990/);
const both=archive.map(r=>r.date>="1961" && r.date<"1991"?{...r,temp:6,rain:40,sun:80}:r);
for (const p of ["temp","rain","sun"]) {
  const unit=p==="rain"?"mm":"h";
  const doc=p==="temp"?{reference:old,regions:{Deutschland:{"01-01":3}}}:
    {reference_period:old,months:{"01":{dates:["01-01"],regions:{
      Deutschland:{["daily_"+unit]:[3]},Bremen:{["official_month_total_"+unit]:91}
    }}}};
  assert.throws(()=>dailyReference(p,doc),/Tagesreferenz/);
  const c=dailyReference(p,doc,old);
  const series=monthSeries(p,"Deutschland",both,c,null,null,old);
  const jan=historical(series,2026,1,2021);
  assert.equal(jan.normal,{temp:6,rain:40,sun:80}[p]);
  assert.equal(jan.clim[0],3);
  assert.equal(jan.reference,old);
  const ch=chronological(series,2026,1,"12");
  assert.equal(ch.bars.at(-1).delta,p==="temp"?2:25);
  assert.equal(ch.reference,old);
  assert.equal(yearReview(series,2026,2021).normal,{temp:6,rain:480,sun:960}[p]);
  if(p!=="sun") assert.equal(yearReview(series,2026,2021,"daily").clim[0],3);
  else assert.equal(monthSeries(p,"Bremen",[],c,null,null,old).normals[0],91);
  for (const date of ["1961-01","1990-01"]) {
    const gap=monthSeries(p,"Deutschland",both.filter(r=>r.date!==date),c,null,null,old);
    assert.equal(gap.normals[0],null);
    assert.equal(yearReview(gap,2026,2021).normal,null);
  }
}

const days=Array.from({length:365},(_,i)=>new Date(Date.UTC(2026,0,i+1)).toISOString().slice(0,10));
const dec=days.slice(-31);
const g={run:new Date().toISOString(),forecast_from:dec[29],forecast_through:dec[30],
  stats:{mean:[...Array(29).fill(null),31,33]}};
const rainYear=monthSeries("rain","Deutschland",archive.slice(0,-1),null,
  {dates:days,regions:{Deutschland:Array(363).fill(1)}},
  {dates:dec,regions:{Deutschland:{observed_through:dec[28],observed_running:dec.map((_,i)=>i+1),models:{gefs:g}}}});
const annual=yearReview(rainYear,2026,1881);
assert.equal(annual.value,11*50+33);
assert.equal(annual.provisional,true);
assert.equal(annual.obs[11],null);
assert.equal(annual.fc[11],annual.value);
assert.equal(annual.forecastFrom,"2026-12-30");
const curve=yearReview(rainYear,2026,1881,"daily");
assert.equal(curve.dates.length,365);
assert.equal(curve.obs[31],32);
assert.equal(curve.fc[364],367);
assert.equal(curve.value,annual.value);
rainYear.byDay.delete("2026-12-14");
assert.equal(yearReview(rainYear,2026,1881).value,null);
assert.equal(yearReview(rainYear,2026,1881,"daily").hasForecast,false);
console.log("PASS: protected broadcast studio, monthly and annual comparisons, leap years, data gaps and forecasts");
