"""One confirmed, sequential action queue per world; never execute automatically."""
import json
from typing import Literal
from sqlalchemy import text
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import HTTPException
from backend.director.compound import Step
from backend.world.sandbox import Identifier

class Create(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=1)
    request_id:str=Field(min_length=36,max_length=36)
    actor_id:Identifier
    steps:list[Step]=Field(min_length=2,max_length=4)
    confirmed:Literal[True]
    @model_validator(mode='after')
    def check(self):
        if self.steps[0].requires_previous_success:
            raise ValueError('First step cannot depend on previous result')
        return self

class Command(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=1)
    request_id:str=Field(min_length=36,max_length=36)
    confirmed:Literal[True]

def get(conn,wid):
    raw=conn.execute(text('SELECT definition FROM world_compound_queue WHERE world_id=:w'),{'w':wid}).scalar_one_or_none()
    return json.loads(raw) if raw else None

def put(conn,wid,q):
    conn.execute(text('INSERT INTO world_compound_queue VALUES (:w,:d) ON CONFLICT(world_id) DO UPDATE SET definition=excluded.definition'),{'w':wid,'d':json.dumps(q,ensure_ascii=False,sort_keys=True)})

def visible(conn,wid,actors):
    q=get(conn,wid)
    return q if q and q['actor_id'] in actors else None

def create(conn,wid,body):
    old=get(conn,wid)
    if old and old['status'] in ('ready','running','blocked'):
        raise HTTPException(409,'Finish or abandon current sequence')
    q={'id':body.request_id,'actor_id':body.actor_id,'status':'ready','index':0,
       'steps':[s.model_dump()|{'outcome':None} for s in body.steps],'active_request':None}
    put(conn,wid,q)

def start(conn,wid,q,rid):
    if q['status']!='ready':
        raise HTTPException(409,'Sequence not ready')
    q['status']='running';q['active_request']=rid
    put(conn,wid,q)

def finish(conn,wid,rid,outcome):
    q=get(conn,wid)
    if not q or q['status']!='running' or q['active_request']!=rid:
        return
    q['steps'][q['index']]['outcome']=outcome
    q['index']+=1;q['active_request']=None
    if q['index']==len(q['steps']):
        q['status']='completed'
    elif q['steps'][q['index']]['requires_previous_success'] and outcome!='success':
        q['status']='blocked'
    else:
        q['status']='ready'
    put(conn,wid,q)

def abandon(conn,wid,q):
    if q['status'] not in ('ready','blocked'):
        raise HTTPException(409,'Cannot abandon an action already being resolved')
    q['status']='abandoned'
    put(conn,wid,q)
