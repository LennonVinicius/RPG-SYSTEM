"use strict";
(() => {
 const el=id=>document.getElementById(id),admin=document.body.dataset.mode==='admin',base=admin?'/api/v1/director/rehearsal':'/api/v1/operator/rehearsal',key='bebox-rehearsal-outbox-v1';
 let token=null,state=null,busy=false,outbox=null;
 try{token=admin?JSON.parse(sessionStorage.getItem('bebox-live-session-v1'))?.master_token:sessionStorage.getItem('bebox-operator-v1');if(!admin){const p=JSON.parse(sessionStorage.getItem(key));if(p?.credential===token)outbox=p.body;}}catch{}
 const status=s=>el('status').textContent=s;
 async function api(path='',method='GET',body,timeout=10000){const r=await fetch(base+path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(timeout)});if(!r.ok)throw Object.assign(Error('HTTP '+r.status),{status:r.status});return r.json();}
 function controls(){for(const b of document.querySelectorAll('button'))b.disabled=busy||!token;if(admin){el('setup').disabled=busy||!token||!el('confirm').checked||!el('context').value.trim();return;}const p=state?.pending;el('submit').disabled=busy||!token||!state||!!p||!!outbox||!el('action').value.trim();el('action').disabled=busy||!!p||!!outbox;el('retry').disabled=busy||!token||!outbox;for(const id of ['generate','prompt','import'])el(id).disabled=busy||!token||!p;el('copy').disabled=busy||!el('prompt-text').value;}
 function remember(body){outbox=body;if(body)sessionStorage.setItem(key,JSON.stringify({credential:token,body}));else sessionStorage.removeItem(key);}
 function render(){if(admin){controls();return;}el('context').textContent=state?.context||'';const turns=state?.history||[],last=turns.at(-1)?.response;el('speaker').textContent=last?.speaker||'Aguardando uma ação';el('narration').textContent=last?.narration||'';el('roll').textContent=last?.roll_request?'Dados físicos: '+last.roll_request:'';el('pending').textContent=state?.pending?'Ação pendente: '+state.pending.action:'Nenhuma ação pendente';el('history').replaceChildren();for(const t of turns.slice(-30)){const p=document.createElement('p');p.textContent=t.action+' — '+t.response.speaker+': '+t.response.narration+(t.response.roll_request?' · '+t.response.roll_request:'');el('history').append(p);}controls();}
 function cleanAnswer(){el('prompt-text').value='';el('answer').value='';}
 async function refresh(){state=await api();if(outbox&&(state.pending?.request_id===outbox.request_id||state.history.some(t=>t.request_id===outbox.request_id)))remember(null);render();}
 async function act(fn){if(busy||!token)return;busy=true;controls();try{await fn();}catch(e){if(e.status===401){state=null;token=null;if(!admin){remember(null);sessionStorage.removeItem('bebox-operator-v1');render();}}status(e.status===409?'Estado alterado ou ensaio não habilitado. Atualize o painel.':'Operação não confirmada: '+e.message+'. A ação pode ser retomada após atualizar.');}finally{busy=false;controls();}}
 if(admin){el('confirm').onchange=controls;el('context').oninput=()=>{el('confirm').checked=false;controls();};el('scene').onchange=()=>{el('confirm').checked=false;controls();};el('setup').onclick=()=>act(async()=>{await api('','PUT',{context:el('context').value,scene:el('scene').value,confirmed:true});el('confirm').checked=false;status('Ensaio ativado. Abra o painel do operador.');});}
 else{
  async function send(){try{state=await api('/action','POST',outbox);remember(null);el('action').value='';cleanAnswer();render();status('Ação registrada. Escolha como receber a narração.');}catch(e){if(e.status>=400&&e.status<500)remember(null);throw e;}}
  el('action').oninput=controls;el('submit').onclick=()=>act(async()=>{if(!state||state.pending||outbox)return;remember({revision:state.revision,request_id:crypto.randomUUID(),action:el('action').value});await send();});el('retry').onclick=()=>act(send);
  el('refresh').onclick=()=>act(async()=>{await refresh();cleanAnswer();status('Atualizado.');});
  el('generate').onclick=()=>act(async()=>{if(!state?.pending)return;status('Gerando somente o momento atual no modelo local.');state=await api('/generate','POST',{revision:state.revision,request_id:state.pending.request_id,model:el('model').value},115000);cleanAnswer();render();status('Narração registrada. Leia e publique se desejar.');});
  el('prompt').onclick=()=>act(async()=>{const p=await api('/prompt');el('prompt-text').value=p.messages.map(m=>m.content).join('\n\n')+'\n\nFormato JSON: '+JSON.stringify(p.response_schema);status('Pedido público pronto para copiar.');});
  el('copy').onclick=()=>act(async()=>{if(navigator.clipboard){await navigator.clipboard.writeText(el('prompt-text').value);status('Pedido copiado.');}else{el('prompt-text').select();status('Selecione e copie o pedido manualmente.');}});
  el('import').onclick=()=>act(async()=>{if(!state?.pending)return;const response=JSON.parse(el('answer').value);state=await api('/answer','POST',{revision:state.revision,request_id:state.pending.request_id,response});cleanAnswer();render();status('Narração registrada. Leia e publique se desejar.');});
  if(token)act(refresh);
 }
 if(!token)status(admin?'Crie o pareamento e emita a credencial do operador.':'Abra primeiro o link do operador.');
 controls();
})();
