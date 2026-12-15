const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
test('projector reuses same image for HP, trade and map revision updates; drops image on hide',async()=>{
 const draws=[],fetches=[],revoked=[],timers=[],events={};let next;
 const id='a'.repeat(32),snapshot={kind:'map',map_view:{floor_art:id}};
 const app={};const floor={isFloor:()=>true,draw:(s,u)=>draws.push({s,u}),blank:()=>draws.push({blank:true})};
 const window={BeboxFloor:{mount:()=>floor},addEventListener:(n,f)=>events[n]=f};
 const ctx={window,document:{hidden:false,addEventListener:(n,f)=>events[n]=f,getElementById:()=>null},
 location:{pathname:'/display/projector',hash:''},sessionStorage:{getItem:()=> 'x'.repeat(43)},AbortSignal,
 fetch:async url=>{fetches.push(url);return {ok:true,json:async()=>next,blob:async()=>({})}},URL:{createObjectURL:()=> 'blob:map',revokeObjectURL:u=>revoked.push(u)},
 setTimeout:(f,ms)=>{timers.push({f,ms});return timers.length},clearTimeout:()=>{}};
 vm.runInNewContext(fs.readFileSync(path.resolve(__dirname,'../../frontend/demo/live.js'),'utf8'),ctx);
 next={revision:1,snapshot,party_view:[{hp:5}]};window.startLive({app});
 await new Promise(setImmediate);
 assert.equal(fetches.filter(x=>x.includes('/art/')).length,1);assert.equal(draws.at(-1).u,'blob:map');
 next={revision:1,snapshot,party_view:[{hp:4}]};await timers.at(-1).f();
 assert.equal(fetches.filter(x=>x.includes('/art/')).length,1);assert.equal(draws.at(-1).s.party_view[0].hp,4);
 next={revision:2,snapshot,party_view:[{hp:4}]};await timers.at(-1).f();
 assert.equal(fetches.filter(x=>x.includes('/art/')).length,1);
 ctx.document.hidden=true;next={revision:3,snapshot:{kind:'blank'}};await timers.at(-1).f();
 assert.deepEqual(revoked,['blob:map']);assert.equal(draws.at(-1).s.kind,'blank');assert.equal(timers.at(-1).ms,5000);
 events.pagehide();
});
