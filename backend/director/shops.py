"""Prepared merchant catalog and direct tabletop transactions."""
import hashlib
import json
from time import time
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from typing import Annotated
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.director.live import ROOT, HEADERS, PublicSnapshot, reply, public_row
from backend.director.guided_dialogue import contacts
from backend.director.contextual_art import select,scene_thumbnail
from backend.world.journey import active
from backend.inventory.capacity import ensure_tradeable
from backend.world.sandbox import Identifier, ResolvedAction, actor, item_name, qty, move_stock, MAX_QUANTITY, checked_uuid, previous_event, append_event
from backend.combat.tracker import combat
from backend.cinema.library import get as scene
from backend.director.travel import available as available_routes,location as route_location
from backend.events.story import statuses
from backend.director.guided_movement import exploration_view

router=APIRouter()
PATH='/api/v1/operator/desk'

class Offer(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    location_id:Identifier
    npc_id:Identifier
    item_id:Identifier
    buy_price:int|None=Field(default=None,ge=1,le=MAX_QUANTITY)
    sell_price:int|None=Field(default=None,ge=1,le=MAX_QUANTITY)

    @model_validator(mode='after')
    def prices(self):
        if self.item_id=='coin' or (self.buy_price is None and self.sell_price is None):
            raise ValueError('Choose a non-currency item and at least one price')
        return self

def validate(conn,wid,cfg):
    keys=[(o.location_id,o.npc_id,o.item_id) for o in cfg.shops]
    if len(set(keys))!=len(keys):
        raise HTTPException(422,'Duplicate shop item')
    allowed={(c.location_id,c.actor_id) for c in cfg.contacts}
    for o in cfg.shops:
        if (o.location_id,o.npc_id) not in allowed:
            raise HTTPException(422,'Shop requires a prepared contact at this location')
        item_name(conn,wid,o.item_id)
    if cfg.shops:
        item_name(conn,wid,'coin')

def scope(conn,row,cfg):
    wid=row['world_id'];visit=active(conn,wid)
    if not visit:
        return None,[],[],None
    people=contacts(conn,wid,cfg.contacts)
    ids={p['id'] for p in people}
    offers=[o for o in cfg.shops if o.location_id==visit['location_id'] and o.npc_id in ids]
    token=hashlib.sha256(f"{wid}:{visit['id']}:{row['revision']}".encode()).hexdigest()
    return visit,people,offers,token

def scene_cards(conn,row,cfg,visit):
    wid=row['world_id']
    routes=available_routes(conn,wid,cfg.routes,row['revision'])
    if not cfg.visual_rules:
        return None,[p for _,p in routes]
    states=statuses(conn,wid)
    current=scene_thumbnail(conn,wid,cfg.visual_rules,visit['location_id'],visit['scene_id'],states) if visit else None
    result=[]
    for route,public in routes:
        dest=route_location(conn,wid,route.destination_id)
        thumb=scene_thumbnail(conn,wid,cfg.visual_rules,dest['id'],dest['scene_id'],states)
        result.append(public|({'thumbnail':thumb} if thumb else {}))
    return current,result

def view(conn,row,cfg):
    from backend.director.guided import pending
    from backend.combat.tracker import sheet
    visit,people,offers,token=scope(conn,row,cfg)
    wid=row['world_id']
    stocks={}
    for r in conn.execute(text("SELECT s.actor_id,s.item_id,s.quantity,i.name FROM world_inventory s JOIN world_items i ON i.world_id=s.world_id AND i.id=s.item_id WHERE s.world_id=:w AND s.actor_id IN (SELECT value FROM json_each(:ids)) AND s.quantity>0 ORDER BY i.name,i.id"),{'w':wid,'ids':json.dumps(sorted(set(cfg.actors)|{o.npc_id for o in offers}))}):
        stocks.setdefault(r.actor_id,{})[r.item_id]=(r.quantity,r.name)
    actors=[];party=[]
    for aid in cfg.actors:
        name=actor(conn,wid,aid).name
        inventory=stocks.get(aid,{})
        data=sheet(conn,wid,aid)
        actors.append({'id':aid,'name':name,'coins':inventory.get('coin',(0,''))[0],'items':{k:v[0] for k,v in inventory.items()}}|({'portrait':cfg.hero_portraits[aid]} if aid in cfg.hero_portraits else {}))
        party.append({'name':name,'inventory':[{'name':v[1],'quantity':v[0],'item_id':k} for k,v in inventory.items() if k!='coin'],'sheet':{k:data[k] for k in ('hp','max_hp','hero_points','conditions')} if data else None})
    thumbnail,routes=scene_cards(conn,row,cfg,visit)
    fight=combat(conn,wid)
    target='tv' if cfg.display_mode=='tv_projector' else 'projector'
    display=conn.execute(text('SELECT snapshot,revision FROM director_displays WHERE session_id=:s AND target=:t'),{'s':row['session_id'],'t':target}).one_or_none()
    return {'preview':public_row(display) if display and cfg.display_mode!='printed_tablet' else None,'token':token,'revision':row['revision'],'location':visit['name'] if visit else None,'display_mode':cfg.display_mode,
            'routes':routes,'thumbnail':thumbnail,'map_token':(exploration_view(conn,wid,cfg.exploration,cfg.actors) or {}).get('token'),
            'contacts':[p|{'shop':any(o.npc_id==p['id'] for o in offers)} for p in people],
            'offers':[{'npc_id':o.npc_id,'item_id':o.item_id,'name':item_name(conn,wid,o.item_id),'buy_price':o.buy_price,'sell_price':o.sell_price,'available':stocks.get(o.npc_id,{}).get(o.item_id,(0,''))[0]>0} for o in offers],
            'actors':actors,'table':{'party':party,'pending':bool(pending(row)),'combat_active':bool(fight and fight['active'])}}

class Show(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    token:str=Field(pattern=r'^[a-f0-9]{64}$')
    npc_id:Identifier|None=None
    kind:Literal['scene','shop']
    confirmed:Literal[True]

class Deal(ResolvedAction):
    token:str=Field(pattern=r'^[a-f0-9]{64}$')
    actor_id:Identifier
    npc_id:Identifier
    item_id:Identifier
    direction:Literal['buy','sell']
    quantity:int=Field(ge=1,le=MAX_QUANTITY)
    unit_price:int=Field(ge=1,le=MAX_QUANTITY)

def guard(conn,row,cfg,token):
    from backend.director.guided import pending
    visit,people,offers,current=scope(conn,row,cfg)
    fight=combat(conn,row['world_id'])
    if not visit or current!=token or pending(row) or (fight and fight['active']):
        raise HTTPException(409,'Current scene changed or another action is active')
    return visit,people,offers

@router.get('/operator/desk',include_in_schema=False)
def page():
    return FileResponse(ROOT/'desk.html',headers=HEADERS)

@router.get('/live/assets/sample-start.js',include_in_schema=False)
def sample_script():
    return FileResponse(ROOT/'sample-start.js',headers=HEADERS)

@router.get('/live/assets/desk-game.css',include_in_schema=False)
def game_css():
    return FileResponse(ROOT/'desk-game.css',headers=HEADERS)

@router.get('/live/assets/desk.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'desk.js',headers=HEADERS)

@router.get(PATH)
def read(request:Request):
    from backend.director.guided import bound,config
    with request.app.state.engine.connect() as conn:
        row=bound(conn,request)
        return reply(view(conn,row,config(row)))

@router.post(PATH+'/show')
def show(request:Request,body:Show):
    from backend.director.guided import bound,config
    with request.app.state.engine.begin() as conn:
        row=bound(conn,request);cfg=config(row);wid=row['world_id']
        visit,people,offers=guard(conn,row,cfg,body.token)
        name=next((p['name'] for p in people if p['id']==body.npc_id),None)
        if body.npc_id and name is None:
            raise HTTPException(403,'NPC not available')
        stock=[o for o in offers if o.npc_id==body.npc_id and o.buy_price is not None and qty(conn,wid,o.npc_id,o.item_id)>0]
        if body.kind=='shop' and not any(o.npc_id==body.npc_id for o in offers):
            raise HTTPException(403,'Shop not available')
        if cfg.display_mode=='printed_tablet':
            return reply({'status':'controller_only'})
        target='tv' if cfg.display_mode=='tv_projector' else 'projector'
        snapshot=PublicSnapshot(scene=scene(conn,visit['scene_id'])['art'],kind=body.kind,art_view=select(conn,wid,cfg.visual_rules,body.npc_id),
            content={'name':visit['name'],'npc':name or '', 'items':[f"{item_name(conn,wid,o.item_id)} · {o.buy_price} moedas" for o in stock[:20]] if body.kind=='shop' else []})
        conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),{'s':snapshot.model_dump_json(exclude_none=True),'sid':row['session_id'],'t':target})
        conn.execute(text("UPDATE director_operators SET handoff=NULL,used='[]',revision=revision+1 WHERE session_id=:sid"),{'sid':row['session_id']})
        return reply({'status':'published','target':target})

@router.post(PATH+'/deal')
def deal(request:Request,body:Deal):
    from backend.director.guided import bound,config
    checked_uuid(body.request_id)
    buyer,seller=(body.actor_id,body.npc_id) if body.direction=='buy' else (body.npc_id,body.actor_id)
    proposed=body.model_dump()|{'kind':'purchase','buyer':buyer,'seller':seller,'item':body.item_id}
    try:
        with request.app.state.engine.begin() as conn:
            row=bound(conn,request);cfg=config(row);wid=row['world_id']
            if body.actor_id not in cfg.actors:
                raise HTTPException(403,'Hero not authorized')
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            visit,people,offers=guard(conn,row,cfg,body.token)
            offer=next((o for o in offers if o.npc_id==body.npc_id and o.item_id==body.item_id),None)
            price=(offer.buy_price if body.direction=='buy' else offer.sell_price) if offer else None
            total=body.unit_price*body.quantity
            if price!=body.unit_price or total>MAX_QUANTITY:
                raise HTTPException(409,'Trade terms changed or not approved')
            equipped=conn.execute(text('SELECT count(*) FROM world_loadout WHERE world_id=:w AND actor_id=:a AND item_id=:i'),{'w':wid,'a':seller,'i':body.item_id}).scalar_one()
            if equipped and qty(conn,wid,seller,body.item_id)-body.quantity<1:
                raise HTTPException(409,'Unequip item before selling')
            ensure_tradeable(conn,wid,body.item_id)
            move_stock(conn,wid,buyer,seller,'coin',total)
            move_stock(conn,wid,seller,buyer,body.item_id,body.quantity)
            name=item_name(conn,wid,body.item_id)
            line=f"{actor(conn,wid,buyer).name} comprou {body.quantity} × {name} de {actor(conn,wid,seller).name} por {total} moedas."
            coins=qty(conn,wid,body.actor_id,'coin')
            result={'success':True,'total':total,'item':name,'quantity':body.quantity,'direction':body.direction,'coins':coins,'balance_before':coins+(total if body.direction=='buy' else -total),'trade_at':int(time())}
            # Keep a currently displayed shop's public product list up to date.
            target='tv' if cfg.display_mode=='tv_projector' else 'projector'
            current=conn.execute(text('SELECT snapshot FROM director_displays WHERE session_id=:s AND target=:t'),{'s':row['session_id'],'t':target}).scalar_one_or_none()
            if current and cfg.display_mode!='printed_tablet':
                snapshot=PublicSnapshot.model_validate_json(current)
                if snapshot.kind=='shop' and snapshot.content and snapshot.content.name==visit['name'] and snapshot.content.npc==actor(conn,wid,body.npc_id).name:
                    visible=[f"{item_name(conn,wid,o.item_id)} · {o.buy_price} moedas" for o in offers if o.npc_id==body.npc_id and o.buy_price is not None and qty(conn,wid,o.npc_id,o.item_id)>0][:20]
                    snapshot.content.items=visible
                    conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),{'s':snapshot.model_dump_json(exclude_none=True),'sid':row['session_id'],'t':target})
            return reply(append_event(conn,wid,body.request_id,{'kind':'purchase','request':proposed,'result':result},{buyer:line,seller:line}))
    except SQLAlchemyError:
        raise HTTPException(503,'Trade not confirmed; retry same request') from None

