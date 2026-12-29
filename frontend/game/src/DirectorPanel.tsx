import {useState} from 'react'
import type {Campaign,Resource,CastCue,PublicCharacter} from './game'

type Character={id:string;name:string;art?:string;kind:string;expressions?:{name:string;art:string}[]}
export function characterLibrary(c:Campaign):Character[]{
 return [...c.resources.filter(r=>['NPCs','Inimigos e criaturas','Companheiros'].includes(r.category)).map(r=>({id:r.id,name:r.name,art:r.art,kind:r.category==='NPCs'?'NPC':r.category==='Companheiros'?'Companheiro':'Criatura',expressions:r.expressions})),...c.heroes.map(h=>({id:'hero:'+h.id,name:h.name,art:h.art,kind:'Herói'}))]
}
export function resolveCast(library:Character[],cues:CastCue[]):PublicCharacter[]{
 return cues.flatMap(cue=>{const character=library.find(c=>c.id===cue.id);if(!character)return [];return [{name:character.name,art:(cue.expression!==undefined?character.expressions?.[cue.expression]?.art:undefined)||character.art}]})
}
export function SceneCast({characters}:{characters:PublicCharacter[]}){
 if(!characters.length)return null
 return <div className="scene-cast" aria-label="Personagens em cena">{characters.map((character,i)=><figure key={i} className="scene-cast-figure">{character.art?<img src={character.art} alt={character.name} draggable={false}/>:<div className="cast-silhouette" aria-hidden="true">♙</div>}<figcaption>{character.name}</figcaption></figure>)}</div>
}
export function CastPanel({characters,cues,onChange,onApply,live}:{characters:Character[];cues:CastCue[];onChange:(cues:CastCue[])=>void;onApply:()=>void;live:boolean}){
 const [search,setSearch]=useState('')
 const visible=characters.filter(c=>(c.name+' '+c.kind).toLocaleLowerCase().includes(search.toLocaleLowerCase()))
 const update=(id:string,expression?:number)=>onChange(cues.map(x=>x.id===id?{id,expression}:x))
 return <div className="director-panel-body cast-panel">
  <div className="cast-status"><span className={live?'live-dot':'preview-dot'}/>{live?'Cena publicada na TV':'Preparação privada'}<span className="cast-count">{cues.length} em cena</span></div>
  <input aria-label="Pesquisar personagens" className="director-input" placeholder="Pesquisar personagens…" value={search} onChange={e=>setSearch(e.target.value)}/>
  <div className="cast-list">{visible.map(c=>{const cue=cues.find(x=>x.id===c.id),expressions=c.expressions??[];const image=(cue?.expression!==undefined?expressions[cue.expression]?.art:undefined)||c.art;return <div className={'cast-row '+(cue?'on-stage':'')} key={c.id}>
   <div className="cast-row-main">{image?<img src={image} alt=""/>:<span className="cast-avatar">♙</span>}<div className="cast-row-name"><strong>{c.name}</strong><small>{c.kind}</small></div><button className="cast-toggle" aria-pressed={!!cue} aria-label={(cue?'Retirar ':'Colocar ')+c.name+(cue?' da cena':' em cena')} onClick={()=>onChange(cue?cues.filter(x=>x.id!==c.id):[...cues,{id:c.id}])}>{cue?'Retirar':'Entrar'}</button></div>
   {cue&&expressions.length>0&&<label className="cast-expression">Aparência<select aria-label={'Aparência de '+c.name} value={cue.expression??''} onChange={e=>update(c.id,e.target.value===''?undefined:Number(e.target.value))}><option value="">Principal</option>{expressions.map((ex,i)=><option key={i} value={i} disabled={!ex.art}>{ex.name||'Aparência '+(i+1)}</option>)}</select></label>}
  </div>})}{!visible.length&&<p className="text-sm text-mist">Nenhum personagem encontrado.</p>}</div>
  <div className="cast-actions"><button className="director-secondary" disabled={!cues.length} onClick={()=>onChange([])}>Retirar todos</button><button className="director-primary" onClick={onApply}>{live?'Atualizar elenco na TV':'Publicar cena na TV'}</button></div>
 </div>
}
export function ScriptPanel({scene,onSave}:{scene:Resource;onSave:(script:string)=>void}){
 const initial=typeof scene.fields?.script==='string'?scene.fields.script:''
 const [draft,setDraft]=useState(initial),[editing,setEditing]=useState(false)
 const details=[['Resumo da cena',scene.description],['Condições de acesso',scene.fields?.entryConditions],['Segredos do mestre',scene.fields?.privateNotes],['Condições de revelação',scene.fields?.reveal]]
 return <div className="director-panel-body script-panel">
  <div className="script-heading"><h3>{scene.name}</h3><button className="director-secondary" onClick={()=>{setDraft(initial);setEditing(v=>!v)}}>{editing?'Cancelar':'Editar roteiro'}</button></div>
  {editing?<><textarea aria-label="Roteiro da cena" className="director-input script-editor" rows={9} value={draft} onChange={e=>setDraft(e.target.value)}/><button className="director-primary" onClick={()=>{onSave(draft);setEditing(false)}}>Salvar roteiro</button></>:initial?<p className="script-text">{initial}</p>:<p className="text-sm text-mist">Nenhum roteiro cadastrado para esta cena.</p>}
  {details.filter(([,v])=>typeof v==='string'&&v.trim()).map(([name,value])=><section key={String(name)} className="script-detail"><h4>{name}</h4><p>{value}</p></section>)}
 </div>
}
