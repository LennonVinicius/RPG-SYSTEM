"use strict";
(() => {
 const el=id=>document.getElementById(id), form=el("editor"), fields=form.elements;
 let session=null, rows=[], current=null, busy=false, dirty=false;
 try{session=JSON.parse(sessionStorage.getItem("bebox-live-session-v1"));}catch{}
 function status(s){el("status").textContent=s;}
 function controls(){for(const b of document.querySelectorAll("button"))b.disabled=busy||!session||(b.id==="duplicate"&&!current)||(b.hasAttribute("data-target")&&(!current||dirty));}
 async function api(path,method="GET",body){const r=await fetch("/api/v1/director/scenes"+path,{method,headers:{Authorization:"Bearer "+session.master_token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",signal:AbortSignal.timeout(5000)});if(!r.ok)throw new Error(r.status===409?"Modelo alterado em outra janela. Reabra o editor.":"Operação não confirmada (HTTP "+r.status+").");return r.json();}
 function list(){el("list").replaceChildren();const q=el("search").value.toLowerCase();for(const r of rows.filter(r=>(r.name+" "+r.region).toLowerCase().includes(q))){const b=document.createElement("button");b.textContent=r.name+" · "+r.region;b.className="scene-button";b.setAttribute("aria-pressed",String(current?.id===r.id));b.onclick=()=>{if(!dirty||confirm("Descartar alterações não salvas?"))choose(r);};el("list").append(b);}controls();}
 function choose(r){current=r;dirty=false;el("output-kind").value=r?.kind||"scene";for(const k of ["name","region","kind","art","npc","line"])fields[k].value=r?.[k]??({kind:"scene",art:"forest"}[k]||"");fields.items.value=r?.items.join("\n")||"";el("title").textContent=r?r.name:"Nova cena";list();}
 async function act(fn){if(busy||!session)return;busy=true;controls();try{await fn();}catch(e){status(e.message);}finally{busy=false;controls();}}
 async function reload(id){rows=await api("");choose(rows.find(r=>r.id===id)||null);}
 el("search").oninput=list;el("new").onclick=()=>{if(!dirty||confirm("Descartar alterações não salvas?"))choose(null);};form.oninput=()=>{dirty=true;controls();};
 form.onsubmit=e=>{e.preventDefault();act(async()=>{const body={};for(const k of ["name","region","kind","art","npc","line"])body[k]=fields[k].value;body.items=fields.items.value.split("\n").map(x=>x.trim()).filter(Boolean);if(current)body.revision=current.revision;const saved=await api(current?"/"+current.id:"",current?"PUT":"POST",body);await reload(saved.id);status("Modelo salvo.");});};
 el("duplicate").onclick=()=>{if(dirty&&!confirm("Duplicar somente a versão salva?"))return;act(async()=>{const saved=await api("/"+current.id+"/duplicate","POST");await reload(saved.id);status("Cópia criada.");});};
 for(const b of document.querySelectorAll("[data-target]"))b.onclick=()=>act(async()=>{await api("/"+current.id+"/publish","POST",{revision:current.revision,kind:el("output-kind").value,light:el("light").value,targets:b.dataset.target==="both"?["tv","projector"]:[b.dataset.target]});status("Publicação confirmada.");});
 if(session)act(async()=>{rows=await api("");choose(rows[0]||null);});else{status("Crie uma sessão no painel do mestre antes de abrir o editor.");controls();}
})();
