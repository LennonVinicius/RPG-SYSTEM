import type { Campaign } from './game'

export type Engine = {worldId:string; master:string; operator:string}
export type Sheet = {hp:number;max_hp:number;hero_points:number;conditions:string[]}
export type Actor = {id:string;name:string;kind:string;sheet:Sheet|null}
export type Fight = {timed_conditions?:{actor_id:string;condition:string;remaining_turns:number|null}[];revision:number;active:boolean;round:number;index:number;order:{actor_id:string;initiative:number}[]}
export type Desk = {token:string;revision:number;contacts:{id:string;name:string;shop:boolean}[];actors:{id:string;name:string;coins:number;items:Record<string,number>}[];offers:{npc_id:string;item_id:string;name:string;buy_price:number|null;sell_price:number|null;available:boolean}[];table:{pending:boolean;combat_active:boolean;party:{inventory:{item_id:string;name:string;quantity:number}[]}[]}}
const prefix='/api/v1/director'
export const requestId=()=>crypto.randomUUID()
export async function call<T>(path:string,token?:string,body?:unknown,method=body===undefined?'GET':'POST'):Promise<T>{
  const r=await fetch(path,{method,headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal:AbortSignal.timeout(15000)})
  const result=await r.json().catch(()=>({}))
  if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'Operação recusada (HTTP '+r.status+').')
  return result as T
}
export const worldPath=(e:Engine)=>prefix+'/worlds/'+e.worldId
export const loadEngine=(id:string):Engine|undefined=>{try{const raw=localStorage.getItem('bebox-engine-'+id);return raw?JSON.parse(raw):undefined}catch{return undefined}}
export async function prepareEngine(id:string,c:Campaign):Promise<Engine>{
  // Explicit, isolated rehearsal. Never import or mutate the actual campaign.
  if(c.id!=='vale-estelar')throw Error('O exemplo é exclusivo da campanha de demonstração.')
  const fresh=await call<{master_token:string}>(prefix+'/sessions',undefined,{})
  const m=fresh.master_token
  const p=await call<{actors:{id:string;name:string;sheet?:Record<string,unknown>;profile?:{name:string}}[];locations:{name:string;scene_id:string}[];configuration:Record<string,unknown>}>(prefix+'/sample-package',m)
  const ids=['hero','scout','mage','bard']
  c.heroes.slice(0,4).forEach((h,i)=>{const a=p.actors.find(x=>x.id===ids[i]);if(a){a.name=h.name;a.sheet={hp:Math.max(0,Math.min(h.max,h.current)),max_hp:h.max,hero_points:h.heroPoints??5,attributes:h.attributes??{}}}})
  const merchant=p.actors.find(a=>a.id==='merchant')!
  merchant.name='Vespa do Lampião';if(merchant.profile)merchant.profile.name=merchant.name
  p.locations[0].name='Taverna do Lampião Torto';p.locations[0].scene_id='tavern';p.configuration.scene='tavern'
  p.configuration.context='Taverna fictícia de ensaio, com comerciante e guardião de treino.'
  const op=await call<{operator_token:string}>(prefix+'/operator',m,{})
  const imported=await call<{world_id:string}>(prefix+'/campaign-import',m,{package:p,request_id:requestId(),confirmed:true})
  await call(prefix+'/guided',m,{...p.configuration,world_id:imported.world_id,confirmed:true},'PUT')
  const e={worldId:imported.world_id,master:m,operator:op.operator_token}
  localStorage.setItem('bebox-engine-'+id,JSON.stringify(e))
  return e
}
