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
  const sun=['#343267','#415996','#678fb8','#abc4d4','#fff3b3','#ffda55','#ffab27','#ee641d','#b32b17'];
  const diff=['#32327d','#3f72af','#80aecb','#c4dbe2','#faf8e9','#ffdd75','#fca32b','#e25c1c','#9e241c'];
  const fmt=(v,d=1)=>Number.isFinite(v)?v.toLocaleString('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}):'–';
  const signed=v=>(v>0?'+':'')+fmt(v);
  const de=d=>d.split('-').reverse().join('.');
  const node=(tag,text,cls='')=>{const el=document.createElement(tag);el.className=cls;el.textContent=text;return el;};
  let meta,grids,catalog,scale,selected,area,request=0,loaded=0;
  let mode,ref,title;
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
    $('Save').disabled=true;
    try{
      const response=await fetchFile(year+'.bin.gz');
      const buf=await response.arrayBuffer();
      const raw=new Uint8Array(buf)[0]===31?await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():buf;
      if(id!==request)return;
      unpack(raw,year);
      $('Year').value=year;
      $('Search').value=''; selected=null;
      $('Status').textContent='01.01.'+year+' – '+de(meta.through)+' · '+fmt(meta.substitutes.length,0)+(meta.substitutes.length===1?' Ersatzstunde':' Ersatzstunden')+' aus DUETT 2 km · ohne Prognose';
      $('Quality').textContent='Für jede Zelle werden die 24 stündlichen DUETT-Werte je Tag aufsummiert. Bei Lücken im 1-km-Raster werden zeitgleiche 2-km-Daten verwendet. Fehlen danach noch Stunden, bleibt die Zelle ohne Jahressumme.'+
        (Object.values(meta.fractions).some(f=>f<1)?' Für den laufenden Monat ist der Anteil am Monatsmittel näherungsweise aus dem deutschlandweiten Tagesverlauf der jeweiligen Klimaperiode berechnet.':'');
      $('Layout').hidden=false;
      paint();loaded=Date.now();
    }finally{if(id===request)$('Save').disabled=false;}
  }
  function failed(e){
    loaded=0;
    $('Status').textContent='Sonnenkarte konnte nicht geladen werden. '+e.message+' ';
    if(meta)$('Year').value=meta.through.slice(0,4);
    const retry=node('button','Erneut laden');
    retry.onclick=()=>window.ensureDuettMap();
    $('Status').append(retry);
  }
  window.ensureDuettMap=async()=>{
    if(loaded&&Date.now()-loaded<900000)return;
    try{
      catalog=await (await fetchFile('index.json')).json();
      const years=Object.keys(catalog).filter(y=>/^\d{4}$/.test(y)).sort().reverse();
      if(!years.length)throw Error('Kein vollständiger Datenstand');
      const choice=$('Year').value||years[0];
      $('Year').replaceChildren(...years.map(y=>new Option(y,y)));
      await loadYear(years.includes(choice)?choice:years[0]);
    }catch(e){failed(e);}
  };

  function palette(colors){
    const rgb=colors.map(c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)));
    return Array.from({length:257},(_,i)=>{
      const x=i/256*(rgb.length-1),k=Math.min(rgb.length-2,Math.floor(x));
      return rgb[k].map((v,j)=>Math.round(v+(rgb[k+1][j]-v)*(x-k)));
    });
  }
  function domain(values){
    const samples=[];
    for(let i=0;i<N;i+=13)if(Number.isFinite(values[i]))samples.push(values[i]);
    if(!samples.length)throw Error('Keine vergleichbaren Zellen');
    samples.sort((a,b)=>a-b);
    const lo=samples[Math.floor(samples.length*.01)],hi=samples[Math.floor(samples.length*.99)];
    const center=mode==='percent'?100:0;
    const span=mode==='hours'?(hi-lo)/4:Math.max(Math.abs(hi-center),Math.abs(lo-center))/2;
    const step=[.5,1,2,5,10,15,20,25,30,40,50,75,100,125,150,200,250,300,400,500,750,1000,2000].find(x=>x>=span)||Math.ceil(span);
    // Early in the year a single clear day may exceed 500 % of the normal.
    // Keep 100 % at the neutral colour without inventing negative percentages.
    const lowerStep=mode==='percent'?Math.min(50,step):step;
    const middle=mode==='hours'?Math.max(2,Math.round((hi+lo)/2/step))*step:center;
    const ticks=Array.from({length:5},(_,i)=>middle+(i-2)*(i<2?lowerStep:step));
    const labels=ticks.map((v,i)=>(i===0?'≤ ':i===4?'≥ ':'')+(mode==='delta'&&v>0?'+':'')+fmt(v,Number.isInteger(v)?0:1));
    return {middle,lowerStep,step,labels,colors:mode==='hours'?sun:diff};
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
    const lut=palette(scale.colors),surface=raster.getContext('2d'),image=surface.createImageData(W,H);
    for(let i=0;i<N;i++){
      const v=values[i];
      if(!Number.isFinite(v)&&obs[i]===missing&&normal[i]===missing)continue;
      const color=Number.isFinite(v)?lut[Math.max(0,Math.min(256,Math.round(128+64*(v-scale.middle)/(v<scale.middle?scale.lowerStep:scale.step))))]:[210,215,220];
      const k=i*4;
      image.data[k]=color[0];image.data[k+1]=color[1];image.data[k+2]=color[2];image.data[k+3]=255;
    }
    surface.putImageData(image,0,0);
    const bar=node('div','','du-scale'),ticks=node('div','','du-ticks');
    bar.style.background='linear-gradient(to right,'+scale.colors.join(',')+')';
    ticks.append(...scale.labels.map(label=>node('span',label)));
    $('Legend').replaceChildren(node('div',title),bar,ticks);
    canvas.setAttribute('aria-label',title+' · 1. Januar bis '+de(meta.through));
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
  $('Year').onchange=()=>{if(catalog?.[$('Year').value])loadYear($('Year').value).catch(failed);};
  $('Save').onclick=()=>{
    if(!meta)return;
    const out=document.createElement('canvas');
    out.width=1600;out.height=2380;
    const c=out.getContext('2d');
    c.scale(2,2);
    c.fillStyle='white';c.fillRect(0,0,800,1190);
    c.fillStyle=ink;c.font='bold 34px Arial';c.fillText('Sonnenschein in Deutschland',44,52);
    c.font='20px Arial';c.fillText('01.01.'+meta.through.slice(0,4)+' – '+de(meta.through)+'   ·   '+title,45,87,720);
    c.drawImage(canvas,30,98,W,H);
    const gradient=c.createLinearGradient(64,0,736,0);
    scale.colors.forEach((v,i)=>gradient.addColorStop(i/(scale.colors.length-1),v));
    c.fillStyle=gradient;c.fillRect(64,1048,672,18);
    c.fillStyle=ink;c.font='bold 17px Arial';c.textAlign='center';
    scale.labels.forEach((text,i)=>c.fillText(text,64+168*i,1091));
    c.textAlign='left';c.font='15px Arial';c.fillStyle='#445668';
    c.fillText('DWD DUETT · 1 km · '+meta.substitutes.length+(meta.substitutes.length===1?' Stunde':' Stunden')+' mit 2-km-Ersatz · ohne Prognose',45,1128,710);
    const note=mode==='hours'?'Grenzen: deutschlandGeoJSON':'DWD-Stationsraster als Referenz'+(meta.fractions[ref]<1?' · Teilmonat über den deutschen Tagesverlauf angenähert':'');
    c.fillText(note,45,1153,710);
    if(!window.DashboardImageSource)c.fillText('marcelherber.github.io/climate-dashboard/',45,1176);
    const filename='DUETT_'+meta.through+'_'+mode+(mode==='hours'?'':'_'+ref)+'.png';
    out.toBlob(blob=>{
      if(!blob){$('Status').textContent='PNG-Export fehlgeschlagen.';return;}
      const a=document.createElement('a');
      a.href=URL.createObjectURL(blob);a.download=filename;a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),60000);
    },'image/png');
  };
})();
