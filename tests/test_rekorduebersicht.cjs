"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const core=require("../rekorduebersicht_core.js");

const COLUMNS=["cat","src","where","metric","period","date","value","station","prev","prev_date","prev_station","rank","flags","since"];
function doc(){
 return {
  version:1,year:2026,generated_at:"2026-12-17T08:00:00Z",columns:COLUMNS,
  states:["Bayern","Berlin","Brandenburg","Hessen"],
  areas:{"Deutschland":["Deutschland"],"Bayern":["Bayern"],"Brandenburg":["Brandenburg"],"Brandenburg/Berlin":["Berlin"],"Hessen":["Hessen"]},
  sources:{
   gm:{label:"DWD-Gebietsmittel",level:"land",status:"ok",data_through:"2026-11-30"},
   gmk:{label:"DWD-Gebietsmittel · Kenntage",level:"land",status:"pending",data_through:"2025-12-31",note:"erst nach Jahresende"},
   hy:{label:"HYRAS",level:"land",status:"ok",data_through:"2026-12-15"},
   abs:{label:"Allzeit",level:"station",status:"ok"},cal:{label:"Kalendertag",level:"station",status:"ok"},
   dek_st:{label:"Dekade Station",level:"station",status:"ok"},dek_land:{label:"Dekade Land",level:"land",status:"ok"},
   jx:{label:"Jahresextreme",level:"land",status:"carried",data_through:"2026-12-13",note:"Nicht aktualisiert"}
  },
  metrics:{
   gm_temp_high:{label:"Temperatur",unit:"°C",dir:"high",theme:"warm",digits:1},
   gm_rain_low:{label:"Niederschlag",unit:"mm",dir:"low",theme:"trocken",digits:0},
   gm_sun_high:{label:"Sonne",unit:"h",dir:"high",theme:"sonne",digits:0},
   hy_tmax_high:{label:"Tmax-Flächenmittel · höchster Tageswert",unit:"°C",dir:"high",theme:"warm",digits:1},
   st_tx_high:{label:"Tmax · höchster Wert aller Zeiten",unit:"°C",dir:"high",theme:"warm",digits:1},
   cal_tn_low:{label:"Tmin · Kalendertagsrekord",unit:"°C",dir:"low",theme:"kalt",digits:1},
   dek_txk_high:{label:"Höchstes Tmax",unit:"°C",dir:"high",theme:"warm",digits:1},
   dek_sum:{label:"Nasseste vollständige Dekade",unit:"mm",dir:"high",theme:"nass",digits:1},
   jx_hot_days_max:{label:"Max. Hitzetage ≥30 °C",unit:"Tage",dir:"high",theme:"warm",digits:0}
  },
  stations:{"02600":["Kitzingen","Bayern",188,1947],"00433":["Berlin-Tempelhof","Berlin",48,1938],"09999":["Neu","Hessen",100,2010]},
  rows:[
   ["monat","gm","Hessen","gm_temp_high","month:06",null,19.6,null,19.48,"2003",null,1,0,1881],
   ["jahreszeit","gm","Brandenburg/Berlin","gm_sun_high","season:spring",null,726.9,null,707,"2020",null,1,0,1951],
   ["jahreszeit","gm","Bayern","gm_rain_low","season:winter",null,80,null,70,"1964",null,2,0,1881],
   ["jahr","gm","Bayern","gm_temp_high","ytd:11",null,11.2,null,11.1,"2022",null,1,2,1881],
   ["kalendertag","hy","Deutschland","hy_tmax_high","day:06-27","2026-06-27",36.1,null,35.2,"2019-06-27",null,1,1,1951],
   ["absolut","abs","02600","st_tx_high","abs","2026-06-26",40.8,null,40.3,"2015-07-05",null,1,1,null],
   ["kalendertag","cal","00433","cal_tn_low","day:01-04","2026-01-04",-18.2,null,-18.2,"1940-01-04",null,1,5,null],
   ["kalendertag","cal","09999","cal_tn_low","day:01-05","2026-01-05",-12,null,-11,"2015-01-05",null,1,1,null],
   ["dekade","dek_land","Bayern","dek_txk_high","decade:06-3","2026-06-26",40.8,"02600",null,null,null,1,1,null],
   ["kenntage","jx","Bayern","jx_hot_days_max","year",null,54,"02600",51,"2018","02600",1,3,1881]
  ]
 };
}
const base={area:"",month:0,level:"",cat:"",theme:"",minYears:0,ranks:false,ties:true,running:true,prelim:true};

