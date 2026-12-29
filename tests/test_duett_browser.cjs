const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {gzipSync}=require('node:zlib');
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
  fields[0].writeUInt16LE(18750,(322*740+553)*2);
  fields[2].writeUInt16LE(12500,(322*740+553)*2);
  return gzipSync(Buffer.concat([header,meta,...fields]));
}

test('DUETT tab, references, station lookup, mobile clicks and PNG export',async()=>{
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
    await page.addScriptTag({path:'js/duett.js'});
    await page.evaluate(()=>window.ensureDuettMap());
    assert.match(await page.innerText('#duStatus'),/28.12.2026 · 1 Ersatzstunde /);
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
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
});
