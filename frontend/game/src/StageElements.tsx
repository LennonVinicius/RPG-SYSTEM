import {useRef,useState,type DragEvent,type PointerEvent} from 'react'
import type {Campaign} from './game'
export type StageElement={id:string;sourceId:string;x:number;y:number;size:number;rotation:number;visible:boolean}
export type StageAsset={id:string;name:string;art?:string;kind:string}
export type StageComposition={items:StageElement[];assets:StageAsset[]}
const mime='application/x-bebox-element'
const clamp=(n:number,min:number,max:number)=>Math.max(min,Math.min(max,n))
export function stageAssets(c:Campaign):StageAsset[]{
 const categories=['NPCs','Inimigos e criaturas','Companheiros','Objetos','Itens','Armas','Poções','Rituais','Documentos','Equipamentos','Ingredientes']
 return [...c.resources.filter(r=>categories.includes(r.category)||!!r.art&&!['Cenas e mapas','Sons e músicas'].includes(r.category)).map(r=>({id:r.id,name:r.name,art:r.art,kind:r.category})),...c.heroes.map(h=>({id:'hero:'+h.id,name:h.name,art:h.art,kind:'Heróis'}))]
}
export function composition(items:StageElement[],assets:StageAsset[],publicOnly=false):StageComposition{
 const filtered=items.filter(i=>(!publicOnly||i.visible)&&assets.some(a=>a.id===i.sourceId))
 return {items:filtered,assets:assets.filter(a=>filtered.some(i=>i.sourceId===a.id))}
}
export function ElementPanel({assets,items,selected,select,add,change,save,publish,map}:{assets:StageAsset[];items:StageElement[];selected:string;select:(id:string)=>void;add:(id:string,x:number,y:number)=>void;change:(items:StageElement[])=>void;save:()=>void;publish:()=>void;map:boolean}){
 const [search,setSearch]=useState(''),[category,setCategory]=useState('all')
 const visible=assets.filter(a=>(category==='all'||a.kind===category)&&(a.name+' '+a.kind).toLocaleLowerCase().includes(search.toLocaleLowerCase()))
 const item=items.find(i=>i.id===selected),asset=item&&assets.find(a=>a.id===item.sourceId)
 const patch=(v:Partial<StageElement>)=>change(items.map(i=>i.id===selected?{...i,...v}:i))
 const reorder=(front:boolean)=>{if(!item)return;const rest=items.filter(i=>i.id!==item.id);change(front?[...rest,item]:[item,...rest])}
 return <div className="director-panel-body element-panel">
  <input className="director-input" aria-label="Pesquisar elementos" placeholder="Pesquisar elementos…" value={search} onChange={e=>setSearch(e.target.value)}/>
  <select className="director-input" aria-label="Categoria dos elementos" value={category} onChange={e=>setCategory(e.target.value)}><option value="all">Todas as categorias</option>{[...new Set(assets.map(a=>a.kind))].map(k=><option key={k}>{k}</option>)}</select>
  <small className="element-hint">Arraste para o palco ou use +. As alterações ficam na prévia até publicar.</small>
  <div className="element-library">{visible.map(a=><div key={a.id} className="element-card" draggable={items.length<60} onDragStart={e=>{e.dataTransfer.setData(mime,a.id);e.dataTransfer.effectAllowed='copy'}} aria-label={'Arrastar '+a.name}>
   {a.art?<img src={a.art} alt="" draggable={false}/>:<span className="element-placeholder">{a.name.slice(0,2).toUpperCase()}</span>}<span><strong>{a.name}</strong><small>{a.kind}</small></span><button type="button" disabled={items.length>=60} className="director-secondary" aria-label={'Adicionar '+a.name} onClick={()=>add(a.id,50,50)}>+</button></div>)}
   {!visible.length&&<p className="text-xs text-mist">Nenhum elemento encontrado.</p>}
  </div>
  <div className="element-inspector"><label>Em {map?'mapa':'cena'} ({items.length}/60)<select className="director-input" aria-label="Elemento selecionado" value={item?.id??''} onChange={e=>select(e.target.value)}><option value="">Selecionar elemento</option>{items.map((i,n)=><option value={i.id} key={i.id}>{assets.find(a=>a.id===i.sourceId)?.name??'Removido'} · {n+1}</option>)}</select></label>
   {item&&<><div className="element-selected-name">{asset?.name??'Elemento'}</div><label>Tamanho {item.size.toFixed(1)}%<input type="range" aria-label="Tamanho do elemento" min=".5" max="70" step=".5" value={item.size} onChange={e=>patch({size:+e.target.value})}/></label><label>Rotação {item.rotation}°<input type="range" aria-label="Rotação do elemento" min="0" max="360" step="5" value={item.rotation} onChange={e=>patch({rotation:+e.target.value})}/></label>
    <div className="element-inspector-buttons"><button type="button" className="director-secondary" aria-pressed={item.visible} onClick={()=>patch({visible:!item.visible})}>{item.visible?'Ocultar':'Mostrar'}</button><button type="button" className="director-secondary" onClick={()=>reorder(true)}>Frente</button><button type="button" className="director-secondary" onClick={()=>reorder(false)}>Fundo</button><button type="button" className="director-secondary" onClick={()=>{change(items.filter(i=>i.id!==item.id));select('')}}>Remover</button></div></>}
  </div>
  <div className="element-actions"><button type="button" className="director-secondary" onClick={save}>Salvar como padrão</button><button type="button" className="director-primary" onClick={publish}>Publicar {map?'mapa':'cena'}</button></div>
 </div>
}
export function StageElements({data,edit=false,map=false,selected,select,add,move}:{data?:StageComposition;edit?:boolean;map?:boolean;selected?:string;select?:(id:string)=>void;add?:(id:string,x:number,y:number)=>void;move?:(id:string,x:number,y:number)=>void}){
 const root=useRef<HTMLDivElement>(null),drag=useRef<{id:string;dx:number;dy:number;x:number;y:number}|null>(null)
 const [preview,setPreview]=useState<{id:string;x:number;y:number}>(),[over,setOver]=useState(false)
 const coords=(x:number,y:number)=>{const b=root.current?.getBoundingClientRect();return b&&b.width>0&&b.height>0?{x:clamp((x-b.left)/b.width*100,0,100),y:clamp((y-b.top)/b.height*100,0,100)}:undefined}
 function drop(e:DragEvent){if(!edit||!e.dataTransfer.types.includes(mime))return;e.preventDefault();e.stopPropagation();setOver(false);const p=coords(e.clientX,e.clientY);if(p)add?.(e.dataTransfer.getData(mime),p.x,p.y)}
 function begin(e:PointerEvent<HTMLButtonElement>,i:StageElement){if(e.button!==0)return;const p=coords(e.clientX,e.clientY);if(!p)return;e.stopPropagation();select?.(i.id);drag.current={id:i.id,dx:p.x-i.x,dy:p.y-i.y,x:i.x,y:i.y};e.currentTarget.setPointerCapture(e.pointerId)}
 function moving(e:PointerEvent<HTMLButtonElement>){const d=drag.current,p=coords(e.clientX,e.clientY);if(!d||!p)return;d.x=clamp(p.x-d.dx,0,100);d.y=clamp(p.y-d.dy,0,100);setPreview({id:d.id,x:d.x,y:d.y})}
 function finish(){const d=drag.current;if(d)move?.(d.id,d.x,d.y);drag.current=null;setPreview(undefined)}
 if(!edit&&!data?.items.length)return null
 return <div ref={root} className={'stage-elements '+(map?'map-elements':'scene-elements')+(edit?' editing-elements':'')+(over?' drag-over':'')} aria-label={map?'Elementos do mapa':'Elementos da cena'} onDragOver={edit?e=>{if(e.dataTransfer.types.includes(mime)){e.preventDefault();e.dataTransfer.dropEffect='copy';setOver(true)}}:undefined} onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node))setOver(false)}} onDrop={drop}>
 {data?.items.filter(i=>i.visible||edit).map(i=>{const a=data.assets.find(a=>a.id===i.sourceId);if(!a)return null;const pos=preview?.id===i.id?preview:i;const style={left:pos.x+'%',top:pos.y+'%',width:i.size+'%',transform:'translate(-50%,-50%) rotate('+i.rotation+'deg)',opacity:i.visible?1:.45}
 const content=a.art?<img src={a.art} alt={a.name} draggable={false}/>:<span className="element-placeholder">{a.name.slice(0,2).toUpperCase()}</span>
 return edit?<button type="button" key={i.id} data-stage-element={i.id} className={'stage-element '+(selected===i.id?'selected-element':'')+(!i.visible?' hidden-element':'')} style={style} aria-label={'Mover '+a.name} title={a.name} onPointerDown={e=>begin(e,i)} onPointerMove={moving} onPointerUp={finish} onPointerCancel={()=>{drag.current=null;setPreview(undefined)}} onLostPointerCapture={()=>{drag.current=null;setPreview(undefined)}} onClick={()=>select?.(i.id)} onKeyDown={e=>{const delta:Record<string,number[]>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};const d=delta[e.key];if(d){e.preventDefault();move?.(i.id,clamp(i.x+d[0],0,100),clamp(i.y+d[1],0,100))}}}>{content}</button>:<div key={i.id} data-stage-element={i.id} className="stage-element" style={style}>{content}</div>})}
 </div>
}
