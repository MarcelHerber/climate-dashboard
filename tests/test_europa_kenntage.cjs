const assert=require("node:assert/strict");const {defs,event,accumulate,fresh,datesBetween,value}=require("../europa_kenntage.js");
const F={tx:0,tn:1,tx_anom:2};
for(const [kind,d] of Object.entries(defs)){if(!d[1])continue;const s={kind,field:d[1],op:d[2],threshold:d[3]},row=[0,0];row[F[s.field]]=s.threshold*10;assert.equal(event(row,F,s),s.op==="ge"||s.op==="le");row[F[s.field]]=null;assert.equal(event(row,F,s),null);}
assert.equal(event([10,-10],F,{kind:"thaw"}),true);assert.equal(event([0,-10],F,{kind:"thaw"}),false);assert.equal(event([10,null],F,{kind:"thaw"}),null);
assert.equal(event([0,0,100],F,{kind:"anomaly",field:"tx_anom",op:"ge",threshold:10}),true);
const st=fresh();[true,true,null,true,false,true,true,true].forEach((v,i)=>accumulate(st,v,"2026-01-0"+(i+1)));assert.equal(st.valid,7);assert.equal(st.count,6);assert.equal(st.longest,3);assert.equal(st.first,"2026-01-01");assert.equal(st.last,"2026-01-08");assert.equal(value(st,"pct"),600/7);assert.equal(datesBetween("2024-02-28","2024-03-01").length,3);console.log("Kenntage: Grenzwerte, fehlende Werte, Serien, Schaltjahr OK.");
