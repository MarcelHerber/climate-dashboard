const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {gzipSync,inflateSync}=require('node:zlib');
const {chromium}=require('playwright');

function fixture(){
  const n=740*940;
  const meta=Buffer.from(JSON.stringify({
    version:1,width:740,height:940,through:'2026-12-28',periods:['1991-2020','1961-1990'],
    places:[['Potsdam','03987','Brandenburg',553,322]],borders:[],substitutes:['202601060950'],
    fractions:{'1991-2020':.87,'1961-1990':.86},
    coords:Array.from({length:48},()=>Array.from({length:38},()=>[13,52]))
  }));
  const header=Buffer.alloc(4);
  header.writeUInt32LE(meta.length);
  const fields=[20000,16000,2500].map(v=>Buffer.from(new Uint16Array(n).fill(v).buffer));
  [18000,18009,18010,18999,19000,19999,20000,21000,22000,23000,23999,24000,25024]
    .forEach((v,i)=>fields[0].writeUInt16LE(v,(80*740+100+i)*2));
  fields[0].writeUInt16LE(18750,(322*740+553)*2);
  fields[2].writeUInt16LE(12500,(322*740+553)*2);
  return gzipSync(Buffer.concat([header,meta,...fields]));
}

test('DUETT tab, references, station lookup, mobile clicks, PNG and vector PDF exports',async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
  try{
    const page=await browser.newPage({viewport:{width:390,height:900}});
    const errors=[];
    page.on('pageerror',e=>errors.push(String(e)));
    const html=fs.readFileSync('index.html','utf8');
    assert.match(html,/switchTab\('duett'\)/);
    assert.match(fs.readFileSync('mobile_navigation.js','utf8'),/\["duett","DUETT-Sonnenkarte"\]/);
    await page.setContent(html.split('<!-- DUETT Sonnenstunden -->')[1].split('<!-- Ende DUETT Sonnenstunden -->')[0]);
    await page.addStyleTag({content:'*{box-sizing:border-box}'});
    await page.addStyleTag({path:'duett.css'});
    await page.route('**/duett-data/**',route=>route.fulfill({
      headers:{'Access-Control-Allow-Origin':'*'},
      body:route.request().url().includes('index.json')?'{"2026":"2026-12-28"}':fixture()
    }));
    await page.addScriptTag({path:'vendor/jspdf/4.2.1/dist/jspdf.umd.min.js'});
    await page.addScriptTag({path:'js/duett.js'});
    await page.evaluate(()=>window.ensureDuettMap());
    assert.match(await page.innerText('#duStatus'),/28.12.2026 · 1 Ersatzstunde /);
    const bands=page.locator('#duLegend .du-bands span');
    assert.deepEqual(await bands.allTextContents(),
      ['bis 1800','1801–1899','1900–1999','2000–2099','2100–2199','2200–2299','2300–2399','2400+']);
    const colors=await page.locator('#duCanvas').evaluate(c=>Array.from({length:13},(_,i)=>
      Array.from(c.getContext('2d').getImageData(200+2*i,160,1,1).data.slice(0,3))));
    const palette=await bands.evaluateAll(nodes=>nodes.map(el=>
      getComputedStyle(el,'::before').backgroundColor.match(/[0-9]+/g).map(Number)));
    assert.equal(new Set(palette.map(String)).size,8);
    assert.deepEqual(colors,[0,0,1,1,2,2,3,4,5,6,6,7,7].map(i=>palette[i]));
    for(const width of [320,390,768,1280,390]){
      await page.setViewportSize({width,height:900});
      assert.ok(await bands.evaluateAll(nodes=>nodes.every(el=>el.scrollWidth<=el.clientWidth+1)));
    }
    await page.selectOption('#duMode','percent');
    await page.fill('#duSearch','03987');
    await page.press('#duSearch','Enter');
    assert.match(await page.innerText('#duStats'),/Potsdam[\s\S]+1.875,0 h[\s\S]+117,2 %/);
    await page.selectOption('#duRef','1961-1990');
    assert.match(await page.innerText('#duStats'),/150,0 %/);
    assert.deepEqual(await page.locator('#duLegend .du-ticks span').allTextContents(),['≤ 0','50','100','500','≥ 900']);
    await page.selectOption('#duMode','delta');
    assert.match(await page.innerText('#duStats'),/\+625,0 h/);
    await page.locator('#duCanvas').click({position:{x:120,y:200}});
    assert.match(await page.innerText('#duStats'),/52,000° N/);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    const [download]=await Promise.all([page.waitForEvent('download'),page.click('#duSave')]);
    assert.equal(download.suggestedFilename(),'DUETT_2026-12-28_delta_1961-1990.png');
    assert.equal(fs.readFileSync(await download.path()).readUInt32BE(16),1600);
    for(const showCities of [true,false]){
      await page.locator('#duCities').setChecked(showCities);
      const [file]=await Promise.all([page.waitForEvent('download',{timeout:10000}),page.click('#duPdf')]);
      assert.equal(file.suggestedFilename(),'DUETT_2026-12-28_delta_1961-1990.pdf');
      const doc=fs.readFileSync(await file.path()).toString('latin1');
      assert.ok(doc.startsWith('%PDF-'));
      assert.doesNotMatch(doc,/\/Subtype\s*\/Image/);
      const stream=doc.match(/stream\r?\n([\s\S]*?)\r?\nendstream/);
      const ops=inflateSync(Buffer.from(stream[1],'latin1')).toString('latin1');
      assert.match(ops,/553 322 2 2 re f/);
      assert.match(ops,/Abweichung in Stunden/);
      assert.equal(ops.includes('Berlin'),showCities);
      assert.match(ops,/marcelherber.github.io/);
    }
    const waitForDate=prefix=>page.waitForFunction(t=>document.querySelector('#duStatus').textContent.startsWith(t),prefix);
    await page.route('**/duett-data/2026-12.bin.gz*',route=>{
      const meta=Buffer.from(JSON.stringify({version:1,width:740,height:940,start:'2026-12-01',
        through:'2026-12-28',periods:['1991-2020','1961-1990'],substitutes:[],fractions:{'1991-2020':.9,'1961-1990':.9}}));
      const size=Buffer.alloc(4);size.writeUInt32LE(meta.length);
      const fields=[500,250,400].map(v=>Buffer.from(new Uint16Array(740*940).fill(v).buffer));
      return route.fulfill({headers:{'Access-Control-Allow-Origin':'*'},body:gzipSync(Buffer.concat([size,meta,...fields]))});
    });
    await page.route('**/duett-grids/days/**',route=>{
      const day=new URL(route.request().url()).pathname.split('/').pop().slice(0,10);
      const meta=Buffer.from(JSON.stringify({day,substitutes:[]}));
      const size=Buffer.alloc(4);size.writeUInt32LE(meta.length);
      const values=new Uint16Array(740*940).fill(day.endsWith('28')?1800:600);
      values[0]=65535;
      return route.fulfill({headers:{'Access-Control-Allow-Origin':'*'},body:gzipSync(Buffer.concat([size,meta,Buffer.from(values.buffer)]))});
    });
    await page.selectOption('#duPeriod','month');
    await waitForDate('01.12.2026 – 28.12.2026');
    assert.match(await page.innerText('#duStats'),/50,0 h/);
    await page.selectOption('#duPeriod','season');
    await page.waitForFunction(()=>document.querySelector('#duett h2').textContent.includes('Winter'));
    await page.selectOption('#duPeriod','day');
    await waitForDate('28.12.2026 ·');
    assert.equal(await page.isVisible('#duMode'),false);
    assert.match(await page.innerText('#duStats'),/3,0 h/);
    await page.click('#duPrev');
    await waitForDate('27.12.2026 ·');
    assert.match(await page.innerText('#duStats'),/1,0 h/);
    await page.selectOption('#duPeriod','custom');
    await page.fill('#duFrom','2026-12-27');
    await waitForDate('27.12.2026 – 28.12.2026');
    assert.match(await page.innerText('#duStats'),/4,0 h/);
    const [film]=await Promise.all([page.waitForEvent('download'),page.click('#duGif')]);
    assert.equal(fs.readFileSync(await film.path()).subarray(0,6).toString(),'GIF89a');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
});
