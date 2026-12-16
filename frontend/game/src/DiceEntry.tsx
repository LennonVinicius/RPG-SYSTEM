import type {KeyboardEvent} from 'react'

const patterns:Record<number,number[]>={1:[4],2:[0,8],3:[0,4,8],4:[0,2,6,8],5:[0,2,4,6,8],6:[0,2,3,5,6,8]}
export function DieFace({face}:{face:number}){
 return <span className="die-face" aria-hidden="true">{Array.from({length:9},(_,i)=><i key={i} className={patterns[face]?.includes(i)?'pip':''}/>)}</span>
}
export function explosionCapacity(initial:number[],extra:number[]){
 return Math.max(0,initial.filter(x=>x===6).length+extra.filter(x=>x===6).length-extra.length)
}
export function validExplosions(initial:number[],extra:number[]){
 let available=initial.filter(x=>x===6).length
 for(const die of extra){if(available<=0)return false;available+=die===6?0:-1}
 return true
}
export default function DiceEntry({label,value,onChange,max=100,disabled=false,required}:{label:string;value:number[];onChange:(v:number[])=>void;max?:number;disabled?:boolean;required?:number}){
 const append=(n:number)=>{if(!disabled&&value.length<max)onChange([...value,n])}
 function keys(e:KeyboardEvent){if(e.altKey||e.ctrlKey||e.metaKey||disabled)return;if(/^[1-6]$/.test(e.key)){e.preventDefault();append(+e.key)}else if(e.key==='Backspace'){e.preventDefault();onChange(value.slice(0,-1))}}
 return <section className="dice-entry" aria-label={label} onKeyDown={keys}>
  <div className="dice-head"><strong>{label}</strong><span>{value.length}{required!==undefined?' / '+required:''} dados</span></div>
  <div className="dice-palette" role="group" aria-label={'Registrar '+label}>{[1,2,3,4,5,6].map(n=><button type="button" className="dice-key" key={n} disabled={disabled||value.length>=max} aria-label={label+': '+n} onClick={()=>append(n)}><DieFace face={n}/><span>{n}</span></button>)}</div>
  <div className="dice-record" aria-label={'Faces registradas: '+label}>{value.length?value.map((n,i)=><button key={i} type="button" disabled={disabled} className={'dice-chip '+(n===6?'six':'')} title={'Remover dado '+(i+1)} aria-label={'Remover '+label+' dado '+(i+1)+': '+n} onClick={()=>onChange(value.filter((_,idx)=>idx!==i))}><DieFace face={n}/><span>{n}</span></button>):<span className="text-mist text-xs">Clique nas faces ou digite 1–6 com foco nos dados.</span>}</div>
  <div className="dice-tools"><button type="button" disabled={disabled||!value.length} onClick={()=>onChange(value.slice(0,-1))}>Desfazer</button><button type="button" disabled={disabled||!value.length} onClick={()=>onChange([])}>Limpar</button></div>
 </section>
}
