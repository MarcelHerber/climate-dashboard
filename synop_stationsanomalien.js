'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const ids = ['syDate','syElement','syRef','syMetric','syRegion','sySearch','syDerived','syMissing','sySort','syOfficial'];
  const num = v => typeof v === 'number' && Number.isFinite(v);
  const fmt = (v, d=1) => num(v) ? v.toLocaleString('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}) : '–';
  const source = r => r.source === 'official' ? 'Europa · '+r.source_label : r.source === 'reported' ? 'Gemeldetes Extrem + Terminwerte' : 'Nur Terminwerte (abgeleitet)';
  const refs = r => r.references?.[$('syRef').value] || {};
  const value = r => $('syMetric').value === 'value' ? r.value : refs(r)[$('syMetric').value];
  const scales = {anomaly:[-8,-4,-1,1,4,8],z:[-3,-2,-1,1,2,3],value:[-20,-10,0,10,20,30],percentile:[5,20,40,60,80,95]};
  const colors = ['#173d91','#3477c9','#a8d7f0','#eee8d8','#f4ac65','#d64c32','#8e1026'];
  let data, map, layer, selected=[], official=[], euContext=null, euRevision=0;
  async function refreshEurope(){
    const revision=++euRevision; official=[]; render();
    if(!$('syOfficial').checked){$('syEuropeStatus').textContent='Nur SYNOP';return;}
    if(!euContext){$('syEuropeStatus').textContent='Europa-Tagesdaten nicht verfügbar.';return;}
    $('syEuropeStatus').textContent='Europa-Tagesdaten werden geladen …';
    try{const rows=await SynopEurope.day(euContext,$('syDate').value,$('syRef').value);if(revision!==euRevision)return;official=rows;$('syEuropeStatus').textContent=rows.length?'Europa-Tagesdaten ergänzt (gleicher Messtag).':'Keine Europa-Tagesdaten für diesen Messtag.';render();}catch(e){if(revision===euRevision)$('syEuropeStatus').textContent='Europa-Tagesdaten nicht verfügbar: '+e.message;}
  }
  function color(v) { if(!num(v))return '#9a9a9a'; const ix=scales[$('syMetric').value].findIndex(x=>v<x);return colors[ix<0?6:ix]; }
  function option(select,v){const el=document.createElement('option');el.value=v;el.textContent=v;select.append(el);}
  function text(tag,s){const e=document.createElement(tag);e.textContent=s;return e;}
  function render(){
    if(!data)return;
    const query=$('sySearch').value.trim().toLowerCase(), europe=$('syRegion').value==='europe';
    selected=SynopEurope.merge(data.records.filter(r=>r.date===$('syDate').value),official).filter(r=>r.date===$('syDate').value&&r.element===$('syElement').value&&($('syDerived').checked||r.source==='reported'||r.source==='official')&&(!$('syMissing').checked||num(refs(r).anomaly))&&(!europe||(r.lat>=34&&r.lat<=72&&r.lon>=-25&&r.lon<=45))&&(!query||((r.name||'')+' '+r.wmo+' '+r.ghcnd_id).toLowerCase().includes(query)));
    selected.sort((a,b)=>{if($('sySort').value==='name')return (a.name||a.wmo).localeCompare(b.name||b.wmo,'de');const x=value(a),y=value(b);if(!num(x))return num(y)?1:0;if(!num(y))return -1;return $('sySort').value==='high'?y-x:x-y;});
    $('syCount').textContent=selected.length.toLocaleString('de-DE')+' Stationswerte · '+selected.filter(r=>num(refs(r).anomaly)).length.toLocaleString('de-DE')+' mit Klimareferenz · '+selected.filter(r=>r.source==='official').length.toLocaleString('de-DE')+' Europa-Tageswerte · '+selected.filter(r=>r.source!=='official').length.toLocaleString('de-DE')+' SYNOP';
    $('syCsv').disabled=!selected.length;
    const bounds=scales[$('syMetric').value], legend=$('syLegend');legend.replaceChildren();
    for(let i=0;i<7;i++){const span=document.createElement('span'),dot=document.createElement('i');dot.style.background=colors[i];span.append(dot,document.createTextNode(i===0?'< '+bounds[0]:i===6?'≥ '+bounds[5]:bounds[i-1]+' bis < '+bounds[i]));legend.append(span);}legend.append(text('span','Grau: kein Wert'));
    if(layer){layer.clearLayers();for(const r of selected){if(!num(r.lat)||!num(r.lon))continue;const p=L.circleMarker([r.lat,r.lon],{radius:5,weight:1,color:'#303030',fillColor:color(value(r)),fillOpacity:.9});const popup=document.createElement('div');popup.append(text('strong',r.name||r.wmo),text('p',(r.wmo||r.station_id)+' · '+r.date+' · '+r.element.toUpperCase()+' '+fmt(r.value)+' °C'),text('p','Abweichung '+fmt(refs(r).anomaly)+' K · '+source(r)));p.bindPopup(popup);layer.addLayer(p);}}
    const body=$('syTable').tBodies[0];body.replaceChildren();for(const r of selected.slice(0,300)){const tr=document.createElement('tr'),b=refs(r);for(const v of [r.name||r.wmo,r.wmo||r.station_id,fmt(r.value),fmt(b.anomaly),fmt(b.z,2),fmt(b.percentile),b.years??'–',source(r)])tr.append(text('td',String(v)));body.append(tr);}
  }
  function csv(){const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';const header=['date','wmo','name','ghcnd_id','lat','lon','element','value','reference','anomaly','z','percentile','years','source','provisional'];const lines=selected.map(r=>[r.date,r.wmo,r.name,r.ghcnd_id,r.lat,r.lon,r.element,r.value,$('syRef').value,refs(r).anomaly,refs(r).z,refs(r).percentile,refs(r).years,source(r),r.source!=='official'].map(quote).join(';'));const url=URL.createObjectURL(new Blob(['\ufeff'+header.join(';')+'\n'+lines.join('\n')],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='synop_vorlaeufig_'+$('syDate').value+'.csv';a.click();URL.revokeObjectURL(url);}
  async function init(){try{const res=await fetch('synop_preliminary/index.json?v='+Date.now(),{cache:'no-store'});if(!res.ok)throw Error('HTTP '+res.status);data=await res.json();if(data.provisional!==true||!Array.isArray(data.records)||!data.records.length)throw Error('Kein gültiger vorläufiger Export');try{euContext=await SynopEurope.open();}catch(e){$('syEuropeStatus').textContent='Europa-Tagesdaten nicht verfügbar: '+e.message;}const dates=new Set(data.records.map(r=>r.date));if(euContext){for(const md of Object.keys(euContext.index.day_station_counts).sort().slice(-7))dates.add(euContext.index.year+'-'+md);}for(const d of [...dates].sort().reverse())option($('syDate'),d);$('syDate').value=data.latest_date;for(const ref of data.references)option($('syRef'),ref);$('syRef').value='1991-2020';const age=(Date.now()-Date.parse(data.generated_at))/3600000;$('syStatus').textContent=(age>6?'Veralteter Export · ':'')+'Jüngster Messtag '+data.latest_date+' · Export '+new Date(data.generated_at).toLocaleString('de-DE')+' · '+data.stations.toLocaleString('de-DE')+' Stationen · '+data.missing_baseline_or_mapping+' ohne Historie oder eindeutige Zuordnung';$('syAttribution').textContent=Object.values(data.attribution||{}).join(' · ')+' · Europa: nationale Wetterdienste und GHCN-Daily gemäß Europa-Anomaliemonitor.';$('syJson').hidden=false;if(window.L){map=L.map('syMap',{preferCanvas:true}).setView([35,0],2);L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors'}).addTo(map);layer=L.layerGroup().addTo(map);}else $('syMap').textContent='Karte nicht verfügbar; Tabelle bleibt nutzbar.';for(const id of ids)$(id).addEventListener(id==='sySearch'?'input':'change',()=>{if(id==='syRegion'&&map){if($('syRegion').value==='europe')map.fitBounds([[34,-25],[72,45]]);else map.setView([35,0],2);}if(['syDate','syRef','syOfficial'].includes(id))refreshEurope();else render();});$('syCsv').addEventListener('click',csv);await refreshEurope();}catch(e){$('syStatus').textContent='Noch kein verifizierter SYNOP-Export verfügbar ('+e.message+').';}}
  init();
})();
