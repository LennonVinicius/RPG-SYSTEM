"""One-shot, preauthorized event reactions to a completed guided action."""
import json
import re
import unicodedata
from typing import Annotated, Literal
from uuid import UUID,uuid5

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import ROOT,HEADERS,local_only,master,reply
from backend.events.story import get as get_event, blockers, statuses
from backend.world.clock import current
from backend.world.journey import active
from backend.world.actions import Category,Observation
from backend.world.sandbox import BASE,Identifier,world,actor,append_event

router=APIRouter()
PATH=BASE+'/{wid}/automatic-events'
Line=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]
Short=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]


class Announcement(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    speaker:Short
    narration:Line


class Rule(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    event_id:Identifier
    category:Category
    outcome:Literal['success','failure','no_effect']
    actor_id:Identifier|None=None
    contact_id:Identifier|None=None
    opportunity_id:Identifier|None=None
    attempt_phrases:list[Annotated[str,StringConstraints(strip_whitespace=True,min_length=2,max_length=100)]]=Field(default_factory=list,max_length=8)
    private_result:Line
    announcement:Announcement|None=None
    observations:list[Observation]=Field(default_factory=list,max_length=12)

    @model_validator(mode='after')
    def distinct(self):
        if self.contact_id is not None and self.opportunity_id is not None:
            raise ValueError('Choose contact or opportunity')
        if any(not phrase_tokens(x) for x in self.attempt_phrases):
            raise ValueError('Phrase requires words')
        if len({phrase_tokens(x) for x in self.attempt_phrases})!=len(self.attempt_phrases):
            raise ValueError('Duplicate phrase')
        if len({o.actor_id for o in self.observations})!=len(self.observations):
            raise ValueError('Duplicate observers')
        return self


class Edit(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=0)
    rules:list[Rule]=Field(max_length=80)
    confirmed:Literal[True]

    @model_validator(mode='after')
    def distinct(self):
        if len({r.event_id for r in self.rules})!=len(self.rules):
            raise ValueError('One automatic rule per event')
        return self


def read_rules(conn,wid):
    row=conn.execute(text('SELECT definition,revision FROM world_automatic_events WHERE world_id=:w'),{'w':wid}).one_or_none()
    return ([Rule.model_validate(x) for x in json.loads(row.definition)],row.revision) if row else ([],0)


def phrase_tokens(value):
    normalized=unicodedata.normalize('NFKD',value.casefold())
    normalized=''.join(c for c in normalized if not unicodedata.combining(c))
    return tuple(re.findall(r'[^\W_]+',normalized))

def matches_action(rule,p):
    if rule.contact_id is not None and (p.get('contact') or {}).get('id')!=rule.contact_id:
        return False
    if rule.opportunity_id is not None:
        if (p.get('opportunity') or {}).get('id')!=rule.opportunity_id:
            return False
        if (p.get('effect') or {}).get('status')!='applied':
            return False
    if rule.attempt_phrases:
        words=phrase_tokens(p['attempt'])
        for phrase in rule.attempt_phrases:
            tokens=phrase_tokens(phrase)
            if any(words[i:i+len(tokens)]==tokens for i in range(len(words)-len(tokens)+1)):
                return True
        return False
    return True

def trigger(conn,wid,p):
    rules,_=read_rules(conn,wid)
    if not rules:
        return None
    minute=current(conn,wid)[0]
    visit=active(conn,wid)
    states=statuses(conn,wid)
    # One event per completed action, in master-approved priority order.
    # No cascades, no automatic execution outside the transaction.
    for rule in rules:
        if rule.category!=p['plan']['category'] or rule.outcome!=p['outcome'] or (rule.actor_id is not None and rule.actor_id!=p['actor_id']):
            continue
        if not matches_action(rule,p):
            continue
        event=get_event(conn,wid,rule.event_id)
        if blockers(event,minute,visit,states):
            continue
        changed=conn.execute(text("UPDATE world_story_events SET status='fired',resolved_minute=:m WHERE world_id=:w AND id=:i AND status='pending'"),{'m':minute,'w':wid,'i':rule.event_id})
        if changed.rowcount!=1:
            raise HTTPException(409,'Event changed')
        rid=str(uuid5(UUID(p['request_id']),'automatic-event:'+rule.event_id))
        request={'kind':'story_event_resolve','event_id':rule.event_id,'decision':'fire','source_action':p['request_id'],'private_result':rule.private_result}
        result={'event_id':rule.event_id,'status':'fired','minute':minute}
        append_event(conn,wid,rid,{'kind':'story_event_resolve','request':request,'result':result},{o.actor_id:o.description for o in rule.observations})
        from backend.campaigns.quests import complete_for_event
        complete_for_event(conn,wid,rule.event_id,rid)
        return rule.announcement.model_dump() if rule.announcement else None
    return None


@router.get('/studio/automatic-events',include_in_schema=False)
def page():
    return FileResponse(ROOT/'automatic-events.html',headers=HEADERS)


@router.get('/live/assets/automatic-events.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'automatic-events.js',headers=HEADERS)


@router.get(PATH)
def read(request:Request,wid:str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        rules,revision=read_rules(conn,wid)
        return reply({'revision':revision,'rules':[r.model_dump() for r in rules]})


@router.put(PATH)
def edit(request:Request,wid:str,body:Edit):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            _,revision=read_rules(conn,wid)
            if revision!=body.revision:
                raise HTTPException(409,'Rules changed')
            for rule in body.rules:
                get_event(conn,wid,rule.event_id)
                if rule.actor_id is not None and actor(conn,wid,rule.actor_id).kind!='pc':
                    raise HTTPException(422,'Trigger actor must be a player')
                if rule.contact_id is not None and actor(conn,wid,rule.contact_id).kind!='npc':
                    raise HTTPException(422,'Trigger contact must be an NPC')
                for observation in rule.observations:
                    actor(conn,wid,observation.actor_id)
            params={'w':wid,'r':revision,'d':json.dumps([r.model_dump() for r in body.rules],ensure_ascii=False)}
            if revision==0:
                conn.execute(text('INSERT INTO world_automatic_events VALUES (:w,:d,1)'),params)
            elif conn.execute(text('UPDATE world_automatic_events SET definition=:d,revision=revision+1 WHERE world_id=:w AND revision=:r'),params).rowcount!=1:
                raise HTTPException(409,'Rules changed')
            return reply({'revision':revision+1})
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None
