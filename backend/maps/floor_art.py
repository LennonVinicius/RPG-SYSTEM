"""Approved complete map images; partial disclosure always uses schematic geometry."""
import hashlib
from typing import Annotated,Literal
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.director.live import ROOT,HEADERS,local_only,master,reply
from backend.world.sandbox import BASE,Identifier,world

router=APIRouter()
PATH=BASE+'/{wid}/floor-art/{lid}'
Id=Annotated[str,StringConstraints(pattern=r'^[0-9a-f]{32}$')]

class Edit(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=0)
    map_revision:int=Field(ge=1)
    asset_id:Id|None=None
    confirmed:Literal[True]


def layout_hash(layout):
    return hashlib.sha256(layout.model_dump_json().encode()).hexdigest()


def binding(conn,wid,lid):
    return conn.execute(text('SELECT asset_id,layout_hash,revision FROM world_floor_art WHERE world_id=:w AND location_id=:l'),{'w':wid,'l':lid}).mappings().one_or_none()


def approved_art(conn,wid,lid,layout,revealed):
    if lid is None or set(revealed)!={a.id for a in layout.areas}:
        return None
    r=binding(conn,wid,lid)
    if not r or not r['asset_id'] or r['layout_hash']!=layout_hash(layout):
        return None
    return r['asset_id']


def state(conn,wid,lid):
    from backend.maps.tracker import current
    _,mr,layout,_=current(conn,wid,lid)
    r=binding(conn,wid,lid)
    loc=conn.execute(text('SELECT scene_id FROM world_locations WHERE world_id=:w AND id=:l'),{'w':wid,'l':lid}).scalar_one()
    assets=[dict(x._mapping) for x in conn.execute(text('SELECT id,title,width,height FROM art_assets WHERE scene_id=:s AND sha256 IS NOT NULL AND width*9=height*16 ORDER BY title,id'),{'s':loc})]
    return {'revision':r['revision'] if r else 0,'map_revision':mr,'asset_id':r['asset_id'] if r else None,'valid':bool(approved_art(conn,wid,lid,layout,{a.id for a in layout.areas})),'assets':assets}


@router.get('/studio/floor-art',include_in_schema=False)
def page():
    return FileResponse(ROOT/'floor-art.html',headers=HEADERS)


@router.get('/live/assets/floor-art.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'floor-art.js',headers=HEADERS)


@router.get(PATH)
def read(request:Request,wid:str,lid:Identifier):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        return reply(state(conn,wid,lid))


@router.put(PATH)
def edit(request:Request,wid:str,lid:Identifier,body:Edit):
    from backend.maps.tracker import current
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            data=state(conn,wid,lid)
            _,mr,layout,_=current(conn,wid,lid)
            if data['revision']!=body.revision or mr!=body.map_revision:
                raise HTTPException(409,'Map or binding changed')
            if body.asset_id is not None and body.asset_id not in {x['id'] for x in data['assets']}:
                raise HTTPException(422,'Choose ready 16:9 image from this scene')
            params={'w':wid,'l':lid,'a':body.asset_id,'h':layout_hash(layout),'r':body.revision}
            if body.revision==0:
                conn.execute(text('INSERT INTO world_floor_art VALUES (:w,:l,:a,:h,1)'),params)
            elif conn.execute(text('UPDATE world_floor_art SET asset_id=:a,layout_hash=:h,revision=revision+1 WHERE world_id=:w AND location_id=:l AND revision=:r'),params).rowcount!=1:
                raise HTTPException(409,'Binding changed')
            return reply(state(conn,wid,lid))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None
