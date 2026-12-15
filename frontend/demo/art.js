"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';let session=null,scenes=[],npcs=[],assets=[],busy=false,url=null;
 try{session=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 function status(s){el('status').textContent=s;}
 function controls(){for(const e of document.querySelectorAll('button,input,select,textarea'))e.disabled=busy||!session;el('publish').disabled=busy||!session||!el('approved').checked||!el('background').value;el('expression').disabled=busy||!session||el('type').value==='scene';}
 async function api(path,method='GET',body,raw=false){const headers={Authorization:'Bearer '+session.master_token};if(body!==undefined)headers['Content-Type']=raw?body.type:'application/json';const r=await fetch(base+path,{method,headers,body:body===undefined?undefined:raw?body:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error('HTTP '+r.status);return r;}
 async function json(...args){return (await api(...args)).json();}
 function options(id,rows,empty=false){const s=el(id);s.replaceChildren();if(empty){const o=document.createElement('option');o.value='';o.textContent='Nenhum';s.append(o);}for(const r of rows){const o=document.createElement('option');o.value=r.id;o.textContent=r.name;s.append(o);}}
 function expressions(){const p=npcs.find(n=>n.id===el('owner').value);options('expression',(p?.expressions||[]).map(x=>({id:x,name:x})));}
 function owners(){options('owner',el('type').value==='scene'?scenes:npcs);expressions();}
 function composition(){el('approved').checked=false;options('background',assets.filter(a=>a.scene_id===el('scene').value&&a.sha256).map(a=>({id:a.id,name:a.title})));options('portrait',assets.filter(a=>a.character_id&&a.sha256).map(a=>({id:a.id,name:a.title+' · '+a.expression})),true);controls();}
 async function reload(id){assets=await json('/art');options('asset',assets.map(a=>({id:a.id,name:a.title+(a.sha256?'':' (sem imagem)')})));if(id)el('asset').value=id;composition();}
 async function act(fn){if(busy||!session)return;busy=true;controls();try{await fn();}catch(e){status('Operação não confirmada: '+e.message);}finally{busy=false;controls();}}
 function file(){const f=el('file').files[0];if(!f||!['image/png','image/jpeg'].includes(f.type)||f.size>6*1024*1024)throw Error('Escolha PNG ou JPEG de até 6 MiB');return f;}
 async function attach(id,f){await api('/art/'+id+'/image','PUT',f,true);await reload(id);status('Imagem armazenada.');}
 el('type').onchange=owners;el('owner').onchange=expressions;el('scene').onchange=composition;
 for(const id of ['background','portrait','line','target'])el(id).oninput=()=>{el('approved').checked=false;controls();};el('approved').onchange=controls;
 el('create').onclick=()=>act(async()=>{const f=file(),isScene=el('type').value==='scene',a=await json('/art','POST',{title:el('title').value,scene_id:isScene?el('owner').value:null,character_id:isScene?null:el('owner').value,expression:isScene?'':el('expression').value,rights_note:el('rights').value});await reload(a.id);await attach(a.id,f);});
 el('attach').onclick=()=>act(()=>attach(el('asset').value,file()));
 function clear(){if(url)URL.revokeObjectURL(url);url=null;el('image').removeAttribute('src');el('image').hidden=true;}
 el('asset').onchange=clear;el('preview').onclick=()=>act(async()=>{clear();url=URL.createObjectURL(await (await api('/art/'+el('asset').value+'/image')).blob());el('image').src=url;el('image').hidden=false;status('Prévia privada.');});
 el('publish').onclick=()=>act(async()=>{await json('/art/publish','POST',{scene_id:el('scene').value,background:el('background').value,portrait:el('portrait').value||null,line:el('line').value,target:el('target').value,confirmed:true});el('approved').checked=false;status('Composição publicada.');});
 window.addEventListener('pagehide',clear);
 if(session)act(async()=>{[scenes,npcs]=await Promise.all([json('/scenes'),json('/characters')]);owners();options('scene',scenes);await reload();});else{status('Crie uma sessão em /master.');controls();}
})();
