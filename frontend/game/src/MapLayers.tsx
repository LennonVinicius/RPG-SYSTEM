import {useEffect,useRef} from 'react'
import type {MapLayer} from './TacticalMap'
export const layerNames:Record<MapLayer['kind'],string>={fire:'Fogo',water:'Água',portal:'Portal',mist:'Névoa local',light:'Luz',image:'Imagem / objeto',video:'Vídeo'}
function LayerVideo({src,paused}:{src:string;paused:boolean}){
 const ref=useRef<HTMLVideoElement>(null)
 useEffect(()=>{const el=ref.current;if(!el)return;if(paused)el.pause();else void el.play().catch(()=>{})},[paused,src])
 return <video ref={ref} src={src} loop muted playsInline autoPlay={!paused} preload="metadata"/>
}
export function MapLayers({layers,paused=false,master=false}:{layers:MapLayer[];paused?:boolean;master?:boolean}){
 return <div className="map-layer-stack" aria-hidden="true" data-paused={paused}>{layers.filter(l=>l.visible||master).map(l=><div key={l.id} className={'map-local-layer layer-'+l.kind+(!l.visible?' layer-private':'')} data-kind={l.kind} style={{left:l.x+'%',top:l.y+'%',width:l.width+'%',height:l.height+'%',opacity:l.opacity/100}}>
  {l.kind==='image'&&l.asset?<img src={l.asset} alt="" draggable={false}/>:l.kind==='video'&&l.asset?<LayerVideo src={l.asset} paused={paused||!l.visible}/>:<i/>}
 </div>)}</div>
}
