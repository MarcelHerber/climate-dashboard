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
      $('Status').textContent='01.01.'+year+' – '+de(meta.through)+' · '+fmt(meta.substitutes.length,0)+(meta.substitutes.length===1?' Ersatzstunde':' Ersatzstunden')+' aus DUETT 2 km · ohne Prognose';
      $('Quality').textContent='Für jede Zelle werden die 24 stündlichen DUETT-Werte je Tag aufsummiert. Bei Lücken im 1-km-Raster werden zeitgleiche 2-km-Daten verwendet. Fehlen danach noch Stunden, bleibt die Zelle ohne Jahressumme.'+
        (Object.values(meta.fractions).some(f=>f<1)?' Für den laufenden Monat ist der Anteil am Monatsmittel näherungsweise aus dem deutschlandweiten Tagesverlauf der jeweiligen Klimaperiode berechnet.':'');
      $('Layout').hidden=false;
      paint();loaded=Date.now();
    }finally{if(id===request)$('Save').disabled=pdfButton.disabled=false;}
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

  function palette(colors,bands=false){
    const rgb=colors.map(c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)));
    if(bands)return rgb;
    return Array.from({length:257},(_,i)=>{
      const x=i/256*(rgb.length-1),k=Math.min(rgb.length-2,Math.floor(x));
      return rgb[k].map((v,j)=>Math.round(v+(rgb[k+1][j]-v)*(x-k)));
    });
  }
  function domain(values){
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
      else if(scale.bands)classes[i]=hourClass(v);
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
    const date='01.01.'+meta.through.slice(0,4)+' – '+de(meta.through);
    const heading=mode==='hours'?'Sonnenstunden':mode==='delta'?'Abweichung in Stunden':'Anteil am Klimamittel';
    const comparison=mode==='hours'?'Summe seit Jahresbeginn':'Referenzperiode '+ref.replace('-','–');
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
      const filename='DUETT_'+meta.through+'_'+mode+(mode==='hours'?'':'_'+ref)+'.pdf';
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
    c.font='20px Arial';c.fillText('01.01.'+meta.through.slice(0,4)+' – '+de(meta.through)+'   ·   '+title,45,87,720);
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
    const filename='DUETT_'+meta.through+'_'+mode+(mode==='hours'?'':'_'+ref)+'.png';
    out.toBlob(blob=>{
      if(!blob){$('Status').textContent='PNG-Export fehlgeschlagen.';return;}
      const a=document.createElement('a');
      a.href=URL.createObjectURL(blob);a.download=filename;a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),60000);
    },'image/png');
  };
})();
