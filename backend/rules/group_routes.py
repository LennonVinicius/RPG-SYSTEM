"""Private group calculator with explicit persistent confirmation."""
from typing import Annotated
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.exc import SQLAlchemyError
from backend.director.live import ROOT, HEADERS, local_only, master, reply
from backend.rules.group import GroupTest, evaluate_group
from backend.world.sandbox import BASE, Identifier, ResolvedAction, actor, world, checked_uuid, previous_event, append_event

router=APIRouter()
PATH=BASE+'/{wid}/group-test'


class Input(GroupTest):
    participants: list[Identifier] = Field(min_length=2,max_length=12)
    title: Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]

    @model_validator(mode='after')
    def participants_match(self):
        if len(self.participants)!=len(self.rolls) or len(set(self.participants))!=len(self.participants):
            raise ValueError('One roll per distinct participant')
        return self


class Confirm(ResolvedAction, Input):
    pass


@router.get('/studio/group-tests',include_in_schema=False)
def page():
    return FileResponse(ROOT/'group-tests.html',headers=HEADERS)


@router.get('/live/assets/group-tests.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'group-tests.js',headers=HEADERS)


def validate(conn,request,wid,body):
    master(conn,request);world(conn,wid)
    for aid in body.participants:
        actor(conn,wid,aid)


@router.post(PATH+'/preview')
def preview(request:Request,wid:str,body:Input):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        validate(conn,request,wid,body)
        return reply(evaluate_group(body))


@router.post(PATH)
def confirm(request:Request,wid:str,body:Confirm):
    local_only(request);checked_uuid(body.request_id)
    proposed={**body.model_dump(),'kind':'group_test'}
    try:
        with request.app.state.engine.begin() as conn:
            validate(conn,request,wid,body)
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:return reply(replay)
            result=evaluate_group(body)
            return reply(append_event(conn,wid,body.request_id,{'kind':'group_test','request':proposed,'result':result},{}))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
