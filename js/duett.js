/* DWD DUETT. Native 1-km cells, north up. All three views use the same cutoff. */
(() => {
  'use strict';
  const base='https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/duett-data/';
  const $=id=>document.getElementById('du'+id);
  const W=740,H=940,N=W*H,missing=65535;
  const canvas=$('Canvas'),ctx=canvas.getContext('2d');
  const raster=document.createElement('canvas');
  raster.width=W;raster.height=H;
  const ink='#112c47';
  const cities=[['Kiel',354,111],['Hamburg',345,197],['Rostock',482,133],['Bremen',265,248],
    ['Hannover',327,328],['Berlin',576,306],['Leipzig',510,440],['Dresden',607,468],
    ['Köln',131,482],['Erfurt',417,482],['Frankfurt',251,578],['Saarbrücken',127,672],
    ['Stuttgart',285,727],['Freiburg',184,812],['Nürnberg',423,652],['München',463,797]];
  // Legend from the 2026 DUETT annual graphic. Group by completed hours,
  // while keeping the original tenths for station readouts and statistics.
  const sun=['#fff5d6','#ffe5a1','#ffd05b','#ffb42e','#f58b1f','#e15718','#b32a10','#811a10'];
  const hourLabels=['bis 1800','1801–1899','1900–1999','2000–2099','2100–2199','2200–2299','2300–2399','2400+'];
  const hourClass=v=>v<1801?0:Math.min(7,Math.floor(v/100)-17);
  const diff=['#32327d','#3f72af','#80aecb','#c4dbe2','#faf8e9','#ffdd75','#fca32b','#e25c1c','#9e241c'];
  const fmt=(v,d=1)=>Number.isFinite(v)?v.toLocaleString('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}):'–';
  const signed=v=>(v>0?'+':'')+fmt(v);
  const de=d=>d.split('-').reverse().join('.');
  const node=(tag,text,cls='')=>{const el=document.createElement(tag);el.className=cls;el.textContent=text;return el;};
  let meta,grids,catalog,scale,selected,area,request=0,loaded=0;
  let mode,ref,title;
  const classes=new Int16Array(N);
  function unpack(buf,year){
    const view=new DataView(buf),len=view.getUint32(0,true);
    if(buf.byteLength!==4+len+6*N)throw Error('Unvollständiges Kartenraster');
    const m=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,4,len)));
    if(m.version!==1||m.width!==W||m.height!==H||m.through.slice(0,4)!==year||
       m.periods.join()!=='1991-2020,1961-1990'||m.through<catalog[year])throw Error('Der neue Datenstand ist noch nicht verfügbar');
    const data=new Uint16Array(3*N);
    for(let i=0;i<data.length;i++)data[i]=view.getUint16(4+len+i*2,true);
    meta=m;grids=[0,1,2].map(j=>data.subarray(j*N,(j+1)*N));
  }
  async function fetchFile(file){
    const r=await fetch(base+file+'?v='+Math.floor(Date.now()/300000),{cache:'no-store',signal:AbortSignal.timeout(35000)});
    if(r.status===404&&file==='index.json')throw Error('Die Erstauswertung der Monatsraster läuft noch.');
    if(!r.ok)throw Error('DUETT-Daten fehlen ('+r.status+')');
    return r;
  }
  async function loadYear(year){
    const id=++request;
    $('Status').textContent='Sonnenscheindauer '+year+' wird geladen …';
    $('Save').disabled=pdfButton.disabled=true;
    try{
      const response=await fetchFile(year+'.bin.gz');
      const buf=await response.arrayBuffer();
      const raw=new Uint8Array(buf)[0]===31?await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():buf;
      if(id!==request)return;
      unpack(raw,year);
      $('Year').value=year;
      $('Search').value=''; selected=null;
      geography=meta;
      meta={...meta,kind:'year',start:year+'-01-01',title:'Summe seit Jahresbeginn'};
      show();loaded=Date.now();
    }catch(error){if(id===request)throw error;}finally{if(id===request)$('Save').disabled=pdfButton.disabled=false;}
  }
  function failed(e){
    loaded=0;
    $('Status').textContent='Sonnenkarte konnte nicht geladen werden. '+e.message+' ';
    $('Save').disabled=pdfButton.disabled=true;
    $('Frame').hidden=true;caption.textContent='';$('Legend').hidden=true;$('Stats').hidden=true;
    const retry=node('button','Erneut laden');
    retry.onclick=()=>geography?refresh():window.ensureDuettMap();
    $('Status').append(retry);
  }
  window.ensureDuettMap=async()=>{
    if(movie||loaded&&Date.now()-loaded<900000)return;
    try{
      catalog=await (await fetchFile('index.json')).json();
      const years=Object.keys(catalog).filter(y=>/^\d{4}$/.test(y)).sort().reverse();
      if(!years.length)throw Error('Kein vollständiger Datenstand');
      const choice=$('Year').value||years[0];
      $('Year').replaceChildren(...years.map(y=>new Option(y,y)));
      $('Year').value=years.includes(choice)?choice:years[0];
      cache.clear();
      if(geography&&period.value!=='year')await refresh();
      else await loadYear($('Year').value);
    }catch(e){failed(e);}
  };

  function palette(colors,bands=false){
    const rgb=colors.map(c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)));
    if(bands)return rgb;
    return Array.from({length:257},(_,i)=>{
      const x=i/256*(rgb.length-1),k=Math.min(rgb.length-2,Math.floor(x));
      return rgb[k].map((v,j)=>Math.round(v+(rgb[k+1][j]-v)*(x-k)));
    });
  }
  function domain(values){
    if(mode==='hours'&&meta.kind!=='year'){
      const length=span(meta.start,meta.through);
      const maximum=length===1?14:values.reduce((a,b)=>Number.isFinite(b)?Math.max(a,b):a,0);
      const step=length===1?2:([1,2,3,4,5,10,15,20,25,30,40,50,60,75,100,125,150,200,250,300,400,500,750,1000].find(x=>x*7>=maximum)||1000);
      return {bands:true,step,colors:sun,labels:sun.map((_,i)=>i===7?7*step+'+':i*step+'–<'+(i+1)*step)};
    }
    // Preserve the adaptive scale while the entire YTD field fits in the first class.
    if(mode==='hours'&&values.some(v=>v>=1801)){
      return {bands:true,colors:sun,labels:hourLabels};
    }
    const samples=[];
    for(let i=0;i<N;i+=13)if(Number.isFinite(values[i]))samples.push(values[i]);
    if(!samples.length)throw Error('Keine vergleichbaren Zellen');
    samples.sort((a,b)=>a-b);
    const lo=samples[Math.floor(samples.length*.01)],hi=samples[Math.floor(samples.length*.99)];
    const center=mode==='percent'?100:0;
    const amplitude=mode==='hours'?(hi-lo)/4:Math.max(Math.abs(hi-center),Math.abs(lo-center))/2;
    const step=[.5,1,2,5,10,15,20,25,30,40,50,75,100,125,150,200,250,300,400,500,750,1000,2000].find(x=>x>=amplitude)||Math.ceil(amplitude);
    // Early in the year a single clear day may exceed 500 % of the normal.
    // Keep 100 % at the neutral colour without inventing negative percentages.
    const lowerStep=mode==='percent'?Math.min(50,step):step;
    const middle=mode==='hours'?Math.max(2,Math.round((hi+lo)/2/step))*step:center;
    const ticks=Array.from({length:5},(_,i)=>middle+(i-2)*(i<2?lowerStep:step));
    const labels=ticks.map((v,i)=>(i===0?'≤ ':i===4?'≥ ':'')+(mode==='delta'&&v>0?'+':'')+fmt(v,Number.isInteger(v)?0:1));
    return {middle,lowerStep,step,labels,colors:mode==='hours'?sun:diff};
  }
  function legendPosition(i){
    return scale.bands?(i+.5)/scale.labels.length:i/(scale.labels.length-1);
  }
  function paint(){
    if(!meta)return;
    $('Tooltip').hidden=true;
    mode=$('Mode').value;ref=$('Ref').value;
    const obs=grids[0],normal=grids[1+meta.periods.indexOf(ref)];
    const values=new Float32Array(N).fill(NaN);
    let sum=0,baseSum=0,count=0,pairs=0,pairedSum=0;
    for(let i=0;i<N;i++){
      if(obs[i]===missing)continue;
      sum+=obs[i];count++;
      if(mode==='hours')values[i]=obs[i]/10;
      if(normal[i]===missing)continue;
      pairs++;baseSum+=normal[i];pairedSum+=obs[i];
      if(mode==='delta')values[i]=(obs[i]-normal[i])/10;
      if(mode==='percent'&&normal[i]>0)values[i]=100*obs[i]/normal[i];
    }
    area=[sum/count/10,baseSum/pairs/10,pairedSum/pairs/10];
    title=mode==='hours'?'Sonnenscheindauer in Stunden':(mode==='percent'?'Anteil am Mittel in %':'Abweichung in Stunden')+' · '+ref.replace('-','–');
    scale=domain(values);
    classes.fill(-1);
    const lut=palette(scale.colors,scale.bands),surface=raster.getContext('2d'),image=surface.createImageData(W,H);
    for(let i=0;i<N;i++){
      const v=values[i];
      if(!Number.isFinite(v)&&obs[i]===missing&&normal[i]===missing)continue;
      if(!Number.isFinite(v))classes[i]=lut.length;
      else if(scale.bands)classes[i]=scale.step?Math.min(7,Math.floor(v/scale.step)):hourClass(v);
      else classes[i]=Math.max(0,Math.min(256,Math.round(128+64*(v-scale.middle)/(v<scale.middle?scale.lowerStep:scale.step))));
      const color=lut[classes[i]]||[210,215,220];
      const k=i*4;
      image.data[k]=color[0];image.data[k+1]=color[1];image.data[k+2]=color[2];image.data[k+3]=255;
    }
    surface.putImageData(image,0,0);
    const bar=node('div','','du-scale'),ticks=node('div','','du-ticks');
    if(scale.bands){
      ticks.classList.add('du-bands');
      scale.labels.forEach((label,i)=>{
        const band=node('span',label);
        band.style.setProperty('--du-band',scale.colors[i]);
        ticks.append(band);
      });
      $('Legend').replaceChildren(node('div',title),ticks);
    }else{
      bar.style.background='linear-gradient(to right,'+scale.colors.join(',')+')';
      ticks.append(...scale.labels.map(label=>node('span',label)));
      $('Legend').replaceChildren(node('div',title),bar,ticks);
    }
    canvas.setAttribute('aria-label',title+' · '+datesText(meta));
    draw();details();
  }
  function draw(){
    if(!meta)return;
    ctx.setTransform(2,0,0,2,0,0);
    ctx.fillStyle='white';ctx.fillRect(0,0,W,H);
    ctx.imageSmoothingEnabled=false;
    ctx.drawImage(raster,0,0);
    ctx.beginPath();
    for(const ring of meta.borders){
      ring.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
    }
    ctx.lineJoin='round';ctx.strokeStyle='#ffffffaa';ctx.lineWidth=2.2;ctx.stroke();
    ctx.strokeStyle='#142d43ad';ctx.lineWidth=1;ctx.stroke();
    if(!$('Cities').checked)return;
    ctx.font='600 17px Arial';ctx.textAlign='center';ctx.textBaseline='bottom';
    for(const [name,x,y] of cities){
      ctx.beginPath();ctx.arc(x,y,3.8,0,Math.PI*2);ctx.strokeStyle='white';ctx.lineWidth=2;
      ctx.stroke();ctx.fillStyle=ink;ctx.fill();
      ctx.strokeStyle='rgba(255,255,255,.92)';ctx.lineWidth=4;
      ctx.strokeText(name,x,y-6);ctx.fillText(name,x,y-6);
    }
  }

  function coordinates(x,y){
    const u=(x+.5)/20,v=(y+.5)/20,i=Math.floor(u),j=Math.floor(v),t=u-i,s=v-j;
    const c=meta.coords;
    const mix=k=>((1-t)*c[j][i][k]+t*c[j][i+1][k])*(1-s)+((1-t)*c[j+1][i][k]+t*c[j+1][i+1][k])*s;
    return fmt(mix(1),3)+'° N · '+fmt(mix(0),3)+'° E';
  }
  function point(x,y,name){
    if(x<0||y<0||x>=W||y>=H)return null;
    const k=y*W+x;
    const a=grids[0][k],b=grids[1+meta.periods.indexOf(ref)][k];
    const value=a===missing?null:a/10,normal=b===missing?null:b/10;
    return {x,y,name:name||coordinates(x,y),value,normal,delta:value!==null&&normal!==null?value-normal:null,
      percent:value!==null&&normal>0?100*value/normal:null};
  }
  function details(){
    if(!meta)return;
    const p=selected?point(...selected):{name:'Deutschland · Rastermittel',value:area[0],normal:area[1],
      delta:area[2]-area[1],percent:area[2]*100/area[1]};
    if(!p)return;
    const marker=$('Marker');
    marker.hidden=!selected;
    if(selected){marker.style.left=100*(p.x+.5)/W+'%';marker.style.top=100*(p.y+.5)/H+'%';}
    const line=(name,value)=>{
      const row=node('div','','du-line');row.append(node('span',name),node('b',value));return row;
    };
    if(meta.daily){
      $('Stats').replaceChildren(node('strong',p.name),node('div',p.value===null?'Keine Daten':fmt(p.value)+' h','du-number'),node('div',datesText(meta)));
      return;
    }
    $('Stats').replaceChildren(node('strong',p.name),
      node('div',p.value===null?'Keine Daten':fmt(p.value)+' h','du-number'),
      line('Mittel '+ref.replace('-','–'),fmt(p.normal)+' h'),line('Differenz',signed(p.delta)+' h'),
      line('Anteil am Mittel',fmt(p.percent)+' %'));
  }
  function pointer(e){
    const box=canvas.getBoundingClientRect();
    const x=Math.floor((e.clientX-box.left)*W/box.width),y=Math.floor((e.clientY-box.top)*H/box.height);
    return point(x,y);
  }
  function tooltip(e){
    const p=pointer(e),tip=$('Tooltip');
    tip.hidden=p?.value==null;
    if(tip.hidden)return;
    tip.textContent=p.name+'\n'+fmt(p.value)+' h · '+fmt(p.percent)+' %\nMittel '+ref.replace('-','–')+' · '+fmt(p.normal)+' h';
    if(meta.daily)tip.textContent=p.name+'\n'+fmt(p.value)+' h';
    const box=canvas.getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top;
    tip.style.left=Math.max(0,Math.min(box.width-tip.offsetWidth,x+12))+'px';
    tip.style.top=(y>tip.offsetHeight+12?y-tip.offsetHeight-10:y+10)+'px';
  }
  canvas.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')tooltip(e);});
  canvas.addEventListener('pointerleave',()=>{$('Tooltip').hidden=true;});
  canvas.addEventListener('click',e=>{
    const p=pointer(e);
    selected=p&&p.value!==null?[p.x,p.y]:null;
    $('Search').value='';details();tooltip(e);
  });
  const clean=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim();
  const label=p=>p[0]+' · '+p[1];
  function search(commit){
    if(!meta)return;
    $('Tooltip').hidden=true;
    const term=clean($('Search').value);
    if(!term){selected=null;details();$('List').replaceChildren();return;}
    const hits=meta.places.filter(p=>clean(label(p)).includes(term)||p[1]===term.padStart(5,'0'));
    const exact=hits.find(p=>clean(label(p))===term||p[1]===term.padStart(5,'0'));
    hits.sort((a,b)=>Number(clean(b[0]).startsWith(term))-Number(clean(a[0]).startsWith(term))||a[0].length-b[0].length);
    $('List').replaceChildren(...hits.slice(0,24).map(p=>new Option(p[2],label(p))));
    const hit=exact||(commit&&hits[0]);
    if(hit){
      selected=[hit[3],hit[4],label(hit)];details();
      if(commit)$('Search').value=label(hit);
    }else if(commit){
      selected=null;details();$('Stats').textContent='Kein passender Stationsort gefunden.';
    }
  }
  $('Search').addEventListener('input',()=>search(false));
  $('Search').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();search(true);}});
  $('Search').addEventListener('change',e=>{e.stopPropagation();search(true);});
  $('Reset').onclick=()=>{$('Search').value='';search(false);$('Tooltip').hidden=true;};
  $('Ref').onchange=$('Mode').onchange=paint;
  $('Cities').onchange=draw;
  // Calendar state is independent of the last successfully rendered frame.
  const panel=node('div','','du-period');
  panel.innerHTML=`
    <label for="duPeriod">Zeitraum</label>
    <select id="duPeriod">
      <option value="year">Jahr</option><option value="season">Jahreszeit</option>
      <option value="month">Monat</option><option value="day">Tag</option>
      <option value="custom">Freie Auswahl</option>
    </select>
    <div id="duDates" hidden>
      <small>Tägliche Aktualisierung bis zum letzten vollständigen Tag (UTC).</small>
      <div class="du-row">
        <button type="button" id="duPrev" aria-label="Vorheriger Zeitraum">‹</button>
        <select id="duSlice" aria-label="Monat oder Jahreszeit"></select>
        <input type="date" id="duFrom" aria-label="Datum oder Beginn">
        <button type="button" id="duNext" aria-label="Nächster Zeitraum">›</button>
      </div>
      <label id="duUntil" for="duTo">bis einschließlich<input type="date" id="duTo"></label>
      <div id="duMotion">
        <div class="du-row"><button type="button" id="duPlay">Abspielen</button>
        <button type="button" id="duGif">GIF speichern</button></div>
        <small id="duFilmInfo"></small>
      </div>
    </div>`;
  $('Year').after(panel);
  const caption=node('div','','du-caption');
  $('Frame').before(caption);
  const period=$('Period'),slice=$('Slice'),from=$('From'),to=$('To');
  const firstDay=()=>Object.keys(catalog).sort()[0]+'-01-01';
  const latest=()=>Object.values(catalog).sort().at(-1);
  const move=(d,n)=>new Date(Date.parse(d)+86400000*n).toISOString().slice(0,10);
  const span=(a,b)=>1+(Date.parse(b)-Date.parse(a))/86400000;
  const monthEnd=m=>new Date(Date.UTC(+m.slice(0,4),+m.slice(5),0)).toISOString().slice(0,10);
  const monthName=m=>new Date(m+'-01').toLocaleDateString('de-DE',{month:'long',year:'numeric',timeZone:'UTC'});
  const datesText=m=>m.start===m.through?de(m.start):de(m.start)+' – '+de(m.through);
  const fileKey=()=>meta.kind==='year'?meta.through:meta.kind+'_'+meta.start+'_'+meta.through;
  const limits=d=>d<firstDay()?firstDay():d>latest()?latest():d;
  const emptyGrid=new Uint16Array(N).fill(missing);
  let geography,parts=[],movie=false,playing=false,previousMode='hours';
  const cache=new Map();
  function calendar(){
    const out=[];
    for(let d=firstDay();d<=latest();d=move(monthEnd(d.slice(0,7)),1)){
      const key=d.slice(0,7),m=+key.slice(5);
      if(period.value==='season'){
        if(![3,6,9,12].includes(m))continue;
        const y=+key.slice(0,4),winter=m===12;
        const end=new Date(Date.UTC(y,m+2,0)).toISOString().slice(0,10);
        const title=['Frühling','Sommer','Herbst','Winter'][m/3-1]+' '+y+(winter?'/'+String(y+1).slice(-2):'');
        out.push({start:d,end:limits(end),title,kind:'season',partial:end>latest()});
      }else{
        const end=monthEnd(key);
        out.push({start:d,end:limits(end),title:monthName(key),kind:'month',partial:end>latest()});
      }
    }
    return out;
  }
  function selection(){
    const kind=period.value;
    if(kind==='year'){
      const y=$('Year').value;
      return {kind,start:y+'-01-01',end:catalog[y],title:'Summe seit Jahresbeginn'};
    }
    if(kind==='day'||kind==='custom'){
      const end=kind==='day'?from.value:to.value;
      if(!from.value||!end||end<from.value||from.value<firstDay()||end>latest())throw Error('Bitte gültigen Zeitraum wählen.');
      return {kind,start:from.value,end,title:kind==='day'?'Tagessumme':'Zeitraumsumme'};
    }
    if(!parts[slice.selectedIndex])throw Error('Noch keine Jahreszeit ab März 2026 verfügbar.');
    return parts[slice.selectedIndex];
  }
  function filmRange(s){
    return s.kind==='day'?{start:limits(move(s.end,-6)),end:s.end}:s;
  }
  function refreshControls(reset=false){
    const kind=period.value,annual=kind==='year',daily=kind==='day'||kind==='custom';
    const old=slice.value;
    if(daily&&!$('Mode').disabled)previousMode=$('Mode').value;
    if(daily)$('Mode').value='hours';
    else if($('Mode').disabled)$('Mode').value=previousMode;
    $('Mode').disabled=$('Ref').disabled=daily;
    for(const id of ['Mode','Ref','Year']){
      const hide=id==='Year'?!annual:daily;
      $(id).hidden=document.querySelector('label[for="du'+id+'"]').hidden=hide;
    }
    $('Dates').hidden=annual;
    $('Until').hidden=kind!=='custom';
    from.hidden=!daily;slice.hidden=daily;
    for(const input of [from,to]){
      input.min=firstDay();input.max=latest();
      if(!input.value||reset)input.value=latest();
    }
    if(reset&&kind==='custom')from.value=limits(move(latest(),-6));
    if(!daily&&!annual){
      parts=calendar();
      slice.replaceChildren(...parts.map(p=>new Option(p.title+(p.partial?' *':''),p.start)));
      slice.selectedIndex=!reset&&parts.some(p=>p.start===old)?parts.findIndex(p=>p.start===old):parts.length-1;
    }
    const s=selection(),f=filmRange(s),days=span(f.start,f.end);
    $('Prev').disabled=daily?s.start<=firstDay():slice.selectedIndex<=0;
    $('Next').disabled=daily?s.end>=latest():slice.selectedIndex>=parts.length-1;
    $('Motion').hidden=annual||kind==='season'||days<2;
    $('Gif').disabled=days>48;
    $('FilmInfo').textContent='Tageskarten · '+de(f.start)+' – '+de(f.end)+(days>48?' · GIF bis 48 Tage':'');
    return s;
  }
  function step(n){
    let s;
    try{s=selection();}catch(e){failed(e);return;}
    if(from.hidden)slice.selectedIndex+=n;
    else{
      const k=n*Math.min(span(s.start,s.end),n>0?span(s.end,latest())-1:span(firstDay(),s.start)-1);
      from.value=move(s.start,k);to.value=move(s.end,k);
    }
    refresh();
  }
  $('Prev').onclick=()=>step(-1);$('Next').onclick=()=>step(1);
  period.onchange=()=>refresh(true);
  $('Year').onchange=slice.onchange=from.onchange=to.onchange=()=>refresh();

  async function part(key){
    if(cache.has(key))return cache.get(key);
    const day=key.length===10;
    const url=day?base.replace('/duett-data/','/duett-grids/')+'days/'+key+'.gz':base+key+'.bin.gz';
    const r=await fetch(url+'?v='+latest(),{signal:AbortSignal.timeout(45000)});
    if(!r.ok)throw Error('Raster für '+key+' noch nicht verfügbar.');
    const buf=await r.arrayBuffer();
    const raw=new Uint8Array(buf)[0]===31?await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():buf;
    const view=new DataView(raw),len=view.getUint32(0,true);
    if(raw.byteLength!==4+len+2*N*(day?1:3))throw Error('Unvollständiges Raster für '+key);
    const m=JSON.parse(new TextDecoder().decode(new Uint8Array(raw,4,len)));
    if(day?m.day!==key:m.start!==key+'-01'||m.through!==limits(monthEnd(key))||m.periods.join()!==geography.periods.join())
      throw Error('Neuer Datenstand für '+key+' wird vorbereitet.');
    if(!Array.isArray(m.substitutes)||(!day&&(m.width!==W||m.height!==H||m.version!==1)))
      throw Error('Ungültiges DUETT-Raster für '+key);
    const data=new Uint16Array(N*(day?1:3));
    for(let i=0;i<data.length;i++)data[i]=view.getUint16(4+len+i*2,true);
    if(cache.size>=8)cache.delete(cache.keys().next().value);
    const result={m,data};cache.set(key,result);return result;
  }
  async function aggregate(s,id){
    const daily=s.kind==='custom'||s.kind==='day';
    const sums=new Uint32Array(N*(daily?1:3)),subs=[],fractions={};
    const keys=[];
    for(let d=s.start;d<=s.end;){
      const m=d.slice(0,7),last=limits(monthEnd(m));
      const whole=d.endsWith('-01')&&last<=s.end&&s.kind!=='day';
      keys.push(whole?m:d);d=move(whole?last:d,1);
    }
    for(let j=0;j<keys.length;j+=4){
      const items=await Promise.all(keys.slice(j,j+4).map(part));
      if(id!==request)return;
      for(const {m,data} of items){
        subs.push(...m.substitutes);
        if(m.fractions)Object.assign(fractions,m.fractions);
        const factor=m.day?1:60;
        for(let i=0;i<sums.length;i++){
          if(data[i]===missing)sums[i]=0xffffffff;
          else if(sums[i]!==0xffffffff)sums[i]+=factor*data[i];
        }
      }
      if(keys.length>4)$('Status').textContent='Raster geladen · '+Math.min(j+4,keys.length)+' / '+keys.length;
    }
    const fields=[];
    for(let i=0;i<sums.length;i+=N){
      const field=new Float32Array(N);
      for(let j=0;j<N;j++)field[j]=sums[i+j]===0xffffffff?missing:sums[i+j]/60;
      fields.push(field);
    }
    if(daily)fields.push(emptyGrid,emptyGrid);
    meta={...geography,...s,through:s.end,substitutes:subs,fractions,daily};
    grids=fields;
  }
  function show(){
    $('Frame').hidden=false;$('Legend').hidden=false;$('Stats').hidden=false;loaded=Date.now();
    const interval=datesText(meta);
    caption.textContent=interval+(meta.partial?' · vorläufig':'');
    document.querySelector('#duett h2').textContent=meta.kind==='year'?'Sonnenschein seit Jahresbeginn':'Sonnenschein · '+(meta.kind==='day'?de(meta.start):meta.title);
    $('Status').textContent=interval+' · '+fmt(meta.substitutes.length,0)+(meta.substitutes.length===1?' Ersatzstunde':' Ersatzstunden')+' aus DUETT 2 km · ohne Prognose';
    $('Quality').textContent='Je Tag werden 24 Stundenwerte (UTC) summiert. Lücken werden mit zeitgleichen 2-km-Werten ergänzt. Verbleibende Lücken ergeben keine Summe.'+
      (!meta.daily&&Object.values(meta.fractions).some(f=>f<1)?' Für Teilmonate wird das Klimamittel anhand des deutschlandweiten Tagesverlaufs angenähert.':'');
    $('Layout').hidden=false;
    paint();
  }
  async function refresh(reset=false){
    const id=++request;
    try{
      const s=refreshControls(reset);
      $('Frame').hidden=true;$('Legend').hidden=true;$('Stats').hidden=true;
      caption.textContent='';
      if(s.kind==='year')return await loadYear(s.start.slice(0,4));
      png.disabled=pdfButton.disabled=true;
      $('Status').textContent='Sonnenkarte wird geladen …';
      await aggregate(s,id);
      if(id===request){show();png.disabled=pdfButton.disabled=false;}
    }catch(e){if(id===request||period.value==='year')failed(e);}
  }

  // The PDF uses the same class indices as the map, never a bitmap or canvas snapshot.
  // Emit one compact PDF rectangle per horizontal run. The next painted run
  // covers the bleed on shared edges, preventing white seams in PDF viewers.
  function pdfGrid(pdf,x,y,unit){
    const colors=palette(scale.colors,scale.bands).concat([[210,215,220]])
      .map(rgb=>rgb.map(v=>(v/255).toFixed(4)).join(' ')+' rg ');
    const write=s=>pdf.internal.write(s);
    write('q '+unit+' 0 0 -'+unit+' '+x+' '+(pdf.internal.pageSize.getHeight()-y)+' cm');
    for(let row=0;row<H;row++){
      const offset=row*W;
      let commands='';
      for(let col=0;col<W;){
        const index=classes[offset+col];
        if(index<0){col++;continue;}
        let end=col+1;
        while(end<W&&classes[offset+end]===index)end++;
        const right=end<W&&classes[offset+end]>=0?end+1:end;
        let bottom=row+1<H;
        for(let i=col;bottom&&i<right;i++)bottom=classes[offset+W+i]>=0;
        commands+=colors[index]+col+' '+row+' '+(right-col)+' '+(bottom?2:1)+' re f\n';
        col=end;
      }
      if(commands)write(commands);
    }
    write('Q');
  }

  function vectorPDF(){
    const PDF=window.jspdf?.jsPDF;
    if(!PDF)throw Error('PDF-Modul nicht geladen. Bitte die Seite neu laden.');
    const pdf=new PDF({unit:'pt',format:'a3',orientation:'portrait',compress:true,precision:3,putOnlyUsedFonts:true});
    const width=pdf.internal.pageSize.getWidth(),height=pdf.internal.pageSize.getHeight();
    const date=datesText(meta);
    const heading=mode==='hours'?'Sonnenstunden':mode==='delta'?'Abweichung in Stunden':'Anteil am Klimamittel';
    const comparison=mode==='hours'?meta.title+(meta.partial?' (vorläufig)':''):'Referenzperiode '+ref.replace('-','–');
    const text=(s,x,y,sz,bold=false,align='left',color=ink)=>{
      pdf.setTextColor(color).setFont('helvetica',bold?'bold':'normal').setFontSize(sz);
      pdf.text(s,x,y,{align});
    };
    pdf.setProperties({title:'Deutschland · '+title+' · '+date,author:'Climate Dashboard Deutschland'});
    pdf.setFillColor('#ed9c19').rect(48,38,28,5,'F');
    text('DEUTSCHLAND    /    SONNENSCHEIN',88,45,13,true);
    text(date,width-48,45,15,true,'right');
    text(heading,48,89,35,true);
    text(comparison,width-48,87,16,false,'right','#395267');
    pdf.setDrawColor('#cad7df').setLineWidth(.9).line(48,110,width-48,110);
    const unit=.98,x0=(width-W*unit)/2,y0=109;
    pdfGrid(pdf,x0,y0,unit);
    const borders=[];
    for(const ring of meta.borders){
      ring.forEach(([x,y],i)=>borders.push({op:i?'l':'m',c:[x0+x*unit,y0+y*unit]}));
      borders.push({op:'h',c:[]});
    }
    if(borders.length){
      pdf.setLineJoin('round');
      pdf.setDrawColor('#ffffff').setLineWidth(1.6).path(borders).stroke();
      pdf.setDrawColor('#526476').setLineWidth(.7).path(borders).stroke();
    }
    if($('Cities').checked){
      for(const [name,x,y] of cities){
        const cx=x0+x*unit,cy=y0+y*unit;
        pdf.setDrawColor('#ffffff').setLineWidth(1.6).setFillColor(ink).circle(cx,cy,3.8,'FD');
        pdf.setFont('helvetica','bold').setFontSize(14);
        const w=pdf.getTextWidth(name)+10;
        pdf.setFillColor('#ffffff').roundedRect(cx-w/2,cy-26,w,18,3,3,'F');
        text(name,cx,cy-12.5,14,true,'center');
      }
    }
    const barX=80,barWidth=width-2*barX;
    text(mode==='percent'?'Prozent des Klimamittels':mode==='delta'?'Differenz zum Klimamittel in Stunden':'Sonnenscheindauer in Stunden',width/2,1035,15,true,'center');
    const lut=palette(scale.colors,scale.bands);
    lut.forEach((rgb,i)=>{
      const x=barX+barWidth*i/lut.length;
      pdf.setFillColor(...rgb).rect(x,1046,barWidth/lut.length+(i<lut.length-1 ? .6 : 0),16,'F');
    });
    scale.labels.forEach((label,i)=>text(label.replace('≤','bis').replace('≥','ab'),barX+barWidth*legendPosition(i),1083,scale.bands?11:14,true,'center'));
    pdf.setDrawColor('#cad7df').setLineWidth(.9).line(48,1101,width-48,1101);
    const n=meta.substitutes.length;
    text('DWD DUETT · 1 km · '+n+(n===1?' Stunde':' Stunden')+' mit 2-km-Ersatz · ohne Prognose',48,1123,13,true);
    const note=mode==='hours'?'Satelliten- und Stationsdaten · Summe der stündlichen Sonnenscheindauer':
      'DWD-Stationsraster als Referenz'+(meta.fractions[ref]<1?' · Teilmonat anhand des deutschen Tagesverlaufs angenähert':'');
    text(note,48,1143,12,false,'left','#445668');
    text('Grenzen: deutschlandGeoJSON',48,1163,12,false,'left','#445668');
    const url='marcelherber.github.io/climate-dashboard/';
    text(url,width-48,1163,12,false,'right','#145eaa');
    const linkWidth=pdf.getTextWidth(url);
    pdf.link(width-48-linkWidth,1150,linkWidth,17,{url:'https://'+url+'?tab=duett'});
    return pdf;
  }

  const png=$('Save'),pdfButton=node('button','PDF (Vektor)','du-save');
  const exports=node('div','');
  exports.style.cssText='display:flex;gap:6px;grid-column:1/-1';
  png.before(exports);
  png.textContent='PNG';
  png.setAttribute('aria-label','Karte als PNG speichern');
  pdfButton.id='duPdf';pdfButton.type='button';
  pdfButton.title='Aktuelle Ansicht als Vektor-PDF im Format A3 speichern';
  exports.append(png,pdfButton);
  pdfButton.onclick=async()=>{
    if(!meta||pdfButton.disabled)return;
    pdfButton.disabled=true;pdfButton.textContent='PDF wird erstellt …';
    try{
      await new Promise(resolve=>requestAnimationFrame(()=>setTimeout(resolve,0)));
      const filename='DUETT_'+fileKey()+'_'+mode+(mode==='hours'?'':'_'+ref)+'.pdf';
      vectorPDF().save(filename);
    }catch(error){
      $('Status').textContent='PDF-Export fehlgeschlagen. '+error.message;
    }finally{
      pdfButton.disabled=false;pdfButton.textContent='PDF (Vektor)';
    }
  };

  $('Save').onclick=()=>{
    if(!meta)return;
    const out=document.createElement('canvas');
    out.width=1600;out.height=2380;
    const c=out.getContext('2d');
    c.scale(2,2);
    c.fillStyle='white';c.fillRect(0,0,800,1190);
    c.fillStyle=ink;c.font='bold 34px Arial';c.fillText('Sonnenschein in Deutschland',44,52);
    c.font='20px Arial';c.fillText(datesText(meta)+'   ·   '+title,45,87,720);
    c.drawImage(canvas,30,98,W,H);
    if(scale.bands){
      const step=672/scale.colors.length;
      scale.colors.forEach((color,i)=>{
        c.fillStyle=color;c.fillRect(64+i*step,1048,step,18);
      });
    }else{
      const gradient=c.createLinearGradient(64,0,736,0);
      scale.colors.forEach((v,i)=>gradient.addColorStop(i/(scale.colors.length-1),v));
      c.fillStyle=gradient;c.fillRect(64,1048,672,18);
    }
    c.fillStyle=ink;c.font=scale.bands?'bold 13px Arial':'bold 17px Arial';c.textAlign='center';
    scale.labels.forEach((text,i)=>c.fillText(text,64+672*legendPosition(i),1091));
    c.textAlign='left';c.font='15px Arial';c.fillStyle='#445668';
    c.fillText('DWD DUETT · 1 km · '+meta.substitutes.length+(meta.substitutes.length===1?' Stunde':' Stunden')+' mit 2-km-Ersatz · ohne Prognose',45,1128,710);
    const note=mode==='hours'?'Grenzen: deutschlandGeoJSON':'DWD-Stationsraster als Referenz'+(meta.fractions[ref]<1?' · Teilmonat über den deutschen Tagesverlauf angenähert':'');
    c.fillText(note,45,1153,710);
    if(!window.DashboardImageSource)c.fillText('marcelherber.github.io/climate-dashboard/',45,1176);
    const filename='DUETT_'+fileKey()+'_'+mode+(mode==='hours'?'':'_'+ref)+'.png';
    out.toBlob(blob=>{
      if(!blob){$('Status').textContent='PNG-Export fehlgeschlagen.';return;}
      const a=document.createElement('a');
      a.href=URL.createObjectURL(blob);a.download=filename;a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),60000);
    },'image/png');
  };
  // Indexed GIF89a encoder shared in source with satellite_film_export.js.
  // Reserve the first palette entries for the exact eight daily map colours.
  function makeGIF(width,height,frames){
    const write16=(a,n)=>a.push(n&255,n>>8);
    const palette=new Uint8Array(768);
    palette.set(gifColors.flat());
    function lzw(indices){
     if(!indices?.length)throw new Error("GIF-Daten fehlen");
     const CLEAR=256,END=257;
     let bits=9,next=258,dict=new Map(),current=0,used=0;
     const out=[];
     function emit(code){
      current|=code<<used;used+=bits;
      while(used>=8){out.push(current&255);current>>>=8;used-=8;}
     }
     emit(CLEAR);
     let prefix=indices[0];
     for(let i=1;i<indices.length;i++){
      const symbol=indices[i],key=(prefix<<8)|symbol;
      if(dict.has(key)){prefix=dict.get(key);continue;}
      emit(prefix);
      if(next<4096){
       dict.set(key,next++);
       // GIF decoder's dictionary trails the encoder by one code.
       if(next===(1<<bits)+1&&bits<12)bits++;
      }else{
       emit(CLEAR);dict=new Map();bits=9;next=258;
      }
      prefix=symbol;
     }
     emit(prefix);emit(END);
     if(used)out.push(current&255);
     return new Uint8Array(out);
    }
    function indexedGIF({width,height,frames,delayCs=75}){
     if(!Number.isInteger(width)||!Number.isInteger(height)||width<1||height<1||width>1024||height>1024)
      throw new Error("Ungültige GIF-Größe");
     if(!Array.isArray(frames)||frames.length<2||frames.length>48)
      throw new Error("GIF benötigt 2 bis 48 Bilder");
     const head=[71,73,70,56,57,97];write16(head,width);write16(head,height);head.push(247,0,0);
     const chunks=[new Uint8Array(head),palette,
       new Uint8Array([33,255,11,78,69,84,83,67,65,80,69,50,46,48,3,1,0,0,0])];
     const delay=Math.max(4,Math.min(65535,Math.round(delayCs)));
     for(const frame of frames){
      if(!ArrayBuffer.isView(frame)||frame.BYTES_PER_ELEMENT!==1||frame.length!==width*height)
       throw new Error("Falsche GIF-Bildlänge");
      const chunk=[33,249,4,4];write16(chunk,delay);chunk.push(0,0,44);
      write16(chunk,0);write16(chunk,0);write16(chunk,width);write16(chunk,height);chunk.push(0,8);
      chunks.push(new Uint8Array(chunk));
      const data=lzw(frame);
      for(let i=0;i<data.length;i+=255){
       const part=data.subarray(i,i+255);
       chunks.push(new Uint8Array([part.length]),part);
      }
      chunks.push(new Uint8Array([0]));
     }
     chunks.push(new Uint8Array([59]));
     return new Blob(chunks,{type:"image/gif"});
    }
    return indexedGIF({width,height,frames});
  }
  const paletteRGB=palette(sun,true);
  function frame(){
    const out=document.createElement('canvas'),w=740,h=1024;
    out.width=w;out.height=h;
    const c=out.getContext('2d',{willReadFrequently:true});
    c.fillStyle='white';c.fillRect(0,0,w,h);
    c.drawImage(canvas,8,42,724,920);
    c.fillStyle=ink;c.font='bold 21px Arial';
    c.fillText('Sonnenstunden · '+de(meta.start),30,29);
    c.textAlign='right';c.font='15px Arial';
    c.fillText('DWD DUETT · '+meta.substitutes.length+' Ersatzstd. · UTC',710,28);
    c.font='bold 14px Arial';c.textAlign='center';
    sun.forEach((v,i)=>{
      c.fillStyle=v;c.fillRect(30+85*i,963,85,12);
      c.fillStyle=ink;c.fillText(scale.labels[i],72+85*i,992);
    });
    c.font='13px Arial';c.fillText('marcelherber.github.io/climate-dashboard/',370,1016);
    const rgba=c.getImageData(0,0,w,h).data,indices=new Uint8Array(w*h);
    const lookup=new Map([[0xffffff,0],...sun.map((v,i)=>[parseInt(v.slice(1),16),i+1])]);
    for(let i=0;i<indices.length;i++){
      const r=rgba[4*i],g=rgba[4*i+1],b=rgba[4*i+2],key=r*65536+g*256+b;
      if(!lookup.has(key)){
        let best=Infinity,index=0;
        gifColors.forEach(([x,y,z],j)=>{
          const dist=(r-x)**2+(g-y)**2+(b-z)**2;
          if(dist<best){best=dist;index=j;}
        });
        lookup.set(key,index);
      }
      indices[i]=lookup.get(key);
    }
    return indices;
  }
  const gifColors=[[255,255,255],...paletteRGB,...Array.from({length:16},(_,i)=>[17,44,71].map(n=>Math.round(n+(255-n)*i/16)))];
  async function animate(save){
    if(movie){playing=false;return;}
    let s;
    try{s=filmRange(selection());}catch(e){failed(e);return;}
    if(!meta||png.disabled||span(s.start,s.end)<2)return;
    const id=++request,old={meta,grids,mode:$('Mode').value};
    movie=playing=true;
    const lock=[...document.querySelectorAll('#duett .du-control input,#duett .du-control select,#duett .du-control button')].filter(el=>!el.disabled&&el!==$('Play'));
    lock.forEach(el=>el.disabled=true);
    $('Play').textContent='Stopp';$('Mode').value='hours';
    const frames=[];
    let error='';
    try{
      for(let d=s.start;playing&&d<=s.end;d=move(d,1)){
        await aggregate({kind:'day',start:d,end:d,title:'Tagessumme'},id);
        if(!playing||id!==request)break;
        show();
        $('FilmInfo').textContent=(save?'GIF · ':'Animation · ')+de(d)+' von '+de(s.end);
        if(save)frames.push(frame());
        await new Promise(resolve=>setTimeout(resolve,save?20:650));
      }
      if(save&&playing&&frames.length===span(s.start,s.end)){
        const link=node('a','');link.href=URL.createObjectURL(makeGIF(740,1024,frames));
        link.download='DUETT_'+s.start+'_'+s.end+'.gif';link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),30000);
      }
    }catch(e){error=e.message;}
    finally{
      lock.forEach(el=>el.disabled=false);
      movie=playing=false;$('Play').textContent='Abspielen';
      meta=old.meta;grids=old.grids;$('Mode').value=old.mode;
      refreshControls();show();
      if(error)$('FilmInfo').textContent=error;
    }
  }
  $('Play').onclick=()=>animate(false);
  $('Gif').onclick=()=>animate(true);
})();
