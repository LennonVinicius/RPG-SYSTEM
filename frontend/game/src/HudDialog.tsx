import {useEffect,useId,useRef,type ReactNode} from 'react'

/** Modal de tarefa do HUD. Não altera a composição da mesa nem publica conteúdo. */
export default function HudDialog({title,subtitle,children,onClose,disabled=false,wide=false}:{title:string;subtitle?:string;children:ReactNode;onClose:()=>void;disabled?:boolean;wide?:boolean}){
 const ref=useRef<HTMLDialogElement>(null),id=useId()
 useEffect(()=>{const el=ref.current;if(el&&!el.open)el.showModal();return()=>{if(el?.open)el.close()}},[])
 return <dialog ref={ref} className={'game-task-dialog '+(wide?'wide':'')} aria-labelledby={id} onCancel={e=>{e.preventDefault();if(!disabled)onClose()}}>
   <header className="game-task-title"><div><h2 id={id}>{title}</h2>{subtitle&&<p>{subtitle}</p>}</div><button className="task-close" type="button" aria-label="Fechar janela" disabled={disabled} onClick={onClose}>×</button></header>
   <div className="game-task-body">{children}</div>
 </dialog>
}
