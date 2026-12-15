"""Preauthorized private events, executed only on fictional clock advancement."""
import json
from typing import Annotated, Literal
from uuid import UUID, uuid5
from fastapi import HTTPException
from pydantic import Field, StringConstraints, model_validator
from sqlalchemy import text
from backend.world.sandbox import ResolvedAction, actor, checked_uuid, previous_event, append_event
from backend.world.actions import Observation

BUDGET = 5


class Authorization(ResolvedAction):
    enabled: bool
    private_result: Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=1000)]
    observations: list[Observation] = Field(default_factory=list,max_length=12)

    @model_validator(mode='after')
    def distinct(self):
        if len({x.actor_id for x in self.observations})!=len(self.observations):
            raise ValueError('Duplicate observers')
        if not self.enabled and self.observations:
            raise ValueError('Disabled event cannot have observations')
        return self


def configure(conn,wid,eid,body):
    from backend.events.story import get
    checked_uuid(body.request_id)
    proposed={'kind':'timed_event_config','event_id':eid,**body.model_dump()}
    replay=previous_event(conn,wid,body.request_id,proposed)
    if replay is not None:
        return replay
    event=get(conn,wid,eid)
    if event['status']!='pending':
        raise HTTPException(409,'Event already resolved')
    if body.enabled and (event['earliest_minute'] is None or event['location_id'] is not None):
        raise HTTPException(422,'Timed events require a time and no party-location gate')
    for o in body.observations:
        if actor(conn,wid,o.actor_id).kind!='npc':
            raise HTTPException(422,'Only NPCs may observe private timed events')
    if body.enabled:
        conn.execute(text('INSERT INTO world_timed_events VALUES (:w,:e,:d) ON CONFLICT(world_id,event_id) DO UPDATE SET definition=excluded.definition'),{'w':wid,'e':eid,'d':body.model_dump_json()})
    else:
        conn.execute(text('DELETE FROM world_timed_events WHERE world_id=:w AND event_id=:e'),{'w':wid,'e':eid})
    return append_event(conn,wid,body.request_id,{'kind':'timed_event_config','request':proposed,'result':{'enabled':body.enabled}},{})


def authorized(conn,wid):
    return {r.event_id:Authorization.model_validate_json(r.definition) for r in conn.execute(text('SELECT event_id,definition FROM world_timed_events WHERE world_id=:w'),{'w':wid})}


def tick(conn,wid,minute,request_id):
    from backend.events.story import get, blockers, statuses
    rules=authorized(conn,wid)
    if not rules:
        return []
    states=statuses(conn,wid)
    eligible=[]
    for eid,rule in rules.items():
        if states.get(eid)!='pending':
            continue
        event=get(conn,wid,eid)
        if event['earliest_minute'] is not None and event['location_id'] is None and not blockers(event,minute,None,states):
            eligible.append((event['earliest_minute'],eid,rule))
    # Snapshot eligibility: no cascade during a single clock operation.
    fired=[]
    for _,eid,rule in sorted(eligible,key=lambda x:(x[0],x[1]))[:BUDGET]:
        changed=conn.execute(text("UPDATE world_story_events SET status='fired',resolved_minute=:m WHERE world_id=:w AND id=:e AND status='pending'"),{'w':wid,'e':eid,'m':minute})
        if changed.rowcount!=1:
            raise HTTPException(409,'Timed event changed')
        rid=str(uuid5(UUID(request_id),'timed-event:'+eid))
        request={'kind':'story_event_resolve','event_id':eid,'decision':'fire','source_clock':request_id,'private_result':rule.private_result}
        append_event(conn,wid,rid,{'kind':'story_event_resolve','request':request,'result':{'event_id':eid,'status':'fired','minute':minute}},{o.actor_id:o.description for o in rule.observations})
        from backend.campaigns.quests import complete_for_event
        complete_for_event(conn,wid,eid,rid)
        fired.append(eid)
    return fired
