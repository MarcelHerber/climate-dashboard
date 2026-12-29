const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium}=require('playwright');
const data=require('../data.json');
const markup=fs.readFileSync('index.html','utf8');

test('real archive renders, selection, comparative detail and narrow viewport',async()=>{
  const fragment=markup.match(/<!-- ================= GEBIETSMITTEL ARCHIV START ================= -->([\s\S]*?)<!-- ================= GEBIETSMITTEL ARCHIV END ================= -->/);
  assert.ok(fragment,'Archive tab is present');
  const executablePath=process.env.CHROMIUM_PATH||(fs.existsSync('/usr/bin/chromium')?'/usr/bin/chromium':undefined);
  const browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox']});
  try{
    const page=await browser.newPage({viewport:{width:1280,height:900},acceptDownloads:true});
    await page.setContent(`<html><body>${fragment[1].replace('class="tab-content"','class="tab-content active"')}</body></html>`);
    await page.addStyleTag({path:'gebietsmittel_archiv.css'});
    await page.addScriptTag({path:'gebietsmittel_archiv.js'});
    await page.evaluate(rows=>window.ensureGebietsmittelArchiveLoaded(rows),data);
    await page.selectOption('#gaYear','2025');
    assert.equal(await page.locator('#gaMonths .ga-period').count(),12);
    assert.equal(await page.locator('#gaSeasons .ga-period').count(),5);
    await page.locator('#gaMonths [data-period="06"]').click();
    assert.match(await page.locator('#gaDetailHeading').innerText(),/Juni 2025/);
    assert.match(await page.locator('#gaDetail').innerText(),/\+2,0 K/);
    assert.match(await page.locator('#gaDetail').innerText(),/78 %/);
    assert.match(await page.locator('#gaDetail').innerText(),/126 %/);
    await page.selectOption('#gaCompareYear','1881');
    assert.equal(await page.locator('#gaDetail .ga-detail-card').nth(2).locator('button').isDisabled(),true);
    await page.selectOption('#gaCompareYear','2024');
    assert.equal(await page.locator('#gaDetail .ga-detail-card').nth(2).locator('button').isDisabled(),false);
    await page.evaluate(()=>{
      const fields={monthlyAreaSelect:['Deutschland'],paramSelect:['temp','sun'],monthSelect:['01','06'],monthlyReferenceSelect:['1961-1990','1991-2020'],regionalMapYearSelect:['2024','2025'],regionalMapYearBSelect:['2024','2025'],regionalMapModeSelect:['anomaly','percent']};
      for(const [id,values] of Object.entries(fields)){const s=document.createElement('select');s.id=id;for(const v of values)s.add(new Option(v,v));document.body.append(s);}
      window.savedArchiveBridge={};window.persistDashboardState=(id,v)=>window.savedArchiveBridge[id]=String(v);
      window.monthlyObservedSelectionTouched=false;window.switchTab=()=>{};window.populateRegionalMapYears=()=>{};window.updateRegionalMap=()=>{};
    });
    await page.locator('#gaDetail .ga-detail-card').nth(2).locator('button').click();
    assert.deepEqual(await page.evaluate(()=>window.savedArchiveBridge),{monthlyAreaSelect:'Deutschland',paramSelect:'sun',monthSelect:'06',monthlyReferenceSelect:'1991-2020',regionalMapYearSelect:'2025',regionalMapYearBSelect:'2024',regionalMapModeSelect:'percent'});
    assert.equal(await page.evaluate(()=>window.monthlyObservedSelectionTouched),true);
    await page.selectOption('#gaParameter','sun');
    assert.equal(await page.locator('#gaTableBody tr').count(),new Set(data.map(r=>r.date.slice(0,4))).size);
    assert.match(await page.locator('#gaTableCaption').innerText(),/Sonnenschein/);
    await page.selectOption('#gaReference','1961');
    assert.match(await page.locator('#gaYearHeading').innerText(),/1961–1990/);
    await page.selectOption('#gaArea','Saarland');
    assert.match(await page.locator('#gaYearHeading').innerText(),/Saarland/);
    const download=page.waitForEvent('download');await page.click('#gaCsv');
    assert.match((await download).suggestedFilename(),/Saarland.*sun\.csv$/);
    await page.setViewportSize({width:390,height:844});
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
    assert.equal(overflow,false,'Only the historical table may scroll horizontally');
  }finally{await browser.close();}
});

