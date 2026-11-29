// Verify the approved shared 13-class ±12 K Europe anomaly palette.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const js = fs.readFileSync("europa_stationsanomalien.js", "utf8");
const cut = (a,b) => {
  const start = js.indexOf(a), end = js.indexOf(b,start);
  assert.ok(start >= 0 && end > start, a);
  return js.slice(start,end);
};
const api = new Function(
  cut("const METRICS =","// Rekordrichtungen:")+
  cut("const NA_COLOR =","const CACHE_MAX")+
  cut("const tenth =","const fmt1 =")+
  cut("function acol(v)","/* ------------------------------------------------------------------ Zustand */")+
  'const S={F:{tx_anom:0,tn_anom:1,tm_anom:2,tx:3,tn:4,tm:5}}; let mode="all"; const $=id=>id==="eaStations"?{value:mode}:null;'+
  cut("function colorFor(","function stripHtml(")+
  'return {METRICS,colorFor,legendModel,acol,setMode:value=>{mode=value;}};'
)();
const edges = [-12,-9,-7,-5,-3,-1,1,3,5,7,9,12];
const colors = ["#0a3670","#1d5ea2","#3984bb","#6eacd1","#a8d0e4","#d6e6ee","#ebe9e4","#faddcc","#f8b799","#e68367","#ca4c41","#ac162a","#8c0a24"];
const labels = ["−12","−9","−7","−5","−3","−1","+1","+3","+5","+7","+9","+12"];
function expected(t) {
  if(t<=-120)return 0;
  if(t<=-90)return 1;
  if(t<=-70)return 2;
  if(t<=-50)return 3;
  if(t<=-30)return 4;
  if(t<=-10)return 5;
  if(t<10)return 6;
  if(t<30)return 7;
  if(t<50)return 8;
  if(t<70)return 9;
  if(t<90)return 10;
  if(t<120)return 11;
  return 12;
}
for(const [i,name] of ["tx_anom","tn_anom","tm_anom"].entries()){
  const m=api.METRICS[name], legend=api.legendModel(m);
  assert.deepEqual(legend.strip.edges,edges);
  assert.deepEqual(legend.strip.colors,colors);
  assert.deepEqual(legend.strip.labels,labels);
  assert.equal(legend.items.length,0);
  for(let t=-300;t<=300;t++){
    const row=[0,0,0,0,0,0];row[i]=t;
    assert.equal(api.colorFor(row,m),colors[expected(t)],name+" "+t);
  }
  assert.equal(api.colorFor([null,null,null],m),"#aeb6bc");
}
for(const [name,count] of [["tx",6],["tn",6],["tm",7],["records",3]]){
  const legend=api.legendModel(api.METRICS[name]);
  assert.equal(legend.strip,null);
  assert.equal(legend.items.length,count);
}
assert.equal(api.colorFor([0,0,0,300,0,0],api.METRICS.tx),"#d66f43");
for (const mode of ["all","year","day"]) {
  api.setMode(mode);
  for (const m of Object.values(api.METRICS)) {
    const notes=api.legendModel(m).notes;
    assert.equal(notes.some(n=>n.label==="kein Wert an diesem Tag"), mode!=="day", mode+" "+m.label);
  }
}
console.log("Europe shared ±12 K palette: 1803 marker color checks, legends and absolute modes passed.");
