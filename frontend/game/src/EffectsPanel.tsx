import {useEffect,useState} from 'react'
import type {Actor,Fight} from './sessionEngine'
import {Portrait} from './CombatHud'
import HudDialog from './HudDialog'
export type EffectCommand={actor_id:string;condition:string;duration:'turns'|'combat_end'|'remove';turns?:number}
export default function EffectsPanel({actors,fight,hero,art,disabled,onCommand}:{actors:Actor[];fight:Fight;hero:string;art:(a:Actor)=>string|undefined;disabled:boolean;onCommand:(command:EffectCommand)=>Promise<boolean>}){
 const participants=fight.order.map(p=>actors.find(a=>a.id===p.actor_id)).filter((a):a is Actor=>!!a?.sheet)
 const [target,setTarget]=useState(hero),[name,setName]=useState(''),[duration,setDuration]=useState<'turns'|'combat_end'>('turns'),[turns,setTurns]=useState(1),[adding,setAdding]=useState(false),[error,setError]=useState('')
 useEffect(()=>{setTarget(hero)},[hero])
 const selected=participants.find(a=>a.id===target)??participants[0]
 const current=fight.order[fight.index]?.actor_id
 const conditions=selected?.sheet?.conditions??[]
 const valid=!!selected&&!!name.trim()&&!conditions.includes(name.trim())&&(duration!=='turns'||Number.isInteger(turns)&&turns>=1&&turns<=100)
 function open(){setName('');setTurns(1);setDuration('turns');setError('');setAdding(true)}
 async function apply(){if(disabled||!valid||!selected)return;setError('');try{if(await onCommand({actor_id:selected.id,condition:name.trim(),duration,turns:duration==='turns'?turns:undefined}))setAdding(false);else setError('Estado não confirmado. Tente novamente.')}catch(e){setError(e instanceof Error?e.message:'Não foi possível aplicar o estado.')}}
 async function remove(condition:string){if(!selected||disabled)return;setError('');try{await onCommand({actor_id:selected.id,condition,duration:'remove'})}catch(e){setError(e instanceof Error?e.message:'Não foi possível remover o estado.')}}
 return <section className="effects-hud redesigned">
  <div className="effect-roster" role="group" aria-label="Alvo do estado">{participants.map(a=><button className={'effect-actor '+(a.id===selected?.id?'chosen':'')} type="button" key={a.id} disabled={disabled} onClick={()=>{setTarget(a.id);setError('')}} aria-pressed={a.id===selected?.id}><Portrait actor={a} art={art}/><span><strong>{a.name}</strong><small>{a.sheet!.conditions.length} {a.sheet!.conditions.length===1?'estado':'estados'}{a.id===current?' · Turno':''}</small></span></button>)}</div>
  {selected&&<div className="effect-detail"><div className="effect-profile"><Portrait actor={selected} art={art}/><div><h3>{selected.name}</h3><p>{selected.sheet?.hp}/{selected.sheet?.max_hp} PV · {selected.sheet?.hero_points} PH</p></div></div><div className="effect-active">
   <div className="effect-heading"><strong>Estados ativos</strong><button className="hud-main" onClick={open} disabled={disabled}>+ Adicionar estado</button></div>
   <div className="effects-tags">{conditions.map(condition=>{const timed=fight.timed_conditions?.find(e=>e.actor_id===selected.id&&e.condition===condition);return <div className="effects-tag" key={condition}><span className="condition-mark" aria-hidden="true">✦</span><span><strong>{condition}</strong><small>{timed?timed.remaining_turns===null?'Até o fim do combate':timed.remaining_turns===1?'1 turno próprio':timed.remaining_turns+' turnos próprios':'Até remoção manual'}</small></span><button type="button" disabled={disabled} aria-label={'Remover '+condition} onClick={()=>void remove(condition)}>×</button></div>})}{!conditions.length&&<p className="effect-empty"><span aria-hidden="true">✓</span> Nenhum estado ativo</p>}</div>
  </div></div>}
  {error&&!adding&&<p role="alert" className="hud-warning">{error}</p>}
  {adding&&selected&&<HudDialog title="Adicionar estado" subtitle={'Alvo: '+selected.name} disabled={disabled} onClose={()=>setAdding(false)}>
   <form className="effect-form" onSubmit={e=>{e.preventDefault();void apply()}}>
    <div className="task-actor"><Portrait actor={selected} art={art}/><div><strong>{selected.name}</strong><p>{selected.sheet?.hp}/{selected.sheet?.max_hp} PV · {conditions.length} estados ativos</p></div></div>
    <label className="task-field">Nome do estado<input aria-label="Nome do estado" maxLength={40} autoFocus placeholder="Ex.: Aturdido" value={name} onChange={e=>setName(e.target.value)}/></label>
    <fieldset className="task-duration"><legend>Quando termina?</legend><div className="duration-options"><button type="button" aria-pressed={duration==='turns'} onClick={()=>setDuration('turns')}><strong>Por turnos</strong><small>Turnos do próprio alvo</small></button><button type="button" aria-pressed={duration==='combat_end'} onClick={()=>setDuration('combat_end')}><strong>Fim do combate</strong><small>Até o encontro acabar</small></button></div></fieldset>
    {duration==='turns'&&<div className="turn-counter"><label htmlFor="effect-turns">Duração</label><div><button type="button" className="stepper" aria-label="Diminuir turnos" disabled={turns<=1} onClick={()=>setTurns(v=>Math.max(1,v-1))}>−</button><input id="effect-turns" aria-label="Turnos do estado" type="number" min={1} max={100} value={turns} onChange={e=>setTurns(+e.target.value)}/><button type="button" className="stepper" aria-label="Aumentar turnos" disabled={turns>=100} onClick={()=>setTurns(v=>Math.min(100,v+1))}>+</button><span>turno(s)</span></div></div>}
    <p className="task-hint">Registre o efeito já arbitrado. O sistema controla a duração, mas não altera dados nem consome itens ou PH.</p>
    {name.trim()&&conditions.includes(name.trim())&&<p className="hud-warning">Este estado já está ativo.</p>}
    {error&&<p className="hud-warning" role="alert">{error}</p>}
    <div className="task-actions"><button type="button" className="hud-secondary" onClick={()=>setAdding(false)} disabled={disabled}>Cancelar</button><button className="hud-main" disabled={disabled||!valid}>Aplicar estado</button></div>
   </form>
  </HudDialog>}
 </section>
}