test('annual card and table use the same provisional months and keep confirmed years authoritative',async()=>{
  const fragment=markup.match(/<!-- ================= GEBIETSMITTEL ARCHIV START ================= -->([\s\S]*?)<!-- ================= GEBIETSMITTEL ARCHIV END ================= -->/);
  const overview=fs.readFileSync('js/uebersicht.js','utf8');
  const executablePath=process.env.CHROMIUM_PATH||(fs.existsSync('/usr/bin/chromium')?'/usr/bin/chromium':undefined);
  const browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox']});
  try{
    const page=await browser.newPage({viewport:{width:390,height:844}});
    await page.setContent(fragment[1].replace('class="tab-content"','class="tab-content active"'));
    await page.addStyleTag({path:'gebietsmittel_archiv.css'});
    await page.addScriptTag({content:overview.slice(overview.indexOf('function seasonForMonth('),overview.indexOf('function liveSeasonValue('))});
    await page.addScriptTag({path:'gebietsmittel_archiv.js'});
    await page.evaluate(()=>{
      window.liveCalendarMonth=()=>'2024-12';
      window.liveMonthlyLabel=r=>r.source;
      window.liveMonthlyValue=(a,m,p)=>m==='2024-12'?{
        value:{temp:10,rain:13,sun:10}[p],through:'2024-12-27',source:'DWD',
        mode:window.partial?'observed':'forecast',complete:!window.partial
      }:null;
      const rows=[];
      for(let y=1991;y<=2024;y++)for(let m=1;m<=12;m++){
        const row={area:'Deutschland',date:y+'-'+String(m).padStart(2,'0'),temp:10,rain:1,sun:10};
        if(y===2024&&m===2)row.temp=30;
        if(y===2024&&m===12){row.temp=row.rain=null;window.december=row;}
        if(y===2024&&m===6)window.june=row;
        rows.push(row);
      }
      window.ensureGebietsmittelArchiveLoaded(rows);
    });
    const year=page.locator('#gaSeasons [data-period="year"]');
    const values=()=>year.locator('.ga-band b').allTextContents();
    const cell=page.locator('#gaTableBody tr').filter({hasText:'2024'}).locator('td:last-child button');
    // 29 warm February days out of 366, 11 mm + 13 mm, already confirmed sunshine.
    assert.deepEqual(await values(),['+1,6 K*','200 %*','100 %']);
    assert.equal(await cell.innerText(),'+1,6 K*');
    assert.equal(await year.locator('.ga-missing').count(),0);
    await year.click();
    assert.match(await page.locator('#gaDetail').innerText(),/Messwerte bis 27.12. · GEFS-Mittel bis 31.12./);
    assert.equal(await page.locator('#gaDetail button:disabled').count(),2);
    await page.selectOption('#gaParameter','rain');
    assert.equal(await cell.innerText(),'200 %*');
    await page.evaluate(()=>{window.partial=true;window.june.temp=null;window.refreshGebietsmittelArchive();});
    assert.deepEqual(await values(),['–','24,0 mm*','100 %']);
    assert.equal(await cell.innerText(),'24,0 mm*');
    assert.match(await page.locator('#gaDetail').innerText(),/Teiljahr/);
    await page.evaluate(()=>{window.december.rain=1;window.refreshGebietsmittelArchive();});
    assert.equal(await cell.innerText(),'100 %');
    await page.selectOption('#gaYear','2025');
    assert.deepEqual(await values(),['–','–','–']);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  }finally{await browser.close();}
});
