import {useState} from 'react'
import {uploadMapImage,type OriginalImage} from './workbench'
export default function MapImagePicker({value,meta,change}:{value?:string;meta?:{width:number;height:number};change:(result?:OriginalImage)=>void}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 return <div className="grid gap-2 rounded border border-line p-3">
  <p className="text-sm font-medium">Mapa original para projetor</p>
  <p className="text-xs text-mist">PNG, JPG ou WebP · até 64 MB · sem cortar ou reduzir. Pode ser panorâmico, quadrado ou vertical.</p>
  {value?<img src={value} alt="Mapa original para projetor" className="max-h-40 w-full rounded bg-night object-contain"/>:<div className="grid h-28 place-items-center rounded border border-dashed border-line text-sm text-mist">Sem mapa</div>}
  {meta&&<p className="text-xs text-gold">{meta.width} × {meta.height} px · original</p>}
  <input aria-label="Mapa original para projetor — arquivo" type="file" accept="image/png,image/jpeg,image/webp" disabled={busy} onChange={async e=>{const f=e.target.files?.[0];e.target.value='';if(!f)return;setBusy(true);setError('');try{change(await uploadMapImage(f))}catch(err){setError((err as Error).message)}finally{setBusy(false)}}}/>
  {value&&<button type="button" className="min-h-9 rounded border border-gold/35 bg-night px-3 text-sm" disabled={busy} onClick={()=>change(undefined)}>Remover mapa</button>}
  {busy&&<p role="status" className="text-xs text-mist">Importando original…</p>}{error&&<p role="alert" className="text-xs text-red-300">{error}</p>}
 </div>
}
