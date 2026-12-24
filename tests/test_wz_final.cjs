'use strict';
// node tests/test_wz_final.cjs
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const read=name=>fs.readFileSync(path.join(__dirname,'..',name),'utf8');
const source=read('wz_tippspiel.html').split('<script>')[1].split('</script>')[0];
const code=source.slice(0,source.indexOf('function renderTable()'));
const {score,resultFor,tableModel,buildHistory,buildStatistics}=new Function(code+'\nreturn {score,resultFor,tableModel,buildHistory,buildStatistics}')();
const {events}=JSON.parse(read('wz_tipps_2026.json'));
const end=events.findIndex(e=>e.id==='2026-12-24');
assert.equal(end,25);
const finale=events[end],previous=events.slice(0,end);
const base=new Map(previous.at(-1).published.map(r=>[r.name.toLowerCase(),r.points]));
const name='Marcel Herber';
const person=r=>r.rows.find(x=>x.name===name);
assert.equal(base.get(name.toLowerCase()),4385);
assert.equal(finale.rows.filter(r=>r.name!=='Isobarenlotse'&&r.tips[0]!=null).length,70);
assert.equal(finale.rows.filter(r=>r.name!=='Isobarenlotse'&&r.tips[2]!=null).length,68);
// Test the provisional state even after the official result replaces it.
const day={...finale,published:null,columns:finale.columns.map((c,i)=>({...c,observation:[34,114,11.2,null][i],status:i===0?'offiziell':'offen'}))};
const run=(obs,e=day)=>score(e,obs,base);
const open=run([34,114,11.2,null]);
const current=person(open);
assert.deepEqual([current.daily,current.bonus,current.gain,current.total,current.rank],[180,null,null,4565,6]);
assert.equal(open.rows.filter(r=>!r.comparison&&r.dailyRank===1)[0].daily,199);
const pair=[34,114,12.6,10.4],perfect=run(pair),p=person(perfect);
assert.deepEqual([p.daily,p.minimum,p.bonus,p.gain,p.total,p.rank],[180,91,200,109,4674,3]);
assert.equal(person(run([34,114,35,-8])).gain,0);
assert.equal(person(run([34,null,12.6,10.4])).gain,null);
assert.equal(person(run([34,114.48,12.6,10.4])).daily,180);
assert.equal(person(run([34,114.5,12.6,10.4])).daily,179);
const badDay=person(run([0,200,12.6,10.4]));
assert.deepEqual([badDay.daily,badDay.minimum,badDay.gain,badDay.total],[9,9,191,4585]);
for(const r of perfect.rows.filter(row=>!row.comparison)){
 const before=base.get(r.name.toLowerCase());
 assert.equal(r.total,before+(r.daily||0)+(r.gain||0));
 assert.ok(r.daily<=200&&r.bonus<=200);
 if(r.tips[2]==null)assert.equal(r.gain,null);
 if(r.tips[0]==null)assert.equal(r.total,before);
}
const all=[...previous,day],local={[day.id]:{0:1,2:12.6,3:10.4}};
const result=resultFor(all,day.id,local);
assert.equal(person(result).total,4674);
const history=buildHistory(all,local);
const stats=buildStatistics(all,local,history);
assert.equal(stats.days.at(-1).maximum,200);
assert.equal(stats.days.at(-1).count,71); // 70 regular and one comparison
assert.equal(stats.days.at(-1).best,199);
assert.equal(history.players.find(x=>x.name===name).history.at(-1).total,4674);
for(const detail of [false,true]){
 const table=tableModel(day,result.rows,detail);
 assert.equal(table.rows.length,day.rows.length);
 assert.ok(table.rows.every(r=>r.cells.length===table.headers.length));
 const own=person(table);
 assert.equal(own.hits.length,detail?6:2);
 assert.equal(own.cells[table.totalIndex],'4.674');
}
const official={...day,published:[{name,points:4600,rank:1}]};
assert.equal(person(run(pair,official)).total,4600);
console.log('WZ final scoring, partial data, history, bonus and exports OK');
