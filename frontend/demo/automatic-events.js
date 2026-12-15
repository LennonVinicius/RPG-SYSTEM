"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';let auth=null,busy=false,revision=null;
 try{auth=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 const path=()=>'/worlds/'+el('world').value+'/automatic-events',status=s=>el('status').textContent=s;
 async function api(p,method='GET',body){const r=await fetch(base+p,{method,headers:{Authorization:'Bearer '+auth.master_token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error('HTTP '+r.status);return r.json();}
 function controls(){const off=busy||!auth;for(const x of document.querySelectorAll('button,input,select,textarea'))x.disabled=off;el('save').disabled=off||revision===null||!el('confirm').checked;}
 async function load(){revision=null;el('rules').value='[]';el('confirm').checked=false;if(!el('world').value)return;const r=await api(path());revision=r.revision;el('rules').value=JSON.stringify(r.rules,null,2);}
 async function act(fn){if(busy||!auth)return;busy=true;controls();try{await fn();}catch(e){status('Operação não confirmada: '+e.message+'. Atualize antes de reenviar.');}finally{busy=false;controls();}}
 el('world').onchange=()=>act(load);el('refresh').onclick=()=>act(load);el('rules').oninput=()=>{el('confirm').checked=false;controls();};el('confirm').onchange=controls;
 el('save').onclick=()=>act(async()=>{const rules=JSON.parse(el('rules').value);const r=await api(path(),'PUT',{revision,rules,confirmed:true});revision=r.revision;el('confirm').checked=false;status('Regras salvas.');});
 if(auth)act(async()=>{for(const w of await api('/worlds')){const o=document.createElement('option');o.value=w.id;o.textContent=w.name;el('world').append(o);}window.BeboxNavigation.selectWorld(el('world'));await load();});else status('Acesso privado necessário.');controls();
})();
