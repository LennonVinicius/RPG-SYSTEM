"use strict";
(() => {
 const key='bebox-selected-world-v1', valid=id=>typeof id==='string'&&/^[0-9a-f]{32}$/.test(id);
 function requested(){return new URLSearchParams(window.location.search).get('world');}
 function stored(){try{return sessionStorage.getItem(key);}catch{return null;}}
 function remember(id){if(valid(id)){try{sessionStorage.setItem(key,id);}catch{}}}
 function selectWorld(select,pendingWorld){
  const explicit=pendingWorld??requested(),ids=new Set([...select.options].map(o=>o.value));
  // Never redirect an explicitly scoped request to a different world.
  if(explicit!==null&&explicit!==undefined)select.value=valid(explicit)&&ids.has(explicit)?explicit:'';
  else if(valid(stored())&&ids.has(stored()))select.value=stored();
  remember(select.value);
  return select.value;
 }
 function link(path,id){return valid(id)?path+'?world='+encodeURIComponent(id):path;}
 window.BeboxNavigation={selectWorld,link,remember};
 document.addEventListener('DOMContentLoaded',()=>{
  const select=document.getElementById('world'),header=document.querySelector('header');
  if(!header||window.location.pathname==='/studio')return;
  const a=document.createElement('a');a.className='studio-nav';a.textContent='Central de mestragem';a.href=link('/studio',select?.value||requested()||stored());
  a.addEventListener('click',()=>{a.href=link('/studio',select?.value||requested()||stored());});
  header.append(a);
  if(select)select.addEventListener('change',()=>remember(select.value));
 });
})();
