"use strict";
(() => {
 const el=id=>document.getElementById(id), base="/api/v1/director";
 let session=null, npcs=[], scenes=[], busy=false;
 try{session=JSON.parse(sessionStorage.getItem("bebox-live-session-v1"));}catch{}
 const status=s=>el("status").textContent=s;
 function controls(){for(const x of document.querySelectorAll("button,select,textarea,input"))x.disabled=busy||!session;el("generate").disabled=busy||!session||!el("model").value||!el("npc").value||!el("player").value.trim();el("publish").disabled=busy||!session||!el("approved").checked||!el("draft").value.trim()||!el("npc").value||!el("scene").value;}
 async function api(path,method="GET",body,timeout=5000){const r=await fetch(base+path,{method,headers:{Authorization:"Bearer "+session.master_token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",signal:AbortSignal.timeout(timeout)});if(!r.ok){let detail;try{detail=(await r.json()).detail;}catch{}throw new Error(typeof detail==="string"?detail:"HTTP "+r.status);}return r.json();}
 function options(id,rows){const sel=el(id);sel.replaceChildren();for(const r of rows){const o=document.createElement("option");o.value=r.id;o.textContent=r.name;sel.append(o);}}
 async function act(fn){if(busy||!session)return;busy=true;controls();try{await fn();}catch(e){status("Operação não confirmada: "+e.message+". Você pode escrever manualmente.");}finally{busy=false;controls();}}
 async function detect(){const d=await api("/laboratory/models");options("model",d.installed.map(m=>({id:m,name:m})));el("provider").textContent=d.available?(d.installed.length?"Ollama disponível":"Nenhum modelo compatível instalado"):"Ollama indisponível";}
 function invalidate(){el("approved").checked=false;controls();}
 el("npc").onchange=()=>{el("draft").value="";el("metrics").textContent="";invalidate();};
 el("player").oninput=invalidate;el("draft").oninput=invalidate;el("scene").onchange=invalidate;el("target").onchange=invalidate;el("approved").onchange=controls;el("model").onchange=controls;
 el("detect").onclick=()=>act(detect);
 el("generate").onclick=()=>act(async()=>{el("approved").checked=false;el("draft").value="";el("metrics").textContent="";status("Gerando localmente…");const v=await api("/laboratory/generate","POST",{character_id:el("npc").value,model:el("model").value,player_line:el("player").value},110000);const p=npcs.find(x=>x.id===el("npc").value);if(v.profile_revision!==p.revision)throw new Error("Ficha mudou; reabra a página");el("draft").value=v.draft.fala;el("metrics").textContent=v.model+" · "+v.metrics.elapsed_ms+" ms · "+(v.metrics.tokens_per_second??"—")+" tokens/s · expressão sugerida: "+v.draft.expressao;status("Rascunho recebido. Revise antes de publicar.");});
 el("publish").onclick=()=>act(async()=>{const p=npcs.find(x=>x.id===el("npc").value),s=scenes.find(x=>x.id===el("scene").value);await api("/laboratory/publish","POST",{character_id:p.id,profile_revision:p.revision,scene_id:s.id,scene_revision:s.revision,target:el("target").value,line:el("draft").value});el("approved").checked=false;status("Fala publicada na saída selecionada.");});
 if(session)act(async()=>{[npcs,scenes]=await Promise.all([api("/characters"),api("/scenes")]);options("npc",npcs);options("scene",scenes);await detect();});else{status("Crie uma sessão no painel do mestre.");controls();}
})();