test("decode maps columns and sections",()=>{
 const d=doc(),rows=core.decode(d);
 assert.equal(rows.length,10);
 assert.equal(rows[0].where,"Hessen");
 assert.equal(core.sectionOf(rows[9]).id,"kenntage");
 assert.equal(core.sectionOf(rows[8]).id,"land");
 assert.equal(core.sectionOf(rows[6]).id,"cal");
});

test("Bundesland filter covers areas, DWD combinations and station states",()=>{
 const d=doc(),rows=core.decode(d);
 const berlin=core.filterRows(d,rows,{...base,area:"Berlin"});
 assert.deepEqual(berlin.map(r=>r.where).sort(),["00433","Brandenburg/Berlin"]);
 const bayern=core.filterRows(d,rows,{...base,area:"Bayern",ranks:true});
 assert.deepEqual(new Set(bayern.map(r=>r.where)),new Set(["Bayern","02600"]));
 const de=core.filterRows(d,rows,{...base,area:"Deutschland"});
 assert.deepEqual(de.map(r=>r.where),["Deutschland"]);
});

test("Monatsfilter nutzt Datum oder Bezugszeitraum; Winter umfasst Dezember bis Februar",()=>{
 const d=doc(),rows=core.decode(d);
 assert.deepEqual(core.monthsOf(rows[2]),[12,1,2]);
 assert.deepEqual(core.monthsOf(rows[3]),[]);
 const june=core.filterRows(d,rows,{...base,month:6});
 assert.deepEqual(june.map(r=>r.src).sort(),["abs","dek_land","gm","hy"]);
 const jan=core.filterRows(d,rows,{...base,month:1,ranks:true});
 assert.ok(jan.some(r=>r.period==="season:winter"));
 assert.ok(!jan.some(r=>r.period==="ytd:11"));
});

test("Platz 2–3, Gleichstände, laufend, vorläufig und Mindest-Messreihe",()=>{
 const d=doc(),rows=core.decode(d);
 assert.equal(core.filterRows(d,rows,base).some(r=>r.rank>1),false);
 assert.equal(core.filterRows(d,rows,{...base,ranks:true}).some(r=>r.rank===2),true);
 assert.equal(core.filterRows(d,rows,{...base,ties:false}).some(r=>r.where==="00433"),false);
 assert.equal(core.filterRows(d,rows,{...base,running:false}).some(r=>r.period==="ytd:11"),false);
 assert.equal(core.filterRows(d,rows,{...base,prelim:false}).every(r=>!(r.flags&1)),true);
 const long=core.filterRows(d,rows,{...base,minYears:30});
 assert.equal(long.some(r=>r.where==="09999"),false);
 assert.equal(long.some(r=>r.where==="00433"),true);
});

test("Texte: Superlative, Zeiträume, Station und bisheriger Rekord",()=>{
 const d=doc(),rows=core.decode(d);
 assert.equal(core.recordText(d,rows[0]),"wärmster Juni seit 1881");
 assert.equal(core.recordText(d,rows[1]),"sonnigster Frühling seit 1951");
 assert.equal(core.recordText(d,rows[2]),"zweittrockenster Winter seit 1881");
 assert.equal(core.recordText(d,rows[3]),"wärmster Zeitraum Januar–November seit 1881");
 assert.equal(core.periodText(d,rows[2]),"Winter 2025/26");
 assert.equal(core.periodText(d,rows[8]),"21.–30.06.2026 (3. Dekade)");
 assert.equal(core.periodText(d,{...rows[8],period:"decade:02-3"}),"21.–28.02.2026 (3. Dekade)");
 assert.equal(core.recordText(d,rows[8]),"Höchstes Tmax der 3. Dekade Juni · alle Stationen");
 assert.equal(core.recordText(d,{...rows[8],src:"dek_st",metric:"dek_sum"}),"Nasseste vollständige Dekade (3. Dekade Juni)");
 assert.equal(core.recordText(d,rows[9]),"meiste Hitzetage ≥30 °C an einer Station seit 1881");
 assert.equal(core.valueText(d,rows[0]),"19,6 °C");
 assert.equal(core.prevText(d,rows[0]),"19,5 °C · 2003");
 assert.equal(core.valueText(d,{...rows[0],value:19.52,prev:19.48}),"19,52 °C");
 assert.equal(core.whereText(d,rows[5]),"Kitzingen (BY, 188 m) · seit 1947");
 assert.equal(core.prevText(d,rows[8]),"alle Top-50-Werte aus 2026");
 assert.deepEqual(core.statusList(rows[6]),["Gleichstand","vorläufig"]);
 assert.deepEqual(core.statusList(rows[9]),["laufend","vorläufig"]);
 assert.equal(core.margin(d,rows[7]),1);
});