@router.get(PATH+'/preview-art/{aid}')
def preview_art(request:Request,aid:str,revision:int):
    from backend.director.guided import bound,config
    from backend.cinema.art import image_response
    with request.app.state.engine.connect() as conn:
        row=bound(conn,request);cfg=config(row)
        if cfg.display_mode=='printed_tablet':
            raise HTTPException(404,'No display')
        target='tv' if cfg.display_mode=='tv_projector' else 'projector'
        display=conn.execute(text('SELECT snapshot,revision FROM director_displays WHERE session_id=:s AND target=:t'),{'s':row['session_id'],'t':target}).one_or_none()
        if not display or display.revision!=revision:
            raise HTTPException(404,'Display changed')
        art=PublicSnapshot.model_validate_json(display.snapshot).art_view
        if not art or aid not in (art.background,art.portrait):
            raise HTTPException(404,'Art not published')
        return image_response(conn,aid)

@router.get(PATH+'/thumbnail/{aid}')
def thumbnail(request:Request,aid:str):
    from backend.director.guided import bound,config
    from backend.cinema.art import thumbnail_response
    with request.app.state.engine.connect() as conn:
        row=bound(conn,request);cfg=config(row)
        current,routes=scene_cards(conn,row,cfg,active(conn,row['world_id']))
        allowed={current}|{r.get('thumbnail') for r in routes}|set(cfg.hero_portraits.values())
        if aid not in allowed:
            raise HTTPException(404,'Thumbnail not authorized')
        return thumbnail_response(conn,aid)

