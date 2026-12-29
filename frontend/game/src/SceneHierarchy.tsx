import {useEffect,useState} from 'react'
import type {ReactNode} from 'react'
import type {Resource} from './game'
export function sceneTrail(scenes:Resource[],id:string):Resource[]{
 const seen=new Set<string>(),result:Resource[]=[];let current=scenes.find(r=>r.id===id)
 while(current&&!seen.has(current.id)){seen.add(current.id);result.unshift(current);current=scenes.find(r=>r.id===current?.parentSceneId)}
 return result
}
export function allowedSceneParents(scenes:Resource[],id:string){
 return scenes.filter(r=>r.id!==id&&!sceneTrail(scenes,r.id).some(x=>x.id===id))
}
export function SceneDirectory({scenes,selected,search,onSelect,render}:{scenes:Resource[];selected:string;search:string;onSelect:(id:string)=>void;render:(r:Resource)=>ReactNode}){
 const [all,setAll]=useState(false)
 useEffect(()=>setAll(false),[selected])
 const trail=sceneTrail(scenes,selected),parentId=trail.length>1?trail[trail.length-2].id:undefined
 const [current]=trail.slice(-1),inside=!!current&&scenes.some(r=>r.parentSceneId===current.id)&&!search.trim()&&!all
 // Display the current level plus the current scene's children, without a permanently expanded tree.
 const level=all?undefined:inside?current.id:parentId
 const visible=search.trim()?scenes.filter(r=>(r.name+' '+(r.code??'')+' '+sceneTrail(scenes,r.id).map(x=>x.name).join(' ')).toLocaleLowerCase().includes(search.toLocaleLowerCase())):scenes.filter(r=>level?r.parentSceneId===level:(!r.parentSceneId||!scenes.some(x=>x.id===r.parentSceneId)||sceneTrail(scenes,r.id).length===1))
 return <div className="scene-directory">
  {!search.trim()&&!all&&(inside||trail.length>1)&&<button className="scene-back" onClick={()=>setAll(true)}>‹ Mapas principais</button>}
  {!search.trim()&&!all&&trail.length>1&&<button className="scene-back" onClick={()=>onSelect(parentId!)}>‹ {trail[trail.length-2].name}</button>}
  {inside&&current&&render(current)}
  {visible.filter(r=>!inside||r.id!==current?.id).map(r=><div key={r.id} onClick={()=>setAll(false)}>{render(r)}</div>)}
  {!visible.length&&!inside&&<p className="text-xs text-mist">Nenhuma cena neste nível.</p>}
 </div>
}
