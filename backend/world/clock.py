"""Fictional time, daily schedules and opt-in execution of routine transitions."""
import json
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.cinema.library import get as get_scene
from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.world.sandbox import BASE, Identifier, ResolvedAction, actor, world, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/clock'
DAY = 1440
MAX_MINUTE = 100_000_000


class Interval(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    start: int = Field(ge=0, lt=DAY)
    end: int = Field(ge=0, le=DAY)
    scene_id: Identifier

    @model_validator(mode='after')
    def valid_interval(self):
        if self.start == self.end:
            raise ValueError('Empty interval; use 0 to 1440 for all day')
        return self

    def active(self, minute):
        return self.start <= minute < self.end if self.start < self.end else minute >= self.start or minute < self.end

    def segments(self):
        return [(self.start, self.end)] if self.start < self.end else [(self.start, DAY), (0, self.end)]


class Routine(Interval):
    actor_id: Identifier
    activity: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Schedule(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    hours: list[Interval] = Field(default_factory=list, max_length=60)
    routines: list[Routine] = Field(default_factory=list, max_length=60)

    @model_validator(mode='after')
    def no_overlap(self):
        for entries, key in ((self.hours, 'scene_id'), (self.routines, 'actor_id')):
            seen = {}
            for entry in entries:
                intervals = seen.setdefault(getattr(entry, key), [])
                for a, b in entry.segments():
                    if a == b:
                        continue
                    if any(a < y and x < b for x, y in intervals):
                        raise ValueError('Overlapping schedule intervals')
                    intervals.append((a, b))
        return self


class Edit(Schedule):
    revision: int = Field(ge=0)
    confirmed: Literal[True]


class Advance(ResolvedAction):
    revision: int = Field(ge=0)
    minutes: int = Field(ge=1, le=7*DAY)
    simulate_routines: bool = False


def current(conn, wid):
    row = conn.execute(text('SELECT minute,revision,schedule FROM world_clocks WHERE world_id=:w'), {'w':wid}).one_or_none()
    return (row.minute, row.revision, Schedule.model_validate_json(row.schedule)) if row else (480, 0, Schedule())


def store(conn, wid, minute, revision, schedule):
    params = {'w':wid, 'm':minute, 'r':revision, 's':schedule.model_dump_json()}
    if revision == 0:
        conn.execute(text('INSERT INTO world_clocks VALUES (:w,:m,1,:s)'), params)
    else:
        changed = conn.execute(text('UPDATE world_clocks SET minute=:m,revision=revision+1,schedule=:s WHERE world_id=:w AND revision=:r'), params)
        if changed.rowcount != 1:
            raise HTTPException(409, 'Clock revision changed')


def time_info(minute):
    day, md = divmod(minute, DAY)
    h, m = divmod(md, 60)
    phase = 'dawn' if 6 <= h < 8 else 'day' if 8 <= h < 18 else 'dusk' if 18 <= h < 20 else 'night'
    return {'minute':minute, 'day':day+1, 'hour':h, 'minute_of_hour':m, 'phase':phase}


def state_data(conn, wid):
    minute, revision, schedule = current(conn, wid)
    md = minute % DAY
    scene_rows = [dict(r._mapping) for r in conn.execute(text('SELECT id,name FROM scene_templates ORDER BY name,id'))]
    actors = [dict(r._mapping) for r in conn.execute(text("SELECT id,name FROM world_actors WHERE world_id=:w AND kind='npc' ORDER BY name,id"), {'w':wid})]
    opening = {s['id']:None for s in scene_rows}
    for interval in schedule.hours:
        opening[interval.scene_id] = bool(opening[interval.scene_id]) or interval.active(md)
    planned = {a['id']:None for a in actors}
    for routine in schedule.routines:
        if routine.active(md):
            planned[routine.actor_id] = {'scene_id':routine.scene_id, 'activity':routine.activity}
    return {**time_info(minute), 'revision':revision, 'schedule':schedule.model_dump(), 'scenes':scene_rows,
            'actors':actors, 'opening':opening, 'planned':planned}


@router.get('/studio/clock', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'clock.html', headers=HEADERS)


@router.get('/live/assets/clock.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'clock.js', headers=HEADERS)


@router.get(PATH)
def state(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        world(conn, wid)
        return reply(state_data(conn, wid))


@router.put(PATH + '/schedule')
def edit(request: Request, wid: str, body: Edit):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            minute, revision, _ = current(conn, wid)
            if body.revision != revision:
                raise HTTPException(409, 'Clock revision changed')
            for sid in {entry.scene_id for entry in [*body.hours, *body.routines]}:
                get_scene(conn, sid)
            for aid in {entry.actor_id for entry in body.routines}:
                if actor(conn, wid, aid).kind != 'npc':
                    raise HTTPException(422, 'Only NPC schedules are supported')
            store(conn, wid, minute, revision, Schedule(hours=body.hours, routines=body.routines))
            return reply(state_data(conn, wid))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; reload clock') from None


def routine_transitions(schedule, start, end):
    """Compute real changes at daily boundaries, not every minute of elapsed time."""
    grouped = {}
    for routine in schedule.routines:
        grouped.setdefault(routine.actor_id, []).append(routine)
    transitions = []
    for aid, routines in grouped.items():
        boundaries = {b % DAY for r in routines for b in (r.start, r.end)}
        def activity(minute):
            r = next((r for r in routines if r.active(minute % DAY)), None)
            return {'scene_id':r.scene_id,'activity':r.activity} if r else None
        for day in range(start // DAY, end // DAY + 1):
            for boundary in sorted(boundaries):
                at = day * DAY + boundary
                if not start < at <= end:
                    continue
                before, after = activity(at-1), activity(at)
                if before != after:
                    transitions.append({'actor_id':aid,'minute':at,'before':before,'after':after})
    return sorted(transitions,key=lambda x:(x['minute'],x['actor_id']))


def routine_observations(conn,wid,transitions):
    grouped = {}
    scene_names = {}
    for t in transitions:
        actor(conn,wid,t['actor_id'])
        info = time_info(t['minute'])
        after = t['after']
        if after:
            sid = after['scene_id']
            if sid not in scene_names:
                scene_names[sid] = get_scene(conn,sid)['name']
            action = 'Iniciei '+after['activity']+' em '+scene_names[sid]+'.'
        else:
            action = 'Encerrei minha atividade programada.'
        grouped.setdefault(t['actor_id'],[]).append(
            f'Dia {info["day"]}, {info["hour"]:02d}:{info["minute_of_hour"]:02d}: {action}')
    # The private event retains every transition; subjective memory retains
    # a bounded summary with the most recent activities.
    return {aid:(' '.join(lines[-5:]))[-1100:] for aid,lines in grouped.items()}


@router.post(PATH + '/advance')
def advance(request: Request, wid: str, body: Advance):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind':'clock_advance'}
    if not body.simulate_routines:
        proposed.pop('simulate_routines')  # preserve replay of legacy clock events
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            minute, revision, schedule = current(conn, wid)
            if revision != body.revision:
                raise HTTPException(409, 'Clock revision changed')
            new_minute = minute + body.minutes
            if new_minute > MAX_MINUTE:
                raise HTTPException(409, 'Clock limit reached')
            store(conn, wid, new_minute, revision, schedule)
            result = {**time_info(new_minute), 'revision':revision+1}
            observations = {}
            if body.simulate_routines:
                transitions = routine_transitions(schedule,minute,new_minute)
                result['routine_transitions'] = transitions
                observations = routine_observations(conn,wid,transitions)
            from backend.events.timed import tick
            fired=tick(conn,wid,new_minute,body.request_id)
            from backend.director.npc_daily import tick as daily_tick
            daily_tick(conn,wid,minute,new_minute,body.request_id)
            if fired:
                result['timed_events']=fired
            return reply(append_event(conn, wid, body.request_id, {'kind':'clock_advance','request':proposed,'result':result}, observations))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None
