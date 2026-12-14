"""Text handouts: reveal individual sections, publish or print only discovered content."""
import html
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, PublicSnapshot, Target, local_only, master, reply
from backend.events.story import get as story_event
from backend.world.sandbox import BASE, Identifier, Short, ResolvedAction, world, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/documents'
Section = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]


class Definition(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    title: Short
    category: Literal['letter', 'clue', 'grimoire', 'card', 'document']
    sections: list[Section] = Field(min_length=1, max_length=8)
    private_notes: str = Field(default='', max_length=1000)
    prerequisite_id: Identifier | None = None


class Create(ResolvedAction, Definition):
    pass


class Command(ResolvedAction):
    revision: int = Field(ge=1)
    operation: Literal['reveal', 'publish']
    section: int | None = Field(default=None, ge=0, lt=8)
    target: Target | None = None


def decode(row):
    return {'id': row.id, **Definition.model_validate_json(row.definition).model_dump(),
            'revealed': json.loads(row.revealed), 'revision': row.revision}


def get(conn, wid, did):
    row = conn.execute(text('SELECT id,definition,revealed,revision FROM world_documents WHERE world_id=:w AND id=:id'), {'w':wid,'id':did}).one_or_none()
    if row is None:
        raise HTTPException(404, 'Document not found')
    return decode(row)


def projection(doc):
    if not doc['revealed']:
        raise HTTPException(409, 'No sections discovered')
    return {'title':doc['title'], 'category':doc['category'],
            'sections':[s for i,s in enumerate(doc['sections']) if i in doc['revealed']]}


@router.get('/studio/documents', include_in_schema=False)
def page():
    return FileResponse(ROOT/'documents.html', headers=HEADERS)


@router.get('/live/assets/documents.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'documents.js', headers=HEADERS)


@router.get(PATH)
def listing(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request); world(conn, wid)
        rows = conn.execute(text('SELECT id,definition,revealed,revision FROM world_documents WHERE world_id=:w ORDER BY id'), {'w':wid})
        return reply([decode(row) for row in rows])


@router.post(PATH, status_code=201)
def create(request: Request, wid: str, body: Create):
    local_only(request); checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind':'document_create'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request); world(conn, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay, 201)
            if conn.execute(text('SELECT count(*) FROM world_documents WHERE world_id=:w'), {'w':wid}).scalar_one() >= 100:
                raise HTTPException(409, 'Document limit reached')
            if body.prerequisite_id:
                story_event(conn, wid, body.prerequisite_id)
            did = secrets.token_hex(16)
            definition = Definition.model_validate(body.model_dump(include=set(Definition.model_fields)))
            conn.execute(text("INSERT INTO world_documents VALUES (:w,:id,:d,'[]',1)"), {'w':wid,'id':did,'d':definition.model_dump_json()})
            return reply(append_event(conn,wid,body.request_id,{'kind':'document_create','request':proposed,'result':{'document_id':did}},{}),201)
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


@router.post(PATH+'/{did}/command')
def command(request: Request, wid: str, did: Identifier, body: Command):
    local_only(request); checked_uuid(body.request_id)
    if (body.operation=='reveal') != (body.section is not None) or (body.operation=='publish') != (body.target is not None):
        raise HTTPException(422, 'Invalid command fields')
    proposed = {**body.model_dump(), 'kind':'document_command', 'document_id':did}
    try:
        with request.app.state.engine.begin() as conn:
            sid=master(conn,request); world(conn,wid)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            doc=get(conn,wid,did)
            if doc['revision']!=body.revision:
                raise HTTPException(409,'Document revision changed')
            if body.operation=='reveal':
                if body.section>=len(doc['sections']):
                    raise HTTPException(422,'Unknown section')
                if body.section in doc['revealed']:
                    raise HTTPException(409,'Already discovered')
                if doc['prerequisite_id'] and story_event(conn,wid,doc['prerequisite_id'])['status']!='fired':
                    raise HTTPException(409,'Document prerequisite not met')
                revealed=sorted(doc['revealed']+[body.section])
                changed=conn.execute(text('UPDATE world_documents SET revealed=:p,revision=revision+1 WHERE world_id=:w AND id=:id AND revision=:r'),{'p':json.dumps(revealed),'w':wid,'id':did,'r':body.revision})
                if changed.rowcount!=1:
                    raise HTTPException(409,'Document revision changed')
            else:
                snapshot=PublicSnapshot(kind='document',document_view=projection(doc))
                conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),{'s':snapshot.model_dump_json(exclude_none=True),'sid':sid,'t':body.target})
            result={'document_id':did,'revision':body.revision+(body.operation=='reveal')}
            return reply(append_event(conn,wid,body.request_id,{'kind':'document_command','request':proposed,'result':result},{}))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


@router.get(PATH+'/{did}/print')
def printable(request: Request, wid: str, did: Identifier, revision: int):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request); world(conn,wid)
        doc=get(conn,wid,did)
        if doc['revision']!=revision:
            raise HTTPException(409,'Document revision changed')
        public=projection(doc)
    title=html.escape(public['title'])
    sections=''.join('<section>'+html.escape(s)+'</section>' for s in public['sections'])
    labels={'letter':'Carta','clue':'Pista','grimoire':'Grimório','card':'Carta de jogo','document':'Documento'}
    page_html='<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title><style>@page{size:A4;margin:18mm}body{font:12pt/1.55 Georgia,serif;color:#181818;max-width:174mm;margin:12mm auto}h1{font-size:22pt;line-height:1.2;overflow-wrap:anywhere}small{letter-spacing:.1em;text-transform:uppercase}section{white-space:pre-wrap;overflow-wrap:anywhere;margin:1em 0;border-top:1px solid #999;padding-top:1em;orphans:3;widows:3}@media print{body{margin:0}}</style></head><body><small>'+labels[public['category']]+'</small><h1>'+title+'</h1>'+sections+'</body></html>'
    return HTMLResponse(page_html,headers={**HEADERS,'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'",'Content-Disposition':'attachment; filename="bebox-documento.html"'})
