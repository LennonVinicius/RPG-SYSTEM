"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director',key='bebox-equipment-pending-v1';let auth=null,state=null,pending=null,busy=false;
 const names={weapon:'Arma',armor:'Armadura',accessory:'Acessório',focus:'Foco mágico',other:'Outro'};
 try{auth=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));pending=JSON.parse(sessionStorage.getItem(key));}catch{}
 const path=()=>'/worlds/'+el('world').value+'/equipment', status=s=>el('status').textContent=s, actor=()=>el('actor').value;
 function controls(){for(const x of document.querySelectorAll('button,select,input,textarea'))x.disabled=busy||!auth||!!pending;el('retry').disabled=busy||!auth||!pending;for(const id of ['create','equip','add'])el(id).disabled=busy||!auth||!!pending||!state||!actor();}
 async function api(path,method='GET',body){const r=await fetch(base+path,{method,headers:{Authorization:'Bearer '+auth.master_token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok){const e=Error('HTTP '+r.status);e.status=r.status;throw e;}return r.json();}
 function options(id,rows){const s=el(id);s.replaceChildren();for(const r of rows){const o=document.createElement('option');o.value=r.id;o.textContent=r.name;s.append(o);}}
 function line(id,s){const p=document.createElement('p');p.textContent=s;el(id).append(p);}
 function render(){for(const id of ['loadout','owned','abilities'])el(id).replaceChildren();options('item',[{id:'',name:'Desequipar'}]);if(!state)return;
  const own=state.items.filter(i=>state.inventory.some(r=>r.actor_id===actor()&&r.item_id===i.id&&r.quantity===1)), slots=state.loadout.filter(r=>r.actor_id===actor());
  options('item',[{id:'',name:'Desequipar'},...own.filter(i=>i.slot===el('slot').value)]);
  el('item').value=slots.find(r=>r.slot===el('slot').value)?.item_id||'';
  for(const s of slots)line('loadout',names[s.slot]+': '+(own.find(i=>i.id===s.item_id)?.name||'Indisponível'));
  for(const i of own)line('owned',i.name+' · '+names[i.slot]+' · '+i.properties+' · '+i.history);
  for(const a of state.abilities.filter(a=>a.actor_id===actor()))line('abilities',a.name+' · '+a.attribute+' · peso '+a.weight+' · '+a.effect+(a.cost?' · '+a.cost:'')+(a.reference?' · '+a.reference:''));
  controls();}
 async function load(){state=null;if(!el('world').value){render();return;}const old=actor();state=await api(path());options('actor',state.actors);if(state.actors.some(a=>a.id===old))el('actor').value=old;render();}
 async function act(fn){if(busy||!auth)return;busy=true;controls();try{await fn();}catch(e){status('Operação não confirmada: '+e.message);}finally{busy=false;controls();}}
 function remember(p){pending=p;if(p)sessionStorage.setItem(key,JSON.stringify(p));else sessionStorage.removeItem(key);}
 async function submit(){try{const p=pending,r=await api(p.path,'POST',p.body);remember(null);await load();status('Registrado #'+r.sequence+(r.replayed?' (já registrado)':''));}catch(e){if(e.status>=400&&e.status<500)remember(null);throw e;}}
 function send(endpoint,data){return act(async()=>{remember({world:el('world').value,path:path()+endpoint,body:{request_id:crypto.randomUUID(),confirmed:true,...data}});await submit();});}
 el('world').onchange=()=>act(load);el('actor').onchange=render;el('slot').onchange=render;
 el('create').onclick=()=>send('',{owner_id:actor(),name:el('name').value,slot:el('category').value,properties:el('properties').value,history:el('history').value});
 el('equip').onclick=()=>send('/slot',{actor_id:actor(),slot:el('slot').value,item_id:el('item').value||null});
 el('add').onclick=()=>send('/abilities',{actor_id:actor(),name:el('ability').value,attribute:el('attribute').value,weight:Number(el('weight').value),effect:el('effect').value,cost:el('cost').value,reference:el('reference').value});
 el('retry').onclick=()=>act(submit);
 if(auth)act(async()=>{options('world',await api('/worlds'));window.BeboxNavigation.selectWorld(el('world'),pending?.world);await load();if(pending)status('Reenvie a requisição pendente.');});else{status('Crie uma sessão em /master.');controls();}
})();
