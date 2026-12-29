import {useEffect,useRef,type PointerEvent} from 'react'
export const FOG_SIZE=64
export const hiddenFog='1'.repeat(FOG_SIZE*FOG_SIZE)
export const clearFog='0'.repeat(FOG_SIZE*FOG_SIZE)
export type FogBrush='hide'|'reveal'
export function fogMask(mask?:string){return mask?.length===hiddenFog.length&&/^[01]+$/.test(mask)?mask:clearFog}
export function paintFog(mask:string,x:number,y:number,previous:{x:number;y:number}|null,brush:FogBrush,size:number){
 const cells=fogMask(mask).split(''),radius=Math.floor(size/2),from=previous??{x,y},steps=Math.max(Math.abs(x-from.x),Math.abs(y-from.y),1)
 for(let i=0;i<=steps;i++){const px=Math.round(from.x+(x-from.x)*i/steps),py=Math.round(from.y+(y-from.y)*i/steps)
  for(let dy=-radius;dy<=radius;dy++)for(let dx=-radius;dx<=radius;dx++){const nx=px+dx,ny=py+dy;if(nx>=0&&nx<FOG_SIZE&&ny>=0&&ny<FOG_SIZE)cells[ny*FOG_SIZE+nx]=brush==='hide'?'1':'0'}}
 return cells.join('')
}
export default function MapFog({mask,gm,brush,size,onChange,onStrokeStart}:{mask:string;gm:boolean;brush?:FogBrush;size:number;onChange?:(mask:string)=>void;onStrokeStart?:()=>void}){
 const ref=useRef<HTMLCanvasElement>(null),latest=useRef(mask),last=useRef<{x:number;y:number}|null>(null)
 useEffect(()=>{latest.current=mask;const ctx=ref.current?.getContext('2d');if(!ctx)return;ctx.clearRect(0,0,FOG_SIZE,FOG_SIZE);ctx.fillStyle=gm?'rgba(5,11,17,.68)':'#050b11';const cells=fogMask(mask);for(let i=0;i<cells.length;i++)if(cells[i]==='1')ctx.fillRect(i%FOG_SIZE,Math.floor(i/FOG_SIZE),1,1)},[mask,gm])
 function paint(e:PointerEvent<HTMLCanvasElement>){if(!brush||!onChange)return;const b=e.currentTarget.getBoundingClientRect(),x=Math.floor((e.clientX-b.left)/b.width*FOG_SIZE),y=Math.floor((e.clientY-b.top)/b.height*FOG_SIZE);const next=paintFog(latest.current,x,y,last.current,brush,size);if(next!==latest.current){latest.current=next;onChange(next)}last.current={x,y}}
 return <canvas ref={ref} className={'stage-fog'+(brush?' paint':'')} aria-label={brush?'Pintar névoa do mapa':'Névoa de exploração'} width={FOG_SIZE} height={FOG_SIZE} onPointerDown={e=>{if(!brush)return;onStrokeStart?.();e.currentTarget.setPointerCapture(e.pointerId);last.current=null;paint(e)}} onPointerMove={e=>{if(e.currentTarget.hasPointerCapture(e.pointerId))paint(e)}} onPointerUp={()=>{last.current=null}} onLostPointerCapture={()=>{last.current=null}}/>
}
