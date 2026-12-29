import { useEffect, useRef, useState } from 'react'

type Props = { label:string; value?:string; onChange:(value?:string)=>void; aspect?:number; originalRatio?:boolean; maxWidth?:number; preserveAlpha?:boolean; hint?:string }
const control='min-h-10 rounded border border-gold/40 bg-night px-3 py-2 text-sm text-parchment hover:border-gold'
const accepted=['image/jpeg','image/png','image/webp']
/** The same crop is used for every image. Crop preview and exported pixels share
 * the identical normalized transform. Never store an uncropped original. */
export function cropGeometry(iw:number,ih:number,aspect:number,zoom:number,x:number,y:number) {
  const baseWidth=Math.min(iw,ih*aspect),baseHeight=baseWidth/aspect
  const width=baseWidth/zoom,height=baseHeight/zoom
  return {sx:(iw-width)*(x+1)/2,sy:(ih-height)*(y+1)/2,width,height}
}
export default function ImageCrop({label,value,onChange,aspect:requestedAspect=1,originalRatio=false,maxWidth=960,preserveAlpha=false,hint}:Props) {
  const [source,setSource]=useState<string>()
  const [image,setImage]=useState<HTMLImageElement>()
  const aspect=originalRatio&&image?image.naturalWidth/image.naturalHeight:requestedAspect
  const [zoom,setZoom]=useState(1),[x,setX]=useState(0),[y,setY]=useState(0),[error,setError]=useState('')
  const canvas=useRef<HTMLCanvasElement>(null),dialog=useRef<HTMLDialogElement>(null),file=useRef<HTMLInputElement>(null)
  const drag=useRef<{x:number;y:number;startX:number;startY:number}|undefined>(undefined)
  useEffect(()=>{if(!source)return;let live=true;const img=new Image();img.onload=()=>{if(live){if(img.naturalWidth*img.naturalHeight>40_000_000){setError('Imagem muito grande (limite de 40 megapixels).');setSource(undefined);return}setImage(img)}};img.onerror=()=>{if(live){setError('Imagem inválida.');setSource(undefined)}};img.src=source;return()=>{live=false;URL.revokeObjectURL(source)}},[source])
  useEffect(()=>{if(source&&!dialog.current?.open)dialog.current?.showModal()},[source])
  useEffect(()=>{
    if(!image||!canvas.current)return
    const c=canvas.current,ctx=c.getContext('2d')
    if(!ctx)return
    const g=cropGeometry(image.naturalWidth,image.naturalHeight,aspect,zoom,x,y)
    c.width=Math.max(1,Math.round(Math.min(560,maxWidth,560*aspect)));c.height=Math.max(1,Math.round(c.width/aspect))
    if(!preserveAlpha){ctx.fillStyle='#111d2c';ctx.fillRect(0,0,c.width,c.height)}
    ctx.drawImage(image,g.sx,g.sy,g.width,g.height,0,0,c.width,c.height)
  },[image,aspect,zoom,x,y,maxWidth,preserveAlpha])
  function close(){dialog.current?.close();setSource(undefined);setImage(undefined);setZoom(1);setX(0);setY(0)}
  function save(){
    if(!image)return
    const g=cropGeometry(image.naturalWidth,image.naturalHeight,aspect,zoom,x,y)
    const out=document.createElement('canvas');out.width=Math.max(1,Math.round(Math.min(maxWidth,maxWidth*aspect,g.width)));out.height=Math.max(1,Math.round(out.width/aspect))
    const ctx=out.getContext('2d');if(!ctx)return
    if(!preserveAlpha){ctx.fillStyle='#111d2c';ctx.fillRect(0,0,out.width,out.height)}ctx.drawImage(image,g.sx,g.sy,g.width,g.height,0,0,out.width,out.height)
    let result=out.toDataURL('image/webp',.86)
    if(!result.startsWith('data:image/webp'))result=out.toDataURL(preserveAlpha?'image/png':'image/jpeg',.86)
    if(result.length>750_000)result=out.toDataURL(preserveAlpha?(result.startsWith('data:image/webp')?'image/webp':'image/png'):'image/jpeg',.68)
    if(result.length>900_000){setError('O recorte excede o limite. Reduza a imagem.');return}
    onChange(result);setError('');close()
  }
  const clamp=(n:number)=>Math.max(-1,Math.min(1,n))
  return <div className="space-y-2 rounded border border-line bg-night/50 p-3">
    <p className="text-sm font-medium text-parchment">{label}</p>{hint&&<p className="text-xs text-mist">{hint}</p>}
    {value?<img src={value} alt={label} style={{aspectRatio:originalRatio?undefined:aspect}} className={'max-h-40 w-full rounded '+(originalRatio?'object-contain':'object-cover')}/>:<div style={{aspectRatio:aspect}} className="grid max-h-32 place-items-center rounded border border-dashed border-line text-sm text-mist">Sem imagem</div>}
    <div className="flex flex-wrap gap-2"><button type="button" className={control} onClick={()=>file.current?.click()}>{value?'Substituir e recortar':'Escolher e recortar'}</button>{value&&<button type="button" className={control} onClick={()=>onChange(undefined)}>Remover</button>}</div>
    <input ref={file} aria-label={label+' — arquivo'} type="file" accept={accepted.join(',')} className="sr-only" onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(!f)return;setError('');if(!accepted.includes(f.type)||f.size>20*1024*1024){setError('Use PNG, JPG ou WebP de até 20 MB.');return}setSource(URL.createObjectURL(f))}}/>
    {error&&!source&&<p role="alert" className="text-sm text-[#ffb9a7]">{error}</p>}
    {source&&<dialog ref={dialog} aria-label={'Recortar: '+label} onCancel={e=>{e.preventDefault();e.stopPropagation();close()}} className="m-auto max-h-[92dvh] w-[min(92vw,38rem)] overflow-auto rounded border border-gold/55 bg-ink p-5 text-parchment shadow-2xl backdrop:bg-black/80">
      <h3 className="mb-3 font-display text-2xl font-bold">Recortar imagem</h3>
      <div className="mx-auto max-w-[420px]" style={{width:aspect<1?'min(100%, 290px)':'100%'}}>
        <canvas ref={canvas} aria-label="Prévia do recorte" className="max-h-[48dvh] w-full touch-none rounded border border-gold/60 object-contain" onPointerDown={e=>{drag.current={x:e.clientX,y:e.clientY,startX:x,startY:y};e.currentTarget.setPointerCapture(e.pointerId)}} onPointerMove={e=>{if(drag.current){setX(clamp(drag.current.startX-(e.clientX-drag.current.x)/110));setY(clamp(drag.current.startY-(e.clientY-drag.current.y)/110))}}} onPointerUp={()=>{drag.current=undefined}} onPointerCancel={()=>{drag.current=undefined}}/>
      </div>
      <p className="my-2 text-xs text-mist">Arraste a imagem ou ajuste o enquadramento com os controles.</p>
      <div className="grid gap-2 sm:grid-cols-3">{([['Zoom',zoom,setZoom,1,4],['Horizontal',x,setX,-1,1],['Vertical',y,setY,-1,1]] as const).map(([name,v,set,min,max])=><label key={name} className="grid gap-1 text-sm">{name}<input aria-label={name} type="range" min={min} max={max} step={.01} value={v} onChange={e=>set(Number(e.target.value))}/></label>)}</div>
      {error&&<p role="alert" className="my-2 text-sm text-[#ffb9a7]">{error}</p>}
      <div className="mt-4 flex flex-wrap justify-end gap-2"><button type="button" className={control} onClick={()=>{setZoom(1);setX(0);setY(0)}}>Redefinir</button><button type="button" className={control} onClick={close}>Cancelar recorte</button><button type="button" disabled={!image} className="rounded bg-gold px-4 py-2 font-semibold text-night" onClick={save}>Aplicar recorte</button></div>
    </dialog>}
  </div>
}
