"""One-shot narrative events; conditions evaluated on demand, never auto-executed."""
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.world.clock import current as clock, MAX_MINUTE
from backend.world.journey import active
from backend.world.sandbox import BASE, Identifier, ResolvedAction, Short, actor, world, checked_uuid, previous_event, append_event
from backend.world.actions import Observation
from backend.events import timed

router = APIRouter()
PATH = BASE + '/{wid}/story-events'
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
MAX_EVENTS = 200


class Definition(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    title: Short
    private_plan: Line
    earliest_minute: int | None = Field(default=None, ge=0, le=MAX_MINUTE)
    location_id: Identifier | None = None
    prerequisite_id: Identifier | None = None


class Create(ResolvedAction, Definition):
    pass


class Resolve(ResolvedAction):
    decision: Literal['fire', 'cancel']
    private_result: Line
    observations: list[Observation] = Field(default_factory=list, max_length=12)

    @model_validator(mode='after')
    def validate_observers(self):
        if len({o.actor_id for o in self.observations}) != len(self.observations):
            raise ValueError('Duplicate observers')
        if self.decision == 'cancel' and self.observations:
            raise ValueError('Cancellation cannot produce observations')
        return self


def get(conn, wid, eid):
    row = conn.execute(text('SELECT id,definition,status,resolved_minute FROM world_story_events WHERE world_id=:w AND id=:id'), {'w':wid,'id':eid}).one_or_none()
    if row is None:
        raise HTTPException(404, 'Story event not found')
    return {'id':row.id, **Definition.model_validate_json(row.definition).model_dump(), 'status':row.status, 'resolved_minute':row.resolved_minute}


def blockers(event, minute, visit, statuses):
    result = []
    if event['status'] != 'pending':
        return ['resolved']
    if event['earliest_minute'] is not None and minute < event['earliest_minute']:
        result.append('time')
    if event['location_id'] is not None and (not visit or visit['location_id'] != event['location_id']):
        result.append('location')
    if event['prerequisite_id'] is not None and statuses.get(event['prerequisite_id']) != 'fired':
        result.append('prerequisite')
    return result


def statuses(conn,wid):
    return dict(conn.execute(text('SELECT id,status FROM world_story_events WHERE world_id=:w'), {'w':wid}).all())


@router.get('/studio/events', include_in_schema=False)
def page():
    return FileResponse(ROOT/'events.html', headers=HEADERS)


@router.get('/live/assets/events.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'events.js', headers=HEADERS)


@router.get(PATH)
def listing(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        world(conn,wid)
        minute = clock(conn,wid)[0]
        visit = active(conn,wid)
        states = statuses(conn,wid)
        events = []
        scheduled = timed.authorized(conn,wid)
        for eid in states:
            event = get(conn,wid,eid)
            reasons = blockers(event,minute,visit,states)
            events.append({**event,'eligible':not reasons,'blockers':reasons,'timed_authorized':eid in scheduled})
        return reply({'minute':minute,'events':sorted(events,key=lambda e:(not e['eligible'],e['title'],e['id']))})


@router.post(PATH, status_code=201)
def create(request: Request, wid: str, body: Create):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {**body.model_dump(),'kind':'story_event_create'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay,201)
            if conn.execute(text('SELECT count(*) FROM world_story_events WHERE world_id=:w'),{'w':wid}).scalar_one() >= MAX_EVENTS:
                raise HTTPException(409,'Story event limit reached')
            if body.location_id and not conn.execute(text('SELECT 1 FROM world_locations WHERE world_id=:w AND id=:id'),{'w':wid,'id':body.location_id}).scalar_one_or_none():
                raise HTTPException(404,'Location not found')
            if body.prerequisite_id:
                get(conn,wid,body.prerequisite_id)
            eid = secrets.token_hex(16)
            definition = Definition.model_validate(body.model_dump(include=set(Definition.model_fields)))
            conn.execute(text("INSERT INTO world_story_events VALUES (:w,:id,:d,'pending',NULL)"),{'w':wid,'id':eid,'d':definition.model_dump_json()})
            return reply(append_event(conn,wid,body.request_id,{'kind':'story_event_create','request':proposed,'result':{'event_id':eid}},{}),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH + '/{eid}/resolve')
def resolve(request: Request, wid: str, eid: Identifier, body: Resolve):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {**body.model_dump(),'kind':'story_event_resolve','event_id':eid,'observations':sorted((o.model_dump() for o in body.observations),key=lambda o:o['actor_id'])}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            event = get(conn,wid,eid)
            minute = clock(conn,wid)[0]
            if event['status'] != 'pending' or (body.decision == 'fire' and blockers(event,minute,active(conn,wid),statuses(conn,wid))):
                raise HTTPException(409,'Story event is not eligible')
            observations = {o.actor_id:o.description for o in body.observations}
            for aid in observations:
                actor(conn,wid,aid)
            status = 'fired' if body.decision == 'fire' else 'cancelled'
            changed = conn.execute(text("UPDATE world_story_events SET status=:s,resolved_minute=:m WHERE world_id=:w AND id=:id AND status='pending'"),{'s':status,'m':minute,'w':wid,'id':eid})
            if changed.rowcount != 1:
                raise HTTPException(409,'Story event already resolved')
            result=append_event(conn,wid,body.request_id,{'kind':'story_event_resolve','request':proposed,'result':{'event_id':eid,'status':status,'minute':minute}},observations)
            if status=='fired':
                from backend.campaigns.quests import complete_for_event
                complete_for_event(conn,wid,eid,body.request_id)
            return reply(result)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH+'/{eid}/timed')
def authorize_timed(request:Request,wid:str,eid:Identifier,body:timed.Authorization):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            world(conn,wid)
            return reply(timed.configure(conn,wid,eid,body))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
