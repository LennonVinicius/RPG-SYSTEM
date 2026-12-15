"""Explicit party visits and contextual prepared cues; private sandbox only."""
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.cinema.library import get as scene
from backend.director.live import HEADERS, ROOT, Snapshot, Target, local_only, master, reply
from backend.voice.cues import COLS, get as cue_get, metadata
from backend.world.clock import current as clock
from backend.world.sandbox import BASE, Identifier, Short, ResolvedAction, actor, world, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/journey'


class Command(ResolvedAction):
    operation: Literal['create_location','enter','leave','encounter','cue']
    value: Identifier
    name: Short | None = None
    npc_id: Identifier | None = None
    target: Target | None = None
    visit_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None


def active(conn, wid):
    return conn.execute(text('SELECT v.*,l.scene_id,l.name FROM world_visits v JOIN world_locations l ON l.world_id=v.world_id AND l.id=v.location_id WHERE v.world_id=:w AND v.departed IS NULL'), {'w':wid}).mappings().one_or_none()


def count_visits(conn, wid, lid):
    return conn.execute(text('SELECT count(*) FROM world_visits WHERE world_id=:w AND location_id=:l'), {'w':wid,'l':lid}).scalar_one()


def eligible(conn, wid, visit, cue, npc_id):
    if not visit or cue['scene_id'] != visit['scene_id'] or not cue['sha256']:
        return None
    kind = cue['kind']
    if cue['character_id']:
        if not npc_id:
            return None
        binding = conn.execute(text('SELECT template_id FROM world_actor_bindings WHERE world_id=:w AND actor_id=:a'), {'w':wid,'a':npc_id}).scalar_one_or_none()
        if binding != cue['character_id']:
            return None
        encounter = conn.execute(text('SELECT visit_id FROM world_encounters WHERE world_id=:w AND actor_id=:a'), {'w':wid,'a':npc_id}).scalar_one_or_none()
        if not encounter or (kind == 'greeting' and encounter != visit['id']):
            return None
    elif npc_id or kind == 'greeting':
        return None
    if kind == 'scene_intro' and count_visits(conn,wid,visit['location_id']) != 1:
        return None
    scope = 'greeting:'+npc_id if kind == 'greeting' else 'intro:'+visit['location_id'] if kind == 'scene_intro' else 'cue:'+cue['id']
    used = conn.execute(text('SELECT 1 FROM world_cue_uses WHERE world_id=:w AND scope=:s'), {'w':wid,'s':scope}).scalar_one_or_none()
    return None if used else scope


@router.get('/studio/journey', include_in_schema=False)
def page():
    return FileResponse(ROOT/'journey.html', headers=HEADERS)


@router.get('/live/assets/journey.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'journey.js', headers=HEADERS)


@router.get(PATH)
def state(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        world(conn,wid)
        v = active(conn,wid)
        rows = lambda sql: [dict(r._mapping) for r in conn.execute(text(sql), {'w':wid})]
        actors = rows("SELECT id,name FROM world_actors WHERE world_id=:w AND kind='npc' ORDER BY name,id")
        options = []
        if v:
            for row in conn.execute(text(f'SELECT {COLS} FROM audio_cues WHERE scene_id=:s ORDER BY title,id'), {'s':v['scene_id']}):
                cue = metadata(row)
                for aid in ([a['id'] for a in actors] if cue['character_id'] else [None]):
                    if eligible(conn,wid,v,cue,aid):
                        options.append({'id':cue['id'],'title':cue['title'],'kind':cue['kind'],'condition_note':cue['condition_note'],'line':cue['line'],'npc_id':aid})
        return reply({'active':dict(v) if v else None, 'locations':rows('SELECT id,name,scene_id FROM world_locations WHERE world_id=:w ORDER BY name,id'),
                      'visits':rows('SELECT id,location_id,entered,departed FROM world_visits WHERE world_id=:w ORDER BY entered DESC,rowid DESC LIMIT 100'),
                      'encounters':rows('SELECT actor_id,visit_id,minute FROM world_encounters WHERE world_id=:w ORDER BY minute,actor_id'),
                      'actors':actors,'cues':options})


@router.post(PATH)
def command(request: Request, wid: str, body: Command):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {**body.model_dump(),'kind':'journey'}
    if (body.operation == 'create_location') != (body.name is not None) or (body.operation == 'cue') != (body.target is not None) or (body.operation != 'cue' and body.npc_id is not None):
        raise HTTPException(422,'Invalid command fields')
    if (body.operation in ('leave','encounter','cue')) != (body.visit_id is not None):
        raise HTTPException(422,'Expected active visit identifier')
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn,request)
            world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            v = active(conn,wid)
            minute = clock(conn,wid)[0]
            result = {'operation':body.operation,'minute':minute}
            p = {'w':wid,'value':body.value,'m':minute}
            if body.operation == 'create_location':
                scene(conn,body.value)
                lid = secrets.token_hex(16)
                conn.execute(text('INSERT INTO world_locations VALUES (:w,:id,:value,:name)'), {**p,'id':lid,'name':body.name})
                result['location_id'] = lid
            elif body.operation == 'enter':
                if v:
                    raise HTTPException(409,'Leave current location first')
                if not conn.execute(text('SELECT 1 FROM world_locations WHERE world_id=:w AND id=:value'),p).scalar_one_or_none():
                    raise HTTPException(404,'Location not found')
                first = count_visits(conn,wid,body.value)==0
                conn.execute(text('INSERT INTO world_visits VALUES (:w,:id,:value,:m,NULL)'), {**p,'id':body.request_id})
                result.update(visit_id=body.request_id,first_visit=first)
            elif not v or v['id'] != body.visit_id:
                raise HTTPException(409,'Active visit changed')
            elif body.operation == 'leave':
                if v['location_id'] != body.value:
                    raise HTTPException(409,'Active location changed')
                conn.execute(text('UPDATE world_visits SET departed=:m WHERE world_id=:w AND id=:id'),{**p,'id':v['id']})
            elif body.operation == 'encounter':
                if actor(conn,wid,body.value).kind != 'npc':
                    raise HTTPException(422,'Select NPC')
                changed = conn.execute(text('INSERT INTO world_encounters VALUES (:w,:value,:visit,:m) ON CONFLICT(world_id,actor_id) DO NOTHING'),{**p,'visit':v['id']})
                result['first_encounter'] = changed.rowcount == 1
            else:
                cue = cue_get(conn,body.value)
                scope = eligible(conn,wid,v,cue,body.npc_id)
                if scope is None:
                    raise HTTPException(409,'Cue not eligible for active visit')
                location_scene = scene(conn,v['scene_id'])
                name = actor(conn,wid,body.npc_id).name if body.npc_id else 'Narrador'
                snapshot = Snapshot(scene=location_scene['art'],kind='dialogue',line=cue['line']).model_dump()
                snapshot['content'] = {'name':v['name'],'npc':name,'items':[]}
                conn.execute(text('INSERT INTO world_cue_uses VALUES (:w,:scope,:value,:visit)'),{**p,'scope':scope,'visit':v['id']})
                conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'), {'s':json.dumps(snapshot,ensure_ascii=False),'sid':sid,'t':body.target})
                result['published'] = True
            return reply(append_event(conn,wid,body.request_id,{'kind':'journey','request':proposed,'result':result},{}))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
