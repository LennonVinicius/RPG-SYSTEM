"""Deterministic contextual initiatives; public wording must be explicitly approved."""
from typing import Annotated, Literal
from pydantic import BaseModel,ConfigDict,Field,StringConstraints,model_validator
from fastapi import HTTPException
from backend.world.sandbox import Identifier,actor
from backend.memory import goals,needs
from backend.memory.social import mood_state,relationship

class Rule(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    id:Identifier
    npc_id:Identifier
    location_id:Identifier
    line:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]
    priority:int=Field(default=40,ge=20,le=80)
    goal_id:Identifier|None=None
    goal_completed:int|None=Field(default=None,ge=0,le=6)
    mood:Literal['neutral','joy','sadness','anger','fear','anxiety','calm']|None=None
    min_intensity:int=Field(default=0,ge=0,le=100)
    subject_id:Identifier|None=None
    min_trust:int=Field(default=-100,ge=-100,le=100)
    need:Literal['hunger','fatigue','social']|None=None
    min_need:int=Field(default=20,ge=0,le=100)

    @model_validator(mode='after')
    def gates(self):
        if (self.goal_id is None)!=(self.goal_completed is None):
            raise ValueError('Goal and milestone count must be supplied together')
        if self.min_intensity and self.mood is None:
            raise ValueError('Intensity requires mood')
        if self.min_trust!=-100 and self.subject_id is None:
            raise ValueError('Trust requires subject')
        if not any((self.goal_id,self.mood,self.subject_id,self.need)):
            raise ValueError('Contextual rule requires a gate')
        return self


def validate(conn,wid,cfg):
    if len({r.id for r in cfg.initiative_rules})!=len(cfg.initiative_rules):
        raise HTTPException(422,'Duplicate initiative rule')
    contacts={(x.actor_id,x.location_id) for x in cfg.contacts}
    for r in cfg.initiative_rules:
        if (r.npc_id,r.location_id) not in contacts:
            raise HTTPException(422,'Rule requires an authorized contact')
        if r.subject_id is not None and r.subject_id not in cfg.actors:
            raise HTTPException(422,'Rule subject must be an authorized player')
        if r.goal_id is not None:
            goal=next((x for x in goals.listing(conn,wid,r.npc_id) if x['id']==r.goal_id),None)
            if not goal or r.goal_completed>goal['total']:
                raise HTTPException(422,'Unknown goal or milestone count')


def match(conn,wid,r):
    if r.goal_id is not None:
        goal=next((x for x in goals.listing(conn,wid,r.npc_id) if x['id']==r.goal_id),None)
        if goal is None or goal['completed']!=r.goal_completed:
            return False
    if r.mood is not None:
        mood=mood_state(conn,wid,r.npc_id)
        if mood['mood']!=r.mood or mood['intensity']<r.min_intensity:
            return False
    if r.subject_id is not None and relationship(conn,wid,r.npc_id,r.subject_id)['trust']<r.min_trust:
        return False
    if r.need is not None:
        state=needs.state(conn,wid,r.npc_id)
        if not state['enabled'] or state['needs'][r.need]<r.min_need:
            return False
    return True
