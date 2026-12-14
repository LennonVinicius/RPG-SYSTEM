"use strict";
(() => {
 const el=id=>document.getElementById(id), base='/api/v1/director';
 let session=null,state=null,busy=false;
 try{session=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 function status(s){el('status').textContent=s;}
 function controls(){for(const x of document.querySelectorAll('button,select,input'))x.disabled=busy||!session;el('move').disabled=busy||!session||!state||!el('actor').value||!el('confirmed').checked;el('publish').disabled=busy||!session||!state?.revision;}
 async function api(path,method='GET',body){const r=await fetch(base+path,{method,headers:{Authorization:'Bearer '+session.master_token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error('HTTP '+r.status);return r.json();}
 function options(id,rows){const s=el(id);s.replaceChildren();for(const r of rows){const o=document.createElement('option');o.value=r.id;o.textContent=r.name;s.append(o);}}
 const path=()=>'/worlds/'+el('world').value+'/map';
 async function load(){state=null;el('areas').replaceChildren();el('visible').replaceChildren();el('confirmed').checked=false;if(!el('world').value)return;state=await api(path());options('actor',state.actors);options('area',Object.entries(state.areas).map(([id,name])=>({id,name})));for(const [id,name] of Object.entries(state.areas)){const section=document.createElement('section');section.className='card';const title=document.createElement('h3');title.textContent=name;section.append(title);for(const a of state.actors.filter(a=>state.positions[a.id]===id)){const p=document.createElement('p');p.textContent=a.name;section.append(p);}el('areas').append(section);}for(const a of state.actors.filter(a=>state.positions[a.id])){const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.value=a.id;label.append(input,document.createTextNode(a.name));el('visible').append(label);}}
 async function act(fn){if(busy||!session)return;busy=true;controls();try{await fn();}catch(e){status('Operação não confirmada: '+e.message+'. Recarregue o mapa antes de tentar novamente.');}finally{busy=false;controls();}}
 el('world').onchange=()=>act(load);el('confirmed').onchange=controls;for(const id of ['actor','area','op'])el(id).onchange=()=>{el('confirmed').checked=false;controls();};
 el('move').onclick=()=>act(async()=>{await api(path()+'/position','PUT',{revision:state.revision,actor_id:el('actor').value,area:el('area').value,operation:el('op').value,confirmed:true});await load();status('Posição registrada. Selecione novamente os personagens públicos.');});
 el('publish').onclick=()=>act(async()=>{await api(path()+'/publish','POST',{revision:state.revision,target:el('target').value,visible:[...el('visible').querySelectorAll('input:checked')].map(x=>x.value),confirmed:true});status('Mapa publicado. Alterações posteriores exigem nova publicação.');});
 if(session)act(async()=>{options('world',await api('/worlds'));await load();});else{status('Crie uma sessão em /master.');controls();}
})();
