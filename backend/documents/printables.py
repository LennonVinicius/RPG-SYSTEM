"""Printable, explicitly scoped materials generated from saved world state."""
import html
import json
import base64
import hashlib

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from backend.director.live import HEADERS, ROOT, local_only, master
from backend.world.sandbox import BASE, Identifier, actor, world
from backend.combat.tracker import sheet
from backend.campaigns.rewards import total_xp
from backend.maps.tracker import current
from backend.maps.layout import AreaId
from backend.maps.floor_art import approved_art

router = APIRouter()
PATH = BASE + '/{wid}/print'
esc = lambda value: html.escape(str(value), quote=True)


def document(title, content, filename, landscape=False):
    orientation = ' landscape' if landscape else ''
    page = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>'+esc(title)+'</title>'
        '<style>@page{size:A4'+orientation+';margin:12mm}*{box-sizing:border-box}body{font:11pt/1.45 Arial,sans-serif;color:#171717;margin:0}'
        'h1{font-size:23pt;margin:4mm 0}h2{font-size:15pt;border-bottom:1px solid #333;margin:5mm 0 2mm}h3{margin:0 0 2mm}'
        'p{white-space:pre-wrap;overflow-wrap:anywhere;margin:2mm 0}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:2mm;text-align:left}'
        '.cards{display:grid;grid-template-columns:1fr 1fr;gap:3mm}.card{border:1px solid #444;padding:3mm;break-inside:avoid;overflow-wrap:anywhere}'
        '.muted{font-size:9pt;color:#444}svg{width:100%;height:auto;max-height:175mm}svg text{font-family:Arial,sans-serif;fill:#111} .page{break-after:page}</style></head><body>'
        '<p class="muted">BEBOX RPG · MATERIAL DE MESA</p><h1>'+esc(title)+'</h1>'+content+'</body></html>')
    return HTMLResponse(page,headers={**HEADERS,'X-Content-Type-Options':'nosniff',
        'Content-Security-Policy':"default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",
        'Content-Disposition':'attachment; filename="'+filename+'"'})


@router.get('/studio/print',include_in_schema=False)
def page():
    return FileResponse(ROOT/'print.html',headers=HEADERS)


