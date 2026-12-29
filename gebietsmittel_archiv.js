/* DWD Gebietsmittel archive — fixed climate anomaly colours, no new data series. */
(() => {
  'use strict';
  const PARAMS={temp:{label:'Temperatur',unit:'°C',min:-4,max:4,neutral:0,colors:['#17458f','#2767be','#81b0e6','#c9ddf4','#f5f5f5','#ffaaaa','#ff5050','#e00000','#990000']},rain:{label:'Niederschlag',unit:'mm',min:0,max:200,neutral:100,colors:['#493021','#765440','#a28b79','#d7c9be','#f5f5f5','#d2ebc5','#8acb80','#359e50','#126030']},sun:{label:'Sonnenschein',unit:'h',min:50,max:150,neutral:100,colors:['#303030','#616161','#999999','#d2d2d2','#f5f5f5','#ffeb94','#ffc13d','#f68b22','#b91c1c']}};
  const MONTHS=['Januar','Februar','März','April','Mai','Juni','Juli','August','September','Oktober','November','Dezember'];
  const PERIODS=[...MONTHS.map((label,i)=>[String(i+1).padStart(2,'0'),label]),['winter','Winter'],['spring','Frühling'],['summer','Sommer'],['autumn','Herbst'],['year','Jahr']];
  const params=Object.keys(PARAMS);
  const finite=v=>typeof v==='number'&&Number.isFinite(v);
  const dateKey=(year,month)=>`${year}-${String(month).padStart(2,'0')}`;
  function buildIndex(rows){const out=new Map();for(const row of rows){if(!row||!/^\d{4}-(0[1-9]|1[0-2])$/.test(row.date))continue;const area=row.area||'Deutschland';if(!out.has(area))out.set(area,new Map());out.get(area).set(row.date,row);}return out;}
  function keys(year,period){if(/^(0[1-9]|1[0-2])$/.test(period))return [[year,Number(period)]];if(period==='winter')return [[year-1,12],[year,1],[year,2]];const months={spring:[3,4,5],summer:[6,7,8],autumn:[9,10,11],year:[1,2,3,4,5,6,7,8,9,10,11,12]}[period]||[];return months.map(m=>[year,m]);}
  function valueFor(byDate,year,period,param){const slots=keys(year,period);if(!slots.length)return null;let sum=0,weight=0;for(const [y,m] of slots){const v=byDate?.get(dateKey(y,m))?.[param];if(!finite(v))return null;const w=param==='temp'?new Date(y,m,0).getDate():1;sum+=v*w;weight+=w;}return param==='temp'?sum/weight:sum;}
  function referenceMean(byDate,period,param,start){const values=[];for(let y=start;y<start+30;y++){const v=valueFor(byDate,y,period,param);if(finite(v))values.push(v);}return values.length>=29?values.reduce((a,b)=>a+b,0)/values.length:null;}
  function anomaly(value,normal,param){if(!finite(value)||!finite(normal))return null;if(param==='temp')return value-normal;return normal>0?value/normal*100:null;}
  function colorFor(value,param){if(!finite(value))return null;const p=PARAMS[param];if(!p)return null;return p.colors[Math.max(0,Math.min(8,Math.round((value-p.min)/(p.max-p.min)*8)))];}
  function rankFor(byDate,years,year,period,param){const v=valueFor(byDate,year,period,param);if(!finite(v))return null;const vals=years.map(y=>valueFor(byDate,y,period,param)).filter(finite);return {rank:vals.filter(x=>x>v).length+1,count:vals.length};}
  function canCompare(byDate,yearA,yearB,period,param){return finite(valueFor(byDate,yearA,period,param))&&finite(valueFor(byDate,yearB,period,param));}
  const format=(v,d=1)=>finite(v)?v.toLocaleString('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}):'–';
  const fmtAnomaly=(v,p)=>finite(v)?p==='temp'?`${v>0?'+':''}${format(v)} K`:`${format(v,0)} %`:'–';
  const fmtValue=(v,p)=>finite(v)?`${format(v)} ${PARAMS[p].unit}`:'–';
  const csvNumber=v=>finite(v)?Number(v.toFixed(6)).toString().replace('.',','):'';
  function csvFor(byDate,years,area,param,start){const lines=['Gebiet;Referenz;Parameter;Jahr;Zeitraum;Messwert;Klimamittel;Abweichung (K oder % vom Mittel)'];const means=new Map(PERIODS.map(([key])=>[key,referenceMean(byDate,key,param,start)]));for(const year of years){for(const [key,label] of PERIODS){const v=valueFor(byDate,year,key,param),n=means.get(key);lines.push([area,`${start}–${start+29}`,PARAMS[param].label,year,label,csvNumber(v),csvNumber(n),csvNumber(anomaly(v,n,param))].join(';'));}}return lines.join('\r\n');}
  const api={buildIndex,valueFor,referenceMean,anomaly,colorFor,rankFor,csvFor,canCompare};
  if(typeof module==='object'&&module.exports)module.exports=api;
  if(typeof window==='undefined'||typeof document==='undefined')return;
  const $=id=>document.getElementById(id);
  const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;};
  let index=null,years=[],area='Deutschland',year=null,start=1991,selected='01',param='temp',compareYear=null,means=null,initialized=false;
  const root=()=>$('gebietsmittelArchive');
  const byDate=()=>index.get(area);
  const labelFor=key=>PERIODS.find(p=>p[0]===key)?.[1]||key;
  const meanFor=(key,p)=>means.get(`${key}:${p}`);
  function recalc(){means=new Map();for(const [key] of PERIODS)for(const p of params)means.set(`${key}:${p}`,referenceMean(byDate(),key,p,start));}
  function fg(hex){const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]>.179?'#151515':'#fff';}
  function paint(node,d,p){const c=colorFor(d,p);if(c){node.style.backgroundColor=c;node.style.color=fg(c);}else node.classList.add('ga-missing');}
  function optionList(target,items,value){target.replaceChildren(...items.map(([v,l])=>{const opt=el('option','',l);opt.value=String(v);return opt;}));target.value=String(value);}
  function legend(target,p){const item=el('div','ga-legend');item.appendChild(el('strong','',PARAMS[p].label));const scale=el('div','ga-scale');for(const c of PARAMS[p].colors){const swatch=el('span');swatch.style.backgroundColor=c;scale.appendChild(swatch);}item.appendChild(scale);const labels=el('div','ga-scale-labels');for(const value of [PARAMS[p].min,PARAMS[p].neutral,PARAMS[p].max])labels.appendChild(el('span','',p==='temp'?`${value>0?'+':''}${value} K`:`${value} %`));item.appendChild(labels);target.appendChild(item);}
  function liveYearValue(y,p){
    if(typeof liveCalendarMonth!=='function'||typeof combineSeason!=='function'||typeof liveMonthlyValue!=='function')return null;
    const current=liveCalendarMonth(),currentYear=Number(current.slice(0,4));
    // Keep a fully observed December visible during the January handover.
    if(y!==currentYear&&!(y===currentYear-1&&current.endsWith('-01')))return null;
    const months=keys(y,'year').map(([yr,m])=>dateKey(yr,m));
    let observedThrough=null;
    const result=combineSeason(months,current,p,m=>byDate().get(m)?.[p],m=>{
      const r=liveMonthlyValue(area,m,p);
      if(r?.mode==='forecast')observedThrough=r.through;
      return r;
    });
    if(!result?.provisional)return null;
    const {value,complete,through,approximate}=result;
    const day=d=>d.slice(8)+'.'+d.slice(5,7)+'.';
    const label=(observedThrough
      ? 'Messwerte bis '+day(observedThrough)+' · GEFS-Mittel bis '+day(through)
      : 'Messwerte bis '+day(through))+(complete?'':' · Teiljahr')+(approximate?' · flächengewichtete Näherung':'');
    return {value,complete,label};
  }
  function liveValue(y,key,p){
    if(key==='year')return liveYearValue(y,p);
    if(/^\d{2}$/.test(key))return typeof liveMonthlyValue==='function'?liveMonthlyValue(area,dateKey(y,Number(key)),p):null;
    return typeof liveSeasonValue==='function'?liveSeasonValue(area,y,key,p):null;
  }
  function valueCell(y,key,p){
    const official=valueFor(byDate(),y,key,p),normal=meanFor(key,p);
    const live=finite(official)?null:liveValue(y,key,p);
    const value=live?.value??official,d=live&&!live.complete?null:anomaly(value,normal,p);
    return {value,normal,d,live};
  }
  const liveLabel=r=>r.label??liveMonthlyLabel(r);
  function periodCard(key,name){const b=el('button','ga-period');b.type='button';b.dataset.period=key;b.setAttribute('aria-pressed',String(selected===key));b.appendChild(el('strong','ga-month-name',name));for(const p of params){const {value,d,live}=valueCell(year,key,p);const band=el('span','ga-band');paint(band,d,p);band.append(el('span','ga-abbr',{temp:'T',rain:'N',sun:'S'}[p]),el('b','',live?(live.complete?fmtAnomaly(d,p):fmtValue(value,p))+'*':fmtAnomaly(d,p)));if(live){band.style.outline='1px dashed currentColor';band.style.outlineOffset='-2px';}band.title=`${PARAMS[p].label}: ${fmtValue(value,p)} · ${fmtAnomaly(d,p)}${live?" · vorläufig: "+liveLabel(live):""}`;b.appendChild(band);}b.addEventListener('click',()=>{selected=key;renderCards();renderDetail();});return b;}
  function renderCards(){const grid=$('gaMonths'),season=$('gaSeasons');grid.replaceChildren(...PERIODS.slice(0,12).map(x=>periodCard(...x)));season.replaceChildren(...PERIODS.slice(12).map(x=>periodCard(...x)));$('gaYearHeading').textContent=`${area} · ${year} · ${start}–${start+29}`;}
  function mapAvailable(p){return canCompare(byDate(),year,compareYear,selected,p)&&canCompare(index.get('Deutschland'),year,compareYear,selected,p);}
  function renderDetail(){
    $('gaDetailHeading').textContent=`${labelFor(selected)} ${year}`;
    const host=$('gaDetail');host.replaceChildren();
    for(const p of params){
      const {value,normal,d,live}=valueCell(year,selected,p),rank=rankFor(byDate(),years,year,selected,p);
      const card=el('article','ga-detail-card');card.appendChild(el('strong','',PARAMS[p].label));
      const band=el('div','ga-detail-value',live&&!live.complete?fmtValue(value,p)+"*":fmtAnomaly(d,p)+(live?"*":""));paint(band,d,p);card.appendChild(band);
      card.appendChild(el('div','ga-absolute',`${live?"Vorläufig:":"Messwert:"} ${fmtValue(value,p)}`));
      if(!live||live.complete)card.appendChild(el('div','ga-muted',`Klimamittel: ${fmtValue(normal,p)}`));
      if(live){card.appendChild(el('div','ga-muted',liveLabel(live)));if(live.details)card.appendChild(el('div','ga-muted',live.details.join(" · ")));}card.appendChild(el('div','ga-muted',live?'Nicht im bestätigten historischen Ranking':rank?`Rang ${rank.rank} von ${rank.count} (höchste zuerst)`:'Keine vollständigen Messwerte'));
      if(compareYear!==null){const other=valueCell(compareYear,selected,p);card.appendChild(el('div','ga-muted',`${compareYear}: ${fmtValue(other.value,p)}${other.live?'*':''}${finite(other.d)?' · '+fmtAnomaly(other.d,p):''}${other.live?' · '+liveLabel(other.live):''}`));}
      const map=el('button','ga-action','Kartenvergleich öffnen');map.type='button';map.disabled=!mapAvailable(p);
      if(map.disabled)map.title='Für mindestens eines der Vergleichsjahre fehlen vollständige Messwerte.';
      map.addEventListener('click',()=>openMap(p));card.appendChild(map);host.appendChild(card);
    }
  }
  function renderTable(){const body=$('gaTableBody'),head=$('gaTableHead');const header=el('tr');header.appendChild(el('th','','Jahr'));for(const [key,label] of PERIODS){const h=el('th','',/^\d/.test(key)?label.slice(0,3):label);h.title=label;header.appendChild(h);}head.replaceChildren(header);const fragment=document.createDocumentFragment();for(const y of [...years].reverse()){const tr=el('tr');const th=el('th','',String(y));th.scope='row';tr.appendChild(th);for(const [key] of PERIODS){const {value,d,live}=valueCell(y,key,param);const td=el('td');const b=el('button','ga-table-cell',live?(live.complete?fmtAnomaly(d,param):fmtValue(value,param))+'*':fmtAnomaly(d,param));if(live){b.style.outline='1px dashed currentColor';b.style.outlineOffset='-2px';}b.type='button';paint(b,d,param);b.title=`${labelFor(key)} ${y}: ${fmtValue(value,param)}${live?" · vorläufig: "+liveLabel(live):""}`;b.setAttribute('aria-label',`${labelFor(key)} ${y}, ${b.textContent}${live?', vorläufig, '+liveLabel(live):''}`);b.addEventListener('click',()=>{year=y;selected=key;$('gaYear').value=String(y);persist('gaYear',y);renderCards();renderDetail();$('gaYearHeading').scrollIntoView({block:'start',behavior:'smooth'});});td.appendChild(b);tr.appendChild(td);}fragment.appendChild(tr);}body.replaceChildren(fragment);$('gaTableLegend').replaceChildren();legend($('gaTableLegend'),param);$('gaTableCaption').textContent=`${PARAMS[param].label} · ${area} · ${start}–${start+29} · ${years[0]}–${years.at(-1)}`;}
  function renderAll(){recalc();renderCards();renderDetail();renderTable();$('gaStatus').textContent=`DWD-Gebietsmittel · ${years.length} Archivjahre · * vorläufig. Jahreszeiten und Jahr enthalten die bestätigten Monate und den aktuellen Monat, sofern verfügbar mit GEFS-Mittel bis Monatsende. Abweichungen werden nur für vollständige Zeiträume berechnet. CSV und historische Ränge enthalten nur bestätigte Werte.`;}
  function persist(id,v){if(typeof persistDashboardState==='function')persistDashboardState(id,String(v));}
  function openMap(p){if(!mapAvailable(p))return;try{const set=(id,v)=>{const e=$(id);if(e&&[...e.options].some(o=>o.value===String(v))){e.value=String(v);persist(id,v);}};set('monthlyAreaSelect',area);set('paramSelect',p);set('monthSelect',selected);if(typeof monthlyObservedSelectionTouched!=='undefined')monthlyObservedSelectionTouched=true;set('monthlyReferenceSelect',`${start}-${start+29}`);if(typeof switchTab==='function')switchTab('monthly');if(typeof populateRegionalMapYears==='function')populateRegionalMapYears({preserve:false});set('regionalMapYearSelect',year);set('regionalMapYearBSelect',compareYear);set('regionalMapModeSelect',p==='temp'?'anomaly':'percent');const map=$('monthlyMapSection');if(map)map.open=true;if(typeof updateRegionalMap==='function')updateRegionalMap();window.setTimeout(()=>map?.scrollIntoView({behavior:'smooth',block:'start'}),180);}catch(e){console.error('Kartenvergleich Archiv',e);}}
  function download(blob,name){const u=URL.createObjectURL(blob),a=el('a');a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1500);}
  function filename(period=year){return `Gebietsmittel_Archiv_${area.replace(/[^\p{L}\p{N}]+/gu,'_')}_${period}_${start}-${start+29}`;}
  async function exportYear(kind){const status=$('gaExportStatus');status.textContent='Export wird erstellt …';try{const node=$('gaExportArea');const canvas=typeof window.captureDashboardWithWhiteBackground==='function'?await window.captureDashboardWithWhiteBackground(node,{scale:2}):await window.html2canvas(node,{scale:2,backgroundColor:'#ffffff'});if(kind==='png'){const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));if(!blob)throw Error('PNG nicht verfügbar');download(blob,`${filename()}.png`);}else{const Pdf=window.jspdf?.jsPDF;if(!Pdf)throw Error('PDF-Bibliothek nicht verfügbar');const w=canvas.width/2,h=canvas.height/2;const pdf=new Pdf({orientation:w>h?'landscape':'portrait',unit:'px',format:[w,h],hotfixes:['px_scaling']});pdf.addImage(canvas.toDataURL('image/png'),'PNG',0,0,w,h);pdf.save(`${filename()}.pdf`);}status.textContent='Export erstellt.';}catch(error){status.textContent=`Export fehlgeschlagen: ${error.message}`;}}
  function bind(){if(initialized)return;initialized=true;$('gaArea').addEventListener('change',e=>{area=e.target.value;renderAll();});$('gaYear').addEventListener('change',e=>{year=Number(e.target.value);renderCards();renderDetail();});$('gaReference').addEventListener('change',e=>{start=Number(e.target.value);renderAll();});$('gaCompareYear').addEventListener('change',e=>{compareYear=Number(e.target.value);renderDetail();});$('gaParameter').addEventListener('change',e=>{param=e.target.value;renderTable();});$('gaPrev').addEventListener('click',()=>changeYear(-1));$('gaNext').addEventListener('click',()=>changeYear(1));$('gaCsv').addEventListener('click',()=>download(new Blob(['\uFEFF',csvFor(byDate(),years,area,param,start)],{type:'text/csv;charset=utf-8'}),`${filename(`${years[0]}-${years.at(-1)}`)}_${param}.csv`));$('gaPng').addEventListener('click',()=>exportYear('png'));$('gaPdf').addEventListener('click',()=>exportYear('pdf'));}
  function changeYear(delta){const next=Math.max(0,Math.min(years.length-1,years.indexOf(year)+delta));year=years[next];$('gaYear').value=String(year);persist('gaYear',year);renderCards();renderDetail();}
  window.ensureGebietsmittelArchiveLoaded=function(rows){if(!root()||!root().classList.contains('active'))return;const input=rows||((typeof monthlyData!=='undefined')?monthlyData:[]);if(!input.length)return;if(!index){index=buildIndex(input);const areas=[...index.keys()];area=areas.includes('Deutschland')?'Deutschland':areas[0];years=[...new Set([...index.values()].flatMap(map=>[...map.keys()].map(k=>Number(k.slice(0,4)))))].sort((a,b)=>a-b);const current=typeof liveCalendarMonth==="function"?liveCalendarMonth():null;if(current){const y=Number(current.slice(0,4));if(!years.includes(y))years.push(y);if(typeof seasonForMonth==="function"){const sy=seasonForMonth(current).year;if(!years.includes(sy))years.push(sy);}years.sort((a,b)=>a-b);selected=current.slice(5);}year=current?Number(current.slice(0,4)):years.at(-1);compareYear=years.filter(y=>y<year).at(-1)||year;optionList($('gaArea'),areas.map(a=>[a,a]),area);optionList($('gaYear'),[...years].reverse().map(y=>[y,y]),year);optionList($('gaCompareYear'),[...years].reverse().map(y=>[y,y]),compareYear);const legends=$('gaLegends');legends.replaceChildren();for(const p of params)legend(legends,p);bind();}renderAll();};
  window.refreshGebietsmittelArchive=()=>{if(index&&root()?.classList.contains('active'))renderAll();};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>window.ensureGebietsmittelArchiveLoaded());else window.ensureGebietsmittelArchiveLoaded();
})();
