const test=require("node:test");
const assert=require("node:assert/strict");
const {isoDates,precipitationValue,precipitationCoverage,precipitationStationData,formatStationValue,accumulate}=require("../hyras_regional.js");
const dates=isoDates("2026-01-30","2026-02-02");
const labels=isoDates("2026-01-01","2026-12-31").map(d=>d.slice(5));
const idx={current_year:2026,data_through:"2026-12-26",reference_period:"1991-2020",minimum_reference_years:5,labels};
const row={id:"01234",reference_years:30,map:{climate_mean_cumulative:labels.map((_,i)=>2*(i+1))}};
const jan=Array(31).fill(null),feb=Array(28).fill(null);
jan[29]=0;jan[30]=4;feb[0]=6;feb[1]=2;
const months=new Map([["2026-01",{stations:{"01234":jan}}],["2026-02",{stations:{"01234":feb}}]]);
function config(metric,reference="1991-2020"){return {parameter:"precipitation",metric,reference}}
test("four exact days across month boundary: sum, difference and percent",()=>{
 assert.equal(precipitationValue(row,dates,months,idx,config("sum")),12);
 assert.equal(precipitationValue(row,dates,months,idx,config("anomaly")),4);
 assert.equal(precipitationValue(row,dates,months,idx,config("percent")),150);
});
test("missing and negative values are not zero; a real zero is valid",()=>{
 assert.equal(precipitationValue(row,dates.slice(0,1),months,idx,config("sum")),0);
 assert.equal(precipitationValue(row,[...dates,"2026-02-03"],months,idx,config("sum")),undefined);
 const bad=new Map([["2026-01",{stations:{"01234":[...Array(29).fill(null),-999]}}]]);
 assert.equal(precipitationValue(row,dates.slice(0,1),bad,idx,config("sum")),undefined);
});
test("no invented reference: old period or insufficient years",()=>{
 assert.equal(precipitationValue(row,dates,months,idx,config("percent","1961-1990")),undefined);
 assert.equal(precipitationValue({...row,reference_years:0},dates,months,idx,config("percent")),undefined);
 assert.equal(precipitationValue({...row,reference_years:0},dates,months,idx,config("sum")),12);
 assert.ok(precipitationCoverage(idx,dates,config("percent","1961-1990")));
 assert.ok(precipitationCoverage(idx,isoDates("2025-12-01","2026-01-01"),config("sum")));
 assert.ok(precipitationCoverage(idx,isoDates("2026-12-26","2026-12-27"),config("sum")));
 assert.equal(precipitationCoverage(idx,dates,config("percent")),"");
});
test("leap day cannot silently disappear from reference comparison",()=>{
 const d=isoDates("2028-02-28","2028-03-01");
 assert.ok(precipitationCoverage({...idx,current_year:2028,data_through:"2028-12-31"},d,config("percent")));
});
test("percent is not a signed anomaly; temperature inspection stays in K",()=>{
 assert.equal(formatStationValue(config("percent"),103.1,true),"103 %");
 assert.equal(formatStationValue(config("sum"),5,true),"5,0 l/m²");
 assert.equal(formatStationValue(config("anomaly"),5,true),"+5,0 l/m²");
 assert.equal(formatStationValue({parameter:"tmean",metric:"anomaly"},2,true),"+2,0 K");
 assert.equal(accumulate([{rows:[[0,null,null,15]]},{rows:[[0,null,null,25]]}],3).get(0),2);
});

test("RR layer requests matching compact month files, filters regions, and projects actual stations",async()=>{
 const station={...row,name:"Teststation",state:"Niedersachsen",latitude:52,longitude:10,height:80};
 const index={...idx,ready:true,generated_at:"snapshot",current_files:["station_precip_current/01.json","station_precip_current/02.json","station_precip_current/03.json"],stations:[station,{...station,id:"99999",state:"Hessen"}]};
 const calls=[];
 let failFebruary=false;
 const prevFetch=global.fetch,prevDocument=global.document;
 global.document={getElementById:()=>({checked:false})};
 global.fetch=async url=>{
  calls.push(url);
  if(failFebruary&&url.includes("/03.json"))return {ok:false,status:404};
  const p=url.includes("/01.json")?{...months.get("2026-01"),year:2026,month:1,data_through:idx.data_through}:url.includes("/02.json")?{...months.get("2026-02"),year:2026,month:2,data_through:idx.data_through}:index;
  return {ok:true,json:async()=>p};
 };
 try{
  const geo={g:{width:2,height:2,x_indices:[0,1],y_indices:[0,1],lon:[[9,11],[9,11]],lat:[[53,53],[51,51]]}};
  const result=await precipitationStationData({...config("percent"),start:dates[0],end:dates.at(-1)},geo,"Niedersachsen",true);
  assert.equal(result.stations.length,1);
  assert.equal(result.stations[0].value,150);
  assert.equal(result.stations[0].name,"Teststation");
  assert.equal(calls.length,3);
  assert.ok(calls.includes("station_precip_current/01.json?v=snapshot&rr=2"));
  failFebruary=true;
  const unavailable=await precipitationStationData({...config("sum"),start:"2026-03-01",end:"2026-03-02"},geo,"Niedersachsen",true);
  assert.equal(unavailable.stations.length,1);
  assert.equal(unavailable.stations[0].value,undefined);
  assert.match(unavailable.note,/HTTP 404/);
 }finally{global.fetch=prevFetch;global.document=prevDocument}
});
