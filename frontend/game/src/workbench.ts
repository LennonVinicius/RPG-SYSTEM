import { useEffect, useRef, useState } from 'react'
import { gameStorage, parseGame, type Game } from './game'

const base = '/api/v1/director/workbench'
const authKey = 'bebox-workbench-master-v2'
let credentials: Promise<string> | undefined
function token(): Promise<string> {
  if (!credentials) credentials = (async () => {
    const saved = sessionStorage.getItem(authKey)
    if (saved) return saved
    const r = await fetch('/api/v1/director/sessions', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'})
    if (!r.ok) throw new Error('Não foi possível autorizar o notebook.')
    const data = await r.json()
    sessionStorage.setItem(authKey,data.master_token); return data.master_token as string
  })().catch(e => {credentials=undefined; throw e})
  return credentials
}
export async function workbenchRequest(path = '', init: RequestInit = {}, retry = true): Promise<Response> {
  const r = await fetch(base+path, {...init, headers:{...init.headers, Authorization:'Bearer '+await token()}, cache:'no-store'})
  if (r.status===401 && retry) {credentials=undefined;sessionStorage.removeItem(authKey);return workbenchRequest(path,init,false)}
  if (!r.ok) {
    const detail = await r.json().catch(()=>({}))
    throw new Error(r.status===409?'Alterações em outra aba. Exporte seu rascunho antes de recarregar.': typeof detail.detail === 'string' ? detail.detail : 'Falha ao acessar o planejamento ('+r.status+').')
  }
  return r
}
export type AudioRecord = { id:string; label:string; mime:string; size:number }
export async function uploadAudio(file: File): Promise<AudioRecord> {
  if (file.size>24*1024*1024) throw new Error('Arquivo de áudio deve ter até 24 MB.')
  return (await workbenchRequest('/audio?label='+encodeURIComponent(file.name),{method:'POST',body:file,headers:{'Content-Type':file.type||'application/octet-stream'}})).json()
}
export async function listAudio():Promise<AudioRecord[]> {return (await workbenchRequest('/audio')).json()}
export async function fetchAudio(id:string):Promise<Blob> {return (await workbenchRequest('/audio/'+encodeURIComponent(id))).blob()}

export function useWorkbench() {
  const [game,setGame]=useState<Game>(gameStorage.load)
  const [status,setStatus]=useState('Carregando planejamento…')
  const [ready,setReady]=useState(false)
  const [failure,setFailure]=useState(false)
  const latest=useRef(game),revision=useRef(0),dirty=useRef(false),saving=useRef(false),timer=useRef<number|undefined>(undefined),alive=useRef(true)
  async function save() {
    if (!dirty.current||saving.current||!alive.current) return
    saving.current=true;setStatus('Salvando…');setFailure(false)
    const snapshot=latest.current
    try {
      const response=await workbenchRequest('',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:revision.current,game:snapshot})})
      revision.current=(await response.json()).revision
      if (latest.current===snapshot) {dirty.current=false;setStatus('Salvo neste computador')}
      else {setStatus('Salvando…');window.clearTimeout(timer.current);timer.current=window.setTimeout(()=>void save(),0)}
    } catch(e) {setFailure(true);setStatus(e instanceof Error?e.message:'Salvamento não confirmado.')}
    finally {saving.current=false}
  }
  async function load() {
    setFailure(false);setStatus('Carregando planejamento…');setReady(false)
    try {
      const obj=await (await workbenchRequest()).json()
      if (!alive.current) return
      revision.current=obj.revision
      const value=obj.game?parseGame(JSON.stringify(obj.game)):gameStorage.load()
      latest.current=value;setGame(value);setReady(true)
      dirty.current=!obj.game
      if (dirty.current) void save(); else setStatus('Salvo neste computador')
    } catch(e) {setFailure(true);setStatus((e instanceof Error?e.message:'Não foi possível carregar.')+' Verifique se o banco foi atualizado.')}
  }
  useEffect(()=>{
    alive.current=true;void load()
    const beforeUnload=(e:BeforeUnloadEvent)=>{if(dirty.current){e.preventDefault();e.returnValue=''}}
    window.addEventListener('beforeunload',beforeUnload)
    return ()=>{alive.current=false;window.clearTimeout(timer.current);window.removeEventListener('beforeunload',beforeUnload)}
  },[])
  function change(value:Game) {
    if(!ready)return
    latest.current=value;dirty.current=true;setGame(value);setStatus('Alterações pendentes…')
    window.clearTimeout(timer.current);timer.current=window.setTimeout(()=>void save(),350)
  }
  return {game,change,ready,status,failure,retry:()=>ready?void save():void load()}
}

export async function uploadVideo(file:File):Promise<string>{
 if(file.size>64*1024*1024)throw Error('Vídeo deve ter até 64 MB.')
 const result=await (await workbenchRequest('/video',{method:'POST',body:file,headers:{'Content-Type':file.type||'application/octet-stream'}})).json()
 return result.url as string
}

export type OriginalImage = {url:string;width:number;height:number;size:number}
export async function uploadMapImage(file:File):Promise<OriginalImage>{
 if(file.size>64*1024*1024)throw Error('Imagem deve ter até 64 MB.')
 return (await workbenchRequest('/map-image',{method:'POST',body:file,headers:{'Content-Type':file.type||'application/octet-stream'}})).json()
}

export async function uploadUvtt(file:File):Promise<OriginalImage & {uvtt:import('./UvttMap').UvttMap}>{
 if(file.size>90*1024*1024)throw Error('Arquivo VTT deve ter até 90 MB.')
 return (await workbenchRequest('/uvtt',{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'}})).json()
}
