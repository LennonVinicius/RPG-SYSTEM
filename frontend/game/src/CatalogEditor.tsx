import MapImagePicker from './MapImagePicker'
import {STAGE_ASPECT,STAGE_WIDTH,STAGE_LABEL,PORTRAIT_MAX_EDGE,validateStageVideo} from './mediaStandards'
import {mapScopes,mapScopeOf,supportsMap,supportsScene} from './game'
import {allowedSceneParents} from './SceneHierarchy'
import {transitionLabels} from './SceneTransition'
import {StageControls,visualProfile} from './SceneStage'
import {uploadVideo} from './workbench'
import { useEffect, useState } from 'react'
import type { Resource, DataField, StockEntry, NpcRoutine, NpcRelation, NpcGoal } from './game'
import { sectionsFor, itemCategories } from './catalog'
import type { FieldDef } from './catalog'
import ImageCrop from './ImageCrop'
import { fetchAudio, listAudio, uploadAudio, type AudioRecord } from './workbench'

const input='min-h-10 w-full rounded border border-line bg-night px-3 py-2 text-parchment'
const button='min-h-10 rounded border border-gold/35 bg-night px-3 py-2 text-sm text-parchment hover:border-gold'
const primary='min-h-11 rounded bg-gold px-4 py-2 font-semibold text-night'
function Field({label,children}:{label:string;children:React.ReactNode}){return <label className="grid min-w-0 gap-1.5 text-sm text-parchment">{label}{children}</label>}
function ValueField({field,value,change,resources,resourceId}:{field:FieldDef;value?:DataField;change:(v:DataField)=>void;resources:Resource[];resourceId:string}){
  const {label,kind}=field
  if(kind==='boolean')return <label className="flex items-center gap-2 rounded border border-line p-3 text-sm"><input type="checkbox" checked={value===true} onChange={e=>change(e.target.checked)}/>{label}</label>
  if(kind==='refs'){const choices=resources.filter(r=>r.id!==resourceId&&field.categories?.includes(r.category)),selected=Array.isArray(value)?value:[];return <fieldset className="rounded border border-line p-3"><legend className="px-1 text-sm text-gold">{label}</legend><div className="grid max-h-32 gap-1 overflow-auto">{choices.map(r=><label className="flex items-center gap-2 text-sm" key={r.id}><input type="checkbox" checked={selected.includes(r.id)} onChange={e=>change(e.target.checked?[...selected,r.id]:selected.filter(id=>id!==r.id))}/>{r.code} · {r.name}</label>)}{!choices.length&&<p className="text-xs text-mist">Cadastre os recursos relacionados primeiro.</p>}</div></fieldset>}
  if(kind==='long')return <Field label={label}><textarea className={input} rows={3} value={typeof value==='string'?value:''} onChange={e=>change(e.target.value)}/></Field>
  if(kind==='select')return <Field label={label}><select className={input} value={typeof value==='string'?value:''} onChange={e=>change(e.target.value)}><option value="">Não definido</option>{field.options?.map(v=><option key={v}>{v}</option>)}</select></Field>
  if(kind==='number')return <Field label={label}><input type="number" min={field.min??0} step="any" className={input} value={typeof value==='number'?value:''} onChange={e=>change(e.target.value===''?'':Math.max(field.min??0,Number(e.target.value)))}/></Field>
  return <Field label={label}><input className={input} value={typeof value==='string'?value:''} onChange={e=>change(e.target.value)}/></Field>
}
function StockEditor({r,resources,change}:{r:Resource;resources:Resource[];change:(v:StockEntry[])=>void}){
  const rows=r.stock??[],items=resources.filter(i=>itemCategories.includes(i.category))
  const edit=(index:number,patch:Partial<StockEntry>)=>change(rows.map((row,i)=>i===index?{...row,...patch}:row))
  return <div className="space-y-3 rounded border border-gold/25 p-3"><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-display text-xl font-bold">Estoque da loja</h3><button type="button" className={button} disabled={!items.length} onClick={()=>change([...rows,{itemId:items[0]?.id??'',quantity:0,buy:0,sell:0,currency:String(r.fields?.currency??''),notes:''}])}>Adicionar mercadoria</button></div>
    {!items.length&&<p className="text-sm text-mist">Cadastre itens, armas ou equipamentos no catálogo para montar o estoque.</p>}
    {rows.map((row,i)=><div key={i} className="space-y-3 rounded border border-line bg-night/70 p-3">
      <div className="flex items-end gap-2"><div className="flex-1"><Field label="Mercadoria"><select className={input} value={row.itemId} onChange={e=>edit(i,{itemId:e.target.value})}><option value="">Selecionar</option>{items.map(item=><option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></Field></div><button type="button" className={button} onClick={()=>change(rows.filter((_,idx)=>idx!==i))}>Remover</button></div>
      <div className="grid grid-cols-3 gap-2">{([['quantity','Estoque'],['buy','Preço ao comprar do NPC'],['sell','Preço ao vender ao NPC']] as const).map(([key,label])=><Field key={key} label={label}><input type="number" min={0} className={input} value={row[key]} onChange={e=>edit(i,{[key]:Math.max(0,Number(e.target.value))})}/></Field>)}</div>
      <Field label="Moeda"><input className={input} value={row.currency} onChange={e=>edit(i,{currency:e.target.value})}/></Field><Field label="Condição de oferta / negociação"><input className={input} value={row.notes??''} onChange={e=>edit(i,{notes:e.target.value})}/></Field>
    </div>)}
  </div>
}
function NpcLife({r,resources,patch}:{r:Resource;resources:Resource[];patch:(p:Partial<Resource>)=>void}){
  const routines=r.routines??[],relations=r.relations??[],goals=r.goals??[],scenes=resources.filter(x=>x.category==='Cenas e mapas'),actors=resources.filter(x=>x.category==='NPCs'&&x.id!==r.id),events=resources.filter(x=>x.category==='Eventos')
  const sectionTitle='flex flex-wrap items-center justify-between gap-2 font-display text-xl text-gold'
  const updateRoutine=(i:number,v:Partial<NpcRoutine>)=>patch({routines:routines.map((row,j)=>i===j?{...row,...v}:row)})
  const updateRelation=(i:number,v:Partial<NpcRelation>)=>patch({relations:relations.map((row,j)=>i===j?{...row,...v}:row)})
  const updateGoal=(i:number,v:Partial<NpcGoal>)=>patch({goals:goals.map((row,j)=>i===j?{...row,...v}:row)})
  return <div className="grid gap-4">
    <section className="grid gap-3 rounded border border-gold/30 p-3"><div className={sectionTitle}>Rotina por horário<button type="button" className={button} disabled={!scenes.length} onClick={()=>patch({routines:[...routines,{start:'08:00',end:'12:00',sceneId:scenes[0]?.id??'',activity:''}]})}>Adicionar horário</button></div>
      {!scenes.length&&<p className="text-sm text-mist">Cadastre cenas para montar a rotina.</p>}
      {routines.map((row,i)=><div key={i} className="grid gap-2 rounded border border-line bg-night/60 p-3">
        <div className="grid grid-cols-2 gap-2"><Field label="Início"><input type="time" className={input} value={row.start} onChange={e=>updateRoutine(i,{start:e.target.value})}/></Field><Field label="Fim"><input type="time" className={input} value={row.end} onChange={e=>updateRoutine(i,{end:e.target.value})}/></Field></div>
        <Field label="Local da atividade"><select className={input} value={row.sceneId} onChange={e=>updateRoutine(i,{sceneId:e.target.value})}>{scenes.map(s=><option key={s.id} value={s.id}>{s.code} · {s.name}</option>)}</select></Field>
        <Field label="Atividade"><input className={input} value={row.activity} onChange={e=>updateRoutine(i,{activity:e.target.value})}/></Field>
        <button type="button" className={button} onClick={()=>patch({routines:routines.filter((_,j)=>j!==i)})}>Remover horário</button>
      </div>)}
    </section>
    <section className="grid gap-3 rounded border border-gold/30 p-3"><div className={sectionTitle}>Relações pessoais<button type="button" className={button} disabled={!actors.length} onClick={()=>patch({relations:[...relations,{targetId:actors[0]?.id??'',kind:'Conhecido',trust:0,notes:''}]})}>Adicionar relação</button></div>
      {relations.map((row,i)=><div key={i} className="grid gap-2 rounded border border-line bg-night/60 p-3"><Field label="Outro NPC"><select className={input} value={row.targetId} onChange={e=>updateRelation(i,{targetId:e.target.value})}>{actors.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></Field><Field label="Tipo de vínculo"><input className={input} value={row.kind} onChange={e=>updateRelation(i,{kind:e.target.value})}/></Field><Field label="Confiança planejada (−100 a 100)"><input type="number" min={-100} max={100} className={input} value={row.trust} onChange={e=>updateRelation(i,{trust:Math.max(-100,Math.min(100,Number(e.target.value)))})}/></Field><Field label="História e consequências"><textarea rows={2} className={input} value={row.notes} onChange={e=>updateRelation(i,{notes:e.target.value})}/></Field><button className={button} type="button" onClick={()=>patch({relations:relations.filter((_,j)=>j!==i)})}>Remover relação</button></div>)}
    </section>
    <section className="grid gap-3 rounded border border-gold/30 p-3"><div className={sectionTitle}>Objetivos e marcos<button type="button" className={button} onClick={()=>patch({goals:[...goals,{title:'',milestones:[],shareWithActor:false}]})}>Adicionar objetivo</button></div>
      {goals.map((row,i)=><div key={i} className="grid gap-2 rounded border border-line bg-night/60 p-3"><Field label="Objetivo pessoal"><input className={input} value={row.title} onChange={e=>updateGoal(i,{title:e.target.value})}/></Field><label className="flex gap-2 text-sm"><input type="checkbox" checked={row.shareWithActor} onChange={e=>updateGoal(i,{shareWithActor:e.target.checked})}/>Autorizar objetivo no contexto desse NPC</label>
      {row.milestones.map((m,j)=><div key={j} className="grid gap-2 rounded border border-line p-2"><Field label="Evento do marco"><select className={input} value={m.eventId} onChange={e=>updateGoal(i,{milestones:row.milestones.map((x,k)=>j===k?{...x,eventId:e.target.value}:x)})}>{events.map(e=><option key={e.id} value={e.id}>{e.name}</option>)}</select></Field><Field label="Descrição do marco"><input className={input} value={m.label} onChange={e=>updateGoal(i,{milestones:row.milestones.map((x,k)=>j===k?{...x,label:e.target.value}:x)})}/></Field><button type="button" className={button} onClick={()=>updateGoal(i,{milestones:row.milestones.filter((_,k)=>k!==j)})}>Remover marco</button></div>)}
      <button type="button" className={button} disabled={!events.length} onClick={()=>updateGoal(i,{milestones:[...row.milestones,{eventId:events[0]?.id??'',label:''}]})}>Vincular marco a evento</button><button type="button" className={button} onClick={()=>patch({goals:goals.filter((_,j)=>j!==i)})}>Remover objetivo</button></div>)}
    </section>
  </div>
}
function validation(r:Resource):string {
  const health=r.fields?.health,max=r.fields?.maxHealth
  if(typeof health==='number'&&typeof max==='number'&&(health>max||max<1))return 'Na ficha de combate, a saúde atual não pode superar a máxima, que deve ser positiva.'
  const segments:{start:number;end:number}[]=[]
  const mins=(v:string)=>{const [h,m]=v.split(':').map(Number);return h*60+m}
  for(const row of r.routines??[]) {
    const start=mins(row.start),end=mins(row.end)
    if(!row.start||!row.end||start===end||!row.activity.trim()||!row.sceneId)return 'Complete os horários, locais e atividades da rotina.'
    const intervals=start<end?[{start,end}]:[{start,end:1440},{start:0,end}]
    for(const a of intervals) {if(segments.some(b=>a.start<b.end&&b.start<a.end))return 'Os horários da rotina não podem se sobrepor.';segments.push(a)}
  }
  return ''
}
function AudioPicker({value,onChange}:{value?:string;onChange:(v?:string)=>void}){
  const [tracks,setTracks]=useState<AudioRecord[]>([]),[busy,setBusy]=useState(false),[status,setStatus]=useState(''),[preview,setPreview]=useState<string>()
  useEffect(()=>{void listAudio().then(setTracks).catch(e=>setStatus(e.message))},[])
  useEffect(()=>()=>{if(preview)URL.revokeObjectURL(preview)},[preview])
  return <div className="space-y-2 rounded border border-line p-3">
    <Field label="Faixa de áudio cadastrada"><select className={input} value={value??''} onChange={e=>{onChange(e.target.value||undefined);setPreview(undefined)}}><option value="">Nenhum arquivo</option>{tracks.map(t=><option key={t.id} value={t.id}>{t.label} ({Math.round(t.size/1024)} KB)</option>)}</select></Field>
    <Field label="Enviar áudio (MP3, WAV, OGG, FLAC, M4A até 24 MB)"><input className="w-full text-xs" type="file" accept="audio/*,.mp3,.wav,.ogg,.flac,.m4a" disabled={busy} onChange={async e=>{const file=e.target.files?.[0];e.target.value='';if(!file)return;setBusy(true);setStatus('Registrando áudio…');try{const track=await uploadAudio(file);setTracks(t=>[...t.filter(x=>x.id!==track.id),track]);onChange(track.id);setPreview(undefined);setStatus('Áudio registrado.')}catch(err){setStatus((err as Error).message)}finally{setBusy(false)}}}/></Field>
    {value&&<button type="button" className={button} onClick={async()=>{try{setPreview(URL.createObjectURL(await fetchAudio(value)));setStatus('Prévia carregada.')}catch(e){setStatus((e as Error).message)}}}>Ouvir prévia</button>}{preview&&<audio key={preview} className="w-full" controls src={preview}/>}
    {status&&<p role="status" className="text-xs text-gold">{status}</p>}
  </div>
}
function VideoPicker({label,value,onChange,freeAspect=false}:{label:string;value?:string;onChange:(url?:string)=>void;freeAspect?:boolean}){
 const [busy,setBusy]=useState(false),[status,setStatus]=useState('')
 return <div className="grid gap-2 rounded border border-line p-3"><strong className="text-sm">{label}</strong>{value&&<video className="w-full max-h-36 bg-black object-contain" src={value} muted controls playsInline preload="metadata"/>}<input aria-label={label} type="file" accept="video/mp4,video/webm,.mp4,.webm" disabled={busy} onChange={async e=>{const file=e.target.files?.[0];e.target.value='';if(!file)return;setBusy(true);setStatus('Enviando…');try{if(file.size>64*1024*1024)throw Error('Vídeo deve ter até 64 MB.');await validateStageVideo(file,freeAspect);onChange(await uploadVideo(file));setStatus('Vídeo registrado. Salve a cena.')}catch(e){setStatus((e as Error).message)}finally{setBusy(false)}}}/>{value&&<button className={button} type="button" onClick={()=>onChange(undefined)}>Usar imagem estática</button>}{status&&<span role="status" className="text-xs text-gold">{status}</span>}</div>
}
function Environment({r,resources,patch}:{r:Resource;resources:Resource[];patch:(p:Partial<Resource>)=>void}){
  const env=r.environment??{},tracks=resources.filter(x=>x.category==='Sons e músicas'&&x.audioId),npcs=resources.filter(x=>['NPCs','Inimigos e criaturas','Companheiros'].includes(x.category))
  const update=(p:Partial<typeof env>)=>patch({environment:{...env,...p}})
  return <div className="grid gap-4">
    <div className="grid gap-3 sm:grid-cols-2"><Field label="Tipo de apresentação"><select className={input} value={r.presentationKind??"both"} onChange={e=>patch({presentationKind:e.target.value as Resource["presentationKind"]})}><option value="both">Cena e mapa</option><option value="map">Somente mapa (projetor)</option><option value="scene">Somente cena (TV)</option></select></Field>{supportsMap(r)&&<Field label="Escala do mapa"><select className={input} value={mapScopeOf(r)} onChange={e=>patch({mapScope:e.target.value as Resource["mapScope"]})}>{Object.entries(mapScopes).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></Field>}<Field label="Mapa superior"><select className={input} value={r.parentSceneId??''} onChange={e=>patch({parentSceneId:e.target.value||undefined})}><option value="">Nível principal</option>{allowedSceneParents(resources.filter(x=>x.category==='Cenas e mapas'&&supportsMap(x)),r.id).map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>{supportsMap(r)&&<Field label="Andar / nível (opcional)"><input className={input} placeholder="Ex.: Térreo, 1º andar, Subsolo" value={r.mapFloor??""} onChange={e=>patch({mapFloor:e.target.value||undefined})}/></Field>}<Field label="Transição ao publicar"><select className={input} value={env.transition??'cut'} onChange={e=>update({transition:e.target.value as keyof typeof transitionLabels})}>{Object.entries(transitionLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field></div>
    <div className="grid gap-3 sm:grid-cols-2">{supportsScene(r)&&<ImageCrop label="Cenário para TV" value={r.background} aspect={STAGE_ASPECT} maxWidth={STAGE_WIDTH} hint={STAGE_LABEL} onChange={background=>patch({background})}/>} {supportsMap(r)&&<MapImagePicker value={r.map} meta={r.mapDimensions} change={result=>patch({map:result?.url,mapDimensions:result?{width:result.width,height:result.height}:undefined})}/>}</div>
    <section className="grid gap-3 rounded border border-line p-3"><h3 className="font-display text-xl font-bold">Movimento e atmosfera</h3><p className="text-xs text-mist">TV: 16:9. Projetor: proporção livre. MP4 (H.264) ou WebM (VP9) até 64 MB, loop com câmera fixa e sem áudio. Use uma imagem estática no mesmo enquadramento.</p><div className="grid gap-3 sm:grid-cols-2">{supportsScene(r)&&<VideoPicker label="Vídeo da cena (TV)" value={r.backgroundVideo} onChange={backgroundVideo=>patch({backgroundVideo})}/>} {supportsMap(r)&&<VideoPicker freeAspect label="Vídeo do mapa (projetor)" value={r.mapVideo} onChange={mapVideo=>patch({mapVideo})}/>}</div>{supportsScene(r)&&<><h4 className="text-gold text-sm">TV</h4><StageControls value={visualProfile(env.tvVisual)} onChange={tvVisual=>update({tvVisual})}/></>}{supportsMap(r)&&<><h4 className="text-gold text-sm">Projetor</h4><StageControls map value={visualProfile(env.mapVisual)} onChange={mapVisual=>update({mapVisual})}/></>}</section>
    {supportsScene(r)&&<><section className="rounded border border-line p-3"><h3 className="mb-3 font-display text-xl font-bold">Direção sonora</h3><div className="grid gap-3">{([['backgroundTrack','Música de fundo (loop)'],['ambientTrack','Som ambiente (loop)'],['entryTrack','Música de entrada'],['exitTrack','Música de saída']] as const).map(([key,label])=><Field key={key} label={label}><select className={input} value={env[key]??''} onChange={e=>update({[key]:e.target.value||undefined})}><option value="">Sem música</option>{tracks.map(t=><option key={t.id} value={t.id}>{t.code} · {t.name}</option>)}</select></Field>)}{!tracks.length&&<p className="text-xs text-mist">Adicione arquivos em Sons e músicas para vincular aqui.</p>}{tracks.length>0&&<fieldset className="grid gap-2 rounded border border-line p-2"><legend className="px-1 text-sm text-gold">Efeitos rápidos do mixer</legend><div className="grid max-h-36 gap-2 overflow-auto">{tracks.map(t=><label key={t.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={(env.effectTracks??[]).includes(t.id)} onChange={e=>update({effectTracks:e.target.checked?[...(env.effectTracks??[]),t.id]:(env.effectTracks??[]).filter(id=>id!==t.id)})}/>{t.name}</label>)}</div></fieldset>}</div></section>
    <section className="rounded border border-line p-3"><h3 className="mb-3 font-display text-xl font-bold">Iluminação da cena</h3><div className="grid grid-cols-2 items-end gap-3"><Field label="Cor da fita LED"><input className="h-11 w-full rounded border border-line" type="color" value={env.ledColor??'#e4bc70'} onChange={e=>update({ledColor:e.target.value})}/></Field><Field label={'Intensidade: '+(env.brightness??70)+'%'}><input type="range" min={0} max={100} value={env.brightness??70} onChange={e=>update({brightness:Number(e.target.value)})}/></Field></div><p className="mt-2 text-xs text-mist">Perfil salvo; controlador físico ainda não conectado.</p></section>
    <fieldset className="rounded border border-line p-3"><legend className="px-1 font-display text-xl font-bold">Personagens que aparecem na entrada</legend><div className="grid max-h-40 gap-2 overflow-auto">{npcs.map(n=><label key={n.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={(env.npcIds??[]).includes(n.id)} onChange={e=>update({npcIds:e.target.checked?[...(env.npcIds??[]),n.id]:(env.npcIds??[]).filter(x=>x!==n.id)})}/>{n.art&&<img src={n.art} className="size-9 rounded object-cover" alt=""/>}{n.name}</label>)}{!npcs.length&&<p className="text-sm text-mist">Cadastre personagens antes de selecionar o elenco.</p>}</div><p className="mt-2 text-xs text-gold">Somente os selecionados são exibidos quando o mestre publica a cena.</p></fieldset></>}
  </div>
}
export default function CatalogEditor({resource,categories,resources,onSave}:{resource:Resource;categories:string[];resources:Resource[];onSave:(r:Resource)=>void}){
  const [r,set]=useState(resource),[tab,setTab]=useState('Identificação'),[error,setError]=useState('')
  const patch=(p:Partial<Resource>)=>set(old=>({...old,...p}))
  const field=(key:string,value:DataField)=>set(old=>({...old,fields:{...old.fields,[key]:value}}))
  const sections=sectionsFor(r.category)
  const extra=r.category==='Cenas e mapas'?['Ambiente e saídas']:['NPCs','Inimigos e criaturas','Companheiros'].includes(r.category)?['Aparências']:r.category==='Sons e músicas'?['Arquivo de áudio']:['Imagem']
  const active=sections.find(s=>s.name===tab)
  return <form className="grid gap-4" onSubmit={e=>{e.preventDefault();if(!r.name.trim()){setTab('Identificação');return}const issue=validation(r);if(issue){setError(issue);return}onSave({...r,name:r.name.trim()})}}>
    <div className="border-b border-line pb-3"><p className="mb-2 text-xs text-gold">{r.code??'Código gerado ao salvar'} · {r.category}</p><div className="flex flex-wrap gap-1" aria-label="Painéis de cadastro">{['Identificação',...extra,...sections.map(s=>s.name)].map(t=><button type="button" key={t} aria-pressed={tab===t} onClick={()=>setTab(t)} className={button+(tab===t?' !bg-[#554229] !border-gold !text-gold':'')}>{t}</button>)}</div></div>
    {tab==='Identificação'&&<><Field label="Nome"><input className={input} required value={r.name} onChange={e=>patch({name:e.target.value})}/></Field><Field label="Categoria"><select className={input} value={r.category} onChange={e=>{if(r.code)return;patch({category:e.target.value,fields:{},environment:undefined,stock:undefined,expressions:undefined,audioId:undefined})}} disabled={!!r.code}>{categories.map(c=><option key={c}>{c}</option>)}</select></Field><Field label="Descrição / resumo privado"><textarea className={input} rows={4} value={r.description} onChange={e=>patch({description:e.target.value})}/></Field></>}
    {tab==='Ambiente e saídas'&&<Environment r={r} resources={resources} patch={patch}/>}
    {tab==='Imagem'&&<ImageCrop label="Imagem do recurso" preserveAlpha value={r.art} aspect={1} onChange={art=>patch({art})}/>}
    {tab==='Aparências'&&<><ImageCrop label="Retrato principal do personagem" preserveAlpha value={r.art} aspect={3/4} maxWidth={PORTRAIT_MAX_EDGE} hint="3:4 · fundo transparente · corpo inteiro" onChange={art=>patch({art})}/><div className="grid gap-3">{(r.expressions??[]).map((ex,i)=><div key={i} className="rounded border border-line p-3"><Field label="Expressão ou aparência alternativa"><input className={input} value={ex.name} onChange={e=>patch({expressions:r.expressions!.map((x,j)=>j===i?{...x,name:e.target.value}:x)})}/></Field><ImageCrop label="Imagem da expressão" preserveAlpha value={ex.art||undefined} aspect={3/4} maxWidth={PORTRAIT_MAX_EDGE} hint="Mesmo enquadramento do retrato principal" onChange={art=>patch({expressions:r.expressions!.map((x,j)=>j===i?{...x,art:art??''}:x)})}/><button type="button" className={button} onClick={()=>patch({expressions:r.expressions!.filter((_,j)=>j!==i)})}>Remover expressão</button></div>)}</div><button type="button" className={button} onClick={()=>patch({expressions:[...(r.expressions??[]),{name:'',art:''}]})}>Adicionar expressão</button></>}
    {tab==='Arquivo de áudio'&&<><AudioPicker value={r.audioId} onChange={audioId=>patch({audioId})}/><ImageCrop label="Capa da faixa (opcional)" value={r.art} onChange={art=>patch({art})}/></>}
    {active&&<><h3 className="font-display text-2xl">{active.name}</h3><div className="grid gap-3">{active.fields.map(f=><ValueField key={f.key} field={f} value={r.fields?.[f.key]} change={v=>field(f.key,v)} resources={resources} resourceId={r.id}/>)}</div>{tab==='Mundo vivo'&&<NpcLife r={r} resources={resources} patch={patch}/>} {tab==='Comércio'&&r.fields?.merchant===true&&<StockEditor r={r} resources={resources} change={stock=>patch({stock})}/>}</>}
    {!r.name.trim()&&tab!=='Identificação'&&<button type="button" className={button} onClick={()=>setTab('Identificação')}>Preencha o nome antes de salvar</button>}
    {error&&<p role="alert" className="text-sm text-[#ffb9a7]">{error}</p>}
    <button type="submit" className={primary} disabled={!r.name.trim()}>Salvar {r.category==='NPCs'?'NPC':r.category==='Cenas e mapas'?'cena':'recurso'}</button>
  </form>
}
