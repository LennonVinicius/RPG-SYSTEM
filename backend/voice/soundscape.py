"""Local licensed WAV library; operator receives only currently authorized tracks."""
import hashlib
import json
import secrets
from typing import Annotated,Literal

from fastapi import APIRouter,HTTPException,Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse,Response
from pydantic import BaseModel,ConfigDict,Field,StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.director.live import ROOT,HEADERS,local_only,master,reply
from backend.director.guided import bound
from backend.world.sandbox import BASE,Identifier,world
from backend.world.journey import active
from backend.events.story import statuses
from backend.voice.cues import validate_wav,MAX_BYTES

router=APIRouter()
ADMIN=BASE+'/{wid}/soundtracks'
OP='/api/v1/operator/soundtracks'
MAX_TRACKS=80
MAX_TOTAL=96*1024*1024


class Track(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    label:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
    channel:Literal['music','ambient','effect']
    location_id:Identifier|None=None
    prerequisite_id:Identifier|None=None
    rights_note:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]


class Release(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=1)
    enabled:bool
    confirmed:Literal[True]


def rows(conn,wid):
    return conn.execute(text('SELECT id,definition,enabled,revision,sha256,duration_ms FROM world_soundtracks WHERE world_id=:w ORDER BY id'),{'w':wid}).mappings().all()


def one(conn,wid,tid):
    r=conn.execute(text('SELECT id,definition,enabled,revision,sha256,duration_ms FROM world_soundtracks WHERE world_id=:w AND id=:i'),{'w':wid,'i':tid}).mappings().one_or_none()
    if r is None:raise HTTPException(404,'Track not found')
    return r


def metadata(row):
    d=Track.model_validate_json(row['definition'])
    return {'id':row['id'],**d.model_dump(),'enabled':bool(row['enabled']),'revision':row['revision'],'ready':row['sha256'] is not None,'duration_ms':row['duration_ms']}


def eligible(conn,wid):
    visit=active(conn,wid)
    states=statuses(conn,wid)
    result=[]
    for r in rows(conn,wid):
        if not r['enabled'] or not r['sha256']:continue
        d=Track.model_validate_json(r['definition'])
        if d.location_id is not None and (not visit or visit['location_id']!=d.location_id):continue
        if d.prerequisite_id is not None and states.get(d.prerequisite_id)!='fired':continue
        result.append({'id':r['id'],'label':d.label,'channel':d.channel,'duration_ms':r['duration_ms']})
    return sorted(result,key=lambda x:(x['channel'],x['label'],x['id']))


@router.get('/studio/soundscape',include_in_schema=False)
def page():
    return FileResponse(ROOT/'soundscape.html',headers=HEADERS)


@router.get('/operator/sound',include_in_schema=False)
def operator_page():
    return FileResponse(ROOT/'operator-sound.html',headers=HEADERS)


@router.get('/live/assets/soundscape.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'soundscape.js',headers=HEADERS)


@router.get('/live/assets/operator-sound.js',include_in_schema=False)
def operator_script():
    return FileResponse(ROOT/'operator-sound.js',headers=HEADERS)


@router.get(ADMIN)
def listing(request:Request,wid:str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        return reply([metadata(r) for r in rows(conn,wid)])


@router.post(ADMIN,status_code=201)
def create(request:Request,wid:str,body:Track):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            if len(rows(conn,wid))>=MAX_TRACKS:raise HTTPException(409,'Track limit reached')
            if body.location_id is not None and not conn.execute(text('SELECT 1 FROM world_locations WHERE world_id=:w AND id=:i'),{'w':wid,'i':body.location_id}).scalar_one_or_none():
                raise HTTPException(422,'Unknown location')
            if body.prerequisite_id is not None and body.prerequisite_id not in statuses(conn,wid):
                raise HTTPException(422,'Unknown event')
            tid=secrets.token_hex(16)
            conn.execute(text('INSERT INTO world_soundtracks (world_id,id,definition,enabled,revision) VALUES (:w,:i,:d,0,1)'),{'w':wid,'i':tid,'d':body.model_dump_json()})
            return reply(metadata(one(conn,wid,tid)),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None


def authorize(request,wid,tid):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid);one(conn,wid,tid)


def store(request,wid,tid,blob,duration):
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            r=one(conn,wid,tid)
            if r['sha256']:raise HTTPException(409,'Audio already attached')
            total=conn.execute(text('SELECT coalesce(sum(length(audio)),0) FROM world_soundtracks')).scalar_one()
            if total+len(blob)>MAX_TOTAL:raise HTTPException(409,'Sound library full')
            changed=conn.execute(text('UPDATE world_soundtracks SET audio=:a,sha256=:h,duration_ms=:d,revision=revision+1 WHERE world_id=:w AND id=:i AND audio IS NULL'),{'w':wid,'i':tid,'a':blob,'h':hashlib.sha256(blob).hexdigest(),'d':duration})
            if changed.rowcount!=1:raise HTTPException(409,'Track changed')
            return reply(metadata(one(conn,wid,tid)))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None


@router.put(ADMIN+'/{tid}/audio')
async def upload(request:Request,wid:str,tid:Identifier):
    await run_in_threadpool(authorize,request,wid,tid)
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='audio/wav':
        raise HTTPException(415,'Expected PCM WAV')
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>MAX_BYTES:raise HTTPException(413,'Audio too large')
        data.extend(chunk)
    blob=bytes(data)
    duration=await run_in_threadpool(validate_wav,blob)
    return await run_in_threadpool(store,request,wid,tid,blob,duration)


@router.put(ADMIN+'/{tid}/release')
def release(request:Request,wid:str,tid:Identifier,body:Release):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            r=one(conn,wid,tid)
            if r['revision']!=body.revision or (body.enabled and not r['sha256']):raise HTTPException(409,'Track changed or audio missing')
            changed=conn.execute(text('UPDATE world_soundtracks SET enabled=:e,revision=revision+1 WHERE world_id=:w AND id=:i AND revision=:r'),{'w':wid,'i':tid,'r':body.revision,'e':body.enabled})
            if changed.rowcount!=1:raise HTTPException(409,'Track changed')
            return reply(metadata(one(conn,wid,tid)))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None


@router.get(OP)
def available(request:Request):
    with request.app.state.engine.connect() as conn:
        row=bound(conn,request)
        return reply({'tracks':eligible(conn,row['world_id'])})


@router.get(OP+'/{tid}/audio')
def play(request:Request,tid:Identifier):
    with request.app.state.engine.connect() as conn:
        row=bound(conn,request);wid=row['world_id']
        if tid not in {r['id'] for r in eligible(conn,wid)}:raise HTTPException(404,'Track not available')
        r=conn.execute(text('SELECT audio,sha256 FROM world_soundtracks WHERE world_id=:w AND id=:i'),{'w':wid,'i':tid}).one()
        if hashlib.sha256(r.audio).hexdigest()!=r.sha256:raise HTTPException(409,'Audio integrity check failed')
        return Response(r.audio,media_type='audio/wav',headers={**HEADERS,'X-Content-Type-Options':'nosniff'})
