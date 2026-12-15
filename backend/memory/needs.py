"""Opt-in, deterministic NPC needs driven by fictional time, not wall time."""
from typing import Literal
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import text
from backend.world.clock import current
from backend.world.sandbox import ResolvedAction, checked_uuid, previous_event, append_event

RATES = {'hunger':30,'fatigue':45,'social':90}  # fictional minutes per point
ACTIONS = {'eat':('hunger',35,'Fiz uma refeição.'),
           'rest':('fatigue',35,'Descansei.'),
           'socialize':('social',25,'Tive uma interação social.')}


class NeedChange(ResolvedAction):
    revision: int = Field(ge=0)
    expected_minute: int = Field(ge=0)
    operation: Literal['enable','eat','rest','socialize']


def state(conn,wid,aid):
    minute,_,_ = current(conn,wid)
    row = conn.execute(text('SELECT revision,minute,hunger,fatigue,social FROM world_npc_needs WHERE world_id=:w AND npc_id=:a'),{'w':wid,'a':aid}).mappings().one_or_none()
    if row is None:
        return dict(enabled=False,revision=0,minute=minute,needs={},suggestion=None)
    # Absolute minute buckets preserve fractional progress across updates.
    values = {k:min(100,row[k]+max(0,minute//rate-row['minute']//rate)) for k,rate in RATES.items()}
    key = max(values,key=values.get)
    suggestion = next(a for a,(k,_,_) in ACTIONS.items() if k==key) if values[key]>=20 else None
    return dict(enabled=True,revision=row['revision'],minute=minute,needs=values,suggestion=suggestion)


def change(conn,wid,aid,body):
    checked_uuid(body.request_id)
    proposed = {'kind':'npc_needs','npc_id':aid,**body.model_dump()}
    replay = previous_event(conn,wid,body.request_id,proposed)
    if replay is not None:
        return replay
    old = state(conn,wid,aid)
    if old['revision']!=body.revision or old['minute']!=body.expected_minute:
        raise HTTPException(409,'Needs or clock changed')
    values = dict(old['needs'])
    observations = {}
    if body.operation=='enable':
        if old['enabled']:
            raise HTTPException(409,'Needs already enabled')
        values = dict(hunger=0,fatigue=0,social=0)
    else:
        if not old['enabled']:
            raise HTTPException(409,'Needs not enabled')
        key,amount,line = ACTIONS[body.operation]
        if values[key]==0:
            raise HTTPException(409,'No need to satisfy')
        values[key]=max(0,values[key]-amount)
        observations[aid]=line
    conn.execute(text('INSERT INTO world_npc_needs(world_id,npc_id,revision,minute,hunger,fatigue,social) VALUES (:w,:a,:r,:m,:hunger,:fatigue,:social) ON CONFLICT(world_id,npc_id) DO UPDATE SET revision=excluded.revision,minute=excluded.minute,hunger=excluded.hunger,fatigue=excluded.fatigue,social=excluded.social'),{'w':wid,'a':aid,'r':old['revision']+1,'m':old['minute'],**values})
    return append_event(conn,wid,body.request_id,{'kind':'npc_needs','request':proposed,'result':state(conn,wid,aid)},observations)
