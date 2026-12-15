const test=require('node:test');
const assert=require('node:assert/strict');
const floor=require('../../frontend/demo/floor.js');
test('floor by default; normalized safe rotation and margin',()=>{
 assert.deepEqual(floor.normalize({mode:'x',rotation:45,margin:99,labels:'yes'}),{mode:'floor',rotation:0,margin:3,labels:true});
 const g=floor.geometry({rotation:90,margin:0});assert.equal(g.w,450);assert.equal(g.h,800);assert.equal(g.transform,'translate(450 0) rotate(90)');
 assert.equal(floor.geometry({rotation:0,margin:0}).viewBox,'0 0 800 450');
});
test('floor excludes narrative, character markers and non-map scenes',()=>{
 const s={kind:'map',line:'SECRET_LINE',map_view:{areas:[{id:'a',name:'Praça <x>',x:125,y:225}],edges:[],markers:[{name:'SECRET_MARKER',area:'a'}]}};
 const svg=floor.svgMarkup(s,{labels:true});assert.ok(svg.includes('Praça &lt;x&gt;'));assert.ok(!svg.includes('SECRET_LINE'));assert.ok(!svg.includes('SECRET_MARKER'));
 assert.ok(!floor.svgMarkup(s,{labels:false}).includes('Praça'));assert.ok(!floor.svgMarkup({...s,kind:'dialogue'},{}).includes('Praça'));
 assert.ok(!floor.svgMarkup(null,{}).includes('<rect'));assert.ok(!floor.svgMarkup({kind:'map'},{}).includes('<rect'));
});
test('only revealed connections; calibration is synthetic',()=>{
 const s={kind:'map',map_view:{areas:[{id:'a',name:'A',x:125,y:225}],edges:[['a','hidden']],markers:[]}};
 assert.ok(!floor.svgMarkup(s,{}).includes('<line'));assert.ok(floor.svgMarkup(s,{},true).includes('200 unidades'));
 assert.ok(!floor.svgMarkup(s,{},true).includes('hidden'));
});
