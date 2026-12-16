import { useEffect, useRef, useState } from 'react'
import type { Resource } from './game'
import { fetchAudio } from './workbench'

export function useSceneAudio(resources:Resource[],volume:number,report:(s:string)=>void, demo=false) {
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
      if(scene.environment?.backgroundTrack)await play(scene.environment.backgroundTrack,true,g)
      else if(demo&&generation.current===g){
        clear();const a=new Audio();channel.current=a;url.current=URL.createObjectURL(ambience(scene.id));a.src=url.current;a.loop=true;a.volume=volume/100;await a.play();if(generation.current===g)setPlaying('Ambiente de ensaio')
      }else if(generation.current===g)setPlaying('')
      if(generation.current===g)report(scene.environment?.backgroundTrack||demo?'Áudio ambiente ativo.':'Cena sem música de fundo vinculada.')
    }catch(e){if(generation.current===g){stop();report('Áudio não confirmado: '+(e instanceof Error?e.message:'verifique o arquivo.'))}}
  }
  return {enabled,playing,transition,stop}
}

// Original quiet synthesized loop, no external or copyrighted track.
function ambience(id:string){
 const rate=16000,frames=rate*8,b=new ArrayBuffer(44+frames*2),v=new DataView(b);const str=(at:number,x:string)=>{for(let i=0;i<x.length;i++)v.setUint8(at+i,x.charCodeAt(i))};str(0,'RIFF');v.setUint32(4,b.byteLength-8,true);str(8,'WAVE');str(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);str(36,'data');v.setUint32(40,frames*2,true);
 const notes=id==='floresta'?[110,137.5,165]:id==='ruinas'?[82.5,123.75,165]:[130,162.5,195];for(let i=0;i<frames;i++){const t=i/rate;let n=0;for(let j=0;j<notes.length;j++)n+=Math.sin(2*Math.PI*Math.round(notes[j]*8)/8*t)*(.055+.025*Math.cos(2*Math.PI*(j+1)*t/8));v.setInt16(44+i*2,Math.round(n*32767),true)}return new Blob([b],{type:'audio/wav'})
}
