const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname,'../../frontend/demo');
const A='a'.repeat(32), B='b'.repeat(32), C='c'.repeat(32);
function env(search='',initial=null){
 const values=new Map();if(initial)values.set('bebox-selected-world-v1',initial);
 const context={window:{location:{search}},URLSearchParams,sessionStorage:{getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v)},document:{addEventListener(){}}};
 vm.runInNewContext(fs.readFileSync(path.join(root,'navigation.js'),'utf8'),context);
 return context.window.BeboxNavigation;
}
function select(){return {options:[{value:A},{value:B}],value:A};}
test('explicit world and pending world take precedence over stored selection',()=>{
 let s=select();assert.equal(env('?world='+B,A).selectWorld(s),B);
 s=select();assert.equal(env('?world='+B,B).selectWorld(s,A),A);
 s=select();assert.equal(env('',B).selectWorld(s),B);
});
test('missing or malformed explicit worlds do not select another world',()=>{
 let s=select();assert.equal(env('?world='+C,A).selectWorld(s),'');
 s=select();assert.equal(env('?world=invalid',A).selectWorld(s),'');
 s=select();assert.equal(env('?world='+A,A).selectWorld(s,C),'');
});
test('links preserve only valid world ids',()=>{
 const n=env();assert.equal(n.link('/studio',B),'/studio?world='+B);
 assert.equal(n.link('/studio','other?x=1'),'/studio');
});
test('all frontend scripts parse',()=>{
 for(const name of fs.readdirSync(root).filter(n=>n.endsWith('.js')))execFileSync(process.execPath,['--check',path.join(root,name)]);
});


test('guided admin encounter editor has required controls and compatible route IDs',()=>{
 const html=fs.readFileSync(path.join(root,'guided-admin.html'),'utf8'),js=fs.readFileSync(path.join(root,'guided.js'),'utf8');
 for(const id of ['encounter-enabled','encounter-chance','encounter-list','encounter-location','encounter-speaker','encounter-line','encounter-weight','encounter-phase','encounter-prerequisite','encounter-add','encounter-table']){assert.ok(html.includes('id="'+id+'"'),id);assert.ok(js.includes("el('"+id+"')")||js.includes("'"+id+"'"),id);}
 assert.ok(js.includes("crypto.randomUUID().replaceAll('-',''),origin_id"));
});


test('guided contact editor exposes private controls',()=>{
 const html=fs.readFileSync(path.join(root,'guided-admin.html'),'utf8'),js=fs.readFileSync(path.join(root,'guided.js'),'utf8');
 for(const id of ['contact-list','contact-npc','contact-location','contact-schedule','contact-add','contacts']){assert.ok(html.includes('id="'+id+'"'),id);assert.ok(js.includes("'"+id+"'"),id);}
});


test('guided interaction editor has required fields and explicit witness selection',()=>{
 const html=fs.readFileSync(path.join(root,'guided-admin.html'),'utf8'),js=fs.readFileSync(path.join(root,'guided.js'),'utf8');
 for(const id of ['interaction-list','interaction-actor','interaction-kind','interaction-other','interaction-item','interaction-label','interaction-quantity','interaction-price','interaction-price-row','interaction-total','interaction-witnesses','interaction-add','opportunities']){assert.ok(html.includes('id="'+id+'"'),id);assert.ok(js.includes("'"+id+"'"),id);}
});


test('guided combat editor keeps ability, physical dice and disclosure fields private',()=>{
 const html=fs.readFileSync(path.join(root,'guided-admin.html'),'utf8'),js=fs.readFileSync(path.join(root,'guided.js'),'utf8');
 for(const id of ['combat-enabled','combat-defeat','combat-npcs','healing-list','healing-actor','healing-ability','healing-amount','healing-target','healing-test','healing-dice','healing-pool','healing-difficulty','healing-threshold','healing-add','combat-access']){assert.ok(html.includes('id="'+id+'"'),id);assert.ok(js.includes("'"+id+"'"),id);}
});


test('contextual initiative editor has private gates and public line',()=>{
 const html=fs.readFileSync(path.join(root,'guided-admin.html'),'utf8'),js=fs.readFileSync(path.join(root,'guided.js'),'utf8');
 for(const id of ['rule-list','rule-contact','rule-line','rule-priority','rule-goal','rule-progress','rule-mood','rule-intensity','rule-subject','rule-trust','rule-need','rule-pressure','rule-add','initiative-rules']){assert.ok(html.includes('id="'+id+'"'),id);assert.ok(js.includes("'"+id+"'"),id);}
});
