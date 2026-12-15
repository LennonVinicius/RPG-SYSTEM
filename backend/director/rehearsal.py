"""Opt-in, public-context-only rehearsal; never reads the campaign bible."""
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, PublicSnapshot, local_only, master, reply
from backend.director.operator import admin_row, operator_row
from backend.intelligence import ollama
from backend.world.sandbox import checked_uuid

router = APIRouter()
ADMIN = '/api/v1/director/rehearsal'
OP = '/api/v1/operator/rehearsal'
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
PROMPT = Path(__file__).resolve().parents[1] / 'intelligence/prompts/rehearsal/v001.txt'


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Configure(Strict):
    context: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]
    scene: Literal['tavern','bakery','forest','camp','ruins'] = 'tavern'
    confirmed: Literal[True]


class Action(Strict):
    revision: int = Field(ge=1)
    request_id: str = Field(min_length=36, max_length=36)
    action: Line


class Response(Strict):
    speaker: Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
    narration: Line
    roll_request: Annotated[str, StringConstraints(strip_whitespace=True,max_length=200)] = ''


class Answer(Strict):
    revision: int = Field(ge=1)
    request_id: str = Field(min_length=36,max_length=36)
    response: Response


class Generate(Strict):
    revision: int = Field(ge=1)
    request_id: str = Field(min_length=36,max_length=36)
    model: Literal['qwen3:1.7b','qwen3:4b','qwen3:8b']


def get(conn, op):
    row = conn.execute(text('SELECT * FROM director_rehearsals WHERE session_id=:sid AND credential_hash=:h'),
                       {'sid':op['session_id'],'h':op['token_hash']}).mappings().one_or_none()
    if row is None:
        raise HTTPException(409,'Rehearsal not enabled for this access')
    return row


def public(row):
    return {'revision':row['revision'],'context':row['context'],'history':json.loads(row['history']),
            'pending':json.loads(row['pending']) if row['pending'] else None}


def messages(row):
    p=public(row)
    return [{'role':'system','content':PROMPT.read_text(encoding='utf-8').strip()},
            {'role':'user','content':json.dumps({'contexto_publico':p['context'],'turnos_recentes':p['history'][-3:],
                'tentativa_atual':p['pending']['action']},ensure_ascii=False)}]


def current_pending(row, revision, rid):
    p=public(row)
    if p['revision']!=revision or not p['pending'] or p['pending']['request_id']!=rid:
        raise HTTPException(409,'Rehearsal changed; refresh')
    return p


@router.get('/studio/rehearsal',include_in_schema=False)
def setup_page():
    return FileResponse(ROOT/'rehearsal-admin.html',headers=HEADERS)


@router.get('/operator/play',include_in_schema=False)
def play_page():
    return FileResponse(ROOT/'rehearsal.html',headers=HEADERS)