test("Textzusammenfassung enthält Filter, Datenstand, Abschnitte und Hinweise",()=>{
 const d=doc(),rows=core.decode(d);
 const f={...base,area:"Bayern",ranks:true};
 const list=core.sortRows(d,core.filterRows(d,rows,f),"date");
 const text=core.textSummary(d,list,f,{now:new Date("2026-12-17T09:00:00Z")});
 assert.match(text,/^Rekordübersicht 2026/);
 assert.match(text,/Filter: Gebiet: Bayern · Monat: alle · inkl\. Plätze 2–3/);
 assert.match(text,/Jahresextreme: 13\.12\.2026 \(letzter gültiger Stand\)/);
 assert.match(text,/== Gebietsmittel · Monat, Jahreszeit, Jahr – 2 Einträge ==/);
 assert.match(text,/zweittrockenster Winter seit 1881: 80 mm, bisher 70 mm · 1964 \[Platz 2\]/);
 assert.match(text,/== Stationen · Allzeitrekorde – 1 Rekorde an 1 Stationen ==/);
 assert.match(text,/Häufigste Stationen: Kitzingen \(BY, 188 m\) 1/);
 assert.match(text,/Ausstehend: DWD-Gebietsmittel · Kenntage – erst nach Jahresende/);
 assert.doesNotMatch(text,/Hessen/);
});

test("CSV mit Semikolon, Dezimalkomma und BOM",()=>{
 const d=doc(),rows=core.decode(d);
 const out=core.csv(d,[rows[0],rows[5]]);
 assert.ok(out.startsWith("\ufeffAbschnitt;Rubrik;Ebene"));
 const lines=out.trim().split("\r\n");
 assert.equal(lines.length,3);
 assert.match(lines[1],/;Hessen;;;;wärmster Juni seit 1881;Juni 2026;;19,6;°C;19,5;2003;/);
 assert.match(lines[2],/;Station;Bayern;Kitzingen;02600;Bayern;/);
});

test("Monatsmatrix zählt Bezugsmonate und Einträge ohne Monat",()=>{
 const d=doc(),rows=core.decode(d);
 const m=core.monthMatrix(d,core.filterRows(d,rows,{...base,ranks:true}));
 assert.equal(m.gm[6],1);
 assert.equal(m.gm[12],1);
 assert.equal(m.gm[0],1);
 assert.equal(m.kenntage[0],1);
 const c=core.counts(d,rows);
 assert.equal(c.station,3);
 assert.equal(c.stationCount,3);
});

const readRecordData=require("../rekorduebersicht.js");
test("Jahresliste nach 404 ohne Cache erneut laden",async t=>{
 const urls=[], index={latest:2026,years:[{year:2026}]};
 t.mock.method(globalThis,"fetch",async url=>{
  urls.push(url);
  return urls.length===1?{ok:false,status:404}:{ok:true,json:async()=>index};
 });
 assert.deepEqual(await readRecordData("index.json"),index);
 assert.match(urls[1],/index\.json\?retry=/);
});
test("Bei fehlenden Pages-Daten Jahresdatei aus dem Repository laden",async t=>{
 const doc={year:2026,rows:[]};
 t.mock.method(globalThis,"fetch",async url=>url.startsWith("https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/main/data/rekorduebersicht/")?
 {ok:true,json:async()=>doc}:{ok:false,status:404});
 assert.deepEqual(await readRecordData("2026.json"),doc);
 await assert.rejects(readRecordData("2025.json"),/2025.json/);
});
