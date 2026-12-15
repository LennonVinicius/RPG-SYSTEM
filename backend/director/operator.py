"""Restricted current handoff, independent of master and viewer credentials."""
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, Empty, PublicSnapshot, Snapshot, Target, digest, token_hash, local_only, master, reply

router = APIRouter()
ADMIN = '/api/v1/director/operator'
OP = '/api/v1/operator'
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Stage(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=0)
    title: Short
    targets: list[Target] = Field(min_length=1, max_length=2)
    scene: Literal['tavern','bakery','forest','camp','ruins'] = 'tavern'
    line: Line | None = None
    speaker: Short | None = None
    source: Target | None = None
    source_revision: int | None = Field(default=None, ge=0)
    confirmed: Literal[True]

    @model_validator(mode='after')
    def shape(self):
        if len(set(self.targets)) != len(self.targets):
            raise ValueError('Duplicate targets')
        if self.source:
            if self.source_revision is None or self.line is not None or self.speaker is not None:
                raise ValueError('Expected source and revision only')
        elif self.line is None or self.speaker is None or self.source_revision is not None:
            raise ValueError('Expected approved speaker and line')
        return self


class Dispatch(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=1)
    target: Target
    confirmed: Literal[True]


class Clear(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=0)


class Hide(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    target: Target


def admin_row(conn,sid):
    return conn.execute(text('SELECT * FROM director_operators WHERE session_id=:sid'), {'sid':sid}).mappings().one_or_none()


def operator_row(conn,request):
    row=conn.execute(text('SELECT * FROM director_operators WHERE token_hash=:h'), {'h':token_hash(request)}).mappings().one_or_none()
    if row is None:
        raise HTTPException(401,'Invalid operator credentials')
    return row


def status(conn,row):
    if row is None:
        return {'enabled':False,'revision':0,'handoff':None,'displays':[]}
    handoff=None
    if row['handoff']:
        d=json.loads(row['handoff'])
        s=PublicSnapshot.model_validate(d['snapshot'])
        handoff={'title':d['title'],'kind':s.kind,'line':s.line,
                 'speaker':s.content.npc if s.content else '',
                 'targets':d['targets'],'used':json.loads(row['used'])}
    displays=[{'target':r.target,'revision':r.revision,'kind':PublicSnapshot.model_validate_json(r.snapshot).kind}
              for r in conn.execute(text('SELECT target,revision,snapshot FROM director_displays WHERE session_id=:sid ORDER BY target'), {'sid':row['session_id']})]
    return {'enabled':True,'revision':row['revision'],'handoff':handoff,'displays':displays}


@router.get('/studio/operator',include_in_schema=False)
def admin_page():
    return FileResponse(ROOT/'operator-admin.html',headers=HEADERS)


@router.get('/operator',include_in_schema=False)
def page():
    return FileResponse(ROOT/'operator.html',headers=HEADERS)


@router.get('/live/assets/operator.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'operator.js',headers=HEADERS)


@router.get(ADMIN)
def admin_status(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        return reply(status(conn,admin_row(conn,master(conn,request))))


@router.post(ADMIN,status_code=201)
def issue(request: Request,body: Empty):
    local_only(request)
    token=secrets.token_urlsafe(32)
    try:
        with request.app.state.engine.begin() as conn:
            sid=master(conn,request)
            conn.execute(text("INSERT INTO director_operators VALUES (:sid,:h,0,NULL,'[]') ON CONFLICT(session_id) DO UPDATE SET token_hash=excluded.token_hash,revision=director_operators.revision+1,handoff=NULL,used='[]'"), {'sid':sid,'h':digest(token)})
            return reply({'operator_token':token},201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None


@router.delete(ADMIN)
def revoke(request: Request):
    local_only(request)
    with request.app.state.engine.begin() as conn:
        sid=master(conn,request)
        conn.execute(text('DELETE FROM director_operators WHERE session_id=:sid'),{'sid':sid})
        return reply({'status':'revoked'})


@router.put(ADMIN+'/handoff')
def stage(request: Request,body: Stage):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            sid=master(conn,request)
            row=admin_row(conn,sid)
            if row is None or row['revision']!=body.revision:
                raise HTTPException(409,'Operator state changed')
            if body.source:
                src=conn.execute(text('SELECT snapshot,revision FROM director_displays WHERE session_id=:sid AND target=:t'),{'sid':sid,'t':body.source}).one()
                if src.revision!=body.source_revision:
                    raise HTTPException(409,'Source display changed')
                snapshot=PublicSnapshot.model_validate_json(src.snapshot)
            else:
                snapshot=PublicSnapshot(scene=body.scene,kind='dialogue',line=body.line,
                                        content={'name':body.title,'npc':body.speaker,'items':[]})
            if snapshot.kind=='blank':
                raise HTTPException(409,'Cannot stage blank display')
            data=json.dumps({'title':body.title,'targets':body.targets,'snapshot':snapshot.model_dump(exclude_none=True)},ensure_ascii=False)
            changed=conn.execute(text("UPDATE director_operators SET revision=revision+1,handoff=:d,used='[]' WHERE session_id=:sid AND revision=:r"),{'sid':sid,'r':body.revision,'d':data})
            if changed.rowcount!=1:
                raise HTTPException(409,'Operator state changed')
            return reply(status(conn,admin_row(conn,sid)))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None


@router.post(ADMIN+'/clear')
def clear(request: Request,body: Clear):
    local_only(request)
    with request.app.state.engine.begin() as conn:
        sid=master(conn,request)
        changed=conn.execute(text("UPDATE director_operators SET revision=revision+1,handoff=NULL,used='[]' WHERE session_id=:sid AND revision=:r"),{'sid':sid,'r':body.revision})
        if changed.rowcount!=1:
            raise HTTPException(409,'Operator state changed')
        return reply(status(conn,admin_row(conn,sid)))


@router.get(OP)
def read(request: Request):
    with request.app.state.engine.connect() as conn:
        return reply(status(conn,operator_row(conn,request)))


@router.post(OP+'/publish')
def publish(request: Request,body: Dispatch):
    try:
        with request.app.state.engine.begin() as conn:
            row=operator_row(conn,request)
            if row['revision']!=body.revision or not row['handoff']:
                raise HTTPException(409,'Handoff changed')
            handoff=json.loads(row['handoff'])
            used=json.loads(row['used'])
            if body.target not in handoff['targets']:
                raise HTTPException(403,'Target not approved')
            if body.target in used:
                return reply({'status':'already_published'})
            snapshot=PublicSnapshot.model_validate(handoff['snapshot'])
            changed=conn.execute(text('UPDATE director_operators SET used=:u WHERE session_id=:sid AND revision=:r AND used=:old'),
                                 {'u':json.dumps([*used,body.target]),'sid':row['session_id'],'r':body.revision,'old':row['used']})
            if changed.rowcount!=1:
                raise HTTPException(409,'Handoff changed')
            conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),
                         {'s':snapshot.model_dump_json(exclude_none=True),'sid':row['session_id'],'t':body.target})
            return reply({'status':'published'})
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same handoff') from None


@router.post(OP+'/hide')
def hide(request: Request,body: Hide):
    with request.app.state.engine.begin() as conn:
        row=operator_row(conn,request)
        conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),
                     {'s':Snapshot().model_dump_json(),'sid':row['session_id'],'t':body.target})
        return reply({'status':'hidden'})
