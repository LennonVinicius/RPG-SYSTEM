"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';let session=null,busy=false;
 try{session=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 const nav=window.BeboxNavigation, phases={dawn:'Amanhecer',day:'Dia',dusk:'Anoitecer',night:'Noite'}, kinds={scene:'Cena',shop:'Loja',map:'Mapa',dialogue:'Diálogo',combat:'Combate',document:'Documento',blank:'Oculta'};
 const status=(s,error=false)=>{el('status').textContent=s;el('status').classList.toggle('studio-error',error);};
 function links(){for(const a of document.querySelectorAll('[data-world]')){a.dataset.path??=a.getAttribute('href').split('?')[0];a.href=nav.link(a.dataset.path,el('world').value);}}
 async function api(path){const r=await fetch(base+path,{headers:{Authorization:'Bearer '+session.master_token},cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Object.assign(Error('HTTP '+r.status),{status:r.status});return r.json();}
 function metric(label,value){const card=document.createElement('div'),name=document.createElement('small'),v=document.createElement('strong');card.className='card studio-metric';name.textContent=label;v.textContent=value;card.append(name,v);el('metrics').append(card);}
 function line(id,text){const li=document.createElement('li');li.textContent=text;el(id).append(li);}
 function clear(){el('overview').hidden=true;for(const id of ['metrics','party','quests','displays'])el(id).replaceChildren();}
 async function load(){clear();links();if(!el('world').value){status('Nenhum mundo. Crie um mundo de teste.');return;}const d=await api('/worlds/'+el('world').value+'/overview');const c=d.clock;
  metric('Sessão narrativa',d.session?'#'+d.session.number+' · '+d.session.title:'Nenhuma ativa');
  metric('Tempo fictício','Dia '+c.day+' · '+String(c.hour).padStart(2,'0')+':'+String(c.minute_of_hour).padStart(2,'0')+' · '+phases[c.phase]);
  metric('Local atual',d.location?.name||'Sem visita ativa');
  metric('Combate',d.combat?'Rodada '+d.combat.round+' · '+d.combat.turn:'Sem combate ativo');
  metric('Acontecimentos elegíveis',String(d.eligible_events));metric('Documentos descobertos',String(d.discovered_documents));
  for(const a of d.party)line('party',a.name+' · '+(a.hp===null?'Sem ficha':a.hp+'/'+a.max_hp+' HP · '+a.hero_points+' PH')+' · '+a.xp+' XP'+(a.conditions.length?' · '+a.conditions.join(', '):''));
  if(!d.party.length)line('party','Nenhum personagem jogador.');
  for(const q of d.quests)line('quests',q.title+' · '+(q.status==='active'?'Em andamento':'Oferecida')+' · '+q.done+'/'+q.revealed+' objetivos revelados cumpridos');
  if(!d.quests.length)line('quests','Nenhuma missão oferecida ou ativa.');
  for(const v of d.displays)line('displays',(v.target==='tv'?'TV':'Projetor')+' · '+kinds[v.kind]+' · revisão '+v.revision);
  el('overview').hidden=false;status('Resumo atualizado. Nenhuma alteração no mundo.');
 }
 async function act(fn){if(busy||!session)return;busy=true;el('world').disabled=true;el('refresh').disabled=true;try{await fn();}catch(e){clear();status(e.status===401?'Pareamento inválido. Abra a direção para criar outro.':'Resumo indisponível. Verifique o servidor e atualize.',true);}finally{busy=false;el('world').disabled=false;el('refresh').disabled=false;}}
 el('world').onchange=()=>{nav.remember(el('world').value);act(load);};el('refresh').onclick=()=>act(load);
 if(session)act(async()=>{const worlds=await api('/worlds');for(const w of worlds){const o=document.createElement('option');o.value=w.id;o.textContent=w.name;el('world').append(o);}nav.selectWorld(el('world'));await load();});else{el('world').disabled=true;el('refresh').disabled=true;status('Abra a direção e pareie as telas para acessar o mundo.',true);}
})();
