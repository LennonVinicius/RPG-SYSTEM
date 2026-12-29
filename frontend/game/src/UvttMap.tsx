import {useEffect,useRef} from 'react'
import {FOG_SIZE,fogMask} from './MapFog'
export type Point={x:number;y:number}
export type Segment={a:Point;b:Point}
export type Portal=Segment&{id:string;position:Point;closed:boolean;freestanding:boolean}
export type UvttMap={id:string;columns:number;rows:number;pixelsPerGrid:number;walls:Segment[];objects:Segment[];portals:Portal[];lights:{position:Point;range:number;color:string;intensity:number;shadows:boolean}[];bakedLighting:boolean}
export const portalClosed=(p:Portal,states?:Record<string,boolean>)=>states?.[p.id]??p.closed
const cross=(a:Point,b:Point,c:Point)=>(b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x)
function along(seg:Segment,p:Point){const dx=seg.b.x-seg.a.x,dy=seg.b.y-seg.a.y,len=Math.hypot(dx,dy);return len>0&&Math.abs(cross(seg.a,seg.b,p))/len<.0001&&p.x>=Math.min(seg.a.x,seg.b.x)-.0001&&p.x<=Math.max(seg.a.x,seg.b.x)+.0001&&p.y>=Math.min(seg.a.y,seg.b.y)-.0001&&p.y<=Math.max(seg.a.y,seg.b.y)+.0001}
export function revealRegion(map:UvttMap,states:Record<string,boolean>|undefined,mask:string,x:number,y:number){
 const n=FOG_SIZE,horiz=new Uint8Array(n*n),vert=new Uint8Array(n*n)
 const open=map.portals.filter(p=>!portalClosed(p,states))
 const add=(seg:Segment,door=false)=>{
  const {a,b}=seg
  const gap=(p:Point)=>!door&&open.some(o=>along(o,p)&&Math.abs(cross(o.a,o.b,a))<.000001&&Math.abs(cross(o.a,o.b,b))<.000001)
  // A boundary crossing blocks the adjacency between two fog-cell centres.
  for(let j=0;j<n;j++){const yy=(j+.5)/n
   if(Math.abs(b.y-a.y)>1e-9&&yy>=Math.min(a.y,b.y)&&yy<=Math.max(a.y,b.y)){
    const xx=a.x+(yy-a.y)*(b.x-a.x)/(b.y-a.y),i=Math.floor(xx*n-.5)
    if(i>=0&&i<n-1&&!gap({x:xx,y:yy})){horiz[j*n+i]=1;if(Math.abs(xx*n-.5-i)<1e-7&&i>0)horiz[j*n+i-1]=1}
   }
   const xx=(j+.5)/n
   if(Math.abs(b.x-a.x)>1e-9&&xx>=Math.min(a.x,b.x)&&xx<=Math.max(a.x,b.x)){
    const yy=a.y+(xx-a.x)*(b.y-a.y)/(b.x-a.x),i=Math.floor(yy*n-.5)
    if(i>=0&&i<n-1&&!gap({x:xx,y:yy})){vert[i*n+j]=1;if(Math.abs(yy*n-.5-i)<1e-7&&i>0)vert[(i-1)*n+j]=1}
   }
  }
 }
 map.walls.forEach(s=>add(s));map.portals.filter(p=>portalClosed(p,states)).forEach(p=>add(p,true))
 const start=Math.min(n-1,Math.max(0,Math.floor(y*n)))*n+Math.min(n-1,Math.max(0,Math.floor(x*n)))
 const seen=new Uint8Array(n*n),queue=[start],cells=fogMask(mask).split('');seen[start]=1
 for(let i=0;i<queue.length;i++){const p=queue[i],col=p%n,row=Math.floor(p/n);cells[p]='0'
  const next=(v:number,blocked:number)=>{if(!blocked&&!seen[v]){seen[v]=1;queue.push(v)}}
  if(col>0)next(p-1,horiz[p-1]);if(col<n-1)next(p+1,horiz[p]);if(row>0)next(p-n,vert[p-n]);if(row<n-1)next(p+n,vert[p])
 }
 return {mask:cells.join(''),fraction:queue.length/(n*n)}
}
export function UvttOverlay({map,states,select,toggle,room}:{map:UvttMap;states?:Record<string,boolean>;select?:(x:number,y:number)=>void;toggle:(id:string)=>void;room:boolean}){
 const ref=useRef<HTMLCanvasElement>(null)
 useEffect(()=>{const canvas=ref.current;if(!canvas)return;const ctx=canvas.getContext('2d');if(!ctx)return;const w=canvas.width,h=canvas.height;ctx.clearRect(0,0,w,h);ctx.lineWidth=2;ctx.strokeStyle='#f7d681';ctx.beginPath();map.walls.forEach(s=>{ctx.moveTo(s.a.x*w,s.a.y*h);ctx.lineTo(s.b.x*w,s.b.y*h)});ctx.stroke();ctx.strokeStyle='#81d5cc';ctx.setLineDash([4,4]);ctx.beginPath();map.objects.forEach(s=>{ctx.moveTo(s.a.x*w,s.a.y*h);ctx.lineTo(s.b.x*w,s.b.y*h)});ctx.stroke();ctx.setLineDash([])},[map])
 return <div className="uvtt-overlay">
  <canvas ref={ref} width={1024} height={Math.max(1,Math.min(2048,Math.round(1024*map.rows/map.columns)))} aria-label="Paredes importadas"/>
  {room&&<button type="button" className="map-pin-placement" aria-label="Selecionar ambiente para revelar" onClick={e=>{const b=e.currentTarget.getBoundingClientRect();select?.((e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height)}}/>}
  {!room&&map.portals.map(p=><button type="button" className={'uvtt-portal '+(portalClosed(p,states)?'closed':'open')} key={p.id} style={{left:p.position.x*100+'%',top:p.position.y*100+'%'}} aria-label={`Passagem ${p.id}: ${portalClosed(p,states)?'fechada':'aberta'}`} title={`Passagem ${p.id} · alternar`} onClick={()=>toggle(p.id)}>{portalClosed(p,states)?'▰':'▱'}</button>)}
 </div>
}
