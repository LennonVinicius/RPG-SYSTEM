"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/operator',key='bebox-table-outbox-v1';
 let token=null,state=null,busy=false,outbox=null;
 try{token=sessionStorage.getItem('bebox-operator-v1');const p=JSON.parse(sessionStorage.getItem(key));if(p?.credential===token)outbox=p;}catch{}
 const status=s=>el('status').textContent=s;
 async function api(path,method='GET',body){const r=await fetch(base+path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Object.assign(Error('HTTP '+r.status),{status:r.status});return r.json();}
 function add(parent,tag,text){const x=document.createElement(tag);x.textContent=text;parent.append(x);return x;}
 function controls(){const off=busy||!token;for(const x of document.querySelectorAll('button,textarea'))x.disabled=off;el('start').disabled=off||!state||!!state.session||state.pending||!!outbox;el('end').disabled=off||!state?.session||state.pending||!!outbox||!el('summary').value.trim();el('end-panel').hidden=!state?.session;el('retry').disabled=off||!outbox;for(const x of document.querySelectorAll('[data-present]'))x.disabled=off||!!state?.pending;for(const x of document.querySelectorAll('[data-reward]'))x.disabled=off||!!outbox||!!state?.pending||!!state?.combat_active;}
 function card(parent,item,kind){const div=document.createElement('article');div.className='card stack';parent.append(div);add(div,'h3',item.title);
  if(kind==='quest'){add(div,'p',item.description+' · '+({offered:'Oferecida',active:'Ativa',completed:'Concluída',failed:'Falhou',declined:'Recusada'}[item.status]||item.status));for(const o of item.objectives)add(div,'p',(o.done?'✓ ':'○ ')+o.text);}
  else for(const s of item.sections)add(div,'p',s);
  if(state.display_mode!=='printed_tablet'){const b=add(div,'button','Liberar para exibição');b.dataset.present='true';b.onclick=()=>act(async()=>{await api('/table/present','POST',{kind,item_id:item.id,revision:item.revision,request_id:crypto.randomUUID(),confirmed:true});await refresh();status('Material liberado; escolha a tela.');});}}
 function render(){el('clock').textContent=state?'Dia '+state.clock.day+' · '+String(state.clock.hour).padStart(2,'0')+':'+String(state.clock.minute_of_hour).padStart(2,'0'):'';
  el('session').textContent=state?.session?'Sessão '+state.session.number+' em andamento':'Nenhuma sessão em andamento';
  el('pending').textContent=state?.pending?'Há uma ação pendente. Retome em Jogar.':state?.combat_active?'Combate em andamento. Retome em Combate.':'';
  for(const id of ['party','quests','documents','recap','dispatch','rewards'])el(id).replaceChildren();
  el('party').className='hub-party';for(const a of state?.party||[]){const card=add(el('party'),'article','');card.className='hero-card';add(card,'h3',a.name);if(a.sheet){add(card,'p','Vida '+a.sheet.hp+'/'+a.sheet.max_hp);const bar=add(card,'progress','');bar.max=a.sheet.max_hp;bar.value=a.sheet.hp;bar.setAttribute('aria-label','Vida de '+a.name);add(card,'p',a.sheet.hero_points+' PH · '+a.xp+' XP');add(card,'small',a.sheet.conditions.join(', ')||'Sem condições');}else add(card,'p','Sem ficha · '+a.xp+' XP');const inv=add(card,'details','');add(inv,'summary','Inventário');const list=add(inv,'ul','');list.className='hero-inventory';for(const item of a.inventory||[])add(list,'li',item.quantity+' × '+item.name);if(!a.inventory?.length)add(list,'li','Vazio');}
  for(const q of state?.quests||[])card(el('quests'),q,'quest');if(!state?.quests.length)add(el('quests'),'p','Nenhuma missão revelada.');
  for(const reward of state?.rewards||[]){const div=add(el('rewards'),'article','');div.className='card stack';add(div,'p',reward.quest+' · '+reward.actor+' · '+[reward.xp?reward.xp+' XP':'',reward.quantity?reward.quantity+' × '+reward.item:''].filter(Boolean).join(' + '));const b=add(div,'button','Confirmar entrega');b.dataset.reward='true';b.onclick=()=>act(()=>submit('/table/claim-reward',{quest_id:reward.quest_id,actor_id:reward.actor_id,revision:reward.revision}));}el('reward-panel').hidden=!state?.rewards?.length;
  for(const d of state?.documents||[])card(el('documents'),d,'document');if(!state?.documents.length)add(el('documents'),'p','Nenhum documento descoberto.');
  if(state?.previous)card(el('recap'),{id:state.previous.id,revision:0,title:'Resumo da sessão '+state.previous.number,sections:[state.previous.public_summary]},'recap');
  const o=state?.output,h=o?.handoff;el('output').textContent=h?h.title+' · '+h.kind:'Nenhum material liberado';for(const target of h?.targets||[]){if(h.used.includes(target))continue;const b=add(el('dispatch'),'button','Publicar '+(target==='tv'?'na TV':'no projetor (cinema)'));b.onclick=()=>act(async()=>{await api('/publish','POST',{revision:o.revision,target,confirmed:true});await refresh();status('Publicado.');});}
  controls();}
 async function refresh(){state=await api('/table');render();}
 function remember(p){outbox=p;if(p)sessionStorage.setItem(key,JSON.stringify(p));else sessionStorage.removeItem(key);}
 async function send(){try{const reward=outbox.path==='/table/claim-reward';await api(outbox.path,'POST',outbox.body);remember(null);if(!reward)el('summary').value='';await refresh();status(reward?'Recompensa registrada.':'Sessão registrada.');}catch(e){if(e.status>=400&&e.status<500)remember(null);throw e;}}
 async function act(fn){if(busy||!token)return;busy=true;controls();try{await fn();}catch(e){if(e.status===401){token=null;state=null;render();}status('Operação não confirmada: '+e.message);}finally{busy=false;controls();}}
 function submit(path,body){remember({credential:token,path,body:{...body,request_id:crypto.randomUUID(),confirmed:true}});return send();}
 el('start').onclick=()=>act(()=>submit('/table/start',{}));el('end').onclick=()=>act(()=>submit('/table/finish',{session_id:state.session.id,public_summary:el('summary').value}));el('retry').onclick=()=>act(send);el('refresh').onclick=()=>act(refresh);el('summary').oninput=controls;
 if(token){el('sound-link').href='/operator/sound#'+encodeURIComponent(token);act(refresh);}else status('Abra o acesso autorizado do operador.');controls();
})();
