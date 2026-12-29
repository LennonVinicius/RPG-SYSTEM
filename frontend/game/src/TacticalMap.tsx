import {StageMedia,type VisualProfile} from './SceneStage'
import MapFog,{FOG_SIZE,fogMask,type FogBrush} from './MapFog'
import {useEffect,useRef,useState,type ReactNode,type PointerEvent} from 'react'

export type TableHero={id:string;name:string;hp:number;max:number;ph:number;conditions:string[];art?:string;turn?:boolean}
type Position={x:number;y:number;rotation:number}
export type MapPin={id:string;sceneId:string;label:string;x:number;y:number;visible:boolean}
export type Layout={grid:boolean;columns:number;opacity:number;labels:boolean;heroes:boolean;size:number;positions:Record<string,Position>;fog?:string;tvVisual?:VisualProfile;mapVisual?:VisualProfile;calibration?:{widthCm:number;cellCm:number};pins?:MapPin[]}
const defaults:Layout={grid:true,columns:16,opacity:45,labels:true,heroes:true,size:100,positions:{}}
const clamp=(n:number,min:number,max:number)=>Math.min(max,Math.max(min,n))
const key=(id:string,scene:string)=>'bebox-tactical-layout-'+id+'-'+scene
const heroKey=(id:string)=>'bebox-tactical-heroes-'+id
export function getLayout(id:string,scene:string):Layout {try{return {...defaults,...JSON.parse(localStorage.getItem(key(id,scene))??'{}')}}catch{return defaults}}
export function saveLayout(id:string,scene:string,layout:Layout){localStorage.setItem(key(id,scene),JSON.stringify(layout))}
export function readHeroes(id:string):TableHero[]{try{return JSON.parse(localStorage.getItem(heroKey(id))??'[]')}catch{return []}}
export function publishHeroes(id:string,heroes:TableHero[]){const value=JSON.stringify(heroes);if(localStorage.getItem(heroKey(id))!==value)localStorage.setItem(heroKey(id),value)}
export function useTableLayout(id:string,scene:string){
 const k=key(id,scene)
 const [state,setState]=useState(()=>({k,layout:getLayout(id,scene)}))
 const layout=state.k===k?state.layout:getLayout(id,scene)
 const setLayout=(layout:Layout)=>setState({k,layout})
 useEffect(()=>{setLayout(getLayout(id,scene));const sync=(e:StorageEvent)=>{if(e.key===key(id,scene)||e.key===null)setLayout(getLayout(id,scene))};window.addEventListener('storage',sync);return()=>window.removeEventListener('storage',sync)},[id,scene])
 return [layout,(next:Layout)=>{saveLayout(id,scene,next);setLayout(next)}] as const
}
export function useTableHeroes(id:string){const [heroes,setHeroes]=useState(()=>readHeroes(id));useEffect(()=>{setHeroes(readHeroes(id));const sync=(e:StorageEvent)=>{if(e.key===heroKey(id)||e.key===null)setHeroes(readHeroes(id))};window.addEventListener('storage',sync);return()=>window.removeEventListener('storage',sync)},[id]);return heroes}
const corners:Position[]=[{x:20,y:12,rotation:180},{x:80,y:12,rotation:180},{x:20,y:88,rotation:0},{x:80,y:88,rotation:0}]
const pos=(layout:Layout,id:string,index:number)=>layout.positions[id]??corners[index%4]
function columnName(i:number){let name='';for(let n=i+1;n>0;n=Math.floor((n-1)/26))name=String.fromCharCode(65+(n-1)%26)+name;return name}
export default function TacticalMap({src,video,profile,fallback,layout,heroes,onChange,editing=false,brush,brushSize=5,gm=false,placePin,onPin,master=false,onStrokeStart}:{src?:string;video?:string;profile?:VisualProfile;brush?:FogBrush;brushSize?:number;gm?:boolean;master?:boolean;onStrokeStart?:()=>void;placePin?:(x:number,y:number)=>void;onPin?:(id:string)=>void;fallback:ReactNode;layout:Layout;heroes:TableHero[];onChange?:(next:Layout)=>void;editing?:boolean}){
 const frame=useRef<HTMLDivElement>(null),drag=useRef<{id:string;offsetX:number;offsetY:number}|null>(null)
 const [bounds,setBounds]=useState({w:0,h:0}),[ratio,setRatio]=useState(16/9),[selected,setSelected]=useState('')
 useEffect(()=>{if(!frame.current)return;const observer=new ResizeObserver(([e])=>setBounds({w:e.contentRect.width,h:e.contentRect.height}));observer.observe(frame.current);return()=>observer.disconnect()},[])
 useEffect(()=>{setRatio(16/9)},[src,video])
 const width=Math.min(bounds.w,bounds.h*ratio),height=width/ratio,cell=width/clamp(layout.columns,1,100)
 const current=heroes.find(h=>h.id===selected)??heroes[0],index=heroes.findIndex(h=>h.id===current?.id)
 const currentPos=current?pos(layout,current.id,index):corners[0]
 const patch=(values:Partial<Layout>)=>onChange?.({...layout,...values})
 function move(id:string,position:Position){patch({positions:{...layout.positions,[id]:position}})}
 function pointer(e:PointerEvent<HTMLButtonElement>,h:TableHero){if(!editing||!frame.current)return;const card=e.currentTarget.getBoundingClientRect();setSelected(h.id);drag.current={id:h.id,offsetX:e.clientX-card.left-card.width/2,offsetY:e.clientY-card.top-card.height/2};e.currentTarget.setPointerCapture(e.pointerId)}
 function moving(e:PointerEvent<HTMLButtonElement>,h:TableHero,index:number){if(!drag.current||drag.current.id!==h.id||!frame.current)return;const b=frame.current.getBoundingClientRect();move(h.id,{...pos(layout,h.id,index),x:clamp((e.clientX-b.left-drag.current.offsetX)/b.width*100,8,92),y:clamp((e.clientY-b.top-drag.current.offsetY)/b.height*100,8,92)})}
 return <div className={'tactical-frame '+(editing?'editing':'')} ref={frame}>
  <div className="tactical-image" style={{width,height}}>
   <StageMedia image={src} video={video} profile={profile} fallback={fallback} onRatio={setRatio}/>
   {layout.grid&&cell>1&&<div className="tactical-grid" aria-label="Grade tática" style={{backgroundSize:cell+'px '+cell+'px',opacity:layout.opacity/100}}>
    {layout.labels&&<><div className="tactical-columns">{Array.from({length:Math.ceil(layout.columns)},(_,i)=><span key={i} style={{left:i*cell+3}}>{columnName(i)}</span>)}</div><div className="tactical-rows">{Array.from({length:Math.ceil(height/cell)},(_,i)=><span key={i} style={{top:i*cell+15}}>{i+1}</span>)}</div></>}
   </div>}
   {(layout.pins??[]).filter(p=>master&&gm||p.visible&&fogMask(layout.fog)[Math.min(FOG_SIZE-1,Math.floor(p.y/100*FOG_SIZE))*FOG_SIZE+Math.min(FOG_SIZE-1,Math.floor(p.x/100*FOG_SIZE))]==='0').map(p=><button type="button" key={p.id} className={'map-pin'+(!p.visible?' private':'')} style={{left:p.x+'%',top:p.y+'%'}} aria-label={p.label} disabled={!master||!onPin} onClick={()=>onPin?.(p.sceneId)}><span className="map-pin-dot"/><span className="map-pin-label">{p.label}</span></button>)}
   {(layout.fog||brush)&&<MapFog mask={fogMask(layout.fog)} gm={gm} brush={brush} size={brushSize} onStrokeStart={onStrokeStart} onChange={fog=>patch({fog})}/>}
   {placePin&&<button type="button" className="map-pin-placement" aria-label="Posicionar local no mapa" onClick={e=>{const b=e.currentTarget.getBoundingClientRect();placePin(Math.round((e.clientX-b.left)/b.width*1000)/10,Math.round((e.clientY-b.top)/b.height*1000)/10)}}/>}
  </div>
  {layout.heroes&&heroes.map((h,i)=>{const p=pos(layout,h.id,i),cardWidth=clamp(bounds.w*.14,86,200)*layout.size/100,cardHeight=(Math.max(45,cardWidth*.38)+(h.conditions.length?16:0))*layout.size/100,vertical=p.rotation%180!==0,halfX=Math.min(bounds.w/2,(vertical?cardHeight:cardWidth)/2+4),halfY=Math.min(bounds.h/2,(vertical?cardWidth:cardHeight)/2+4),style={left:'clamp('+halfX+'px,'+p.x+'%,calc(100% - '+halfX+'px))',top:'clamp('+halfY+'px,'+p.y+'%,calc(100% - '+halfY+'px))',transform:'translate(-50%,-50%) rotate('+p.rotation+'deg) scale('+layout.size/100+')'}
   const content=<>{h.art&&<img src={h.art} alt="" draggable={false}/>}<div className="table-hero-info"><strong>{h.name}{h.turn?' · ▶':''}</strong><div className="table-health"><i style={{width:clamp(h.max?h.hp/h.max*100:0,0,100)+'%'}}/></div><small>{h.hp}/{h.max} PV · {h.ph} PH</small>{h.conditions.length>0&&<span className="table-condition">{h.conditions.join(' · ')}</span>}</div></>
   return editing&&!brush?<button key={h.id} aria-label={'Mover '+h.name} className={'table-hero '+(h.turn?'turn ':'')+(current?.id===h.id?'selected':'')} style={style} onPointerDown={e=>pointer(e,h)} onPointerMove={e=>moving(e,h,i)} onPointerUp={()=>{drag.current=null}} onPointerCancel={()=>{drag.current=null}} onLostPointerCapture={()=>{drag.current=null}} onClick={()=>setSelected(h.id)}>{content}</button>:<div key={h.id} className={'table-hero '+(h.turn?'turn':'')} style={style}>{content}</div>
  })}
  {editing&&<div className="tactical-tools">
   <label><input type="checkbox" checked={layout.grid} onChange={e=>patch({grid:e.target.checked})}/> Grade</label>
   <label>Colunas <input aria-label="Colunas da grade" type="number" min={1} max={100} step="any" value={layout.columns} onChange={e=>patch({columns:clamp(+e.target.value,1,100),calibration:undefined})}/></label>
   <label>Opacidade <input aria-label="Opacidade da grade" type="range" min={10} max={90} value={layout.opacity} onChange={e=>patch({opacity:+e.target.value})}/></label>
   <label><input type="checkbox" checked={layout.labels} onChange={e=>patch({labels:e.target.checked})}/> Coordenadas</label>
   <label><input type="checkbox" checked={layout.heroes} onChange={e=>patch({heroes:e.target.checked})}/> Heróis</label>
   <label>HUD <input aria-label="Tamanho do HUD" type="range" min={50} max={130} value={layout.size} onChange={e=>patch({size:+e.target.value})}/></label>
   {current&&layout.heroes&&<><select aria-label="Herói para posicionar" value={current.id} onChange={e=>setSelected(e.target.value)}>{heroes.map(h=><option key={h.id} value={h.id}>{h.name}</option>)}</select><button onClick={()=>move(current.id,{...currentPos,rotation:(currentPos.rotation+90)%360})}>Girar 90°</button><label>X <input aria-label="Posição horizontal" type="range" min={8} max={92} value={currentPos.x} onChange={e=>move(current.id,{...currentPos,x:+e.target.value})}/></label><label>Y <input aria-label="Posição vertical" type="range" min={8} max={92} value={currentPos.y} onChange={e=>move(current.id,{...currentPos,y:+e.target.value})}/></label></>}
   <button onClick={()=>onChange?.({...layout,...defaults,calibration:undefined})}>Restaurar</button>
  </div>}
 </div>
}