@router.get('/live/assets/rehearsal.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'rehearsal.js',headers=HEADERS)


@router.put(ADMIN)
def configure(request:Request,body:Configure):
    local_only(request)
    with request.app.state.engine.begin() as conn:
        sid=master(conn,request)
        op=admin_row(conn,sid)
        if op is None:
            raise HTTPException(409,'Issue operator access first')
        # Explicit setup resets only the disposable narrative rehearsal.
        conn.execute(text("""INSERT INTO director_rehearsals VALUES (:sid,:h,1,:c,:s,'[]',NULL)
            ON CONFLICT(session_id) DO UPDATE SET credential_hash=excluded.credential_hash,
            revision=director_rehearsals.revision+1,context=excluded.context,scene=excluded.scene,history='[]',pending=NULL"""),
            {'sid':sid,'h':op['token_hash'],'c':body.context,'s':body.scene})
        return reply({'enabled':True})


@router.get(OP)
def state(request:Request):
    with request.app.state.engine.connect() as conn:
        return reply(public(get(conn,operator_row(conn,request))))


@router.post(OP+'/action')
def action(request:Request,body:Action):
    checked_uuid(body.request_id)
    with request.app.state.engine.begin() as conn:
        op=operator_row(conn,request);row=get(conn,op);p=public(row)
        for previous in p['history']+([p['pending']] if p['pending'] else []):
            if previous['request_id']==body.request_id:
                if previous['action']!=body.action:
                    raise HTTPException(409,'Request id already used')
                return reply(p)
        if p['revision']!=body.revision or p['pending']:
            raise HTTPException(409,'Rehearsal changed or action pending')
        if len(p['history'])>=100:
            raise HTTPException(409,'Rehearsal limit reached; create another rehearsal')
        pending=json.dumps({'request_id':body.request_id,'action':body.action},ensure_ascii=False)
        changed=conn.execute(text('UPDATE director_rehearsals SET pending=:p,revision=revision+1 WHERE session_id=:sid AND revision=:r'),
                             {'p':pending,'sid':op['session_id'],'r':body.revision})
        if changed.rowcount!=1:
            raise HTTPException(409,'Rehearsal changed')
        return reply(public(get(conn,op)))


@router.get(OP+'/prompt')
def prompt(request:Request):
    with request.app.state.engine.connect() as conn:
        row=get(conn,operator_row(conn,request))
        if not row['pending']:
            raise HTTPException(409,'Submit an action first')
        return reply({'messages':messages(row),'response_schema':Response.model_json_schema()})


def store_answer(conn,op,row,revision,rid,response):
    p=public(row)
    # Safe retry after a lost response, without redispatching an old handoff.
    for turn in p['history']:
        if turn['request_id']==rid:
            if turn['response']!=response.model_dump():
                raise HTTPException(409,'Answer already recorded')
            return p
    p=current_pending(row,revision,rid)
    history=[*p['history'],{**p['pending'],'response':response.model_dump()}]
    changed=conn.execute(text('UPDATE director_rehearsals SET history=:h,pending=NULL,revision=revision+1 WHERE session_id=:sid AND revision=:r'),
                         {'h':json.dumps(history,ensure_ascii=False),'sid':op['session_id'],'r':revision})
    if changed.rowcount!=1:
        raise HTTPException(409,'Rehearsal changed')
    # Public narration only. Roll request remains on the operator panel.
    snapshot=PublicSnapshot(scene=row['scene'],kind='dialogue',line=response.narration,
                           content={'name':'Ensaio narrativo','npc':response.speaker,'items':[]})
    handoff=json.dumps({'title':'Ensaio narrativo','targets':['tv','projector'],'snapshot':snapshot.model_dump(exclude_none=True)},ensure_ascii=False)
    conn.execute(text("UPDATE director_operators SET handoff=:h,used='[]',revision=revision+1 WHERE session_id=:sid"),
                 {'h':handoff,'sid':op['session_id']})
    return public(get(conn,op))


@router.post(OP+'/answer')
def answer(request:Request,body:Answer):
    checked_uuid(body.request_id)
    try:
        with request.app.state.engine.begin() as conn:
            op=operator_row(conn,request)
            return reply(store_answer(conn,op,get(conn,op),body.revision,body.request_id,body.response))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; refresh before retry') from None


@router.post(OP+'/generate')
def generate(request:Request,body:Generate):
    checked_uuid(body.request_id)
    with request.app.state.engine.connect() as conn:
        op=operator_row(conn,request);row=get(conn,op)
        p=public(row)
        if any(t['request_id']==body.request_id for t in p['history']):
            return reply(p)
        current_pending(row,body.revision,body.request_id)
        context=messages(row)
    try:
        raw,_=ollama.generate(body.model,context,Response.model_json_schema())
        response=Response.model_validate_json(raw)
    except ollama.ModelError as e:
        raise HTTPException(503,e.code) from None
    except ValidationError:
        raise HTTPException(502,'Invalid narration; action remains pending') from None
    try:
        with request.app.state.engine.begin() as conn:
            op=operator_row(conn,request)
            return reply(store_answer(conn,op,get(conn,op),body.revision,body.request_id,response))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; refresh before retry') from None