@router.get('/live/assets/print.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'print.js',headers=HEADERS)


@router.get(PATH+'/sheet/{aid}')
def print_sheet(request:Request,wid:str,aid:Identifier,revision:int):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        a=actor(conn,wid,aid)
        if a.kind!='pc':
            raise HTTPException(422,'Only player sheets may be exported here')
        profile=sheet(conn,wid,aid)
        if not profile or profile['revision']!=revision:
            raise HTTPException(409,'Sheet revision changed')
        xp=total_xp(conn,wid,aid)
        # No biographies, hidden facts, private history or other actors.
        abilities=[json.loads(r.definition) for r in conn.execute(text('SELECT definition FROM world_abilities WHERE world_id=:w AND actor_id=:a ORDER BY id'),{'w':wid,'a':aid})]
        possessions=[dict(r._mapping) for r in conn.execute(text('SELECT i.name,v.quantity FROM world_inventory v JOIN world_items i ON i.world_id=v.world_id AND i.id=v.item_id WHERE v.world_id=:w AND v.actor_id=:a AND v.quantity>0 ORDER BY i.name'),{'w':wid,'a':aid})]
        equipped=[dict(r._mapping) for r in conn.execute(text('SELECT l.slot,i.name FROM world_loadout l JOIN world_items i ON i.world_id=l.world_id AND i.id=l.item_id WHERE l.world_id=:w AND l.actor_id=:a ORDER BY l.slot'),{'w':wid,'a':aid})]
    content='<p>Saúde: '+esc(profile['hp'])+' / '+esc(profile['max_hp'])+' · Pontos de Herói: '+esc(profile['hero_points'])+' · XP: '+esc(xp)+'</p>'
    content+='<h2>Atributos</h2><table>'+''.join('<tr><th>'+esc(k)+'</th><td>'+esc(v)+'</td></tr>' for k,v in profile['attributes'].items())+'</table>'
    content+='<h2>Condições</h2><p>'+esc(', '.join(profile['conditions']) or 'Nenhuma')+'</p><h2>Proezas</h2>'
    content+=''.join('<div class="card"><h3>'+esc(x['name'])+'</h3><p>'+esc(x['attribute'])+' · Peso '+esc(x['weight'])+' · '+esc(x['cost'])+'</p><p>'+esc(x['effect'])+'</p></div>' for x in abilities) or '<p>Nenhuma registrada.</p>'
    content+='<h2>Inventário atual</h2>'+(''.join('<p>'+esc(x['name'])+' × '+esc(x['quantity'])+'</p>' for x in possessions) or '<p>Vazio.</p>')
    content+='<h2>Equipado</h2>'+(''.join('<p>'+esc(x['name'])+'</p>' for x in equipped) or '<p>Nenhum.</p>')
    return document(a.name,content,'bebox-ficha.html')


class Cards(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    items:list[Identifier]=Field(min_length=1,max_length=30)
    confirmed:bool


@router.post(PATH+'/cards')
def print_cards(request:Request,wid:str,body:Cards):
    local_only(request)
    if not body.confirmed or len(set(body.items))!=len(body.items):
        raise HTTPException(422,'Confirm distinct selected cards')
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        if actor(conn,wid,body.actor_id).kind!='pc':
            raise HTTPException(422,'Select a player character')
        items={r.item_id:json.loads(r.definition) for r in conn.execute(text('SELECT e.item_id,e.definition FROM world_equipment e JOIN world_inventory v ON v.world_id=e.world_id AND v.item_id=e.item_id WHERE e.world_id=:w AND v.actor_id=:a AND v.quantity=1'),{'w':wid,'a':body.actor_id})}
        if not set(body.items)<=items.keys():
            raise HTTPException(409,'Selected equipment no longer owned')
    # Item history can contain undiscovered lore; deliberately excluded.
    content='<div class="cards">'+''.join('<article class="card"><h2>'+esc(items[i]['name'])+'</h2><p>'+esc(items[i]['properties'])+'</p></article>' for i in body.items)+'</div>'
    return document('Cartas de equipamento',content,'bebox-equipamentos.html')


class MapPrint(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=0)
    areas:list[AreaId]=Field(min_length=1,max_length=16)
    confirmed:bool


@router.post(PATH+'/map')
def print_map(request:Request,wid:str,body:MapPrint,location_id:Identifier | None = None):
    local_only(request)
    if not body.confirmed or len(set(body.areas))!=len(body.areas):
        raise HTTPException(422,'Confirm distinct visible areas')
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        _,revision,layout,_=current(conn,wid,location_id)
        if revision!=body.revision:
            raise HTTPException(409,'Map revision changed')
        selected={a.id:a for a in layout.areas if a.id in body.areas}
        if set(selected)!=set(body.areas):
            raise HTTPException(422,'Unknown area')
        aid=approved_art(conn,wid,location_id,layout,set(selected))
        if aid:
            image=conn.execute(text('SELECT image,sha256 FROM art_assets WHERE id=:i'),{'i':aid}).one()
            if hashlib.sha256(image.image).hexdigest()!=image.sha256:
                raise HTTPException(409,'Map artwork integrity check failed')
            data=base64.b64encode(image.image).decode('ascii')
            content='<img alt="Mapa artístico revelado" style="width:100%;height:auto;max-height:160mm;object-fit:contain" src="data:image/png;base64,'+data+'"><p class="muted">Impressão ajustada ao papel A4; confira tamanho das bases antes de jogar.</p>'
            return document('Mapa artístico',content,'bebox-mapa.html',True)
    # No markers, hidden areas, hidden edges, or internal identifiers.
    lines=[]
    for a,b in layout.edges:
        if a in selected and b in selected:
            x,y=selected[a],selected[b]
            lines.append(f'<line x1="{x.x}" y1="{x.y}" x2="{y.x}" y2="{y.y}" stroke="#555" stroke-width="3"/>')
    nodes=[]
    for i,a in enumerate(selected.values(),1):
        nodes.append(f'<rect x="{a.x-75}" y="{a.y-35}" width="150" height="70" rx="8" fill="white" stroke="#111" stroke-width="2"/><text x="{a.x}" y="{a.y+6}" text-anchor="middle" font-size="24">{i}</text>')
    legend=''.join('<p>'+str(i)+' · '+esc(a.name)+'</p>' for i,a in enumerate(selected.values(),1))
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450" role="img" aria-label="Mapa por áreas">'+''.join(lines+nodes)+'</svg>'
    return document('Mapa por áreas',svg+'<div class="cards">'+legend+'</div><p class="muted">Mapa esquemático, sem escala física calibrada. Posicione miniaturas manualmente.</p>','bebox-mapa.html',True)
