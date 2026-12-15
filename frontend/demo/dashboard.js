"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';let session=null,busy=false;
 try{session=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 const nav=window.BeboxNavigation, phases={dawn:'Amanhecer',day:'Dia',dusk:'Anoitecer',night:'Noite'}, kinds={scene:'Cena',shop:'Loja',map:'Mapa',dialogue:'Diálogo',combat:'Combate',document:'Documento',blank:'Oculta'};
 const status=(s,error=false)=>{el('status').textContent=s;el('status').classList.toggle('studio-error',error);};
 function links(){for(const a of document.querySelectorAll('[data-world]')){a.dataset.path??=a.getAttribute('href').split('?')[0];a.href=nav.link(a.dataset.path,el('world').value);}}
 async function api(path){const r=await fetch(base+path,{headers:{Authorization:'Bearer '+session.master_token},cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Object.assign(Error('HTTP '+r.status),{status:r.status});return r.json();}
 function pairLinks(){el('connect').hidden=!!session;for(const t of ['tv','projector']){const a=el('open-'+t);a.hidden=!session?.viewers?.[t];if(!a.hidden)a.href=location.origin+'/display/'+t+'#'+session.viewers[t];else a.removeAttribute('href');}}
 function hero(a){const div=document.createElement('article');div.className='hero-card';const name=document.createElement('h3');name.textContent=a.name;div.append(name);const health=document.createElement('p');health.textContent=a.hp===null?'Sem ficha':'Vida '+a.hp+'/'+a.max_hp;div.append(health);if(a.hp!==null){const bar=document.createElement('progress');bar.max=a.max_hp;bar.value=a.hp;bar.setAttribute('aria-label','Vida de '+a.name);div.append(bar);}const info=document.createElement('p');info.textContent=(a.hero_points===null?'':a.hero_points+' PH · ')+a.xp+' XP';div.append(info);const cond=document.createElement('small');cond.textContent=a.conditions.join(', ')||'Sem condições';div.append(cond);el('party').append(div);}
 function metric(label,value){const card=document.createElement('div'),name=document.createElement('small'),v=document.createElement('strong');card.className='card studio-metric';name.textContent=label;v.textContent=value;card.append(name,v);el('metrics').append(card);}
 function line(id,text){const li=document.createElement('li');li.textContent=text;el(id).append(li);}
 function clear(){el('overview').hidden=true;for(const id of ['metrics','party','quests','displays'])el(id).replaceChildren();}
 async function load(){clear();links();if(!el('world').value){status('Nenhum mundo. Crie um mundo de teste.');return;}const d=await api('/worlds/'+el('world').value+'/overview');const c=d.clock;
  metric('Sessão narrativa',d.session?'#'+d.session.number+' · '+d.session.title:'Nenhuma ativa');
  metric('Tempo fictício','Dia '+c.day+' · '+String(c.hour).padStart(2,'0')+':'+String(c.minute_of_hour).padStart(2,'0')+' · '+phases[c.phase]);
  metric('Local atual',d.location?.name||'Sem visita ativa');
  metric('Combate',d.combat?'Rodada '+d.combat.round+' · '+d.combat.turn:'Sem combate ativo');
  for(const a of d.party)hero(a);
  if(!d.party.length)el('party').textContent='Nenhum personagem jogador.';
  for(const q of d.quests)line('quests',q.title+' · '+(q.status==='active'?'Em andamento':'Oferecida')+' · '+q.done+'/'+q.revealed+' objetivos revelados cumpridos');
  if(!d.quests.length)line('quests','Nenhuma missão oferecida ou ativa.');
  for(const v of d.displays)line('displays',(v.target==='tv'?'TV':'Projetor')+' · '+kinds[v.kind]+' · revisão '+v.revision);
  el('overview').hidden=false;status('Mesa conectada.');
 }
 async function act(fn){if(busy||!session)return;busy=true;el('world').disabled=true;el('refresh').disabled=true;try{await fn();}catch(e){clear();if(e.status===401){session=null;sessionStorage.removeItem('bebox-live-session-v1');pairLinks();}status(e.status===401?'Acesso expirado. Clique em Conectar mesa.':'Resumo indisponível. Verifique o servidor e atualize.',true);}finally{busy=false;el('world').disabled=false;el('refresh').disabled=false;}}
 el('world').onchange=()=>{nav.remember(el('world').value);act(load);};el('refresh').onclick=()=>act(load);
 async function loadWorlds(){const worlds=await api('/worlds');el('world').replaceChildren();for(const w of worlds){const o=document.createElement('option');o.value=w.id;o.textContent=w.name;el('world').append(o);}nav.selectWorld(el('world'));await load();}
 el('connect').onclick=async()=>{if(busy||session)return;el('connect').disabled=true;try{const r=await fetch(base+'/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error('HTTP '+r.status);session=await r.json();sessionStorage.setItem('bebox-live-session-v1',JSON.stringify(session));pairLinks();await act(loadWorlds);}catch(e){status('Não foi possível conectar a mesa.',true);}finally{el('connect').disabled=false;}};
 el('sample').onclick=async()=>{if(busy||!window.confirm('Criar nova mesa de teste fictícia? A campanha atual será preservada.'))return;busy=true;el('sample').disabled=true;el('connect').disabled=true;status('Preparando mesa de teste…');try{await window.BeboxSample.start();location.assign('/operator/desk');}catch(e){status('Não foi possível preparar a mesa: '+e.message,true);}finally{busy=false;el('sample').disabled=false;el('connect').disabled=false;}};
 pairLinks();if(session)act(loadWorlds);else{el('world').disabled=true;el('refresh').disabled=true;status('Clique em Conectar mesa para começar.');}
})();
