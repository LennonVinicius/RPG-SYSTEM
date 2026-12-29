import {useEffect,useRef,useState} from 'react'
import type {Resource} from './game'
import type {SceneAudio} from './sceneAudio'
export function MixerPanel({audio,scene,tracks,onStart}:{audio:SceneAudio;scene?:Resource;tracks:Resource[];onStart:()=>void}){
 const [chosen,setChosen]=useState('')
 const {mix,playing}=audio
 const favorites=(scene?.environment?.effectTracks??[]).map(id=>tracks.find(r=>r.id===id)).filter((r):r is Resource=>!!r)
 const patch=(key:'master'|'music'|'ambient'|'effects',value:number)=>audio.patchMix({...mix,[key]:value})
 const rows=[{key:'music',label:'Música',name:playing.music},{key:'ambient',label:'Ambiente',name:playing.ambient},{key:'effects',label:'Efeitos',name:playing.effects??playing.cue}] as const
 return <div className="scene-mixer" aria-label="Mixer de som">
  <div className="mixer-master"><label htmlFor="master-mix">Volume geral <strong>{mix.master}%</strong></label><input id="master-mix" type="range" min="0" max="100" value={mix.master} onChange={e=>patch('master',+e.target.value)}/><button className="mixer-play" disabled={!scene} type="button" onClick={onStart}>{audio.enabled&&audio.activeId===scene?.id?'Reativar ambiente':'Ativar ambiente'}</button><button className="mixer-stop" type="button" onClick={audio.stop}>Parar tudo</button></div>
  <div className="mixer-channels">{rows.map(r=><div key={r.key} className="mixer-channel"><div><strong>{r.label}</strong><small title={r.name}>{r.name??'Inativo'}</small></div><label><span>{mix[r.key]}%</span><input aria-label={'Volume de '+r.label.toLowerCase()} type="range" min="0" max="100" value={mix[r.key]} onChange={e=>patch(r.key,+e.target.value)}/></label><button type="button" aria-pressed={mix.muted[r.key]} aria-label={(mix.muted[r.key]?'Reativar ':'Silenciar ')+r.label.toLowerCase()} onClick={()=>audio.patchMix({...mix,muted:{...mix.muted,[r.key]:!mix.muted[r.key]}})}>{mix.muted[r.key]?'Mudo':'Som'}</button></div>)}</div>
  <div className="mixer-effects"><div className="flex items-center justify-between gap-2"><strong>Efeitos rápidos</strong><button type="button" onClick={audio.stopEffects}>Parar efeitos</button></div>{favorites.length>0&&<div className="mixer-pad">{favorites.map(r=><button type="button" key={r.id} onClick={()=>audio.effect(r.id)}>▶ {r.name}</button>)}</div>}<div className="mixer-pick"><select aria-label="Faixa de efeito" value={chosen} onChange={e=>setChosen(e.target.value)}><option value="">Escolher som…</option>{tracks.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select><button type="button" disabled={!tracks.some(t=>t.id===chosen)} onClick={()=>audio.effect(chosen)}>Tocar</button></div></div>
 </div>
}

/** Non-modal, so the master can still move the map and fire cues in real time. */
export function MixerFlyout({audio,scene,tracks,onStart,onClose}:{audio:SceneAudio;scene?:Resource;tracks:Resource[];onStart:()=>void;onClose:()=>void}){
 const close=useRef<HTMLButtonElement>(null),last=useRef<HTMLElement|null>(null)
 useEffect(()=>{last.current=document.activeElement as HTMLElement|null;close.current?.focus();return()=>last.current?.focus()},[])
 useEffect(()=>{const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'&&!document.querySelector('dialog[open]'))onClose()};window.addEventListener('keydown',escape);return()=>window.removeEventListener('keydown',escape)},[onClose])
 return <aside className="mixer-flyout" role="dialog" aria-label="Mixer de som" aria-modal="false"><header><div><h2>Mixer de som</h2><small>{scene?.name??'Sem cena selecionada'}</small></div><button ref={close} type="button" aria-label="Fechar janela" onClick={onClose}>×</button></header><div className="mixer-flyout-body"><MixerPanel audio={audio} scene={scene} tracks={tracks} onStart={onStart}/></div></aside>
}
