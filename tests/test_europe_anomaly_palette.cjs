// Compare directly with the HYRAS palette; verify rendering and export share it.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const js = fs.readFileSync("europa_stationsanomalien.js", "utf8");
const py = fs.readFileSync("scripts/build_hyras_daily_anomaly_maps.py", "utf8");
const ticks = JSON.parse("[" + py.match(/DAILY_ANOMALY_TICKS = \[([\s\S]*?)\]/)[1].replace(/,\s*$/, "") + "]");
const colors = [...py.match(/DAILY_ANOMALY_COLORS = \[([\s\S]*?)\]/)[1].matchAll(/"([^"]+)"/g)].map(m => m[1]);
const cut = (a,b) => js.slice(js.indexOf(a), js.indexOf(b,js.indexOf(a)));
const ctx = vm.createContext({});
vm.runInContext(cut("const METRICS =","// Rekordrichtungen:")+
  cut("const NA_COLOR =","const CACHE_MAX")+
  cut("const tenth =","const fmt1 =")+
  cut("const DAILY_ANOMALY_TICKS =","/* ------------------------------------------------------------------ Zustand */")+
  'const S={F:{tx_anom:0,tn_anom:1,tm_anom:2,tx:3,tn:4,tm:5}};'+
  cut("function colorFor(","function legend(m)")+
  'globalThis.api={METRICS,colorFor,legendModel,dailyAnomalyColor,acol};',ctx);
const api=ctx.api;
for (const name of ["tx_anom","tn_anom"]) {
  const m=api.METRICS[name], legend=api.legendModel(m).items;
  assert.deepEqual(Array.from(legend,x=>x[1]),colors);
  assert.equal(legend.length,21);
  const index=name==="tx_anom"?0:1;
  for(let i=0;i<ticks.length;i++){
    const row=[0,0,0,0,0,0];row[index]=ticks[i]*10;
    assert.equal(api.colorFor(row,m),colors[i+1]);
    row[index]=ticks[i]*10-1;
    assert.equal(api.colorFor(row,m),colors[i]);
  }
  assert.equal(api.colorFor([null,null,0],m),"#aeb6bc");
}
assert.equal(api.colorFor([0,0,160],api.METRICS.tm_anom),api.acol(160));
assert.equal(api.legendModel(api.METRICS.tm_anom).items.length,7);
assert.equal(api.colorFor([0,0,0,300,0,0],api.METRICS.tx),"#d66f43");
console.log("Europe Tmax/Tmin anomaly colors and legend match HYRAS; Tmean and absolute unchanged.");
