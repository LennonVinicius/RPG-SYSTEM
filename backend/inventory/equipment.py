"""Unique equipment and descriptive abilities; effects are manually adjudicated."""
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.inventory.capacity import ensure_space
from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.world.sandbox import BASE, Identifier, Short, ResolvedAction, actor, world, qty, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/equipment'
Note = Annotated[str, StringConstraints(max_length=1000)]
Slot = Literal['weapon','armor','accessory','focus','other']


class Equipment(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    name: Short
    slot: Slot
    properties: Note
    history: Note


class CreateEquipment(ResolvedAction, Equipment):
    owner_id: Identifier


class Equip(ResolvedAction):
    actor_id: Identifier
    slot: Slot
    item_id: Identifier | None = None


class Ability(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    name: Short
    attribute: Short
    weight: int = Field(ge=0, le=12)
    effect: Note
    cost: Annotated[str, StringConstraints(max_length=120)] = ''
    reference: Annotated[str, StringConstraints(max_length=200)] = ''


class CreateAbility(ResolvedAction, Ability):
    actor_id: Identifier


def item(conn,wid,iid):
    row=conn.execute(text('SELECT definition FROM world_equipment WHERE world_id=:w AND item_id=:i'),{'w':wid,'i':iid}).scalar_one_or_none()
    if row is None:
        raise HTTPException(404,'Equipment not found')
    return Equipment.model_validate_json(row)


@router.get('/studio/equipment',include_in_schema=False)
def page():
    return FileResponse(ROOT/'equipment.html',headers=HEADERS)


@router.get('/live/assets/equipment.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'equipment.js',headers=HEADERS)


@router.get(PATH)
def listing(request: Request,wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        def rows(sql):
            return [dict(r._mapping) for r in conn.execute(text(sql),{'w':wid})]
        items=[{'id':r['item_id'],**Equipment.model_validate_json(r['definition']).model_dump()} for r in rows('SELECT item_id,definition FROM world_equipment WHERE world_id=:w ORDER BY item_id')]
        abilities=[{'id':r['id'],'actor_id':r['actor_id'],**Ability.model_validate_json(r['definition']).model_dump()} for r in rows('SELECT id,actor_id,definition FROM world_abilities WHERE world_id=:w ORDER BY actor_id,id')]
        return reply({'items':items,'abilities':abilities,
                      'actors':rows('SELECT id,name,kind FROM world_actors WHERE world_id=:w ORDER BY name,id'),
                      'inventory':rows('SELECT actor_id,item_id,quantity FROM world_inventory WHERE world_id=:w AND quantity>0'),
                      'loadout':rows('SELECT actor_id,slot,item_id FROM world_loadout WHERE world_id=:w ORDER BY actor_id,slot')})


@router.post(PATH,status_code=201)
def create(request: Request,wid: str,body: CreateEquipment):
    local_only(request);checked_uuid(body.request_id)
    proposed={**body.model_dump(),'kind':'equipment_create'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay,201)
            owner=actor(conn,wid,body.owner_id)
            if conn.execute(text('SELECT count(*) FROM world_equipment WHERE world_id=:w'),{'w':wid}).scalar_one()>=200:
                raise HTTPException(409,'Equipment limit reached')
            iid=secrets.token_hex(16)
            params={'w':wid,'i':iid,'a':body.owner_id,'n':body.name}
            definition=Equipment.model_validate(body.model_dump(include=set(Equipment.model_fields)))
            conn.execute(text('INSERT INTO world_items VALUES (:w,:i,:n)'),params)
            conn.execute(text('INSERT INTO world_equipment VALUES (:w,:i,:d)'),{**params,'d':definition.model_dump_json()})
            ensure_space(conn,wid,body.owner_id,{iid:1})
            conn.execute(text('INSERT INTO world_inventory VALUES (:w,:a,:i,1)'),params)
            return reply(append_event(conn,wid,body.request_id,{'kind':'equipment_create','request':proposed,'result':{'item_id':iid}}, {body.owner_id:f'{owner.name} recebeu {body.name}.'}),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH+'/slot')
def equip(request: Request,wid: str,body: Equip):
    local_only(request);checked_uuid(body.request_id)
    proposed={**body.model_dump(),'kind':'equipment_slot'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            actor(conn,wid,body.actor_id)
            p={'w':wid,'a':body.actor_id,'s':body.slot,'i':body.item_id}
            if body.item_id:
                e=item(conn,wid,body.item_id)
                if e.slot!=body.slot or qty(conn,wid,body.actor_id,body.item_id)!=1:
                    raise HTTPException(409,'Equipment not owned or wrong slot')
                conn.execute(text('INSERT INTO world_loadout VALUES (:w,:a,:s,:i) ON CONFLICT(world_id,actor_id,slot) DO UPDATE SET item_id=excluded.item_id'),p)
            else:
                conn.execute(text('DELETE FROM world_loadout WHERE world_id=:w AND actor_id=:a AND slot=:s'),p)
            return reply(append_event(conn,wid,body.request_id,{'kind':'equipment_slot','request':proposed,'result':{'item_id':body.item_id}},{}))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH+'/abilities',status_code=201)
def create_ability(request: Request,wid: str,body: CreateAbility):
    local_only(request);checked_uuid(body.request_id)
    proposed={**body.model_dump(),'kind':'ability_create'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay,201)
            actor(conn,wid,body.actor_id)
            p={'w':wid,'a':body.actor_id}
            if conn.execute(text('SELECT count(*) FROM world_abilities WHERE world_id=:w AND actor_id=:a'),p).scalar_one()>=30:
                raise HTTPException(409,'Ability limit reached')
            aid=secrets.token_hex(16)
            definition=Ability.model_validate(body.model_dump(include=set(Ability.model_fields)))
            conn.execute(text('INSERT INTO world_abilities VALUES (:w,:a,:id,:d)'),{**p,'id':aid,'d':definition.model_dump_json()})
            return reply(append_event(conn,wid,body.request_id,{'kind':'ability_create','request':proposed,'result':{'ability_id':aid}},{}),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None

