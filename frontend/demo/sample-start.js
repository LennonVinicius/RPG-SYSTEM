"use strict";
window.BeboxSample = {
 async start(){
  const base='/api/v1/director';
  const call=async(path,method='GET',body,token)=>{
   const r=await fetch(path,{method,headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(15000)});
   if(!r.ok)throw Error('HTTP '+r.status+' em '+path);
   return r.json();
  };
  const fresh=await call(base+'/sessions','POST',{}),m=fresh.master_token;
  const p=await call(base+'/sample-package','GET',undefined,m);
  const token=(await call(base+'/operator','POST',{},m)).operator_token;
  const imported=await call(base+'/campaign-import','POST',{package:p,request_id:crypto.randomUUID(),confirmed:true},m);
  await call(base+'/guided','PUT',{...p.configuration,world_id:imported.world_id,confirmed:true},m);
  const state=await call('/api/v1/operator/desk','GET',undefined,token);
  if(state.map_token)await call('/api/v1/operator/campaign/map','POST',{token:state.map_token,target:'projector',confirmed:true},token);
  const merchant=state.contacts.find(x=>x.shop);
  await call('/api/v1/operator/desk/show','POST',{token:state.token,npc_id:merchant?.id||null,kind:merchant?'shop':'scene',confirmed:true},token);
  sessionStorage.setItem('bebox-live-session-v1',JSON.stringify(fresh));
  sessionStorage.setItem('bebox-operator-v1',token);
  sessionStorage.setItem('bebox-selected-world-v1',imported.world_id);
  return {session:fresh,token,worldId:imported.world_id};
 }
};
