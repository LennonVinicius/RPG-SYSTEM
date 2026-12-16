"use strict";
window.startLive = ({app,catalog,kinds,draft,renderStage,esc}) => {
 const base="/api/v1/director", storage="bebox-live-session-v1";
 const el=id=>document.getElementById(id);
 async function api(path,token,method="GET",body){
  const headers={}; if(token)headers.Authorization="Bearer "+token;
  if(body!==undefined)headers["Content-Type"]="application/json";
  const r=await fetch(base+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",signal:AbortSignal.timeout(5000)});
  if(!r.ok)throw Object.assign(new Error("HTTP "+r.status),{status:r.status});
  return r.json();
 }
 if(location.pathname.startsWith("/display/")){
  const target=location.pathname.split("/")[2], key="bebox-viewer-"+target;
  if(target==="tv")document.body.classList.add("live-tv");
  let token=location.hash.slice(1)||sessionStorage.getItem(key);
  if(location.hash){sessionStorage.setItem(key,token);history.replaceState(null,"",location.pathname);}
  let revision=-1, partySignature='',artCache=new Map(),portraitCache=new Map(),floorImage=null,latest=null,drawGeneration=0,modeChanged=false;
  const floor=target==='projector'?window.BeboxFloor.mount(app,()=>{modeChanged=true;revision=-1;}):null;
  function clearArt(){for(const u of artCache.values())URL.revokeObjectURL(u);artCache.clear();for(const u of portraitCache.values())URL.revokeObjectURL(u);portraitCache.clear();floorImage=null;}
  function retainArt(ids){for(const [id,url] of artCache)if(!ids.includes(id)){URL.revokeObjectURL(url);artCache.delete(id);}}
  async function getArt(id,v,generation){if(artCache.has(id))return artCache.get(id);const r=await fetch(base+'/display/'+target+'/art/'+id+'?revision='+v.revision,{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:AbortSignal.timeout(5000)});if(!r.ok)throw Object.assign(Error('Artwork unavailable'),{status:r.status});const blob=await r.blob();if(generation!==drawGeneration)return null;const url=URL.createObjectURL(blob);artCache.set(id,url);return url;}
  async function portraits(v){
   const ids=[...new Set((v.party_view||[]).map(h=>h.portrait).filter(Boolean))];
   for(const [id,url] of portraitCache)if(!ids.includes(id)){URL.revokeObjectURL(url);portraitCache.delete(id);}
   const generation=drawGeneration;
   for(const id of ids){if(portraitCache.has(id))continue;try{
    const r=await fetch(base+'/display/'+target+'/portrait/'+id+'?revision='+v.revision,{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:AbortSignal.timeout(5000)});
    if(!r.ok)continue;const blob=await r.blob();if(generation!==drawGeneration)return v;
    portraitCache.set(id,URL.createObjectURL(blob));
   }catch{}}
   return {...v,party_view:(v.party_view||[]).map(h=>({...h,portrait_url:portraitCache.get(h.portrait)}))};
  }
  async function draw(v){
   const generation=++drawGeneration;latest=v;const display={...v.snapshot,party_view:v.party_view||[]};if(floor?.isFloor()){
    const id=['map','combat'].includes(v.snapshot.kind)?v.snapshot.map_view?.floor_art:null;
    retainArt(id?[id]:[]);floorImage=id?await getArt(id,v,generation):null;
    if(generation!==drawGeneration||!floor.isFloor())return;
    floor.draw(display,floorImage);return;
   }if(floor)floor.prepareCinema();floorImage=null;retainArt(Object.values(v.snapshot.art_view||{}).filter(Boolean));
   app.innerHTML='<div class="screen"><div class="stage"></div></div>';
   const stage=app.querySelector('.stage');
   if(!v.snapshot.art_view){if(['scene','dialogue','shop'].includes(v.snapshot.kind)){const c=v.snapshot.content;stage.innerHTML='';const empty=document.createElement('div');empty.className='desk-preview';const title=document.createElement('h2');title.textContent=c?.name||'Cena';empty.append(title);const note=document.createElement('small');note.textContent='Sem arte cadastrada';empty.append(note);stage.append(empty);const caption=document.createElement('div');caption.className='stage-caption';const text=document.createElement('p');text.textContent=[c?.npc,v.snapshot.line].filter(Boolean).join(' · ');caption.append(text);if(v.snapshot.kind==='shop'&&c?.items?.length){const list=document.createElement('div');list.className='stock';for(const item of c.items){const span=document.createElement('span');span.textContent=item;list.append(span);}caption.append(list);}stage.append(caption);}else stage.innerHTML=renderStage(v.snapshot);renderParty(stage,v.party_view);return;}
   const view=v.snapshot.art_view, frame=document.createElement('div');frame.className='live-scene-frame';frame.style.cssText='position:relative;aspect-ratio:16/9;background:#111;overflow:hidden';
   for(const [role,id] of Object.entries(view)){if(!id)continue;const u=await getArt(id,v,generation);if(!u||generation!==drawGeneration)return;const img=document.createElement('img');img.src=u;img.alt=role==='background'?'Cenário':'Personagem';img.className=role==='background'?'live-scene-background':'live-scene-portrait';img.style.cssText=role==='background'?'width:100%;height:100%;object-fit:contain':'position:absolute;bottom:0;right:5%;height:90%;max-width:45%;object-fit:contain';frame.append(img);}
   stage.append(frame);const caption=document.createElement('div');caption.className='stage-caption';const h=document.createElement('h2');h.textContent=v.snapshot.content.name;caption.append(h);if(v.snapshot.line){const p=document.createElement('p');p.textContent=v.snapshot.content.npc+': '+v.snapshot.line;caption.append(p);}if(v.snapshot.kind==='shop'&&v.snapshot.content.items.length){const list=document.createElement('div');list.className='stock';for(const item of v.snapshot.content.items){const span=document.createElement('span');span.textContent=item;list.append(span);}caption.append(list);}stage.append(caption);renderParty(stage,v.party_view);
  }
  function renderParty(stage,heroes){stage?.querySelector('.tv-party')?.remove();if(!stage||!heroes?.length)return;const panel=document.createElement('div');panel.className='tv-party';for(const a of heroes){const card=document.createElement('div');card.className='tv-hero';if(a.portrait_url){const img=document.createElement('img');img.src=a.portrait_url;img.alt='';img.className='tv-portrait';card.append(img);}const name=document.createElement('strong');name.textContent=a.name;card.append(name);if(a.hp!==null){const label=document.createElement('small');label.textContent='Vida '+a.hp+'/'+a.max_hp+' · '+a.hero_points+' PH';card.append(label);const bar=document.createElement('progress');bar.value=a.hp;bar.max=a.max_hp;bar.setAttribute('aria-label','Vida de '+a.name);card.append(bar);}if(a.conditions.length){const cond=document.createElement('small');cond.textContent=a.conditions.join(', ');card.append(cond);}panel.append(card);}stage.append(panel);}
  let timer=null,polling=false,stopped=false;
  window.addEventListener('pagehide',()=>{stopped=true;clearTimeout(timer);drawGeneration++;clearArt();});
  window.addEventListener('pageshow',e=>{if(e.persisted&&token){stopped=false;revision=-1;poll();}});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&token&&!stopped){clearTimeout(timer);poll();}});
  async function poll(){
   if(polling||stopped)return;polling=true;clearTimeout(timer);
   try{const v=await api("/display/"+target,token);if(stopped)return;const sig=JSON.stringify(v.party_view||[]);
    if(v.revision!==revision||modeChanged){modeChanged=false;const enriched=await portraits(v);if(stopped)return;await draw(enriched);if(stopped)return;revision=v.revision;}
    else if(sig!==partySignature){const enriched=await portraits(v);if(stopped)return;latest=enriched;if(floor?.isFloor())floor.draw({...v.snapshot,party_view:enriched.party_view},floorImage);else renderParty(app.querySelector('.stage'),enriched.party_view);}
    partySignature=sig;
   }
   catch(e){drawGeneration++;clearArt();latest=null;if(floor?.isFloor())floor.blank();else app.innerHTML='<div class="screen"><div class="blank">Tela desconectada · aguardando acesso</div></div>';revision=-1;if(e.status===401)stopped=true;}
   finally{polling=false;if(!stopped)timer=setTimeout(poll,document.hidden?5000:1000);}
  }
  if(token)poll();else if(floor?.isFloor())floor.blank();else app.textContent="Abra o link de pareamento fornecido pelo mestre.";
  return;
 }
 let session=null,d=draft("tavern"),busy=false;
 try{session=JSON.parse(sessionStorage.getItem(storage));}catch{}
 app.innerHTML=`<header><div><div class="eyebrow">Bebox RPG / pareamento de telas</div><h1>Mesa de direção</h1></div><div class="buttons"><button id="new">Parear telas</button><button id="end">Encerrar pareamento</button><button id="hide">Ocultar telas</button></div></header><div class="workspace"><aside><h3>Biblioteca de cenas</h3><p><a href="/studio">Central de mestragem</a></p><p><a href="/studio/scenes">Abrir editor de cenas</a></p><p><a href="/studio/characters">Character Studio</a></p><p><a href="/laboratory">Laboratório de IA</a></p><p><a href="/studio/audio">Falas preparadas</a></p><p><a href="/studio/art">Biblioteca de artes</a></p><p><a href="/studio/world">Laboratório do mundo</a></p><input id="search" class="search" aria-label="Buscar cenas" placeholder="Buscar cenário…"><div id="library" class="stack"></div></aside><main><div class="eyebrow">Preparação privada · dados fictícios</div><h2 id="title"></h2><div class="stage" id="stage"></div><div class="fields"><label>Modo<select id="kind">${Object.entries(kinds).map(([k,v])=>`<option value="${k}">${v}</option>`).join("")}</select></label><label>Iluminação<select id="light"><option value="day">Dia</option><option value="night">Noite</option></select></label></div><div class="card"><label>Fala pública<textarea id="line" maxlength="500"></textarea></label></div><div class="buttons"><button class="primary" data-send="tv">Enviar à TV</button><button class="primary" data-send="projector">Enviar ao projetor</button></div><div id="status" role="status" aria-live="polite"></div></main><section class="outputs"><h3>Exibições</h3>${["tv","projector"].map(t=>`<div class="output"><b>${t==="tv"?"TV · cenários e diálogos":"Projetor · chão da mesa"}</b><p id="${t}-state">Sem sessão</p><a id="${t}-link" target="_blank" rel="noopener noreferrer" hidden>Abrir tela</a><label>Link de pareamento<input id="${t}-url" readonly aria-label="Link ${t}"></label></div>`).join("")}<p class="notice">Use monitores estendidos, não espelhados. No projetor, pressione F2 para abrir calibração, rotação e tela cheia; feche o painel antes de jogar. O modo chão não exibe falas ou retratos. Somente sandbox. Links permitem leitura da tela, não controle. Não compartilhar fora da mesa. HTTP local sem criptografia; não inserir segredos.</p></section></div>`;
 function library(){const q=el("search").value.toLowerCase();el("library").innerHTML=catalog.filter(c=>(c.name+" "+c.region).toLowerCase().includes(q)).map(c=>`<button class="scene-button" data-scene="${c.id}" aria-pressed="${c.id===d.scene}">${esc(c.name)}<small>${esc(c.region)}</small></button>`).join("")||'<p class="empty">Nenhuma cena.</p>';}
 function preview(){el("title").textContent=catalog.find(c=>c.id===d.scene).name;el("stage").innerHTML=renderStage(d);}
 function fields(){el("kind").value=d.kind;el("light").value=d.light;el("line").value=d.line;library();preview();}
 function status(s){el("status").textContent=s;}
 function links(){for(const t of ["tv","projector"]){const a=el(t+"-link"),url=session?location.origin+"/display/"+t+"#"+session.viewers[t]:"";a.hidden=!session;if(session)a.href=url;else a.removeAttribute("href");el(t+"-url").value=url;if(!session)el(t+"-state").textContent="Sem sessão";}el("new").disabled=!!session||busy;el("end").disabled=!session||busy;el("hide").disabled=!session||busy;for(const b of app.querySelectorAll("[data-send]"))b.disabled=!session||busy;}
 async function refresh(){if(!session)return;const rows=await api("/displays",session.master_token);for(const t of ["tv","projector"]){const v=rows[t];el(t+"-state").textContent=kinds[v.snapshot.kind]+" · revisão "+v.revision;}}
 function clear(){session=null;sessionStorage.removeItem(storage);links();}
 async function action(fn){if(busy)return;busy=true;links();try{await fn();}catch(e){if(e.status===401){clear();status("Sessão inválida ou encerrada. Crie outra.");}else status("Operação não confirmada. Verifique o servidor e tente novamente.");}finally{busy=false;links();}}
 el("search").addEventListener("input",library);el("kind").addEventListener("change",e=>{d.kind=e.target.value;preview();});el("light").addEventListener("change",e=>{d.light=e.target.value;preview();});el("line").addEventListener("input",e=>{d.line=e.target.value;preview();});
 app.addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;if(b.dataset.scene){d=draft(b.dataset.scene);fields();return;}
  if(b.id==="new")action(async()=>{session=await api("/sessions",null,"POST",{});sessionStorage.setItem(storage,JSON.stringify(session));await refresh();status("Sessão criada. Abra os links de exibição.");});
  else if(b.id==="end"&&session)action(async()=>{await api("/sessions/current",session.master_token,"DELETE");clear();status("Sessão encerrada; links revogados.");});
  else if(session&&(b.dataset.send||b.id==="hide"))action(async()=>{const hide=b.id==="hide";await api("/displays",session.master_token,"PUT",{targets:hide?["tv","projector"]:[b.dataset.send],snapshot:hide?{kind:"blank"}:{...d}});await refresh();status(hide?"Telas ocultadas.":"Publicação confirmada pelo servidor.");});
 });
 fields();links();if(session)action(refresh);else status("Crie uma sessão para começar.");
};