class DeskDialogue(ResolvedAction):
    token:str=Field(pattern=r'^[a-f0-9]{64}$')
    actor_id:Identifier
    npc_id:Identifier
    player_line:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]
    reply_line:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]

@router.post(PATH+'/dialogue')
def dialogue(request:Request,body:DeskDialogue):
    """Record an ordinary manual exchange, using the existing guided finalizer."""
    from backend.director import guided
    checked_uuid(body.request_id)
    try:
        with request.app.state.engine.begin() as conn:
            row=guided.bound(conn,request);cfg=guided.config(row);wid=row['world_id']
            if body.actor_id not in cfg.actors:
                raise HTTPException(403,'Hero not authorized')
            existing=conn.execute(text('SELECT payload FROM world_events WHERE world_id=:w AND request_id=:r'),{'w':wid,'r':body.request_id}).scalar_one_or_none()
            if existing:
                event=json.loads(existing)
                if event.get('kind')!='guided_action' or event.get('request',{}).get('desk_dialogue')!=body.model_dump():
                    raise HTTPException(409,'Request already recorded')
                return reply({'status':'recorded','replayed':True})
            visit,people,_=guard(conn,row,cfg,body.token)
            attempt=guided.Attempt(revision=row['revision'],request_id=body.request_id,actor_id=body.actor_id,attempt=body.player_line,npc_id=body.npc_id)
            p=guided.build_attempt(conn,row,attempt)
            p.update(phase='narrate',plan=guided.routine_plan(p).model_dump(),outcome='no_effect',desk_dialogue=body.model_dump())
            guided.save(conn,row,p)
            row=guided.find(conn,wid)
            narration=guided.Narration(speaker=p['contact']['name'],narration=body.reply_line)
            finish=guided.Finish(revision=row['revision'],request_id=body.request_id,narration=narration,confirmed=True)
            guided.finish_action(conn,row,finish,narration)
            # Publish only the exact finalizer handoff; preserve the projected map.
            handoff=conn.execute(text('SELECT handoff FROM director_operators WHERE session_id=:s'),{'s':row['session_id']}).scalar_one_or_none()
            if handoff and cfg.display_mode=='tv_projector':
                data=json.loads(handoff)
                snapshot=PublicSnapshot.model_validate(data['snapshot'])
                conn.execute(text("UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target='tv'"),{'s':snapshot.model_dump_json(exclude_none=True),'sid':row['session_id']})
                conn.execute(text("UPDATE director_operators SET used='[\"tv\"]' WHERE session_id=:sid"),{'sid':row['session_id']})
            return reply({'status':'recorded','replayed':False})
    except SQLAlchemyError:
        raise HTTPException(503,'Conversation not confirmed; retry same request') from None

