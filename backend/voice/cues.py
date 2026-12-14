"""Prepared dialogue assets, local sandbox only; no network voice provider."""
import hashlib
import io
import json
import secrets
import wave
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.characters.studio import get as get_character
from backend.cinema.library import get as get_scene
from backend.director.live import ROOT, HEADERS, Snapshot, Target, local_only, master, reply

router = APIRouter()
BASE = '/api/v1/director/cues'
MAX_BYTES = 12 * 1024 * 1024
MAX_TOTAL = 96 * 1024 * 1024
MAX_CUES = 200
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
COLS = 'id,scene_id,character_id,title,kind,line,condition_note,source,rights_note,once_per_session,sha256,duration_ms,length(audio) AS size_bytes'


class CueInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    scene_id: Short
    character_id: Short | None = None
    title: Short
    kind: Literal['greeting', 'scene_intro', 'key_moment', 'reaction', 'farewell']
    line: Line
    condition_note: Line
    source: Literal['elevenlabs', 'local', 'human', 'other']
    rights_note: Line
    once_per_session: bool = True


class PublishCue(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    target: Target
    confirmed: Literal[True]


def validate_wav(data):
    if not 44 <= len(data) <= MAX_BYTES:
        raise HTTPException(422, 'Invalid WAV')
    try:
        with wave.open(io.BytesIO(data), 'rb') as w:
            rate, frames, channels = w.getframerate(), w.getnframes(), w.getnchannels()
            if not (8000 <= rate <= 48000 and channels in (1, 2) and w.getsampwidth() == 2 and 0 < frames <= 120 * rate):
                raise ValueError()
            if len(w.readframes(frames)) != frames * channels * 2:
                raise ValueError()
            return max(1, round(frames * 1000 / rate))
    except (wave.Error, EOFError, ValueError):
        raise HTTPException(422, 'Invalid WAV') from None


def metadata(row):
    result = dict(row._mapping)
    result['once_per_session'] = bool(result['once_per_session'])
    return result


def get(conn, cid):
    row = conn.execute(text(f'SELECT {COLS} FROM audio_cues WHERE id=:id'), {'id': cid}).one_or_none()
    if row is None:
        raise HTTPException(404, 'Cue not found')
    return metadata(row)


def authorize(request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)


@router.get('/studio/audio', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'cues.html', headers=HEADERS)


@router.get('/live/assets/cues.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'cues.js', headers=HEADERS)


@router.get(BASE)
def listing(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        sid = master(conn, request)
        rows = conn.execute(text(f'SELECT {COLS} FROM audio_cues ORDER BY title,id'))
        cues = [metadata(row) for row in rows]
        uses = dict(conn.execute(text('SELECT cue_id,count FROM audio_cue_uses WHERE session_id=:sid'), {'sid': sid}).all())
        return reply([{**cue, 'uses': uses.get(cue['id'], 0)} for cue in cues])


@router.post(BASE, status_code=201)
def create(request: Request, body: CueInput):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            if conn.execute(text('SELECT count(*) FROM audio_cues')).scalar_one() >= MAX_CUES:
                raise HTTPException(409, 'Cue limit reached')
            get_scene(conn, body.scene_id)
            if body.character_id is not None:
                get_character(conn, body.character_id)
            cid = secrets.token_hex(16)
            conn.execute(text('INSERT INTO audio_cues (id,scene_id,character_id,title,kind,line,condition_note,source,rights_note,once_per_session) VALUES (:id,:scene_id,:character_id,:title,:kind,:line,:condition_note,:source,:rights_note,:once_per_session)'), {'id': cid, **body.model_dump()})
            return reply(get(conn, cid), 201)
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


def store(request, cid, data, duration):
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            cue = get(conn, cid)
            if cue['sha256'] is not None:
                raise HTTPException(409, 'Audio already attached; create a new cue')
            total = conn.execute(text('SELECT coalesce(sum(length(audio)),0) FROM audio_cues')).scalar_one()
            if total + len(data) > MAX_TOTAL:
                raise HTTPException(409, 'Audio library full')
            changed = conn.execute(text('UPDATE audio_cues SET audio=:audio,sha256=:hash,duration_ms=:duration WHERE id=:id AND audio IS NULL'), {'audio': data, 'hash': hashlib.sha256(data).hexdigest(), 'duration': duration, 'id': cid})
            if changed.rowcount != 1:
                raise HTTPException(409, 'Audio already attached')
            return reply(get(conn, cid))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


@router.put(BASE + '/{cid}/audio')
async def upload(request: Request, cid: str):
    await run_in_threadpool(authorize, request)
    if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'audio/wav':
        raise HTTPException(415, 'Expected PCM WAV')
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, 'Audio too large')
        data.extend(chunk)
    blob = bytes(data)
    duration = await run_in_threadpool(validate_wav, blob)
    return await run_in_threadpool(store, request, cid, blob, duration)


@router.get(BASE + '/{cid}/audio')
def download(request: Request, cid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        cue = get(conn, cid)
        if cue['sha256'] is None:
            raise HTTPException(404, 'Audio not attached')
        data = conn.execute(text('SELECT audio FROM audio_cues WHERE id=:id'), {'id': cid}).scalar_one()
        if hashlib.sha256(data).hexdigest() != cue['sha256']:
            raise HTTPException(409, 'Audio integrity check failed')
        return Response(data, media_type='audio/wav', headers={**HEADERS, 'X-Content-Type-Options': 'nosniff'})


@router.post(BASE + '/{cid}/publish')
def publish(request: Request, cid: str, body: PublishCue):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            cue = get(conn, cid)
            if cue['sha256'] is None:
                raise HTTPException(409, 'Audio not attached')
            used = conn.execute(text('SELECT count FROM audio_cue_uses WHERE session_id=:sid AND cue_id=:cid'), {'sid': sid, 'cid': cid}).scalar_one_or_none()
            if used and cue['once_per_session']:
                raise HTTPException(409, 'Cue already published this session')
            scene = get_scene(conn, cue['scene_id'])
            name = get_character(conn, cue['character_id'])['name'] if cue['character_id'] else 'Narrador'
            snapshot = Snapshot(scene=scene['art'], kind='dialogue', line=cue['line']).model_dump()
            snapshot['content'] = {'name': scene['name'], 'npc': name, 'items': []}
            conn.execute(text('INSERT INTO audio_cue_uses (session_id,cue_id,count) VALUES (:sid,:cid,1) ON CONFLICT(session_id,cue_id) DO UPDATE SET count=count+1'), {'sid': sid, 'cid': cid})
            conn.execute(text('UPDATE director_displays SET snapshot=:snapshot,revision=revision+1 WHERE session_id=:sid AND target=:target'), {'snapshot': json.dumps(snapshot, ensure_ascii=False), 'sid': sid, 'target': body.target})
            return reply({'status': 'published', 'uses': (used or 0)+1})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None
