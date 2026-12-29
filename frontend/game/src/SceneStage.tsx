import {useEffect,useRef,useState,type ReactNode} from 'react'
export type SceneTransition='cut'|'fade'|'wipe'
export type VisualProfile={time:'day'|'dusk'|'night';weather:'none'|'rain'|'snow'|'mist'|'embers';intensity:number;paused:boolean;title:boolean}
export const defaultVisual:VisualProfile={time:'day',weather:'none',intensity:45,paused:false,title:false}
export type VisualMedia={video?:string;image?:string}
const weatherNames={none:'Sem efeito',rain:'Chuva',snow:'Neve',mist:'Neblina',embers:'Brasas'}
const timeNames={day:'Dia',dusk:'Entardecer',night:'Noite'}
export function visualProfile(value?:Partial<VisualProfile>):VisualProfile{return {...defaultVisual,...value}}
export function StageControls({value,onChange,map=false}:{value:VisualProfile;onChange:(v:VisualProfile)=>void;map?:boolean}){
 const patch=(p:Partial<VisualProfile>)=>onChange({...value,...p})
 return <div className="stage-settings">
  <div className="stage-control"><label>Horário</label><div className="stage-choice">{Object.entries(timeNames).map(([k,n])=><button type="button" key={k} aria-pressed={value.time===k} onClick={()=>patch({time:k as VisualProfile['time']})}>{n}</button>)}</div></div>
  <label className="stage-control">Clima<select aria-label="Clima" value={value.weather} onChange={e=>patch({weather:e.target.value as VisualProfile['weather']})}>{Object.entries(weatherNames).map(([k,n])=><option key={k} value={k}>{n}</option>)}</select></label>
  {value.weather!=='none'&&<label className="stage-control">Intensidade {value.intensity}%<input type="range" min={10} max={100} value={value.intensity} onChange={e=>patch({intensity:+e.target.value})}/></label>}
  <label className="stage-toggle"><input type="checkbox" checked={value.paused} onChange={e=>patch({paused:e.target.checked})}/> Pausar movimento</label>
  {!map&&<label className="stage-toggle"><input type="checkbox" checked={value.title} onChange={e=>patch({title:e.target.checked})}/> Título na TV</label>}
 </div>
}
export function StageMedia({image,video,profile=defaultVisual,fit='contain',fallback,onRatio}:{image?:string;video?:string;profile?:VisualProfile;fit?:'contain'|'cover';fallback?:ReactNode;onRatio?:(n:number)=>void}){
 const ref=useRef<HTMLVideoElement>(null),imageRef=useRef<HTMLImageElement>(null),[failed,setFailed]=useState(false)
 useEffect(()=>setFailed(false),[video])
 useEffect(()=>{const el=ref.current;if(!el)return;if(profile.paused)el.pause();else void el.play().catch(()=>{})},[video,profile.paused,failed])
 const live=video&&!failed
 useEffect(()=>{const img=imageRef.current;if(!live&&img?.naturalHeight)onRatio?.(img.naturalWidth/img.naturalHeight)},[live,image,onRatio])
 return <div className="stage-media" data-time={profile.time} data-weather={profile.weather} data-paused={profile.paused}>
  {image?<img ref={imageRef} src={image} alt="" draggable={false} style={{objectFit:fit}} onLoad={e=>{if(!live&&e.currentTarget.naturalHeight)onRatio?.(e.currentTarget.naturalWidth/e.currentTarget.naturalHeight)}}/>:fallback}
  {live&&<video ref={ref} src={video} poster={image} muted loop playsInline autoPlay={!profile.paused} preload="metadata" style={{objectFit:fit}} onError={()=>setFailed(true)} onLoadedMetadata={e=>{const v=e.currentTarget;if(v.videoHeight)onRatio?.(v.videoWidth/v.videoHeight);if(profile.paused)v.pause()}}/>}
  <div className="stage-light" aria-hidden="true"/>
  {profile.weather!=='none'&&<div className={'stage-weather '+profile.weather} aria-hidden="true" style={{opacity:profile.intensity/100}}>{profile.weather!=='mist'&&Array.from({length:32},(_,i)=><i key={i} style={{left:(i*37%100)+'%',top:(i*19%100)+'%',animationDelay:-(i*0.43)+'s',animationDuration:(profile.weather==='rain'?0.7+i%5*.12:3+i%7*.6)+'s'}}/>)}</div>}
 </div>
}
