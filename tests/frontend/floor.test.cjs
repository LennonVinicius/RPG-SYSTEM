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

test('approved floor image shares map coordinates and rotation',()=>{
 const s={kind:'map',map_view:{floor_art:'a'.repeat(32),areas:[{id:'a',name:'Praça',x:125,y:225}],edges:[],markers:[{name:'MARKER',area:'a'}]}};
 const svg=floor.svgMarkup(s,{rotation:90,labels:false},false,'blob:local-map');
 assert.ok(svg.includes('href="blob:local-map"'));assert.ok(svg.includes('width="800" height="450"'));
 assert.ok(svg.includes('translate(450 0) rotate(90)'));assert.ok(!svg.includes('MARKER'));assert.ok(!svg.includes('Praça'));
 assert.ok(!floor.svgMarkup(s,{},true,'blob:local-map').includes('blob:local-map'));
 assert.ok(!floor.svgMarkup(s,{},false,'https://external.example/map.png').includes('<image'));
 assert.ok(!floor.svgMarkup({...s,map_view:{...s.map_view,floor_art:null}},{},false,'blob:local-map').includes('<image'));
});

test('opt-in seat HUD uses explicit seat coordinates and escapes inventory names',()=>{const s={kind:'map',map_view:{areas:[],edges:[],markers:[]},party_view:[{seat:2,name:'Herói <x>',hp:4,max_hp:5,hero_points:3,coins:12,conditions:['Preso'],inventory:[{name:'Mapa <x>',quantity:1}]}]};const svg=floor.svgMarkup(s,{});assert.ok(svg.includes('rotate(180 100 37)'));assert.ok(svg.includes('12 moedas'));assert.ok(svg.includes('Mapa &lt;x&gt;'));assert.ok(!floor.svgMarkup(s,{},true).includes('Herói'));assert.ok(!floor.svgMarkup({...s,kind:'blank'},{}).includes('Herói'));});

test('trade highlight belongs to its seat and retains map',()=>{const s={kind:'map',map_view:{areas:[{id:'a',name:'Praça',x:400,y:225}],edges:[],markers:[]},party_view:[{seat:0,name:'Herói',hp:5,max_hp:5,hero_points:5,coins:7,conditions:[],inventory:[{name:'Mapa',quantity:1}],trade:{direction:'buy',item:'Mapa <x>',quantity:1,balance_before:10,coins:7}}]};const svg=floor.svgMarkup(s,{});assert.ok(svg.includes('Praça'));assert.ok(svg.includes('Compra: 1× Mapa &lt;x&gt;'));assert.ok(svg.includes('10 → 7 moedas'));assert.ok(svg.includes('#7df0a3'));assert.ok(!floor.svgMarkup(s,{},true).includes('Compra:'));});

test('seat portraits accept only local blob images',()=>{const s={kind:'map',map_view:{areas:[],edges:[]},party_view:[{seat:0,name:'Herói',hp:5,max_hp:5,hero_points:3,portrait_url:'blob:hero'}]};assert.ok(floor.svgMarkup(s,{}).includes('href="blob:hero"'));s.party_view[0].portrait_url='https://external.example/secret';assert.ok(!floor.svgMarkup(s,{}).includes('external.example'));});
