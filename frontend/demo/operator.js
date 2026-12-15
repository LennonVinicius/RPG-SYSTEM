"use strict";
(() => {
 const el=id=>document.getElementById(id),admin=document.body.dataset.mode==='admin',base=admin?'/api/v1/director/operator':'/api/v1/operator',key='bebox-operator-v1';
 let token=null,state=null,busy=false,stopped=false;
 try {
  if(admin)token=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'))?.master_token;
  else{
   // Never read master credentials in the restricted page.
   token=location.hash.slice(1)||sessionStorage.getItem(key);
   if(location.hash){sessionStorage.setItem(key,token);history.replaceState(null,'',location.pathname);}
  }
 }catch{}
 const status=s=>el('status').textContent=s, names={tv:'TV',projector:'Projetor'},kind={scene:'Cena',shop:'Loja',map:'Mapa',dialogue:'Diálogo',combat:'Combate',document:'Documento',blank:'Oculta'};
 function controls(){
  for(const b of document.querySelectorAll('button'))b.disabled=busy||!token;
  if(admin){
   const enabled=!!state?.enabled,copy=!!el('source').value;
   el('revoke').disabled=busy||!token||!enabled;
   el('stage').disabled=busy||!token||!enabled||!el('confirmed').checked;
   el('clear').disabled=busy||!token||!state?.handoff;
   for(const id of ['scene','speaker','line'])el(id).disabled=copy;
  }else{
   for(const t of ['tv','projector']){el('send-'+t).disabled=busy||!token||!state?.handoff?.targets.includes(t)||state.handoff.used.includes(t);el('hide-'+t).disabled=busy||!token||!state?.enabled;}
   el('exit').disabled=!token;
  }
 }
 function render(){
  const h=state?.handoff;
  el('handoff').textContent=h?h.title:'Nenhuma liberação ativa';
  el('dialogue').textContent=h?(h.line?(h.speaker?h.speaker+': ':'')+h.line:'Conteúdo visual liberado · '+kind[h.kind]):'';
  el('displays').textContent=(state?.displays||[]).map(d=>names[d.target]+': '+kind[d.kind]+' (rev. '+d.revision+')').join(' · ');
  controls();
 }
 async function api(path='',method='GET',body){
  const r=await fetch(base+path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(8000)});
  if(!r.ok)throw Object.assign(Error('HTTP '+r.status),{status:r.status});return r.json();
 }
 async function refresh(){state=await api();render();}
 function fail(e){state=null;render();if(e.status===401&&!admin){sessionStorage.removeItem(key);token=null;stopped=true;controls();}status(e.status===401?'Acesso inválido ou revogado.':'Operação não confirmada. Atualize antes de tentar novamente.');}
 async function act(fn){if(busy||!token||stopped)return;busy=true;controls();try{await fn();}catch(e){fail(e);}finally{busy=false;controls();}}
 el('refresh').onclick=()=>act(async()=>{await refresh();status('Atualizado.');});
 if(admin){
  for(const id of ['title','source','scene','speaker','line','tv','projector'])el(id).oninput=()=>{el('confirmed').checked=false;controls();};
  el('confirmed').onchange=controls;
  el('issue').onclick=()=>act(async()=>{el('link').value='';const r=await api('','POST',{});el('link').value=location.origin+'/operator#'+r.operator_token;await refresh();status('Acesso emitido. Entregue apenas este link ao operador.');});
  el('revoke').onclick=()=>act(async()=>{await api('','DELETE');el('link').value='';await refresh();status('Acesso revogado.');});
  el('stage').onclick=()=>act(async()=>{
   const source=el('source').value,targets=['tv','projector'].filter(t=>el(t).checked),body={revision:state.revision,title:el('title').value,targets,confirmed:true};
   if(source)Object.assign(body,{source,source_revision:state.displays.find(d=>d.target===source)?.revision});
   else Object.assign(body,{scene:el('scene').value,speaker:el('speaker').value,line:el('line').value});
   state=await api('/handoff','PUT',body);el('confirmed').checked=false;el('line').value='';render();status('Conteúdo liberado. Ainda não foi enviado às telas.');
  });
  el('clear').onclick=()=>act(async()=>{state=await api('/clear','POST',{revision:state.revision});render();status('Liberação retirada.');});
 }else{
  for(const t of ['tv','projector']){
   el('send-'+t).onclick=()=>act(async()=>{const r=await api('/publish','POST',{revision:state.revision,target:t,confirmed:true});await refresh();status(r.status==='already_published'?'Conteúdo já enviado.':'Publicação confirmada.');});
   el('hide-'+t).onclick=()=>act(async()=>{await api('/hide','POST',{target:t});await refresh();status(names[t]+' ocultada.');});
  }
  el('exit').onclick=()=>{stopped=true;token=null;state=null;sessionStorage.removeItem(key);render();status('Acesso local encerrado.');};
  async function poll(){if(stopped||!token)return;if(!busy)await act(refresh);if(!stopped)setTimeout(poll,1500);}
  if(token)poll();
 }
 render();if(admin&&token)act(refresh);else if(!token)status(admin?'Crie um pareamento em /master.':'Abra o link de acesso fornecido pelo mestre.');
})();
