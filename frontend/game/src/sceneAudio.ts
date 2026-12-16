import { useEffect, useRef, useState } from 'react'
import type { Resource } from './game'
import { fetchAudio } from './workbench'

export function useSceneAudio(resources:Resource[],volume:number,report:(s:string)=>void) {
  const [enabled,setEnabled]=useState(false),[playing,setPlaying]=useState('')
  const generation=useRef(0),active=useRef<Resource|undefined>(undefined),channel=useRef<HTMLAudioElement|undefined>(undefined),url=useRef<string|undefined>(undefined),cancel=useRef<(()=>void)|undefined>(undefined)
  function clear() {
    cancel.current?.();cancel.current=undefined
    if(channel.current){channel.current.pause();channel.current.removeAttribute('src');channel.current.load();channel.current=undefined}
    if(url.current){URL.revokeObjectURL(url.current);url.current=undefined}
  }
  function stop(){generation.current++;clear();active.current=undefined;setEnabled(false);setPlaying('')}
  useEffect(()=>()=>{generation.current++;clear()},[])
  useEffect(()=>{if(channel.current)channel.current.volume=volume/100},[volume])
  async function play(ref:string|undefined,loop:boolean,g:number) {
    if(!ref||generation.current!==g)return
    const track=resources.find(r=>r.id===ref&&r.category==='Sons e músicas')
    if(!track?.audioId)throw Error('Faixa vinculada não encontrada.')
    const blob=await fetchAudio(track.audioId)
    if(generation.current!==g)return
    clear()
    const a=new Audio();channel.current=a;url.current=URL.createObjectURL(blob);a.src=url.current;a.loop=loop;a.volume=volume/100
    setPlaying(track.name)
    if(loop){await a.play();return}
    await new Promise<void>((resolve,reject)=>{
      const finish=()=>{cancel.current=undefined;resolve()}
      cancel.current=finish
      a.onended=finish
      a.onerror=()=>{cancel.current=undefined;reject(Error('Arquivo de áudio não pode ser reproduzido.'))}
      a.play().catch(error=>{cancel.current=undefined;reject(error)})
    })
    if(generation.current===g)clear()
  }
  async function transition(scene:Resource) {
    const previous=active.current
    active.current=scene;const g=++generation.current;clear();setPlaying('');setEnabled(true)
    try {
      if(previous?.id!==scene.id)await play(previous?.environment?.exitTrack,false,g)
      if(previous?.id!==scene.id)await play(scene.environment?.entryTrack,false,g)
      await play(scene.environment?.backgroundTrack,true,g)
      if(generation.current===g&&!scene.environment?.backgroundTrack)setPlaying('')
      if(generation.current===g)report('Ambiente da cena ativo.')
    }catch(e){if(generation.current===g){stop();report('Áudio não confirmado: '+(e instanceof Error?e.message:'verifique o arquivo.'))}}
  }
  return {enabled,playing,transition,stop}
}
