"use strict";
(() => {
 const el=id=>document.getElementById(id), form=el("editor"), fields=form.elements;
 const scalar=["name","species","occupation","public_description","speech_style","voice_description","private_notes"], arrays=["traits","goals","knowledge","expressions"];
 let session=null, rows=[], current=null, busy=false, dirty=false;
 try{session=JSON.parse(sessionStorage.getItem("bebox-live-session-v1"));}catch{}
 function status(s){el("status").textContent=s;}
 function controls(){for(const b of document.querySelectorAll("button"))b.disabled=busy||!session||((b.id==="duplicate"||b.id==="context")&&(!current||dirty));for(const f of fields)if(f.tagName!=="BUTTON")f.disabled=busy||!session;}
 async function api(path,method="GET",body){const r=await fetch("/api/v1/director/characters"+path,{method,headers:{Authorization:"Bearer "+session.master_token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",signal:AbortSignal.timeout(5000)});if(!r.ok)throw new Error(r.status===409?"Ficha alterada em outra janela. Reabra o editor.":"Operação não confirmada (HTTP "+r.status+").");return r.json();}
 function list(){el("list").replaceChildren();const q=el("search").value.toLowerCase();for(const r of rows.filter(r=>(r.name+" "+r.occupation).toLowerCase().includes(q))){const b=document.createElement("button");b.textContent=r.name+" · "+r.occupation;b.className="scene-button";b.setAttribute("aria-pressed",String(current?.id===r.id));b.onclick=()=>{if(!dirty||confirm("Descartar alterações não salvas?"))choose(r);};el("list").append(b);}controls();}
 function choose(r){current=r;dirty=false;for(const k of scalar)fields[k].value=r?.[k]||"";for(const k of arrays)fields[k].value=(r?.[k]||(k==="expressions"?["neutro"]:[])).join("\n");el("title").textContent=r?r.name:"Novo NPC";el("result").value="";list();}
 async function act(fn){if(busy||!session)return;busy=true;controls();try{await fn();}catch(e){status(e.message);}finally{busy=false;controls();}}
 async function reload(id){rows=await api("");choose(rows.find(r=>r.id===id)||null);}
 el("search").oninput=list;el("new").onclick=()=>{if(!dirty||confirm("Descartar alterações não salvas?"))choose(null);};form.oninput=()=>{dirty=true;el("result").value="";controls();};
 form.onsubmit=e=>{e.preventDefault();const body={};for(const k of scalar)body[k]=fields[k].value;for(const k of arrays)body[k]=fields[k].value.split("\n").map(x=>x.trim()).filter(Boolean);if(current)body.revision=current.revision;act(async()=>{const saved=await api(current?"/"+current.id:"",current?"PUT":"POST",body);await reload(saved.id);status("NPC salvo.");});};
 el("duplicate").onclick=()=>act(async()=>{const saved=await api("/"+current.id+"/duplicate","POST");await reload(saved.id);status("Cópia criada, sem notas e conhecimentos reservados.");});
 el("context").onclick=()=>act(async()=>{el("result").value="";const request=await api("/"+current.id+"/actor-context","POST",{player_line:el("player").value});el("result").value=JSON.stringify(request,null,2);status("Contexto preparado; IA não executada.");});
 if(session)act(async()=>{rows=await api("");choose(rows[0]||null);});else{status("Crie uma sessão no painel do mestre.");controls();}
})();
