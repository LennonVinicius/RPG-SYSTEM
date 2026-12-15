"""Private voice profiles and explicit synthesis of reviewed text."""
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from backend.characters.studio import get as get_character
from backend.director.live import HEADERS, local_only, master, reply
from backend.voice import piper

router = APIRouter(prefix='/api/v1/director/voice')


class Preset(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    voice: Literal['pt_BR-faber-medium', 'pt_BR-edresson-low']
    pace: float = Field(ge=0.75, le=1.35, allow_inf_nan=False)
    revision: int = Field(ge=0)


class Speak(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    character_id: str = Field(max_length=32)
    profile_revision: int = Field(ge=1)
    voice_revision: int = Field(ge=1)
    line: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    approved: Literal[True]


def current(conn, cid):
    row = conn.execute(text('SELECT voice, pace, revision FROM npc_voice_profiles WHERE character_id=:id'), {'id': cid}).one_or_none()
    return dict(row._mapping) if row else None


@router.get('/models')
def models(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    return reply({'installed': piper.installed(), 'supported': list(piper.VOICES)})


@router.get('/profiles/{cid}')
def profile(request: Request, cid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        get_character(conn, cid)
        return reply({'preset': current(conn, cid)})


@router.put('/profiles/{cid}')
def save(request: Request, cid: str, body: Preset):
    local_only(request)
    with request.app.state.engine.begin() as conn:
        master(conn, request)
        get_character(conn, cid)
        old = current(conn, cid)
        if body.revision != (old['revision'] if old else 0):
            raise HTTPException(409, 'Voice revision changed')
        if old:
            result = conn.execute(text('UPDATE npc_voice_profiles SET voice=:voice,pace=:pace,revision=revision+1 WHERE character_id=:id AND revision=:revision'), {'id': cid, **body.model_dump()})
            if result.rowcount != 1:
                raise HTTPException(409, 'Voice revision changed')
        else:
            conn.execute(text('INSERT INTO npc_voice_profiles VALUES (:id,:voice,:pace,1)'), {'id': cid, 'voice': body.voice, 'pace': body.pace})
        return reply({'preset': current(conn, cid)})


def checked(conn, request, body):
    master(conn, request)
    character = get_character(conn, body.character_id)
    preset = current(conn, body.character_id)
    if not preset or preset['revision'] != body.voice_revision or character['revision'] != body.profile_revision:
        raise HTTPException(409, 'Profile revision changed or voice not configured')
    return preset


@router.post('/synthesize')
def synthesize(request: Request, body: Speak):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        preset = checked(conn, request, body)
    try:
        audio, cached, elapsed = piper.synthesize(preset['voice'], preset['pace'], body.line)
    except piper.VoiceError as exc:
        raise HTTPException(409 if str(exc) == 'voice_busy' else 503, str(exc)) from None
    with request.app.state.engine.connect() as conn:
        checked(conn, request, body)
    return Response(audio, media_type='audio/wav', headers={**HEADERS, 'X-Voice-Cached': str(cached).lower(), 'X-Voice-Elapsed-Ms': str(elapsed)})
