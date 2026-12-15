"""Private quest plans and explicitly revealed public journal entries."""
import json
import secrets
from uuid import UUID, uuid5
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, PublicSnapshot, Target, local_only, master, reply
from backend.events.story import get as story_event
from backend.world.sandbox import BASE, Identifier, Short, ResolvedAction, world, checked_uuid, previous_event, append_event, actor, item_name, MAX_QUANTITY

router = APIRouter()
PATH = BASE + '/{wid}/quests'
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class CompletionPath(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    event_id: Identifier
    objective: int = Field(ge=0, lt=12)


class PlannedReward(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    actor_id: Identifier
    xp: int = Field(default=0, ge=0, le=100000)
    source: Identifier | None = None
    item: Identifier | None = None
    quantity: int = Field(default=0, ge=0, le=MAX_QUANTITY)

    @model_validator(mode='after')
    def shape(self):
        if self.quantity:
            if not self.source or not self.item or self.source==self.actor_id:
                raise ValueError('Reward needs a distinct source and item')
        elif self.source is not None or self.item is not None:
            raise ValueError('Unexpected stock fields')
        if not self.xp and not self.quantity:
            raise ValueError('Empty reward')
        return self


def validate_rewards(conn,wid,rewards):
    for reward in rewards:
        if actor(conn,wid,reward.actor_id).kind!='pc':
            raise HTTPException(422,'Reward recipient must be a player')
        if reward.quantity:
            actor(conn,wid,reward.source)
            item_name(conn,wid,reward.item)


class Definition(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    title: Short
    description: Line
    private_notes: Line
    objectives: list[Line] = Field(min_length=1, max_length=12)
    prerequisite_id: Identifier | None = None
    completion_paths: list[CompletionPath] = Field(default_factory=list, max_length=8)
    planned_rewards: list[PlannedReward] = Field(default_factory=list, max_length=12)

    @model_validator(mode='after')
    def distinct_paths(self):
        if len({p.actor_id for p in self.planned_rewards})!=len(self.planned_rewards):
            raise ValueError('One planned reward per character')
        if len({p.event_id for p in self.completion_paths})!=len(self.completion_paths):
            raise ValueError('Duplicate completion event')
        if any(p.objective>=len(self.objectives) for p in self.completion_paths):
            raise ValueError('Unknown completion objective')
        return self


class Create(ResolvedAction, Definition):
    pass


class Command(ResolvedAction):
    revision: int = Field(ge=1)
    operation: Literal['offer','accept','decline','reveal','check','complete','fail','publish']
    objective: int | None = Field(default=None, ge=0, lt=12)
    target: Target | None = None


def decode(row):
    return {'id':row.id, **Definition.model_validate_json(row.definition).model_dump(),
            'status':row.status, 'progress':json.loads(row.progress), 'revision':row.revision}


def get(conn,wid,qid):
    row = conn.execute(text('SELECT id,definition,status,progress,revision FROM world_quests WHERE world_id=:w AND id=:id'),{'w':wid,'id':qid}).one_or_none()
    if row is None:
        raise HTTPException(404,'Quest not found')
    return decode(row)


def public_entry(q):
    return {'title':q['title'],'description':q['description'],'status':q['status'],
            'objectives':[{'text':label,'done':p['done']} for label,p in zip(q['objectives'],q['progress']) if p['visible']]}


def complete_for_event(conn,wid,eid,source_id):
    """Only active quests opt into event-driven completion. No quest auto-acceptance."""
    rows=conn.execute(text("SELECT id,definition,status,progress,revision FROM world_quests WHERE world_id=:w AND status='active' ORDER BY id"),{'w':wid}).all()
    for row in rows:
        q=decode(row)
        path=next((p for p in q['completion_paths'] if p['event_id']==eid),None)
        if path is None:
            continue
        progress=q['progress']
        progress[path['objective']]={'visible':True,'done':True}
        changed=conn.execute(text("UPDATE world_quests SET status='completed',progress=:p,revision=revision+1 WHERE world_id=:w AND id=:i AND revision=:r AND status='active'"),{'p':json.dumps(progress),'w':wid,'i':q['id'],'r':q['revision']})
        if changed.rowcount!=1:
            raise HTTPException(409,'Quest changed during event')
        rid=str(uuid5(UUID(source_id),'quest-path:'+q['id']))
        result={'quest_id':q['id'],'status':'completed','revision':q['revision']+1}
        append_event(conn,wid,rid,{'kind':'quest_path_completed','request':{'event_id':eid,'objective':path['objective'],'source_event':source_id},'result':result},{})


@router.get('/studio/quests', include_in_schema=False)
def page():
    return FileResponse(ROOT/'quests.html',headers=HEADERS)


@router.get('/live/assets/quests.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'quests.js',headers=HEADERS)


@router.get(PATH)
def listing(request: Request,wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        rows = conn.execute(text('SELECT id,definition,status,progress,revision FROM world_quests WHERE world_id=:w ORDER BY id'),{'w':wid})
        return reply([decode(r) for r in rows])


@router.post(PATH,status_code=201)
def create(request: Request,wid: str,body: Create):
    local_only(request);checked_uuid(body.request_id)
    proposed = {**body.model_dump(),'kind':'quest_create'}
    if not body.completion_paths:
        proposed.pop('completion_paths')
    if not body.planned_rewards:
        proposed.pop('planned_rewards')
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay,201)
            if conn.execute(text('SELECT count(*) FROM world_quests WHERE world_id=:w'),{'w':wid}).scalar_one() >= 100:
                raise HTTPException(409,'Quest limit reached')
            if body.prerequisite_id:
                story_event(conn,wid,body.prerequisite_id)
            for path in body.completion_paths:
                story_event(conn,wid,path.event_id)
            validate_rewards(conn,wid,body.planned_rewards)
            qid = secrets.token_hex(16)
            definition = Definition.model_validate(body.model_dump(include=set(Definition.model_fields)))
            progress = [{'visible':False,'done':False} for _ in body.objectives]
            conn.execute(text("INSERT INTO world_quests VALUES (:w,:id,:d,'hidden',:p,1)"),{'w':wid,'id':qid,'d':definition.model_dump_json(),'p':json.dumps(progress)})
            return reply(append_event(conn,wid,body.request_id,{'kind':'quest_create','request':proposed,'result':{'quest_id':qid}},{}),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH+'/{qid}/command')
def command(request: Request,wid: str,qid: Identifier,body: Command):
    local_only(request);checked_uuid(body.request_id)
    if (body.operation in ('reveal','check')) != (body.objective is not None) or (body.operation=='publish') != (body.target is not None):
        raise HTTPException(422,'Invalid command fields')
    proposed = {**body.model_dump(),'kind':'quest_command','quest_id':qid}
    try:
        with request.app.state.engine.begin() as conn:
            sid=master(conn,request);world(conn,wid)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            q=get(conn,wid,qid)
            if q['revision']!=body.revision:
                raise HTTPException(409,'Quest revision changed')
            status, progress, op = q['status'],q['progress'],body.operation
            if op=='offer' and status=='hidden':
                if q['prerequisite_id'] and story_event(conn,wid,q['prerequisite_id'])['status']!='fired':
                    raise HTTPException(409,'Quest prerequisite not met')
                status='offered'
            elif op=='accept' and status=='offered':status='active'
            elif op=='decline' and status=='offered':status='declined'
            elif op=='fail' and status=='active':status='failed'
            elif op=='complete' and status=='active' and not q['completion_paths'] and all(p['done'] for p in progress):status='completed'
            elif op in ('reveal','check') and status in ('offered','active'):
                if body.objective>=len(progress):raise HTTPException(422,'Unknown objective')
                p=progress[body.objective]
                if op=='reveal' and not p['visible']:p['visible']=True
                elif op=='check' and status=='active' and p['visible'] and not p['done']:p['done']=True
                else:raise HTTPException(409,'Objective operation not allowed')
            elif op=='publish' and status!='hidden':
                snapshot=PublicSnapshot(kind='document',quest_view=public_entry(q))
                conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),{'s':snapshot.model_dump_json(exclude_none=True),'sid':sid,'t':body.target})
            else:raise HTTPException(409,'Quest operation not allowed')
            if op!='publish':
                changed=conn.execute(text('UPDATE world_quests SET status=:s,progress=:p,revision=revision+1 WHERE world_id=:w AND id=:id AND revision=:r'),{'s':status,'p':json.dumps(progress),'w':wid,'id':qid,'r':body.revision})
                if changed.rowcount!=1:raise HTTPException(409,'Quest revision changed')
            result={'quest_id':qid,'status':status,'revision':body.revision+(op!='publish')}
            return reply(append_event(conn,wid,body.request_id,{'kind':'quest_command','request':proposed,'result':result},{}))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
