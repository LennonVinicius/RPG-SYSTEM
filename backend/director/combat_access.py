"""Private combat disclosure policy. Only chosen NPC identities are revealed."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator, StringConstraints
from sqlalchemy import text
from backend.inventory.equipment import Ability
from fastapi import HTTPException
from backend.combat.tracker import Label
from backend.world.sandbox import Identifier, Short, actor, item_name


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


class ConditionAbility(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    ability_id:Identifier
    condition:Label
    target:Literal['self','party','enemy']='enemy'
    duration:Literal['turns','combat_end']='turns'
    turns:int|None=Field(default=1,ge=1,le=100)
    test:HealingTest|None=None

    @model_validator(mode='after')
    def shape(self):
        if (self.duration=='turns')!=(self.turns is not None):
            raise ValueError('Specify turns only for turn-based duration')
        return self


class OffensiveAbility(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    ability_id:Identifier
    test:HealingTest


class Transformation(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    name:Short
    attributes:dict[Label,Annotated[int,Field(ge=0,le=100)]]=Field(min_length=1,max_length=12)
    hero_cost:Literal[0,1]=0


class MovementAbility(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    ability_id:Identifier
    range_areas:int=Field(default=1,ge=1,le=3)
    required_equipment:Identifier|None=None
    combine_attack:bool=False


class BossAttack(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    name:Short
    test:HealingTest


class BossPhase(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    at_or_below_percent:int=Field(ge=1,le=99)
    name:Short
    narration:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=240)]
    attack:BossAttack


class Boss(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    attack:BossAttack
    phases:list[BossPhase]=Field(default_factory=list,max_length=5)

    @model_validator(mode='after')
    def ordered(self):
        values=[p.at_or_below_percent for p in self.phases]
        if values!=sorted(set(values),reverse=True):
            raise ValueError('Boss thresholds must be distinct and descending')
        return self


class CombatAccess(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    npcs:list[Identifier]=Field(default_factory=list,max_length=20)
    defeat_condition:Label
    healing:list[HealingAbility]=Field(default_factory=list,max_length=30)
    conditions:list[ConditionAbility]=Field(default_factory=list,max_length=30)
    offensive:list[OffensiveAbility]=Field(default_factory=list,max_length=30)
    transformations:list[Transformation]=Field(default_factory=list,max_length=12)
    movement:list[MovementAbility]=Field(default_factory=list,max_length=30)
    bosses:list[Boss]=Field(default_factory=list,max_length=8)


def validate_access(conn,wid,cfg,players=()):
    if cfg is None:
        return
    if len(set(cfg.npcs))!=len(cfg.npcs):
        raise HTTPException(422,'Duplicate revealed NPCs')
    for aid in cfg.npcs:
        if actor(conn,wid,aid).kind!='npc':
            raise HTTPException(422,'Select only revealed NPCs')

    rules=[*cfg.healing,*cfg.conditions,*cfg.offensive]
    if len({(x.actor_id,x.ability_id) for x in rules})!=len(rules):
        raise HTTPException(422,'Duplicate ability authorization')
    for rule in rules:
        if rule.actor_id not in players or actor(conn,wid,rule.actor_id).kind!='pc':
            raise HTTPException(422,'Ability requires an authorized player')
        get_ability(conn,wid,rule.actor_id,rule.ability_id)
    for rule in cfg.conditions:
        if rule.condition.strip().casefold() in {cfg.defeat_condition.strip().casefold(),'para baixo'}:
            raise HTTPException(422,'A condition ability cannot assign defeat')
    if len({r.actor_id for r in cfg.transformations})!=len(cfg.transformations):
        raise HTTPException(422,'One transformation per player')
    for rule in cfg.transformations:
        if rule.actor_id not in players or actor(conn,wid,rule.actor_id).kind!='pc':
            raise HTTPException(422,'Transformation requires an authorized player')

    if len({(r.actor_id,r.ability_id) for r in cfg.movement})!=len(cfg.movement):
        raise HTTPException(422,'Duplicate movement authorization')
    for rule in cfg.movement:
        key=(rule.actor_id,rule.ability_id)
        if rule.actor_id not in players or actor(conn,wid,rule.actor_id).kind!='pc':
            raise HTTPException(422,'Movement requires an authorized player')
        get_ability(conn,wid,*key)
        if key in {(r.actor_id,r.ability_id) for r in [*cfg.healing,*cfg.conditions]}:
            raise HTTPException(422,'Movement conflicts with another effect')
        if rule.combine_attack != (key in {(r.actor_id,r.ability_id) for r in cfg.offensive}):
            raise HTTPException(422,'Combined movement requires a matching offensive authorization')
        if rule.required_equipment is not None:
            item_name(conn,wid,rule.required_equipment)
    if len({r.actor_id for r in cfg.bosses})!=len(cfg.bosses):
        raise HTTPException(422,'Duplicate boss authorization')
    if any(r.actor_id not in cfg.npcs for r in cfg.bosses):
        raise HTTPException(422,'Boss requires a revealed NPC')
