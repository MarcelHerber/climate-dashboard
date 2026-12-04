/* Read-only integration of national daily data in the worldwide map. */
(function(root){
  'use strict';
  const num=v=>typeof v==='number'&&Number.isFinite(v);
  const fields=p=>Object.fromEntries(p.fields.map((x,i)=>[x,i]));
  const name=v=>String(v||'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^a-z0-9]/g,'');
  const gid=v=>String(v||'').toUpperCase().split(':').pop();
  const hav=(a,b)=>{const rad=Math.PI/180,dy=(a.lat-b.lat)*rad,dx=(a.lon-b.lon)*rad;return 6371*2*Math.asin(Math.min(1,Math.sqrt(Math.sin(dy/2)**2+Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin(dx/2)**2)));};
  function same(a,b){
    if(!num(a.lat)||!num(a.lon)||!num(b.lat)||!num(b.lon)||hav(a,b)>5)return false;
    if(a.country==='CA'||b.country==='CA')return /^\d{5}$/.test(a.wmo||'')&&a.wmo===b.wmo;
    return (/^[A-Z0-9]{11}$/.test(gid(a.ghcnd_id))&&gid(a.ghcnd_id)===gid(b.ghcnd_id))||
      (name(a.name).length>=4&&name(a.name)===name(b.name));
  }
  function merge(synop,official){
    // Identical day and element required. Never suppress on geography alone.
    const buckets=new Map();
    const key=(lat,lon)=>Math.floor(lat*4)+','+Math.floor(lon*4);
    for(const r of official){const k=key(r.lat,r.lon);if(!buckets.has(k))buckets.set(k,[]);buckets.get(k).push(r);}
    return official.concat(synop.filter(r=>{
      const y=Math.floor(r.lat*4),x=Math.floor(r.lon*4);
      for(let dy=-1;dy<=1;dy++)for(let dx=-3;dx<=3;dx++){
        if((buckets.get((y+dy)+','+(x+dx))||[]).some(a=>a.date===r.date&&a.element===r.element&&same(a,r)))return false;
      }
      return true;
    }));
  }
  async function json(url){
    const res=await fetch(url,{cache:'no-store'});
    if(!res.ok)throw Error('HTTP '+res.status+' '+url);
    const bytes=new Uint8Array(await res.arrayBuffer());
    if(bytes[0]===31&&bytes[1]===139){
      if(!root.DecompressionStream)throw Error('Browser unterstützt gzip nicht');
      return JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text());
    }
    return JSON.parse(new TextDecoder().decode(bytes));
  }
  async function open(){
    const base='europe_anomaly/';
    const index=await json(base+'index.json?v='+Date.now());
    if(index.ready!==true||index.synthetic)throw Error('Europa-Index nicht produktiv');
    const v=encodeURIComponent(index.generated_at);
    const stations=await json(base+'stations.json.gz?v='+encodeURIComponent(index.stations_id));
    if(stations.stations_id!==index.stations_id)throw Error('Europa-Stationsindex nicht synchron');
    return {base,index,stations,v,cache:new Map()};
  }
  function convert(ctx,day,ref,reference){
    const {index,stations}=ctx;
    if(day.stations_id!==index.stations_id|| (ref&&(ref.stations_id!==index.stations_id||ref.date!==day.date||ref.ref!==reference.replace('-','_'))))throw Error('Europa-Tagesdateien nicht synchron');
    const f=fields(day),s=fields(stations);
    const byIndex=new Map(ref?ref.rows.map(r=>[r[0],r]):[]);
    const rows=[];
    for(const r of day.rows){
      const m=stations.stations[r[f.idx]];
      if(!m||!num(m[s.lat])||!num(m[s.lon]))continue;
      for(const [element,k,ri] of [['tmax','tx',1],['tmin','tn',2]]){
        if(!num(r[f[k]]))continue;
        const a=ref?byIndex.get(r[f.idx])?.[ri]:r[f[k+'_anom']];
        const source=stations.sources[m[s.source]]||{};
        rows.push({wmo:'',ghcnd_id:m[s.id],station_id:m[s.id],name:m[s.name],lat:m[s.lat],lon:m[s.lon],date:day.date,element,value:r[f[k]]/10,source:'official',source_label:source.label||source.key||'Europa-Tagesdaten',references:{[reference]:{anomaly:num(a)?a/10:null}}});
      }
    }
    return rows;
  }
  async function day(ctx,iso,reference){
    const {base,index,v,cache}=ctx;
    const md=iso.slice(5),key=reference.replace('-','_');
    if(Number(iso.slice(0,4))!==index.year||!index.day_station_counts[md])return [];
    if(!index.references.some(r=>r.key===key))throw Error('Unbekannte Europa-Klimareferenz');
    const k=iso+'|'+key;
    if(cache.has(k))return cache.get(k);
    const p=(async()=>{
      const [d,r]=await Promise.all([json(base+'calendar/'+md+'.json.gz?v='+v),key===index.default_reference?null:json(base+'calendar_ref/'+key+'/'+md+'.json.gz?v='+v)]);
      if(d.date!==iso)throw Error('Europa-Messtag stimmt nicht');
      return convert(ctx,d,r,reference);
    })();
    cache.set(k,p);
    while(cache.size>12)cache.delete(cache.keys().next().value);
    try{return await p;}catch(e){cache.delete(k);throw e;}
  }
  async function openCanada(){
    const base='canada_anomaly/';
    const index=await json(base+'index.json?v='+Date.now());
    if(index.ready!==true||index.synthetic||index.source!=='eccc_ca'||!Array.isArray(index.dates))throw Error('Kanada-Index nicht produktiv');
    return {base,index,v:encodeURIComponent(index.generated_at),cache:new Map()};
  }
  async function canadaDay(ctx,iso){
    if(!ctx.index.dates.includes(iso))return [];
    if(ctx.cache.has(iso))return ctx.cache.get(iso);
    const p=(async()=>{const d=await json(ctx.base+iso+'.json.gz?v='+ctx.v);
      if(d.date!==iso||d.source!=='eccc_ca'||!Array.isArray(d.records)||d.records.some(r=>r.date!==iso||r.country!=='CA'||r.source!=='official'))throw Error('Kanada-Tagesdatei ungültig');
      return d.records;})();
    ctx.cache.set(iso,p);while(ctx.cache.size>7)ctx.cache.delete(ctx.cache.keys().next().value);
    try{return await p;}catch(e){ctx.cache.delete(iso);throw e;}
  }
  async function openArchive(kind){
    const base=kind+'/';
    const index=await json(base+'index.json?v='+Date.now());
    if(index.ready!==true||index.synthetic||index.source!==(kind==='world_ghcn'?'ghcn_daily':'synop_archive'))throw Error('Archiv nicht produktiv');
    return {base,index,cache:new Map(),years:new Map()};
  }
  async function archiveDay(ctx,iso){
    if(!ctx.index.dates.includes(iso))return [];
    const d=await json(ctx.base+iso+'.json.gz?v='+Date.now());
    if(d.date!==iso||d.source!=='synop_archive'||!Array.isArray(d.records))throw Error('SYNOP-Archiv ungültig');
    return d.records;
  }
  async function ghcnDay(ctx,iso){
    const y=iso.slice(0,4),meta=ctx.index.years[y];
    if(!meta?.dates.includes(iso))return [];
    if(!ctx.years.has(y))ctx.years.set(y,json(ctx.base+y+'/index.json.gz?v='+encodeURIComponent(meta.generated_at)));
    const [idx,d]=await Promise.all([ctx.years.get(y),json(ctx.base+y+'/'+iso+'.json.gz?v='+encodeURIComponent(meta.generated_at))]);
    if(idx.source!=='ghcn_daily'||idx.generated_at!==meta.generated_at||d.date!==iso||d.source!=='ghcn_daily'||d.generated_at!==meta.generated_at)throw Error('GHCN-Archiv nicht synchron');
    return d.rows.map(r=>{
      const s=idx.stations[r[0]];if(!s||!num(r[2]))throw Error('GHCN Stationsindex ungültig');
      const refs=Object.fromEntries(idx.references.map((key,i)=>[key,{anomaly:num(r[i+3])?r[i+3]/10:null}]));
      return {station_id:s[0],ghcnd_id:s[0],name:s[1],lat:s[2],lon:s[3],wmo:s[4],date:iso,element:r[1]===0?'tmax':'tmin',value:r[2]/10,source:'ghcn',source_label:'NOAA GHCN-Daily',references:refs};
    });
  }
  function combineLive(archived,live){
    const out=new Map(archived.map(r=>[r.wmo+'|'+r.element,r]));
    for(const r of live){const k=r.wmo+'|'+r.element;const old=out.get(k);if(old?.source==='reported'&&r.source!=='reported')continue;out.set(k,r);}
    return [...out.values()];
  }
  const api={open,day,merge,convert,same,openCanada,canadaDay,openArchive,archiveDay,ghcnDay,combineLive};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  else root.SynopEurope=api;
})(typeof globalThis!=='undefined'?globalThis:this);
