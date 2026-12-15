"""A confirmed meal consumes an explicitly authorized food from the NPC's own stock."""
import json
from uuid import UUID,uuid5
from sqlalchemy import text
from fastapi import HTTPException
from pydantic import Field
from backend.world.sandbox import Identifier,ResolvedAction,checked_uuid,append_event
from backend.world.journey import active
from backend.combat.tracker import combat
from backend.memory import needs
from backend.director.guided_dialogue import contacts

class Meal(ResolvedAction):
    revision:int=Field(ge=1)
    source_id:str=Field(min_length=36,max_length=36)
    item_id:Identifier

def validate_food(conn,wid,items):
    if len(set(items))!=len(items) or 'coin' in items:
        raise HTTPException(422,'Invalid food items')
    for iid in items:
        if not conn.execute(text('SELECT 1 FROM world_items WHERE world_id=:w AND id=:i'),{'w':wid,'i':iid}).scalar_one_or_none():
            raise HTTPException(422,'Unknown food item')

def available(conn,wid,cfg):
    if cfg.npc_daily_mode!='manual' or not cfg.npc_initiatives or not cfg.npc_food_items:
        return []
    visit=active(conn,wid)
    fight=combat(conn,wid)
    if not visit or (fight and fight['active']):
        return []
    visible={c['id'] for c in contacts(conn,wid,cfg.contacts)}
    row=conn.execute(text("SELECT request_id,payload FROM world_events WHERE world_id=:w AND json_extract(payload,'$.kind')='npc_initiative' ORDER BY sequence DESC LIMIT 1"),{'w':wid}).one_or_none()
    if not row:
        return []
    result=json.loads(row.payload)['result']
    aid=result['npc_id']
    if aid not in visible or result['action']!='eat' or result.get('visit_id')!=visit['id']:
        return []
    st=needs.state(conn,wid,aid)
    if st['revision']!=result['need_revision'] or st['needs'].get('hunger',0)<=0:
        return []
    # Only offer food types actually available to this NPC; never disclose quantities.
    rows=conn.execute(text('SELECT i.id,i.name FROM world_items i JOIN world_inventory s ON s.world_id=i.world_id AND s.item_id=i.id WHERE i.world_id=:w AND s.actor_id=:a AND s.quantity>0 ORDER BY i.id'),{'w':wid,'a':aid})
    food=[{'id':r.id,'name':r.name} for r in rows if r.id in cfg.npc_food_items]
    return [{'source_id':row.request_id,'speaker':result['speaker'],'foods':food}] if food else []

def execute(conn,wid,cfg,body):
    checked_uuid(body.source_id)
    option=next((x for x in available(conn,wid,cfg) if x['source_id']==body.source_id),None)
    if not option or body.item_id not in {x['id'] for x in option['foods']}:
        raise HTTPException(409,'Meal or food no longer available')
    payload=conn.execute(text('SELECT payload FROM world_events WHERE world_id=:w AND request_id=:r'),{'w':wid,'r':body.source_id}).scalar_one()
    aid=json.loads(payload)['result']['npc_id']
    st=needs.state(conn,wid,aid)
    changed=conn.execute(text('UPDATE world_inventory SET quantity=quantity-1 WHERE world_id=:w AND actor_id=:a AND item_id=:i AND quantity>=1'),{'w':wid,'a':aid,'i':body.item_id})
    if changed.rowcount!=1:
        raise HTTPException(409,'Food unavailable')
    child=str(uuid5(UUID(body.request_id),'npc-meal-v1'))
    needs.change(conn,wid,aid,needs.NeedChange(request_id=child,confirmed=True,revision=st['revision'],expected_minute=st['minute'],operation='eat'))
    name=next(x['name'] for x in option['foods'] if x['id']==body.item_id)
    return {'actor_id':aid,'item_id':body.item_id,'quantity':1,'speaker':option['speaker'],'line':'Comeu '+name+'.'}
