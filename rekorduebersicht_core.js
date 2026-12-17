/* Rekordübersicht · reine Logik (Filter, Texte, Zusammenfassung), ohne DOM. */
(function(root){
"use strict";
const MONTHS=["Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"];
const SEASONS={winter:[12,1,2],spring:[3,4,5],summer:[6,7,8],autumn:[9,10,11]};
const SEASON_NAMES={winter:"Winter",spring:"Frühling",summer:"Sommer",autumn:"Herbst"};
const STATE_SHORT={"Baden-Württemberg":"BW","Bayern":"BY","Berlin":"BE","Brandenburg":"BB","Bremen":"HB","Hamburg":"HH","Hessen":"HE","Mecklenburg-Vorpommern":"MV","Niedersachsen":"NI","Nordrhein-Westfalen":"NW","Rheinland-Pfalz":"RP","Saarland":"SL","Sachsen":"SN","Sachsen-Anhalt":"ST","Schleswig-Holstein":"SH","Thüringen":"TH"};
const CATEGORIES={absolut:"Allzeitrekord",kalendertag:"Kalendertag",dekade:"Dekade",monat:"Monat",jahreszeit:"Jahreszeit",jahr:"Jahr",kenntage:"Kenntage"};
const THEMES={warm:"Wärme",kalt:"Kälte",nass:"Nässe",trocken:"Trockenheit",sonne:"Sonne",truebe:"Sonnenarmut",schnee:"Schnee",wind:"Wind",druck:"Luftdruck"};
/* Abschnitte der Seite in Anzeigereihenfolge. */
const SECTIONS=[
 {id:"gm",title:"Gebietsmittel · Monat, Jahreszeit, Jahr",srcs:["gm"],intro:"Amtliche DWD-Gebietsmittel seit 1881 (Sonne seit 1951). Jahreszeiten und Jahr wie im Dashboard: Temperatur nach Tagen gewichtet, Niederschlag und Sonne als Summe."},
 {id:"kenntage",title:"Kenntage",srcs:["gmk","jx"],cats:["kenntage"],intro:"DWD-Flächenmittel der Kenntage (nur als Jahreswert) und die höchste Kenntagszahl einer Station im Gebiet."},
 {id:"hy",title:"Rekordmonitor · Tageswerte der Flächenmittel",srcs:["hy"],intro:"HYRAS-Flächenmittel je Bundesland: höchster bzw. niedrigster Tageswert am Kalendertag, in der Dekade, im Monat, in der Jahreszeit oder im Jahr – wie im Bundesländer-Rekordmonitor."},
 {id:"land",title:"Landesrekorde aus Stationswerten · Dekade und Jahr",srcs:["dek_land","jx"],cats:["dekade","jahr"],intro:"Extremwert aller DWD-Stationen eines Gebiets: Dekadenrekorde und Jahresextreme (z. B. TXx, RR24x, Andauern)."},
 {id:"abs",title:"Stationen · Allzeitrekorde",srcs:["abs"],station:true,intro:"Neue Höchst- bzw. Tiefstwerte seit Messbeginn der Station (DWD-KL, Tmax/Tmin)."},
 {id:"cal",title:"Stationen · Kalendertagsrekorde",srcs:["cal"],station:true,intro:"Höchstes Tmax bzw. tiefstes Tmin für den jeweiligen Kalendertag."},
 {id:"dek_st",title:"Stationen · Dekadenrekorde",srcs:["dek_st"],station:true,intro:"Persönlicher Rekord der Station für die Monatsdekade (Temperatur, Niederschlag, Schnee, Sonne, Wind, Luftdruck)."}
];
const FLAG={prelim:1,running:2,tie:4};

function decode(doc){
 const cols=doc.columns||[];
 return (doc.rows||[]).map((r,i)=>{const o={id:i};cols.forEach((c,j)=>{o[c]=r[j];});return o;});
}
function level(doc,row){return (doc.sources?.[row.src]?.level)==="station"?"station":"land";}
function sectionOf(row){
 return SECTIONS.find(s=>s.srcs.includes(row.src)&&(!s.cats||s.cats.includes(row.cat)))||null;
}
function monthsOf(row){
 if(row.date)return [+row.date.slice(5,7)];
 const p=String(row.period||"");
 if(/^(day|decade):\d{2}/.test(p))return [+p.slice(p.indexOf(":")+1,p.indexOf(":")+3)];
 if(/^month:\d{2}$/.test(p))return [+p.slice(6)];
 if(p.startsWith("season:"))return SEASONS[p.slice(7)]||[];
 return [];
}
function stateOf(doc,row){
 if(level(doc,row)==="station")return doc.stations?.[row.where]?.[1]||null;
 return null;
}
function stationYears(doc,row){
 const first=doc.stations?.[row.where]?.[3];
 return Number.isFinite(first)?doc.year-first+1:null;
}
/* filters: {area:"",month:0,level:"",cat:"",theme:"",minYears:30,ranks:false,ties:true,running:true,prelim:true} */
function matches(doc,row,f,skip){
 skip=skip||{};
 const lv=level(doc,row);
 if(f.level&&f.level!==lv)return false;
 if(!skip.area&&f.area){
  if(lv==="station"){if(f.area==="Deutschland"||stateOf(doc,row)!==f.area)return false;}
  else if(f.area==="Deutschland"){if(row.where!=="Deutschland")return false;}
  else if(!(doc.areas?.[row.where]||[]).includes(f.area))return false;
 }
 if(!skip.month&&f.month&&!monthsOf(row).includes(+f.month))return false;
 if(f.cat&&row.cat!==f.cat)return false;
 if(f.theme&&doc.metrics?.[row.metric]?.theme!==f.theme)return false;
 if(lv==="station"&&f.minYears){const y=stationYears(doc,row);if(y===null||y<f.minYears)return false;}
 if(!f.ranks&&row.rank>1)return false;
 if(f.ties===false&&(row.flags&FLAG.tie))return false;
 if(f.running===false&&(row.flags&FLAG.running))return false;
 if(f.prelim===false&&(row.flags&FLAG.prelim))return false;
 return true;
}
function filterRows(doc,rows,f,skip){return rows.filter(r=>matches(doc,r,f,skip));}

function num(v,d){
 if(!Number.isFinite(v))return "–";
 return v.toLocaleString("de-DE",{minimumFractionDigits:d,maximumFractionDigits:d});
}
function digitsFor(doc,row){
 const m=doc.metrics?.[row.metric]||{};let d=Number.isFinite(m.digits)?m.digits:1;
 if(Number.isFinite(row.prev)&&row.value!==row.prev&&num(row.value,d)===num(row.prev,d))d=Math.max(d,2);
 return d;
}
function valueText(doc,row,v){
 const m=doc.metrics?.[row.metric]||{};const d=digitsFor(doc,row);
 return num(v===undefined?row.value:v,d)+(m.unit?" "+m.unit:"");
}
function germanDate(s){
 if(!s)return "";
 if(/^\d{4}$/.test(s))return s;
 if(/^\d{4}-\d{2}$/.test(s))return s.slice(5,7)+"/"+s.slice(0,4);
 return s.slice(8,10)+"."+s.slice(5,7)+"."+s.slice(0,4);
}
function decadeText(p,year){
 const m=+p.slice(0,2),d=+p.slice(3),mm=String(m).padStart(2,"0");
 if(year){const end=d===1?10:d===2?20:new Date(Date.UTC(year,m,0)).getUTCDate();return String(d*10-9).padStart(2,"0")+".–"+end+"."+mm+"."+year+" ("+d+". Dekade)";}
 return d+". Dekade "+MONTHS[m-1];
}
function periodText(doc,row){
 const p=String(row.period||""),y=doc.year;
 if(p==="abs")return row.date?germanDate(row.date):"Allzeit";
 if(p.startsWith("day:"))return row.date?germanDate(row.date):p.slice(7,9)+"."+p.slice(4,6)+".";
 if(p.startsWith("decade:"))return decadeText(p.slice(7),y);
 if(p.startsWith("month:"))return MONTHS[+p.slice(6)-1]+" "+y;
 if(p.startsWith("season:")){const s=p.slice(7);return SEASON_NAMES[s]+" "+(s==="winter"?(y-1)+"/"+String(y).slice(2):y);}
 if(p.startsWith("ytd:"))return "Januar–"+MONTHS[+p.slice(4)-1]+" "+y;
 if(p==="year")return "Jahr "+y;
 return p;
}
const GM_STEM={temp:{high:"wärmst",low:"kältest"},rain:{high:"nassest",low:"trockenst"},sun:{high:"sonnigst",low:"sonnenärmst"}};
function rankPrefix(rank){return rank===2?"zweit":rank===3?"dritt":"";}
function recordText(doc,row){
 const m=doc.metrics?.[row.metric]||{};const p=String(row.period||"");
 const since=row.since?" seit "+row.since:"";
 if(row.src==="gm"){
  const [,param,dir]=row.metric.split("_");const stem=rankPrefix(row.rank)+(GM_STEM[param]?.[dir]||m.label);
  if(p.startsWith("month:"))return stem+"er "+MONTHS[+p.slice(6)-1]+since;
  if(p.startsWith("season:"))return stem+"er "+SEASON_NAMES[p.slice(7)]+since;
  if(p.startsWith("ytd:"))return stem+"er Zeitraum Januar–"+MONTHS[+p.slice(4)-1]+since;
  return stem+"es Jahr"+since;
 }
 if(row.src==="gmk"){
  const label=String(m.label||"").split(" · ")[0];const dir=m.dir==="high"?"meiste":"wenigste";
  return (row.rank>1?row.rank+".-":"")+dir+" "+label+" (Flächenmittel)"+since;
 }
 if(row.src==="hy"){
  const base=String(m.label||"");
  const cmp=p.startsWith("day:")?"am Kalendertag":p.startsWith("decade:")?"in dieser Dekade":p.startsWith("month:")?"im "+MONTHS[+p.slice(6)-1]:p.startsWith("season:")?"im "+SEASON_NAMES[p.slice(7)]+(p.endsWith("winter")?" (Dez.–Feb.)":""):"im ganzen Jahr";
  return base+" "+cmp+since;
 }
 if(row.src==="cal")return m.label+" für den "+p.slice(7,9)+"."+p.slice(4,6)+".";
 if(row.src==="dek_st"||row.src==="dek_land"){
  const label=String(m.label||row.metric),dek=decadeText(p.slice(7));
  return (/Dekade/.test(label)?label+" ("+dek+")":label+" der "+dek)+(row.src==="dek_land"?" · alle Stationen":"");
 }
 if(row.src==="jx")return row.cat==="kenntage"?"meiste "+String(m.label||"").replace(/^max\.\s*/i,"")+" an einer Station"+since:m.label+since;
 return m.label||row.metric;
}
function stationText(doc,sid,withYears){
 const s=doc.stations?.[sid];if(!s)return sid?"Station "+sid:"";
 const st=STATE_SHORT[s[1]]||s[1]||"";
 return s[0]+(st?" ("+st+(Number.isFinite(s[2])?", "+Math.round(s[2])+" m":"")+")":"")+(withYears&&Number.isFinite(s[3])?" · seit "+s[3]:"");
}
function whereText(doc,row){
 if(level(doc,row)==="station")return stationText(doc,row.where,true);
 return row.where+(row.station?" · "+stationText(doc,row.station):"");
}
function prevText(doc,row){
 if(!Number.isFinite(row.prev)){
  if(row.src==="dek_land")return "alle Top-50-Werte aus "+doc.year;
  return "–";
 }
 const parts=[germanDate(row.prev_date),row.prev_station?stationText(doc,row.prev_station):""].filter(Boolean);
 return [valueText(doc,row,row.prev)].concat(parts).join(" · ");
}
function margin(doc,row){
 if(!Number.isFinite(row.prev))return null;
 const dir=doc.metrics?.[row.metric]?.dir;return dir==="low"?row.prev-row.value:row.value-row.prev;
}
function statusList(row){
 const out=[];
 if(row.rank>1)out.push("Platz "+row.rank);
 if(row.flags&FLAG.tie)out.push("Gleichstand");
 if(row.flags&FLAG.running)out.push("laufend");
 if(row.flags&FLAG.prelim)out.push("vorläufig");
 return out;
}
function sortRows(doc,rows,mode){
 const out=rows.slice();
 if(mode==="margin")out.sort((a,b)=>(margin(doc,b)??-1e9)-(margin(doc,a)??-1e9)||String(b.date).localeCompare(String(a.date)));
 else if(mode==="area")out.sort((a,b)=>whereText(doc,a).localeCompare(whereText(doc,b),"de")||String(a.date||a.period).localeCompare(String(b.date||b.period)));
 else out.sort((a,b)=>String(b.date||sortKey(doc,b)).localeCompare(String(a.date||sortKey(doc,a)))||a.where.localeCompare(b.where,"de"));
 return out;
}
function sortKey(doc,row){
 const m=monthsOf(row),y=doc.year;
 if(!m.length)return y+"-12-31";
 const last=String(row.period).startsWith("season:winter")?2:Math.max(...m);
 return y+"-"+String(last).padStart(2,"0")+"-28";
}
function counts(doc,rows){
 const c={total:rows.length,land:0,station:0,stations:new Set(),bySection:{},byCat:{}};
 for(const r of rows){
  const lv=level(doc,r);c[lv]++;if(lv==="station")c.stations.add(r.where);
  const s=sectionOf(r);if(s)c.bySection[s.id]=(c.bySection[s.id]||0)+1;
  c.byCat[r.cat]=(c.byCat[r.cat]||0)+1;
 }
 c.stationCount=c.stations.size;delete c.stations;return c;
}
function monthMatrix(doc,rows){
 const out={};
 for(const s of SECTIONS)out[s.id]=Array(13).fill(0);
 for(const r of rows){
  const s=sectionOf(r);if(!s)continue;
  const ms=monthsOf(r);if(!ms.length)out[s.id][0]++;else ms.forEach(m=>out[s.id][m]++);
 }
 return out;
}
function filterText(doc,f){
 const parts=["Gebiet: "+(f.area||"alle"),"Monat: "+(f.month?MONTHS[f.month-1]:"alle")];
 if(f.level)parts.push("Ebene: "+(f.level==="station"?"Stationen":"Gebiete"));
 if(f.cat)parts.push("Rubrik: "+CATEGORIES[f.cat]);
 if(f.theme)parts.push("Thema: "+THEMES[f.theme]);
 if(f.minYears)parts.push("Stationen mit mindestens "+f.minYears+" Jahren seit Messbeginn");
 if(f.ranks)parts.push("inkl. Plätze 2–3");
 if(f.ties===false)parts.push("ohne Gleichstände");
 if(f.running===false)parts.push("nur abgeschlossene Zeiträume");
 if(f.prelim===false)parts.push("ohne vorläufige Werte");
 return parts.join(" · ");
}
function line(doc,row){
 const st=statusList(row);
 return "- "+periodText(doc,row)+" · "+whereText(doc,row)+": "+recordText(doc,row)+": "+valueText(doc,row)
  +(Number.isFinite(row.prev)?", bisher "+prevText(doc,row):"")+(st.length?" ["+st.join(", ")+"]":"");
}
function sourceStand(doc){
 return Object.entries(doc.sources||{}).map(([k,s])=>{
  const st=s.status==="ok"?"":s.status==="pending"?" (ausstehend)":s.status==="carried"?" (letzter gültiger Stand)":" (fehlt)";
  return s.label+": "+(s.data_through?germanDate(s.data_through):"–")+st;
 });
}
function textSummary(doc,rows,f,opts){
 opts=opts||{};const limit=opts.limit||40;const now=opts.now||new Date();
 const out=[];
 out.push("Rekordübersicht "+doc.year+" · Climate Dashboard Deutschland");
 out.push("Erstellt: "+now.toLocaleDateString("de-DE")+" · Datensatz vom "+germanDate(String(doc.generated_at||"").slice(0,10)));
 out.push("Filter: "+filterText(doc,f));
 out.push("");
 out.push("Datenstand je Quelle:");
 sourceStand(doc).forEach(s=>out.push("  "+s));
 out.push("");
 out.push("Hinweise: „vorläufig“ = aktuelle, noch nicht endgültig geprüfte DWD-Daten; „laufend“ = Zeitraum noch nicht abgeschlossen, der Wert kann sich ändern; „Gleichstand“ = bisherigen Rekord eingestellt. Verglichen wird jeweils mit allen Jahren vor "+doc.year+".");
 const c=counts(doc,rows);
 out.push("");
 out.push("Gesamt: "+c.total+" Einträge · "+c.land+" Gebietsrekorde · "+c.station+" Stationsrekorde an "+c.stationCount+" Stationen");
 for(const sec of SECTIONS){
  const list=rows.filter(r=>sectionOf(r)===sec);
  if(!list.length)continue;
  out.push("");
  const stations=new Set(list.filter(r=>level(doc,r)==="station").map(r=>r.where));
  out.push("== "+sec.title+" – "+list.length+(sec.station?" Rekorde an "+stations.size+" Stationen":" Einträge")+" ==");
  if(sec.station){
   const by=new Map();list.forEach(r=>by.set(r.where,(by.get(r.where)||0)+1));
   const top=[...by.entries()].sort((a,b)=>b[1]-a[1]).slice(0,10);
   out.push("Häufigste Stationen: "+top.map(([sid,n])=>stationText(doc,sid)+" "+n).join("; "));
   const byMetric=new Map();list.forEach(r=>{const l=doc.metrics?.[r.metric]?.label||r.metric;byMetric.set(l,(byMetric.get(l)||0)+1);});
   out.push("Nach Größe: "+[...byMetric.entries()].sort((a,b)=>b[1]-a[1]).map(([l,n])=>l+" "+n).join("; "));
   const sorted=sortRows(doc,list,"margin").slice(0,limit);
   out.push("Größte Abstände zum bisherigen Rekord"+(list.length>sorted.length?" (Auswahl "+sorted.length+" von "+list.length+"; vollständige Liste als CSV)":"")+":");
   sorted.forEach(r=>out.push(line(doc,r)));
  }else{
   const sorted=sortRows(doc,list,"date");const cap=Math.max(limit*4,150);
   sorted.slice(0,cap).forEach(r=>out.push(line(doc,r)));
   if(sorted.length>cap)out.push("… "+(sorted.length-cap)+" weitere Einträge in der CSV-Datei");
  }
 }
 const pending=Object.values(doc.sources||{}).filter(s=>s.status==="pending");
 if(pending.length){out.push("");pending.forEach(s=>out.push("Ausstehend: "+s.label+" – "+(s.note||"")));}
 out.push("");
 out.push("Quellen: DWD Climate Data Center (Gebietsmittel, HYRAS, Stationsdaten KL/RR); Auswertung: Climate Dashboard Deutschland.");
 return out.join("\n")+"\n";
}
function csvCell(v){const s=v===null||v===undefined?"":String(v);return /[;"\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;}
function csv(doc,rows){
 const head=["Abschnitt","Rubrik","Ebene","Gebiet","Station","Stations-ID","Bundesland","Rekord","Zeitraum","Datum","Wert","Einheit","Bisher","Bisher_Datum","Bisher_Station","Platz","Gleichstand","laufend","vorläufig","Vergleich_seit"];
 const lines=[head.join(";")];
 for(const r of rows){
  const lv=level(doc,r),m=doc.metrics?.[r.metric]||{},sid=lv==="station"?r.where:r.station;
  const st=doc.stations?.[sid];const d=digitsFor(doc,r);
  lines.push([sectionOf(r)?.title||"",CATEGORIES[r.cat]||r.cat,lv==="station"?"Station":"Gebiet",lv==="station"?(st?.[1]||""):r.where,st?.[0]||"",sid||"",st?.[1]||"",
   recordText(doc,r),periodText(doc,r),r.date||"",num(r.value,d).replace(/\./g,""),m.unit||"",Number.isFinite(r.prev)?num(r.prev,d).replace(/\./g,""):"",r.prev_date||"",
   r.prev_station?stationText(doc,r.prev_station):"",r.rank,r.flags&FLAG.tie?"ja":"",r.flags&FLAG.running?"ja":"",r.flags&FLAG.prelim?"ja":"",
   lv==="station"?(st?.[3]||""):(r.since||"")].map(csvCell).join(";"));
 }
 return "\ufeff"+lines.join("\r\n")+"\r\n";
}
const api={MONTHS,SEASONS,SEASON_NAMES,STATE_SHORT,CATEGORIES,THEMES,SECTIONS,FLAG,decode,level,sectionOf,monthsOf,stateOf,stationYears,matches,filterRows,num,valueText,germanDate,periodText,recordText,stationText,whereText,prevText,margin,statusList,sortRows,counts,monthMatrix,filterText,textSummary,csv};
if(typeof module!=="undefined")module.exports=api;else root.RecordOverview=api;
})(typeof globalThis!=="undefined"?globalThis:this);
