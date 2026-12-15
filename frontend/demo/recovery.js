"use strict";
(() => {
 const el=id=>document.getElementById(id);let auth=null,busy=false;
 try{auth=JSON.parse(sessionStorage.getItem('bebox-live-session-v1'));}catch{}
 const status=s=>el('status').textContent=s;
 function controls(){el('confirm').disabled=busy||!auth;el('backup').disabled=busy||!auth||!el('confirm').checked;}
 el('confirm').onchange=controls;
 el('backup').onclick=async()=>{if(busy||!auth||!el('confirm').checked)return;busy=true;controls();status('');el('location').textContent='';
  try{const r=await fetch('/api/v1/director/recovery/backup',{method:'POST',headers:{Authorization:'Bearer '+auth.master_token,'Content-Type':'application/json'},body:JSON.stringify({confirmed:true}),cache:'no-store',signal:AbortSignal.timeout(45000)});if(!r.ok)throw Error('HTTP '+r.status);const data=await r.json();status('Cópia criada. Guarde-a em local privado.');el('location').textContent=data.folder+' / '+data.filename;el('confirm').checked=false;}
  catch(e){status('Não foi possível confirmar a cópia: '+e.message+'. Confira a pasta de backups antes de repetir.');}
  finally{busy=false;controls();}
 };
 if(!auth)status('Abra a central privada primeiro.');controls();
})();
