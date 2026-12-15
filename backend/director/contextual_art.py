"""Explicitly authorized world-scoped art for the current visit and speaker."""
from typing import Annotated
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field,StringConstraints,model_validator
from sqlalchemy import text
from backend.cinema.art import get
from backend.characters.studio import get as character
from backend.events.story import statuses
from backend.world.journey import active
from backend.world.dialogue import binding
from backend.world.sandbox import Identifier,actor

ArtId=Annotated[str,StringConstraints(pattern=r'^[0-9a-f]{32}$')]

class Visual(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    location_id:Identifier
    prerequisite_id:Identifier|None=None
    npc_id:Identifier|None=None
    background:ArtId
    portrait:ArtId|None=None
    expressions:dict[Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)],ArtId]=Field(default_factory=dict,max_length=8)

    @model_validator(mode='after')
    def shape(self):
        if (self.portrait is not None or self.expressions) and self.npc_id is None:
            raise ValueError('Portrait needs an explicit NPC')
        return self

def assets_match(conn,wid,rule,scene_id):
    bg=get(conn,rule.background)
    if bg['scene_id']!=scene_id or not bg['sha256']:
        return False
    if rule.portrait or rule.expressions:
        template=binding(conn,wid,rule.npc_id)
        if not template:
            return False
        if rule.portrait:
            portrait=get(conn,rule.portrait)
            if portrait['character_id']!=template or not portrait['sha256']:
                return False
        profile=character(conn,template)
        for expression,aid in rule.expressions.items():
            portrait=get(conn,aid)
            if expression not in profile['expressions'] or portrait['character_id']!=template or portrait['expression']!=expression or not portrait['sha256']:
                return False
    return True

def validate(conn,wid,rules):
    keys=[(r.location_id,r.npc_id,r.prerequisite_id) for r in rules]
    if len(set(keys))!=len(keys):
        raise HTTPException(422,'Duplicate contextual artwork gate')
    states=statuses(conn,wid)
    for rule in rules:
        scene_id=conn.execute(text('SELECT scene_id FROM world_locations WHERE world_id=:w AND id=:i'),{'w':wid,'i':rule.location_id}).scalar_one_or_none()
        if scene_id is None or (rule.prerequisite_id and rule.prerequisite_id not in states):
            raise HTTPException(422,'Unknown artwork location or event')
        if rule.npc_id and actor(conn,wid,rule.npc_id).kind!='npc':
            raise HTTPException(422,'Artwork contact must be an NPC')
        try:
            if not assets_match(conn,wid,rule,scene_id):
                raise HTTPException(422,'Artwork not ready or wrong owner')
        except HTTPException as e:
            if e.status_code==404:
                raise HTTPException(422,'Artwork not found') from None
            raise

def selected_rule(conn,wid,rules,npc_id=None):
    if not rules:
        return None
    visit=active(conn,wid)
    if not visit:
        return None
    states=statuses(conn,wid)
    # Specific NPC plus event, then NPC, event, location fallback.
    # For equally specific event rules, later prepared entry takes precedence.
    candidates=[]
    for index,rule in enumerate(rules):
        if rule.location_id!=visit['location_id'] or (rule.npc_id is not None and rule.npc_id!=npc_id):
            continue
        if rule.prerequisite_id is not None and states.get(rule.prerequisite_id)!='fired':
            continue
        candidates.append(((int(rule.npc_id is not None),int(rule.prerequisite_id is not None),index),rule))
    for _,rule in sorted(candidates,key=lambda x:x[0],reverse=True):
        try:
            if assets_match(conn,wid,rule,visit['scene_id']):
                return rule
        except HTTPException as e:
            if e.status_code!=404:
                raise
    return None

def select(conn,wid,rules,npc_id=None,expression=None):
    rule=selected_rule(conn,wid,rules,npc_id)
    if rule is None:
        return None
    return {'background':rule.background,'portrait':rule.expressions.get(expression,rule.portrait)}

def expressions(conn,wid,rules,npc_id):
    rule=selected_rule(conn,wid,rules,npc_id)
    return set(rule.expressions) if rule else set()
