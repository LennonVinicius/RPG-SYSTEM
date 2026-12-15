"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';let auth=null,data=null,busy=false,url=null;
 try{auth=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 const path=()=>'/worlds/'+el('world').value+'/floor-art/'+el('location').value,status=s=>el('status').textContent=s;
 async function api(p,method='GET',body,blob=false){const r=await fetch(base+p,{method,headers:{Authorization:'Bearer '+auth.master_token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error('HTTP '+r.status);return blob?r.blob():r.json();}
 function opts(id,rows){el(id).replaceChildren();for(const r of rows){const o=document.createElement('option');o.value=r.id;o.textContent=r.name;el(id).append(o);}}
 function clear(){if(url)URL.revokeObjectURL(url);url=null;el('preview').hidden=true;el('preview').removeAttribute('src');}
 function controls(){const off=busy||!auth;for(const x of document.querySelectorAll('button,input,select'))x.disabled=off;el('save').disabled=off||!data?.map_revision||!el('confirm').checked;}
 async function preview(){clear();el('confirm').checked=false;if(el('asset').value){url=URL.createObjectURL(await api('/art/'+el('asset').value+'/image','GET',undefined,true));el('preview').src=url;el('preview').hidden=false;}}
 async function load(){data=null;clear();el('confirm').checked=false;opts('asset',[]);if(!el('location').value)return;data=await api(path());opts('asset',[{id:'',name:'Sem arte: mapa esquemático'},...data.assets.map(x=>({id:x.id,name:x.title+' · '+x.width+'×'+x.height}))]);el('asset').value=data.asset_id||'';await preview();status(data.valid?'Arte aprovada para desenho atual.':data.asset_id?'Desenho alterado; confira e aprove novamente.':'Nenhuma arte aprovada.');}
 async function locations(){data=null;opts('location',[]);if(el('world').value){const m=await api('/worlds/'+el('world').value+'/map');opts('location',m.locations);if(m.active_location_id)el('location').value=m.active_location_id;}await load();}
 async function act(fn){if(busy||!auth)return;busy=true;controls();try{await fn();}catch(e){status('Operação não confirmada: '+e.message);}finally{busy=false;controls();}}
 el('world').onchange=()=>act(locations);el('location').onchange=()=>act(load);el('asset').onchange=()=>act(preview);el('confirm').onchange=controls;el('save').onclick=()=>act(async()=>{await api(path(),'PUT',{revision:data.revision,map_revision:data.map_revision,asset_id:el('asset').value||null,confirmed:true});await load();});window.addEventListener('pagehide',clear);
 if(auth)act(async()=>{opts('world',await api('/worlds'));window.BeboxNavigation.selectWorld(el('world'));await locations();});else status('Acesso privado necessário.');controls();
})();