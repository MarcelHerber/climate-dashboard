"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const core=require("../stratosphere_s2s_maps.js");

function run(cycle="2026-12-15T00:00:00Z"){
 const start=Date.parse(cycle);
 return {schema:1,cycle_utc:cycle,days:Array.from({length:47},(_,i)=>({
  day:i,step_h:24*i,image:"t10_anom_d"+String(i).padStart(2,"0")+".png",
  valid:new Date(start+i*86400000).toISOString().slice(0,10),polar_cap_anomaly_k:i===30?12.34:-1.5,
  u60_mean_ms:i===30?-3.2:null,vortex_low:{dam:2896.4,lat:70.5,lon:-60}}))};
}

test("Index: nur gültige Läufe, neueste zuerst",()=>{
 const runs=core.validIndex({runs:[
  {cycle_utc:"2026-12-14T00:00:00Z",path:"20261214/"},
  {cycle_utc:"2026-12-15T00:00:00Z",path:"20261215/"},
  {cycle_utc:"2026-12-16T12:00:00Z",path:"20261216/"},
  {cycle_utc:"2026-12-13T00:00:00Z",path:"../x/"},
  {cycle_utc:"2026-12-12T00:00:00Z",path:"20261211/"}]});
 assert.deepEqual(runs.map(r=>r.path),["20261215/","20261214/"]);
 assert.deepEqual(core.validIndex(null),[]);
});

test("Laufprüfung verlangt 47 fortlaufende Tage",()=>{
 const e={cycle_utc:"2026-12-15T00:00:00Z",path:"20261215/"};
 assert.equal(core.validRun(run(),e),true);
 const short=run();short.days.pop();
 assert.equal(core.validRun(short,e),false);
 const gap=run();gap.days[10].valid="2026-12-26";
 assert.equal(core.validRun(gap,e),false);
 const other=run("2026-12-14T00:00:00Z");
 assert.equal(core.validRun(other,e),false);
 const bad=run();bad.days[3].image="../x.png";
 assert.equal(core.validRun(bad,e),false);
});

test("Bildadresse und Beschriftung",()=>{
 const e={cycle_utc:"2026-12-15T00:00:00Z",path:"20261215/"},r=run();
 assert.equal(core.imageUrl(e,r.days[30]),core.BASE+"20261215/t10_anom_d30.png?v=2026-12-15");
 assert.ok(core.BASE.startsWith("https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/stratosphere-s2s-maps-data/"));
 assert.deepEqual(core.caption(r,30),["Tag 30 · gültig Do 14.01.2027 00 UTC","Polkappe 60–90° N +12,3 K",
  "U60N-Mittel -3,2 m/s","Wirbelzentrum 2896 dam bei 70,5° N, 60,0° W"]);
 assert.deepEqual(core.caption(r,0).slice(0,2),["Tag 0 · gültig Di 15.12.2026 00 UTC","Polkappe 60–90° N -1,5 K"]);
 assert.equal(core.runLabel(e),"Lauf 15.12.2026 00 UTC");
});
