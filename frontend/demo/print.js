"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/director';let auth=null,data=null,busy=false;
 try{auth=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 const status=s=>el('status').textContent=s,path=()=>'/worlds/'+el('world').value,actor=()=>data?.combat.actors.find(a=>a.id===el('actor').value);
 function controls(){const off=busy||!auth;for(const x of document.querySelectorAll('button,input,select'))x.disabled=off;el('sheet').disabled=off||!actor()?.sheet;el('cards').disabled=off||!data||!el('cards-ok').checked||!selected('items').length;el('map').disabled=off||!data?.map||!el('map-ok').checked||!selected('areas').length;}
 function selected(id){return [...el(id).querySelectorAll('input:checked')].map(x=>x.value);}
 async function api(p,method='GET',body,download=false){const r=await fetch(base+p,{method,headers:{Authorization:'Bearer '+auth.master_token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error('HTTP '+r.status);return download?r.blob():r.json();}
 function options(id,rows){el(id).replaceChildren();for(const r of rows){const o=document.createElement('option');o.value=r.id;o.textContent=r.name;el(id).append(o);}}
 function checks(id,rows){el(id).replaceChildren();for(const r of rows){const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.value=r.id;label.append(input,document.createTextNode(' '+r.name));el(id).append(label);}}
 const mapQuery=()=>el('location').value?'?location_id='+encodeURIComponent(el('location').value):'';
 async function loadMap(){el('map-ok').checked=false;checks('areas',[]);if(!data)return;data.map=null;data.map=await api(path()+'/map'+mapQuery());checks('areas',data.map.layout.areas);}
 function renderItems(){el('cards-ok').checked=false;checks('items',data?data.equipment.items.filter(i=>data.equipment.inventory.some(x=>x.actor_id===el('actor').value&&x.item_id===i.id&&x.quantity===1)).map(i=>({id:i.id,name:i.name+' · '+i.properties})):[]);controls();}
 async function load(){data=null;el('map-ok').checked=false;options('location',[]);options('actor',[]);checks('areas',[]);renderItems();if(!el('world').value)return;const [combat,equipment,map]=await Promise.all([api(path()+'/combat'),api(path()+'/equipment'),api(path()+'/map')]);data={combat,equipment,map};options('actor',combat.actors.filter(a=>a.kind==='pc'&&a.sheet));options('location',[{id:'',name:'Mapa geral (legado)'},...map.locations]);el('location').value=map.active_location_id||'';await loadMap();renderItems();}
 async function act(fn){if(busy||!auth)return;busy=true;controls();try{await fn();}catch(e){status('Não foi possível concluir: '+e.message+'. Atualize os dados.');}finally{busy=false;controls();}}
 function save(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);status('Arquivo preparado. Abra no navegador para imprimir.');}
 el('world').onchange=()=>act(load);el('location').onchange=()=>act(loadMap);el('actor').onchange=renderItems;el('refresh').onclick=()=>act(load);document.addEventListener('change',e=>{if(e.target.closest('#areas'))el('map-ok').checked=false;if(e.target.closest('#items'))el('cards-ok').checked=false;controls();});
 el('sheet').onclick=()=>act(async()=>{const a=actor();if(a?.sheet)save(await api(path()+'/print/sheet/'+a.id+'?revision='+a.sheet.revision,'GET',undefined,true),'bebox-ficha.html');});
 el('cards').onclick=()=>act(async()=>save(await api(path()+'/print/cards','POST',{actor_id:el('actor').value,items:selected('items'),confirmed:true},true),'bebox-equipamentos.html'));
 el('map').onclick=()=>act(async()=>save(await api(path()+'/print/map'+mapQuery(),'POST',{revision:data.map.revision,areas:selected('areas'),confirmed:true},true),'bebox-mapa.html'));
 if(auth)act(async()=>{options('world',await api('/worlds'));window.BeboxNavigation.selectWorld(el('world'));await load();});else{status('Crie um pareamento em /master.');controls();}
})();
