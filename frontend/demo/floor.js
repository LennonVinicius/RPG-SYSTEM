"use strict";
(function(root){
 const KEY='bebox-projector-floor-v1',rotations=[0,90,180,270];
 const defaults={mode:'floor',rotation:0,margin:3,labels:true};
 const legacy={areas:[{id:'entrance',name:'Entrada',x:125,y:225},{id:'hall',name:'Salão',x:400,y:225},{id:'counter',name:'Balcão',x:400,y:75},{id:'exit',name:'Saída',x:675,y:225}],edges:[['entrance','hall'],['hall','counter'],['hall','exit']]};
 function normalize(raw){const r=raw&&typeof raw==='object'?raw:{};return {mode:r.mode==='cinema'?'cinema':'floor',rotation:rotations.includes(r.rotation)?r.rotation:0,margin:Number.isInteger(r.margin)&&r.margin>=0&&r.margin<=15?r.margin:3,labels:typeof r.labels==='boolean'?r.labels:true};}
 function geometry(settings){const s=normalize(settings),vertical=s.rotation===90||s.rotation===270,w=vertical?450:800,h=vertical?800:450;
  const padding=s.margin/100,transform={0:'',90:'translate(450 0) rotate(90)',180:'translate(800 450) rotate(180)',270:'translate(0 800) rotate(270)'}[s.rotation];
  return {w,h,viewBox:[-w*padding,-h*padding,w*(1+2*padding),h*(1+2*padding)].join(' '),transform};}
 function view(snapshot){if(!snapshot||!['map','combat'].includes(snapshot.kind)||!snapshot.map_view)return null;const v=snapshot.map_view;return {areas:v.areas??legacy.areas,edges:v.edges??legacy.edges};}
 function svgMarkup(snapshot,settings,calibrating=false,imageUrl=null){
  const s=normalize(settings),g=geometry(s),v=view(snapshot),esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let content='';
  if(calibrating){
   content='<rect width="800" height="450" fill="#111" stroke="#fff" stroke-width="2"/><path d="M0 225H800M400 0V450" stroke="#6b7478" stroke-width="1"/><path d="M300 225H500M300 211V239M500 211V239M400 215V235" stroke="#fff" stroke-width="4"/><text x="400" y="202" text-anchor="middle" fill="#fff" font-size="16">Referência: 200 unidades</text><rect x="324" y="265" width="152" height="72" rx="8" fill="none" stroke="#fff" stroke-width="2"/><text x="400" y="310" text-anchor="middle" fill="#fff" font-size="13">Área de exemplo</text><text x="20" y="25" fill="#fff" font-size="16">TOPO</text>';
  }else if(v&&snapshot.map_view.floor_art&&typeof imageUrl==='string'&&imageUrl.startsWith('blob:')){
   content='<image href="'+esc(imageUrl)+'" width="800" height="450" preserveAspectRatio="xMidYMid meet"/>';
   if(s.labels)content+=v.areas.map(a=>'<text x="'+a.x+'" y="'+(a.y-21)+'" fill="#fff" stroke="#202020" stroke-width="2" paint-order="stroke" text-anchor="middle" font-size="12">'+esc(a.name.slice(0,24))+'</text>').join('');
  }else if(v){
   const byId=new Map(v.areas.map(a=>[a.id,a]));
   content=v.edges.map(([a,b])=>{const p=byId.get(a),q=byId.get(b);return p&&q?'<line x1="'+p.x+'" y1="'+p.y+'" x2="'+q.x+'" y2="'+q.y+'" stroke="#9a9175" stroke-width="28" stroke-linecap="round"/>':'';}).join('');
   content+=v.areas.map(a=>'<rect x="'+(a.x-76)+'" y="'+(a.y-36)+'" width="152" height="72" rx="8" fill="#344d42" stroke="#e5c98b" stroke-width="2"/>'+(s.labels?'<text x="'+a.x+'" y="'+(a.y-21)+'" fill="#fff" text-anchor="middle" font-size="11">'+esc(a.name.length>24?a.name.slice(0,23)+'…':a.name)+'</text>':'')).join('');
  }
  if(v&&!calibrating&&Array.isArray(snapshot.party_view)){const seats=[[12,365],[588,365],[588,10],[12,10]];for(const hero of snapshot.party_view){const pos=seats[hero.seat];if(!pos)continue;const [x,baseY]=pos,trade=hero.trade,height=trade?99:74,y=trade&&hero.seat<2?baseY-25:baseY,rot=hero.seat>=2?' rotate(180 100 '+height/2+')':'',hp=hero.hp===null?'Sem ficha':'Vida '+hero.hp+'/'+hero.max_hp+' · '+hero.hero_points+' PH',ratio=hero.max_hp>0?Math.max(0,Math.min(1,hero.hp/hero.max_hp)):0;const inventory=(hero.inventory||[]).map(i=>i.quantity+'× '+i.name).join(' · '),portrait=typeof hero.portrait_url==='string'&&hero.portrait_url.startsWith('blob:')?'<image href="'+esc(hero.portrait_url)+'" x="157" y="5" width="36" height="28" preserveAspectRatio="xMidYMid meet"/>':'';content+='<g transform="translate('+x+' '+y+')'+rot+'"><rect width="200" height="'+height+'" rx="8" fill="#101923" fill-opacity=".95" stroke="'+(trade?'#7df0a3':'#b5c8d9')+'" stroke-width="'+(trade?2:1)+'"/><text x="9" y="15" fill="#fff" font-size="12" font-weight="bold">'+esc(hero.name.slice(0,portrait?19:26))+'</text><text x="9" y="29" fill="#fff" font-size="10">'+esc(hp)+'</text>'+portrait+'<rect x="9" y="34" width="182" height="4" rx="2" fill="#45505c"/><rect x="9" y="34" width="'+182*ratio+'" height="4" rx="2" fill="#83d699"/><text x="9" y="50" fill="#efc982" font-size="10">'+esc(hero.coins??0)+' moedas · '+esc((hero.conditions||[]).join(', ').slice(0,22))+'</text><text x="9" y="64" fill="#e8eaf0" font-size="9">'+esc((inventory||'Inventário vazio').slice(0,38))+(hero.more_items||inventory.length>38?'…':'')+'</text>'+(trade?'<text x="9" y="78" font-size="10" font-weight="bold" fill="#83ef9f">'+esc(((trade.direction==='buy'?'Compra: ':'Venda: ')+trade.quantity+'× '+trade.item).slice(0,38))+'</text><text x="9" y="91" font-size="10" fill="#efc982">'+esc(trade.balance_before+' → '+trade.coins+' moedas')+'</text>':'')+'</g>';}}
  return '<svg id="floor-canvas" xmlns="http://www.w3.org/2000/svg" viewBox="'+g.viewBox+'" preserveAspectRatio="xMidYMid meet" aria-label="'+(calibrating?'Calibração do chão':'Mapa de chão')+'"><g transform="'+g.transform+'">'+content+'</g></svg>';
 }
 function mount(app,onMode){
  let s=defaults;try{s=normalize({...JSON.parse(localStorage.getItem(KEY)),mode:'floor'});}catch{}
  let snapshot=null,calibrating=false,imageUrl=null;
  const panel=document.createElement('section');panel.id='floor-settings';panel.hidden=true;panel.setAttribute('aria-label','Configuração do projetor');
  panel.innerHTML='<h2>Projetor · chão</h2><p>F2 abre ou fecha este painel. O modo chão mostra apenas mapas públicos; miniaturas são físicas.</p><label>Modo<select id="floor-mode-select"><option value="floor">Chão da mesa</option><option value="cinema">Cinema temporário (sem TV)</option></select></label><label>Rotação<select id="floor-rotation"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label><label>Margem de segurança (%)<input id="floor-margin" type="number" min="0" max="15" step="1"></label><label><span><input id="floor-labels" type="checkbox"> Nomes das áreas</span></label><div class="buttons"><button id="floor-calibrate">Exibir referência</button><button id="floor-fullscreen">Tela cheia</button></div><p>Na referência, meça fisicamente a linha de 200 unidades com uma régua. Ajuste a posição e o zoom óptico do projetor e a margem até caber na mesa. O desenho de áreas é esquemático, não uma escala oficial. Corrija a perspectiva no equipamento.</p><button id="floor-close">Voltar à mesa</button>';
  document.body.append(panel);
  const el=id=>panel.querySelector('#'+id);
  function persist(){try{localStorage.setItem(KEY,JSON.stringify({...s,mode:'floor'}));}catch{}}
  function render(){if(s.mode!=='floor')return;document.body.classList.add('floor-mode');app.innerHTML=svgMarkup(snapshot,s,calibrating,imageUrl);}
  function fields(){el('floor-mode-select').value=s.mode;el('floor-rotation').value=String(s.rotation);el('floor-margin').value=s.margin;el('floor-labels').checked=s.labels;el('floor-calibrate').disabled=s.mode!=='floor';el('floor-calibrate').textContent=calibrating?'Ocultar referência':'Exibir referência';}
  function hide(){panel.hidden=true;if(calibrating){calibrating=false;render();fields();}}
  function open(){panel.hidden=false;fields();el('floor-mode-select').focus();}
  document.addEventListener('keydown',e=>{if(e.key==='F2'){e.preventDefault();panel.hidden?open():hide();}else if(e.key==='Escape'&&!panel.hidden)hide();});
  // Pointer access without projecting a persistent toolbar.
  app.addEventListener('dblclick',()=>{panel.hidden?open():hide();});
  el('floor-mode-select').onchange=()=>{s=normalize({...s,mode:el('floor-mode-select').value});calibrating=false;persist();fields();if(s.mode==='floor')render();else{document.body.classList.remove('floor-mode');app.replaceChildren();}onMode();};
  for(const id of ['floor-rotation','floor-margin','floor-labels'])el(id).onchange=()=>{s=normalize({...s,rotation:Number(el('floor-rotation').value),margin:Number(el('floor-margin').value),labels:el('floor-labels').checked});persist();fields();render();};
  el('floor-calibrate').onclick=()=>{calibrating=!calibrating;fields();render();};
  el('floor-fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{el('floor-fullscreen').textContent='Use F11 no navegador';}};
  el('floor-close').onclick=hide;fields();if(s.mode==='floor')render();
  return {isFloor:()=>s.mode==='floor',draw:(v,url=null)=>{snapshot=v;imageUrl=url;render();},blank:()=>{snapshot=null;imageUrl=null;calibrating=false;fields();render();},prepareCinema:()=>{document.body.classList.remove('floor-mode');}};
 }
 const api={normalize,geometry,view,svgMarkup,mount};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.BeboxFloor=api;
})(typeof window!=='undefined'?window:null);
