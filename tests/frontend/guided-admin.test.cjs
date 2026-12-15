const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {randomUUID}=require('node:crypto');
const root=path.resolve(__dirname,'../../frontend/demo');
const W='a'.repeat(32), L='b'.repeat(32), D='c'.repeat(32);
class Element {
 constructor(tag='div'){this.tag=tag;this.children=[];this.value='';this.checked=false;this.disabled=false;this.hidden=false;this.textContent='';}
 append(...nodes){for(const n of nodes){this.children.push(n);if(this.tag==='select'&&this.children.length===1)this.value=n.value;}}
 replaceChildren(...nodes){this.children=[];if(this.tag==='select')this.value='';this.append(...nodes);}
 querySelectorAll(sel){const all=this.children.flatMap(n=>n instanceof Element?[n,...n.querySelectorAll('*')]:[]);return sel==='*'?all:all.filter(n=>n.tag==='input'&&(sel!=='input:checked'||n.checked));}
 querySelector(sel){return this.querySelectorAll(sel)[0]||null;}
}
async function fixture(){
 const html=fs.readFileSync(path.join(root,'guided-admin.html'),'utf8'),nodes=new Map(),calls=[];
 for(const m of html.matchAll(/<([a-z0-9]+)\b([^>]*\bid="([^"]+)"[^>]*)>/g)){const e=new Element(m[1]);e.value=m[2].match(/\bvalue="([^"]*)"/)?.[1]||'';nodes.set(m[3],e);}
 const el=id=>{assert.ok(nodes.has(id),'missing '+id);return nodes.get(id);};
 const actors=[{id:'hero',name:'Herói',kind:'pc'},{id:'merchant',name:'Mercador',kind:'npc'}];
 let fail=false;
 const cfg={actors:['hero'],context:'Praça',contacts:[],routes:[],opportunities:[],initiative_rules:[],encounter_table:null,combat_access:null};
 const fetch=async(url,opt)=>{calls.push({url,opt});const p=url.replace('/api/v1/director','');let data;
 if(p==='/worlds')data=[{id:W,name:'Mundo'}];
 else if(p==='/worlds/'+W){if(fail)throw Error('offline');data={actors,items:[{id:'map',name:'Mapa'},{id:'coin',name:'Moedas'}]};}
 else if(p==='/guided/'+W)data={configuration:cfg};
 else if(p.endsWith('/journey'))data={locations:[{id:L,name:'Praça'},{id:D,name:'Bosque'}]};
 else if(p.endsWith('/story-events'))data={events:[]};
 else if(p==='/art')data=[];
 else if(p.endsWith('/equipment'))data={abilities:[{id:'heal',actor_id:'hero',name:'Cura'}]};
 else if(p.endsWith('/goals'))data=[{id:'goal',title:'Biblioteca',completed:1,total:2}];
 else if(p==='/guided'&&opt.method==='PUT')data={};
 else throw Error('unexpected '+p);
 return {ok:true,json:async()=>data};};
 const doc={body:{dataset:{mode:'admin'}},getElementById:el,querySelectorAll:()=>[...nodes.values()].filter(e=>['input','select','button','textarea'].includes(e.tag)),createElement:t=>new Element(t),createTextNode:s=>s,addEventListener(){}};
 vm.runInNewContext(fs.readFileSync(path.join(root,'guided.js'),'utf8'),{document:doc,window:{BeboxNavigation:{selectWorld:s=>s.value=W}},sessionStorage:{getItem:()=>JSON.stringify({master_token:'test'})},fetch,AbortSignal,crypto:{randomUUID}});
 await new Promise(setImmediate);
 assert.equal(el('context').value,'Praça',el('status').textContent);
 return {el,calls,fail:()=>fail=true};
}
test('guided admin constructs and saves compatible combined configuration',async()=>{
 const {el,calls}=await fixture(),set=(id,v)=>el(id).value=v;
 set('contact-npc','merchant');set('contact-location',L);await el('contact-add').onclick();
 assert.equal(JSON.parse(el('contacts').value).length,1);
 await el('contact-add').onclick();assert.equal(JSON.parse(el('contacts').value).length,1);
 set('rule-contact','merchant:'+L);await el('rule-contact').onchange();set('rule-goal','goal');set('rule-progress','1');set('rule-line','Boa notícia');await el('rule-add').onclick();
 assert.equal(JSON.parse(el('initiative-rules').value)[0].goal_completed,1);
 set('route-origin',L);set('route-destination',D);set('route-label','Viajar');set('route-context','Bosque');set('route-minutes','15');await el('route-add').onclick();
 assert.match(JSON.parse(el('routes').value)[0].id,/^[a-f0-9]{32}$/);
 set('encounter-location',D);set('encounter-speaker','Narrador');set('encounter-line','Uma carta');set('encounter-weight','1');await el('encounter-add').onclick();
 el('encounter-enabled').checked=false;await el('encounter-enabled').onchange();assert.equal(JSON.parse(el('encounter-table').value).chance,0);
 assert.equal(JSON.parse(el('encounter-table').value).entries.length,1);
 set('interaction-actor','hero');set('interaction-other','merchant');set('interaction-item','map');set('interaction-kind','purchase');set('interaction-label','Comprar mapa');set('interaction-quantity','2');set('interaction-price','5');await el('interaction-add').onclick();
 assert.equal(JSON.parse(el('opportunities').value)[0].unit_price,5);
 el('combat-enabled').checked=true;await el('combat-enabled').onchange();set('healing-actor','hero');el('healing-actor').onchange();set('healing-ability','heal');set('healing-amount','2');set('healing-target','self');await el('healing-add').onclick();
 assert.equal(JSON.parse(el('combat-access').value).healing[0].ability_id,'heal');
 el('confirm').checked=true;await el('configure').onclick();const saved=calls.findLast(c=>c.opt.method==='PUT');assert.ok(saved,el('status').textContent);const body=JSON.parse(saved.opt.body);
 assert.equal(body.contacts.length,1);assert.equal(body.routes.length,1);assert.equal(body.initiative_rules.length,1);assert.equal(body.opportunities.length,1);assert.equal(body.combat_access.healing.length,1);assert.equal(body.encounter_table.chance,0);
});
test('failed world reload cannot save stale configuration',async()=>{
 const {el,calls,fail}=await fixture();fail();await el('world').onchange();el('confirm').checked=true;await el('configure').onclick();assert.equal(calls.some(c=>c.opt.method==='PUT'),false);assert.equal(el('configure').disabled,true);
});
