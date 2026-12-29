import {useState} from 'react'
import {uploadMapImage,uploadUvtt,type OriginalImage} from './workbench'
import type {UvttMap} from "./UvttMap"
export default function MapImagePicker({value,meta,uvtt,change}:{value?:string;meta?:{width:number;height:number};uvtt?:UvttMap;change:(result?:OriginalImage & {uvtt?:UvttMap})=>void}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 return <div className="grid gap-2 rounded border border-line p-3">
  <p className="text-sm font-medium">Mapa original para projetor</p>
  <p className="text-xs text-mist">PNG, JPG ou WebP · até 64 MB · sem cortar ou reduzir. Pode ser panorâmico, quadrado ou vertical.</p>
  {value?<img src={value} alt="Mapa original para projetor" className="max-h-40 w-full rounded bg-night object-contain"/>:<div className="grid h-28 place-items-center rounded border border-dashed border-line text-sm text-mist">Sem mapa</div>}
  <label className="grid gap-1 text-sm font-medium">Importar do Dungeon Alchemist / Universal VTT
   <input aria-label="Importar Universal VTT" type="file" accept=".dd2vtt,.uvtt,.df2vtt" disabled={busy} onChange={async e=>{const f=e.target.files?.[0];e.target.value='';if(!f)return;setBusy(true);setError('');try{change(await uploadUvtt(f))}catch(err){setError((err as Error).message)}finally{setBusy(false)}}}/>
  </label>
  {uvtt&&<p className="text-xs text-gold">Universal VTT · {uvtt.columns} × {uvtt.rows} células · {uvtt.walls.length} segmentos · {uvtt.portals.length} passagens · {uvtt.lights.length} luzes importadas</p>}
  {meta&&<p className="text-xs text-gold">{meta.width} × {meta.height} px · original</p>}
  <input aria-label="Mapa original para projetor — arquivo" type="file" accept="image/png,image/jpeg,image/webp" disabled={busy} onChange={async e=>{const f=e.target.files?.[0];e.target.value='';if(!f)return;setBusy(true);setError('');try{change(await uploadMapImage(f))}catch(err){setError((err as Error).message)}finally{setBusy(false)}}}/>
  {value&&<button type="button" className="min-h-9 rounded border border-gold/35 bg-night px-3 text-sm" disabled={busy} onClick={()=>change(undefined)}>Remover mapa</button>}
  {busy&&<p role="status" className="text-xs text-mist">Importando original…</p>}{error&&<p role="alert" className="text-xs text-red-300">{error}</p>}
 </div>
}
