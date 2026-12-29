import {useEffect,useRef,useState} from 'react'
import type {PublicPresentation} from './game'
import type {SceneTransition} from './SceneStage'
export const transitionLabels={cut:'Corte direto',fade:'Escurecer',wipe:'Cortina'}
export const transitionMs=360
export function useOutputTransition(initial:PublicPresentation|null){
 const [data,setData]=useState(initial),[phase,setPhase]=useState<'idle'|'cover'|'reveal'>('idle'),[kind,setKind]=useState<SceneTransition>('fade')
 const current=useRef(initial),pending=useRef(initial),timer=useRef<number|undefined>(undefined),phaseRef=useRef<'idle'|'cover'|'reveal'>('idle')
 const show=(next:PublicPresentation|null)=>{current.current=next;setData(next)}
 const step=(next:typeof phase)=>{phaseRef.current=next;setPhase(next)}
 function receive(next:PublicPresentation|null){
  pending.current=next
  const mode=next?.transition??'cut'
  if(!next||!current.current||mode==='cut'||window.matchMedia('(prefers-reduced-motion: reduce)').matches){
   window.clearTimeout(timer.current);step('idle');show(next);return
  }
  if(phaseRef.current==='cover')return
  if(current.current.sceneId===next.sceneId){show(next);return}
  window.clearTimeout(timer.current);setKind(mode);step('cover')
  timer.current=window.setTimeout(()=>{show(pending.current);step('reveal');timer.current=window.setTimeout(()=>step('idle'),transitionMs)},transitionMs)
 }
 useEffect(()=>()=>window.clearTimeout(timer.current),[])
 return {data,receive,phase,kind}
}
export function TransitionCurtain({phase,kind}:{phase:'idle'|'cover'|'reveal';kind:SceneTransition}){
 return <div aria-hidden="true" className="output-transition" data-kind={kind} data-phase={phase}/>
}
