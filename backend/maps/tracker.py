"""Physical miniature positions confirmed manually; public map is an explicit snapshot."""
import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import AreaId, HEADERS, ROOT, Snapshot, PublicSnapshot, Target, local_only, master, reply
from backend.world.sandbox import BASE, Identifier, actor, world
from backend.maps.layout import Layout, DEFAULT

router = APIRouter()
PATH = BASE + '/{wid}/map'



class Position(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=0)
    actor_id: Identifier
    area: AreaId
    operation: Literal['place', 'move']
    confirmed: Literal[True]


class PublishMap(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=1)
    target: Target
    visible: list[Identifier] = Field(max_length=32)
    confirmed: Literal[True]
    visible_areas: list[AreaId] | None = Field(default=None, max_length=16)


class EditLayout(Layout):
    revision: int = Field(ge=0)
    confirmed: Literal[True]


def current(conn, wid):
    row = conn.execute(text('SELECT positions,revision,layout FROM world_maps WHERE world_id=:w'), {'w': wid}).one_or_none()
    return (json.loads(row.positions), row.revision, Layout.model_validate_json(row.layout) if row.layout else DEFAULT, bool(row.layout)) if row else ({}, 0, DEFAULT, False)


@router.get('/studio/maps', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'maps.html', headers=HEADERS)


@router.get('/live/assets/maps.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'maps.js', headers=HEADERS)


@router.get(PATH)
def state(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        world(conn, wid)
        positions, revision, layout, custom = current(conn, wid)
        actors = [dict(r._mapping) for r in conn.execute(text('SELECT id,name FROM world_actors WHERE world_id=:w ORDER BY name,id'), {'w': wid})]
        return reply({'revision': revision, 'areas': {a.id:a.name for a in layout.areas}, 'edges': layout.model_dump(mode='json')['edges'], 'layout':layout.model_dump(mode='json'), 'actors': actors, 'positions': positions})


@router.put(PATH + '/position')
def position(request: Request, wid: str, body: Position):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            actor(conn, wid, body.actor_id)
            positions, revision, layout, custom = current(conn, wid)
            if revision != body.revision:
                raise HTTPException(409, 'Map revision changed')
            if body.area not in {a.id for a in layout.areas}:
                raise HTTPException(422, "Unknown area")
            old = positions.get(body.actor_id)
            if body.operation == 'move' and (old is None or not any({old, body.area} == set(edge) for edge in layout.edges)):
                raise HTTPException(409, 'Areas are not adjacent or actor not placed')
            positions[body.actor_id] = body.area
            params = {'w': wid, 'p': json.dumps(positions), 'r': revision}
            if revision == 0:
                conn.execute(text('INSERT INTO world_maps (world_id,positions,revision) VALUES (:w,:p,1)'), params)
            else:
                changed = conn.execute(text('UPDATE world_maps SET positions=:p,revision=revision+1 WHERE world_id=:w AND revision=:r'), params)
                if changed.rowcount != 1:
                    raise HTTPException(409, 'Map revision changed')
            return reply({'revision': revision + 1, 'positions': positions})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; reload map') from None


@router.post(PATH + '/publish')
def publish(request: Request, wid: str, body: PublishMap):
    local_only(request)
    if len(set(body.visible)) != len(body.visible):
        raise HTTPException(422, 'Duplicate visible actors')
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            world(conn, wid)
            positions, revision, layout, custom = current(conn, wid)
            if revision != body.revision:
                raise HTTPException(409, 'Map revision changed')
            ids = {a.id for a in layout.areas}
            revealed = ids if body.visible_areas is None else set(body.visible_areas)
            if not revealed <= ids or (body.visible_areas is not None and len(revealed) != len(body.visible_areas)):
                raise HTTPException(422, "Invalid visible areas")
            if custom and body.visible_areas is None:
                raise HTTPException(422, "Select visible areas explicitly")
            markers = []
            for aid in body.visible:
                if aid not in positions:
                    raise HTTPException(422, 'Visible actor not placed')
                if positions[aid] not in revealed:
                    raise HTTPException(422, "Actor in hidden area")
                markers.append({'name': actor(conn, wid, aid).name, 'area': positions[aid]})
            view = {'markers': markers}
            if custom or body.visible_areas is not None:
                view.update(areas=[a.model_dump() for a in layout.areas if a.id in revealed], edges=[list(e) for e in layout.edges if set(e) <= revealed])
            payload = PublicSnapshot(**Snapshot(kind='map').model_dump(), map_view=view, content={'name': 'Mapa por áreas', 'npc': '', 'items': []})
            conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'), {'s': payload.model_dump_json(exclude_none=True), 'sid': sid, 't': body.target})
            return reply({'status': 'published', 'map_revision': revision})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; reload map') from None


@router.put(PATH + '/layout')
def edit_layout(request: Request, wid: str, body: EditLayout):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            positions, revision, _, _ = current(conn, wid)
            if revision != body.revision:
                raise HTTPException(409, 'Map revision changed')
            if not set(positions.values()) <= {a.id for a in body.areas}:
                raise HTTPException(409, 'Move actors before removing occupied areas')
            layout = Layout(areas=body.areas, edges=body.edges)
            params = {'w':wid, 'r':revision, 'layout':layout.model_dump_json()}
            if revision == 0:
                conn.execute(text("INSERT INTO world_maps (world_id,positions,revision,layout) VALUES (:w,'{}',1,:layout)"), params)
            else:
                changed = conn.execute(text('UPDATE world_maps SET layout=:layout,revision=revision+1 WHERE world_id=:w AND revision=:r'), params)
                if changed.rowcount != 1:
                    raise HTTPException(409, 'Map revision changed')
            return reply({'revision':revision+1, 'layout':layout.model_dump(mode='json')})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; reload map') from None
