import {useEffect,useRef,useState} from 'react'
import type {Resource} from './game'
import {fetchAudio} from './workbench'

type Group='music'|'ambient'|'effects'
type Channel=Group|'cue'
export type Mix={master:number;music:number;ambient:number;effects:number;muted:Record<Group,boolean>}
type Slot={generation:number;audio?:HTMLAudioElement;url?:string;finish?:()=>void}
const keys:Channel[]=['music','ambient','effects','cue']
const defaultMix=(master:number):Mix=>({master,music:80,ambient:75,effects:85,muted:{music:false,ambient:false,effects:false}})
const level=(x:number)=>Number.isFinite(x)?Math.min(100,Math.max(0,x)):0
function readMix(session:string,master:number):Mix{try{const saved=JSON.parse(localStorage.getItem('bebox-mixer-'+session)??'{}');return {...defaultMix(master),...saved,muted:{...defaultMix(master).muted,...saved.muted}}}catch{return defaultMix(master)}}
function group(channel:Channel):Group{return channel==='cue'?'effects':channel}
function volume(mix:Mix,channel:Channel){const g=group(channel);return mix.muted[g]?0:level(mix.master)*level(mix[g])/10000}
export function useSceneAudio(resources:Resource[],master:number,report:(s:string)=>void,demo=false,session='default'){
 const [enabled,setEnabled]=useState(false),[playing,setPlaying]=useState<Partial<Record<Channel,string>>>({}),[mix,setMix]=useState(()=>readMix(session,master)),[activeId,setActiveId]=useState('')
 const mixRef=useRef(mix),slots=useRef<Record<Channel,Slot>>({music:{generation:0},ambient:{generation:0},effects:{generation:0},cue:{generation:0}})
 const sceneGeneration=useRef(0),active=useRef<Resource|undefined>(undefined),mounted=useRef(true)
 function patchMix(next:Mix){mixRef.current=next;setMix(next);try{localStorage.setItem('bebox-mixer-'+session,JSON.stringify(next))}catch{}for(const k of keys){const a=slots.current[k].audio;if(a)a.volume=volume(next,k)}}
 function clear(k:Channel,notify=true){
  const s=slots.current[k];s.generation++;s.finish?.();s.finish=undefined
  if(s.audio){s.audio.onended=null;s.audio.onerror=null;s.audio.pause();s.audio.removeAttribute('src');s.audio.load();s.audio=undefined}
  if(s.url){URL.revokeObjectURL(s.url);s.url=undefined}
  if(notify&&mounted.current)setPlaying(p=>({...p,[k]:undefined}))
 }
 function stop(){sceneGeneration.current++;keys.forEach(k=>clear(k));active.current=undefined;setActiveId('');setEnabled(false)}
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;sceneGeneration.current++;keys.forEach(k=>clear(k,false))}},[])
 async function play(k:Channel,ref:string|undefined,loop:boolean,provided?:Blob){
  clear(k);if(!ref&&!provided)return
  const s=slots.current[k],g=s.generation,track=resources.find(r=>r.id===ref&&r.category==='Sons e músicas')
  try{
   if(!provided&&!track?.audioId)throw Error('Faixa não encontrada.')
   const blob=provided??await fetchAudio(track!.audioId!)
   if(s.generation!==g||!mounted.current)return
   const a=new Audio();s.audio=a;s.url=URL.createObjectURL(blob);a.src=s.url;a.loop=loop;a.volume=volume(mixRef.current,k)
   setPlaying(p=>({...p,[k]:track?.name??'Ambiente de ensaio'}))
   if(loop){await a.play();return}
   await new Promise<void>((resolve,reject)=>{s.finish=resolve;a.onended=()=>resolve();a.onerror=()=>reject(Error('Arquivo não pode ser reproduzido.'));a.play().catch(reject)})
   if(s.generation===g)clear(k)
  }catch(e){if(s.generation===g){clear(k);report('Áudio não confirmado: '+(e instanceof Error?e.message:'verifique a faixa.'))}}
 }
 async function transition(scene:Resource){
  const previous=active.current,g=++sceneGeneration.current;active.current=scene;setActiveId(scene.id);setEnabled(true)
  const env=scene.environment
  clear('cue');clear('effects')
  // Loops run independently; sonic entry/exit cues use their own one-shot slot.
  void play('music',env?.backgroundTrack,true)
  void play('ambient',env?.ambientTrack,true,!env?.ambientTrack&&!env?.backgroundTrack&&demo?ambience(scene.id):undefined)
  if(previous?.id!==scene.id){await play('cue',previous?.environment?.exitTrack,false);if(sceneGeneration.current===g)await play('cue',env?.entryTrack,false)}
 }
 function effect(ref:string){void play('effects',ref,false)}
 return {enabled,playing,mix,activeId,patchMix,transition,stop,effect,stopEffects:()=>{clear('effects');clear('cue')}}
}
export type SceneAudio=ReturnType<typeof useSceneAudio>
// Original quiet synthesized loop, no external or copyrighted track.
function ambience(id:string){
 const rate=16000,frames=rate*8,b=new ArrayBuffer(44+frames*2),v=new DataView(b);const str=(at:number,x:string)=>{for(let i=0;i<x.length;i++)v.setUint8(at+i,x.charCodeAt(i))};str(0,'RIFF');v.setUint32(4,b.byteLength-8,true);str(8,'WAVE');str(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);str(36,'data');v.setUint32(40,frames*2,true);
 const notes=id==='floresta'?[110,137.5,165]:id==='ruinas'?[82.5,123.75,165]:[130,162.5,195];for(let i=0;i<frames;i++){const t=i/rate;let n=0;for(let j=0;j<notes.length;j++)n+=Math.sin(2*Math.PI*Math.round(notes[j]*8)/8*t)*(.055+.025*Math.cos(2*Math.PI*(j+1)*t/8));v.setInt16(44+i*2,Math.round(n*32767),true)}return new Blob([b],{type:'audio/wav'})
}
