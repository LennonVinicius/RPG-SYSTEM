"use strict";
(() => {
 const el=id=>document.getElementById(id),base='/api/v1/operator/soundtracks';let token=null,tracks=[],epoch=0,checking=false,automatic={},following=false;
 const lastDesired={music:undefined,ambient:undefined};
 try{const supplied=location.hash.slice(1);if(supplied){history.replaceState(null,'',location.pathname);token=decodeURIComponent(supplied);sessionStorage.setItem('bebox-operator-v1',token);}else token=sessionStorage.getItem('bebox-operator-v1');}catch{}
 const channels={};const status=s=>el('status').textContent=s;
 for(const [key,label,volume] of [['music','Música',35],['ambient','Ambiente',45],['effect','Efeitos',70]]){
  const box=document.createElement('section');box.className='card stack';box.innerHTML='<h2>'+label+'</h2><label>Faixa<select></select></label><label>Volume<input type="range" min="0" max="100" value="'+volume+'"></label><div class="buttons"><button>Reproduzir</button><button>Parar</button></div><p aria-live="polite"></p>';
  el('channels').append(box);const [play,stop]=box.querySelectorAll('button'),audio=new Audio();audio.loop=key!=='effect';audio.volume=volume/100;
  const c={key,audio,select:box.querySelector('select'),volume:box.querySelector('input'),play,stop,info:box.querySelector('p'),id:null,url:null,generation:0,automatic:false};channels[key]=c;
  c.volume.oninput=()=>{audio.volume=Number(c.volume.value)/100;};
  c.play.onclick=()=>start(c);c.stop.onclick=()=>halt(c);audio.onended=()=>halt(c);audio.onerror=()=>{if(c.id){halt(c);status('Não foi possível reproduzir a faixa.');}};
 }
 function halt(c){c.generation++;c.audio.pause();c.audio.removeAttribute('src');c.audio.load();if(c.url)URL.revokeObjectURL(c.url);c.url=null;c.id=null;c.automatic=false;c.info.textContent='Parado';}
 function stopAll(){for(const c of Object.values(channels))halt(c);}
 async function fetchAuth(path=''){const r=await fetch(base+path,{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:AbortSignal.timeout(8000)});if(!r.ok)throw Error('HTTP '+r.status);return r;}
 function render(){for(const c of Object.values(channels)){const old=c.select.value;c.select.replaceChildren();for(const t of tracks.filter(t=>t.channel===c.key)){const o=document.createElement('option');o.value=t.id;o.textContent=t.label;c.select.append(o);}if([...c.select.options].some(o=>o.value===old))c.select.value=old;c.play.disabled=!token||!c.select.value;if(c.id&&!tracks.some(t=>t.id===c.id))halt(c);}}
 function resetFollow(){following=false;el('follow').checked=false;lastDesired.music=lastDesired.ambient=undefined;}
 async function syncFollow(){if(!following)return;const starts=[];for(const key of ['music','ambient']){const c=channels[key],desired=automatic[key]||null;if(lastDesired[key]===desired)continue;lastDesired[key]=desired;if(!desired){if(c.automatic)halt(c);continue;}if(c.id===desired){c.automatic=true;continue;}c.select.value=desired;starts.push(start(c,true));}await Promise.all(starts);}
 async function refresh(){if(checking||!token)return;checking=true;try{const data=await (await fetchAuth()).json();tracks=data.tracks;automatic=data.automatic||{};render();status(tracks.length?'Faixas liberadas para o momento atual.':'Nenhuma faixa liberada.');await syncFollow();}catch(e){epoch++;tracks=[];automatic={};resetFollow();stopAll();render();status('Acesso indisponível: som interrompido.');}finally{checking=false;}}
 async function start(c,auto=false){const id=c.select.value;if(!tracks.some(t=>t.id===id&&t.channel===c.key))return;halt(c);c.automatic=auto;const generation=c.generation,at=epoch;c.info.textContent='Carregando…';try{const r=await fetchAuth('/'+encodeURIComponent(id)+'/audio'),blob=await r.blob();if(at!==epoch||generation!==c.generation||!tracks.some(t=>t.id===id)||(auto&&!following))return;c.url=URL.createObjectURL(blob);c.id=id;c.audio.src=c.url;await c.audio.play();if(generation===c.generation)c.info.textContent='Reproduzindo';}catch(e){if(generation===c.generation){halt(c);status('Reprodução não iniciada: '+e.message+'. Clique novamente após conferir a saída de áudio.');}}}
 el('follow').checked=false;el('follow').disabled=!token;el('follow').onchange=()=>{following=el('follow').checked;lastDesired.music=lastDesired.ambient=undefined;if(following)syncFollow();else for(const c of Object.values(channels)){if(c.automatic)halt(c);}};
 el('stop-all').onclick=()=>{resetFollow();epoch++;stopAll();};el('refresh').onclick=refresh;window.addEventListener('pagehide',()=>{resetFollow();epoch++;stopAll();});render();if(token){refresh();setInterval(refresh,3000);}else status('Abra primeiro o acesso autorizado do operador nesta aba.');
})();
