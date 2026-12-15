"""Private NPC goals with ordered milestones based on personally perceived events."""
import secrets
from typing import Annotated
from pydantic import Field, StringConstraints, BaseModel, ConfigDict, model_validator
from sqlalchemy import text
from fastapi import HTTPException
from backend.world.sandbox import Identifier, ResolvedAction, checked_uuid, previous_event, append_event
from backend.events.story import get as story_event

Line=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=240)]


class Milestone(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    label: Line
    event_id: Identifier


class Definition(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    title: Line
    milestones: list[Milestone]=Field(min_length=1,max_length=6)
    share_with_actor: bool=False

    @model_validator(mode='after')
    def distinct(self):
        if len({m.event_id for m in self.milestones})!=len(self.milestones):
            raise ValueError('Duplicate milestone event')
        return self


class Create(ResolvedAction,Definition):
    pass


def perceived_resolution(conn,wid,aid,eid):
    # The NPC must have received a perception of the successful resolution.
    # Only event metadata is read; private plan/result prose is not loaded.
    return conn.execute(text(
        "SELECT 1 FROM world_perceptions p JOIN world_events e "
        "ON e.world_id=p.world_id AND e.request_id=p.request_id "
        "WHERE p.world_id=:w AND p.actor_id=:a "
        "AND json_extract(e.payload,'$.kind')='story_event_resolve' "
        "AND json_extract(e.payload,'$.result.event_id')=:e "
        "AND json_extract(e.payload,'$.result.status')='fired' LIMIT 1"
    ),{'w':wid,'a':aid,'e':eid}).scalar_one_or_none() is not None


def listing(conn,wid,aid):
    rows=conn.execute(text('SELECT id,definition FROM world_npc_goals WHERE world_id=:w AND npc_id=:a ORDER BY id'),{'w':wid,'a':aid})
    result=[]
    for row in rows:
        goal=Definition.model_validate_json(row.definition)
        progress=[]
        previous=True
        for m in goal.milestones:
            done=previous and perceived_resolution(conn,wid,aid,m.event_id)
            progress.append({'label':m.label,'event_id':m.event_id,'done':done})
            previous=done
        count=sum(m['done'] for m in progress)
        result.append({'id':row.id,'title':goal.title,'share_with_actor':goal.share_with_actor,'milestones':progress,'completed':count,'total':len(progress)})
    return result


def actor_context(conn,wid,aid):
    # Only opt-in own goals, never event IDs, future milestone text or other NPC plans.
    result=[]
    for g in listing(conn,wid,aid):
        if not g['share_with_actor']:
            continue
        result.append({'objetivo':g['title'],'concluido':g['completed']==g['total'],
                       'etapas_concluidas':[m['label'] for m in g['milestones'] if m['done']]})
    return result[:4]


def create(conn,wid,aid,body):
    checked_uuid(body.request_id)
    proposed={'kind':'npc_goal_create','npc_id':aid,**body.model_dump()}
    replay=previous_event(conn,wid,body.request_id,proposed)
    if replay is not None:
        return replay
    if conn.execute(text('SELECT count(*) FROM world_npc_goals WHERE world_id=:w AND npc_id=:a'),{'w':wid,'a':aid}).scalar_one()>=8:
        raise HTTPException(409,'NPC goal limit reached')
    for milestone in body.milestones:
        story_event(conn,wid,milestone.event_id)
    gid=secrets.token_hex(16)
    definition=Definition.model_validate(body.model_dump(include=set(Definition.model_fields)))
    conn.execute(text('INSERT INTO world_npc_goals VALUES (:w,:a,:i,:d)'),{'w':wid,'a':aid,'i':gid,'d':definition.model_dump_json()})
    return append_event(conn,wid,body.request_id,{'kind':'npc_goal_create','request':proposed,'result':{'goal_id':gid}},{})
