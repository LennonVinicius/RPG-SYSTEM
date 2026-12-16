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
  // Import only the explicitly fictional starter art. Never alter an imported
  // real campaign. Reuse finished sample assets to avoid duplicate blobs.
  async function picture(file,wide=false){
   const response=await fetch('/game/art/'+file,{cache:'no-store',signal:AbortSignal.timeout(5000)});
   if(!response.ok)throw Error('Artes do frontend indisponíveis');
   const bitmap=await createImageBitmap(await response.blob());
   const scale=Math.min(1,1200/Math.max(bitmap.width,bitmap.height)),canvas=document.createElement('canvas');
   canvas.width=wide?1200:Math.round(bitmap.width*scale);canvas.height=wide?675:Math.round(bitmap.height*scale);
   const ctx=canvas.getContext('2d');
   // Preserve the complete supplied map without stretching or cropping it.
   ctx.fillStyle='#101923';ctx.fillRect(0,0,canvas.width,canvas.height);
   const fit=Math.min(canvas.width/bitmap.width,canvas.height/bitmap.height);
   const w=Math.round(bitmap.width*fit),h=Math.round(bitmap.height*fit);
   ctx.drawImage(bitmap,Math.round((canvas.width-w)/2),Math.round((canvas.height-h)/2),w,h);bitmap.close();
   return new Promise((resolve,reject)=>canvas.toBlob(x=>x?resolve(x):reject(Error('Imagem inválida')),'image/jpeg',.86));
  }
  async function attach(file,owner,title,existing,wide=false){
   const ready=existing.find(a=>a.title===title&&a.sha256&&(owner.scene_id?a.scene_id===owner.scene_id:a.character_id===owner.character_id));
   if(ready)return ready.id;
   const blob=await picture(file,wide);
   const record=await call(base+'/art','POST',{...owner,title,rights_note:'Arte fornecida no frontend importado; uso local de ensaio.'},m);
   const r=await fetch(base+'/art/'+record.id+'/image',{method:'PUT',headers:{Authorization:'Bearer '+m,'Content-Type':'image/jpeg'},body:blob,signal:AbortSignal.timeout(15000)});
   if(!r.ok)throw Error('Não foi possível registrar a arte de ensaio');
   return record.id;
  }
  let artworkWarning='',floorArt=null,npcArtwork=null;
  try{
   const existing=await call(base+'/art','GET',undefined,m);
   // The sample was formerly a schematic plaza. The new illustrated venue
   // keeps the same test actors, items and rules, only changing public names.
   const bg=await attach('tavern.webp',{scene_id:'tavern'},'Bebox ensaio v2: taverna',existing);
   const portraits={};
   const cast=[['hero','Luma','luma.webp'],['scout','Bento','bento.webp'],['mage','Tilda','tilda.webp'],['bard','Iori','iori.webp']];
   for(const [id,name,file] of cast){
    const title='Bebox ensaio v2: '+name;
    const ready=existing.find(a=>a.title===title&&a.sha256&&a.character_id);
    if(ready)portraits[id]=ready.id;
    else{
     const profile=await call(base+'/characters','POST',{name:'Ensaio Bebox — '+name},m);
     portraits[id]=await attach(file,{character_id:profile.id,expression:'neutro'},title,existing);
    }
   }
   p.locations[0].name='Taverna de ensaio';p.locations[0].scene_id='tavern';
   p.configuration.scene='tavern';p.configuration.context='Uma taverna fictícia com mercador e guardião de treino.';
   p.configuration.visual_rules=[{location_id:'square',background:bg}];
   p.configuration.hero_portraits=portraits;
   for(const [id,name] of cast)p.actors.find(a=>a.id===id).name=name;
   // The tavern artwork is a fully revealed synthetic demo. Match its three
   // logical areas to the actual illustration, and approve only this layout.
   floorArt=await attach('map-tavern.webp',{scene_id:'tavern'},'Bebox ensaio v2: mapa 16x9',existing,true);
   p.locations[0].layout.areas=[{id:'entry',name:'Entrada',x:400,y:380},{id:'hall',name:'Salão',x:400,y:195},{id:'shop',name:'Balcão',x:550,y:105}];
   p.quests[0].title='Conheça a taverna';p.quests[0].objectives=['Conversar com o mercador','Visitar a taverna'];p.quests[0].description='Converse com o mercador e explore as áreas.';
   npcArtwork={background:bg};
   const merchant=p.actors.find(a=>a.id==='merchant');merchant.name='Mabel';merchant.profile.name='Mabel';
  }catch(e){artworkWarning='Parte das artes do ensaio está indisponível: '+e.message;}

  const token=(await call(base+'/operator','POST',{},m)).operator_token;
  const imported=await call(base+'/campaign-import','POST',{package:p,request_id:crypto.randomUUID(),confirmed:true},m);
  if(floorArt){
   try{
    const path=base+'/worlds/'+imported.world_id+'/floor-art/square',binding=await call(path,'GET',undefined,m);
    await call(path,'PUT',{revision:binding.revision,map_revision:binding.map_revision,asset_id:floorArt,confirmed:true},m);
   }catch(e){artworkWarning='Mapa ilustrado indisponível; usando o mapa esquemático: '+e.message;}
  }
  if(npcArtwork){
   try{
    // Import creates a fresh, world-bound NPC profile. Register its artwork
    // against that profile rather than replacing a protected binding.
    const binding=await call(base+'/worlds/'+imported.world_id+'/actors/merchant/binding','GET',undefined,m);
    const portrait=await attach('mabel.webp',{character_id:binding.template_id,expression:'neutro'},'Bebox ensaio v2: Mabel',[]);
    p.configuration.visual_rules.push({location_id:'square',npc_id:'merchant',background:npcArtwork.background,portrait});
   }catch(e){artworkWarning='Retrato de NPC indisponível: '+e.message;}
  }
  await call(base+'/guided','PUT',{...p.configuration,world_id:imported.world_id,confirmed:true},m);
  const state=await call('/api/v1/operator/desk','GET',undefined,token);
  if(state.map_token)await call('/api/v1/operator/campaign/map','POST',{token:state.map_token,target:'projector',confirmed:true},token);
  const merchant=state.contacts.find(x=>x.shop);
  await call('/api/v1/operator/desk/show','POST',{token:state.token,npc_id:merchant?.id||null,kind:merchant?'shop':'scene',confirmed:true},token);
  sessionStorage.setItem('bebox-live-session-v1',JSON.stringify(fresh));
  if(artworkWarning)sessionStorage.setItem('bebox-sample-warning',artworkWarning);else sessionStorage.removeItem('bebox-sample-warning');
  sessionStorage.setItem('bebox-operator-v1',token);
  sessionStorage.setItem('bebox-selected-world-v1',imported.world_id);
  return {session:fresh,token,worldId:imported.world_id};
 }
};

