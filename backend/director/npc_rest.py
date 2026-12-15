"""Confirm an announced rest, not merely the intent to rest."""
import json
from uuid import UUID,uuid5
from sqlalchemy import text
from fastapi import HTTPException
from pydantic import Field
from backend.world.sandbox import ResolvedAction,checked_uuid,previous_event,append_event
from backend.world.journey import active
from backend.combat.tracker import combat
from backend.memory import needs
from backend.director.guided_dialogue import contacts

class Rest(ResolvedAction):
    revision:int=Field(ge=1)
    source_id:str=Field(min_length=36,max_length=36)

def available(conn,wid,cfg):
    if cfg.npc_daily_mode!='manual' or not cfg.npc_initiatives or not active(conn,wid):
        return []
    fight=combat(conn,wid)
    if fight and fight['active']:
        return []
    visible={c['id'] for c in contacts(conn,wid,cfg.contacts)}
    if not visible:
        return []
    # Only the most recent initiative, bound to the same unchanged visit.
    row=conn.execute(text("SELECT request_id,payload FROM world_events WHERE world_id=:w AND json_extract(payload,'$.kind')='npc_initiative' ORDER BY sequence DESC LIMIT 1"),{'w':wid}).one_or_none()
    if not row:
        return []
    result=json.loads(row.payload)['result']
    aid=result['npc_id']
    visit=active(conn,wid)
    if aid not in visible or result['action']!='rest' or result.get('visit_id')!=visit['id']:
        return []
    st=needs.state(conn,wid,aid)
    if st['revision']!=result['need_revision'] or st['needs'].get('fatigue',0)<=0:
        return []
    return [{'source_id':row.request_id,'speaker':result['speaker'],'label':'Confirmar que o NPC descansou'}]

def execute(conn,wid,cfg,body):
    checked_uuid(body.source_id)
    option=next((x for x in available(conn,wid,cfg) if x['source_id']==body.source_id),None)
    if option is None:
        raise HTTPException(409,'Rest no longer available')
    payload=conn.execute(text('SELECT payload FROM world_events WHERE world_id=:w AND request_id=:r'),{'w':wid,'r':body.source_id}).scalar_one()
    aid=json.loads(payload)['result']['npc_id']
    st=needs.state(conn,wid,aid)
    child=str(uuid5(UUID(body.request_id),'npc-rest-v1'))
    needs.change(conn,wid,aid,needs.NeedChange(request_id=child,confirmed=True,revision=st['revision'],expected_minute=st['minute'],operation='rest'))
    return {'speaker':option['speaker'],'line':'Descansou um pouco.'}
