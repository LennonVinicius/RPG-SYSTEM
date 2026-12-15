"""Campaign sessions persist independently of display pairing credentials."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, PublicSnapshot, Target, local_only, master, reply
from backend.world.clock import current as clock
from backend.world.sandbox import BASE, Short, ResolvedAction, world, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/campaign-sessions'
SessionId = Annotated[str, StringConstraints(min_length=36, max_length=36)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
Notes = Annotated[str, StringConstraints(max_length=3000)]


class Start(ResolvedAction):
    title: Short


class Finish(ResolvedAction):
    public_summary: Summary
    private_notes: Notes = ''


class PublishRecap(ResolvedAction):
    target: Target


def get(conn, wid, cid):
    row = conn.execute(text('SELECT * FROM world_campaign_sessions WHERE world_id=:w AND id=:id'), {'w':wid,'id':cid}).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, 'Campaign session not found')
    return dict(row)


@router.get('/studio/campaign', include_in_schema=False)
def page():
    return FileResponse(ROOT/'campaign.html', headers=HEADERS)


@router.get('/live/assets/campaign.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'campaign.js', headers=HEADERS)


@router.get(PATH)
def listing(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request); world(conn,wid)
        return reply([dict(r._mapping) for r in conn.execute(text('SELECT * FROM world_campaign_sessions WHERE world_id=:w ORDER BY number DESC'), {'w':wid})])


def start_core(conn,wid,body,proposed):
    if conn.execute(text('SELECT 1 FROM world_campaign_sessions WHERE world_id=:w AND ended_minute IS NULL'), {'w':wid}).scalar_one_or_none():
        raise HTTPException(409,'Finish active session first')
    number = conn.execute(text('SELECT coalesce(max(number),0)+1 FROM world_campaign_sessions WHERE world_id=:w'), {'w':wid}).scalar_one()
    if number > 500:
        raise HTTPException(409,'Campaign session limit reached')
    minute = clock(conn,wid)[0]
    conn.execute(text("INSERT INTO world_campaign_sessions VALUES (:w,:id,:n,:title,:m,NULL,'','')"), {'w':wid,'id':body.request_id,'n':number,'title':body.title,'m':minute})
    return append_event(conn,wid,body.request_id,{'kind':'campaign_start','request':proposed,'result':{'session_id':body.request_id,'number':number,'minute':minute}},{})


def finish_core(conn,wid,cid,body,proposed):
    session = get(conn,wid,cid)
    if session['ended_minute'] is not None:
        raise HTTPException(409,'Session already finished')
    minute = clock(conn,wid)[0]
    changed = conn.execute(text('UPDATE world_campaign_sessions SET ended_minute=:m,public_summary=:summary,private_notes=:notes WHERE world_id=:w AND id=:id AND ended_minute IS NULL'), {'m':minute,'summary':body.public_summary,'notes':body.private_notes,'w':wid,'id':cid})
    if changed.rowcount != 1:
        raise HTTPException(409,'Session already finished')
    return append_event(conn,wid,body.request_id,{'kind':'campaign_finish','request':proposed,'result':{'session_id':cid,'minute':minute}},{})


@router.post(PATH, status_code=201)
def start(request: Request, wid: str, body: Start):
    local_only(request); checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind':'campaign_start'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request); world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay,201)
            return reply(start_core(conn,wid,body,proposed),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH+'/{cid}/finish')
def finish(request: Request, wid: str, cid: SessionId, body: Finish):
    local_only(request); checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind':'campaign_finish','session_id':cid}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request); world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            return reply(finish_core(conn,wid,cid,body,proposed))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.post(PATH+'/{cid}/publish')
def publish(request: Request, wid: str, cid: SessionId, body: PublishRecap):
    local_only(request); checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind':'campaign_recap','session_id':cid}
    try:
        with request.app.state.engine.begin() as conn:
            sid=master(conn,request); world(conn,wid)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            session=get(conn,wid,cid)
            if session['ended_minute'] is None:
                raise HTTPException(409,'Finish session before publishing recap')
            title=f"Sessão {session['number']} — {session['title']}"[:100]
            snapshot=PublicSnapshot(kind='document',document_view={'title':title,'category':'document','sections':[session['public_summary']]})
            conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'), {'s':snapshot.model_dump_json(exclude_none=True),'sid':sid,'t':body.target})
            return reply(append_event(conn,wid,body.request_id,{'kind':'campaign_recap','request':proposed,'result':{'published':True}},{}))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
