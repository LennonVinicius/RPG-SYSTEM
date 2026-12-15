"""Private combat disclosure policy. Only chosen NPC identities are revealed."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from backend.inventory.equipment import Ability
from fastapi import HTTPException
from backend.combat.tracker import Label
from backend.world.sandbox import Identifier, actor


class HealingTest(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    pool:int=Field(ge=1,le=100)
    difficulty:int=Field(ge=0,le=200)
    threshold:Literal[3,4,5]=4


class HealingAbility(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    ability_id:Identifier
    amount:int=Field(ge=1,le=1000)
    target:Literal['self','party']='self'
    test:HealingTest|None=None


def get_ability(conn,wid,aid,ability_id):
    raw=conn.execute(text('SELECT definition FROM world_abilities WHERE world_id=:w AND actor_id=:a AND id=:i'),
        {'w':wid,'a':aid,'i':ability_id}).scalar_one_or_none()
    if raw is None:
        raise HTTPException(422,'Ability not registered for this character')
    return Ability.model_validate_json(raw)


class CombatAccess(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    npcs:list[Identifier]=Field(default_factory=list,max_length=20)
    defeat_condition:Label
    healing:list[HealingAbility]=Field(default_factory=list,max_length=30)


def validate_access(conn,wid,cfg,players=()):
    if cfg is None:
        return
    if len(set(cfg.npcs))!=len(cfg.npcs):
        raise HTTPException(422,'Duplicate revealed NPCs')
    for aid in cfg.npcs:
        if actor(conn,wid,aid).kind!='npc':
            raise HTTPException(422,'Select only revealed NPCs')

    if len({(x.actor_id,x.ability_id) for x in cfg.healing})!=len(cfg.healing):
        raise HTTPException(422,'Duplicate healing authorization')
    for rule in cfg.healing:
        if rule.actor_id not in players or actor(conn,wid,rule.actor_id).kind!='pc':
            raise HTTPException(422,'Healing ability requires an authorized player')
        get_ability(conn,wid,rule.actor_id,rule.ability_id)
