"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';
 let session=null, scenes=[], bound=null, token=null, busy=false, pending=null;
 try{session=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));pending=JSON.parse(sessionStorage.getItem('bebox-dialogue-pending'));}catch{}
 const status=s=>el('status').textContent=s;
 const path=()=>'/worlds/'+el('world').value+'/actors/'+el('npc').value;
 function controls(){for(const x of document.querySelectorAll('button,select,input,textarea'))x.disabled=busy||!session||!!pending;el('retry').disabled=busy||!session||!pending;el('bind').disabled=busy||!session||!!pending||!!bound||!el('npc').value||!el('template').value;el('context').disabled=busy||!session||!!pending||!bound||!el('speaker').value||!el('player').value.trim();el('generate').disabled=el('context').disabled||!el('model').value;el('save').disabled=busy||!session||!!pending||!token||!el('confirmed').checked||!el('line').value.trim();}
 async function api(p,method='GET',body,timeout=10000){const r=await fetch(base+p,{method,headers:{Authorization:'Bearer '+session.master_token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(timeout)});if(!r.ok){const e=Error('HTTP '+r.status);e.status=r.status;throw e;}return r.json();}
 function options(id,rows){const select=el(id);select.replaceChildren();for(const r of rows){const o=document.createElement('option');o.value=r.id;o.textContent=r.name;select.append(o);}}
 function invalidate(){token=null;el('confirmed').checked=false;el('preview').value='';el('line').value='';controls();}
 async function act(fn){if(busy||!session)return;busy=true;controls();try{await fn();}catch(e){status('Operação não confirmada: '+e.message+'. Revise ou tente novamente.');}finally{busy=false;controls();}}
 async function loadBinding(){bound=null;invalidate();if(!el('npc').value)return;const v=await api(path()+'/binding');bound=v.template_id;el('binding').textContent=bound?'Perfil vinculado.':'Escolha e vincule um perfil.';if(bound)el('template').value=bound;}
 async function loadWorld(){bound=null;invalidate();if(!el('world').value)return;const w=await api('/worlds/'+el('world').value);options('npc',w.actors.filter(a=>a.kind==='npc'));options('speaker',w.actors.filter(a=>a.kind==='pc'));await loadBinding();}
 async function detect(){const d=await api('/laboratory/models');options('model',d.installed.map(m=>({id:m,name:m})));}
 const input=()=>({speaker_id:el('speaker').value,player_line:el('player').value});
 el('world').onchange=()=>act(loadWorld);el('npc').onchange=()=>act(loadBinding);el('speaker').onchange=invalidate;el('player').oninput=invalidate;el('line').oninput=()=>{el('confirmed').checked=false;controls();};el('confirmed').onchange=controls;el('target').onchange=()=>{el('confirmed').checked=false;controls();};el('scene').onchange=el('target').onchange;
 el('bind').onclick=()=>act(async()=>{await api(path()+'/binding','PUT',{template_id:el('template').value});await loadBinding();status('Perfil vinculado.');});
 el('detect').onclick=()=>act(detect);el('model').onchange=controls;
 el('context').onclick=()=>act(async()=>{invalidate();const v=await api(path()+'/dialogue-context','POST',input());token=v.context_token;el('preview').value=JSON.stringify(JSON.parse(v.messages[1].content),null,2);status('Contexto preparado; escreva a resposta manualmente.');});
 el('generate').onclick=()=>act(async()=>{invalidate();status('Gerando rascunho local…');const v=await api(path()+'/dialogue-generate','POST',{...input(),model:el('model').value},110000);token=v.context_token;el('line').value=v.draft.fala;status('Rascunho recebido. Revise antes de registrar.');});
 function persist(p){pending=p;if(p)sessionStorage.setItem('bebox-dialogue-pending',JSON.stringify(p));else sessionStorage.removeItem('bebox-dialogue-pending');}
 async function submit(){try{const v=await api(pending.path,'POST',pending.body);persist(null);invalidate();status('Conversa registrada #'+v.sequence+(v.published?' e publicada.':'.'));}catch(e){if(e.status>=400&&e.status<500)persist(null);throw e;}}
 el('save').onclick=()=>act(async()=>{const body={...input(),request_id:crypto.randomUUID(),confirmed:true,context_token:token,line:el('line').value};if(el('target').value){const scene=scenes.find(s=>s.id===el('scene').value);if(!scene)throw Error('Selecione uma cena');Object.assign(body,{target:el('target').value,scene_id:scene.id,scene_revision:scene.revision});}persist({path:path()+'/dialogue',body});await submit();});el('retry').onclick=()=>act(submit);
 if(session)act(async()=>{const [worlds,templates,ss]=await Promise.all([api('/worlds'),api('/characters'),api('/scenes')]);scenes=ss;options('world',worlds);window.BeboxNavigation.selectWorld(el('world'),pending?.path?.split('/')[2]);options('template',templates);options('scene',scenes);await loadWorld();await detect();if(pending)status('Existe uma requisição pendente; reenvie sem duplicar.');});else{status('Crie uma sessão no painel do mestre.');controls();}
})();
