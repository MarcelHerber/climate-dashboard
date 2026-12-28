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
  assert.equal(fetched.length,0);
  for (const [path,suffix] of [
    ["observations?year=2020","hyras-data/tmean/regions/current_2020.json"],
    ["observations?year=2020&parameter=rain","bundeslaender-data-precipitation/2020.json"],
    ["observations?year=2020&parameter=sun","bundeslaender-data-sunshine/2020.json"],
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
  const climate=dailyReference(p,{reference_period:"1991-2020",months:{"02":{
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
console.log("PASS: private broadcast routes, archives, monthly normals, daily totals and GEFS gaps");
