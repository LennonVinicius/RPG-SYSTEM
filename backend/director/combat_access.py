"""Private combat disclosure policy. Only chosen NPC identities are revealed."""
from pydantic import BaseModel, ConfigDict, Field
from fastapi import HTTPException
from backend.combat.tracker import Label
from backend.world.sandbox import Identifier, actor


class CombatAccess(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    npcs:list[Identifier]=Field(default_factory=list,max_length=20)
    defeat_condition:Label


def validate_access(conn,wid,cfg):
    if cfg is None:
        return
    if len(set(cfg.npcs))!=len(cfg.npcs):
        raise HTTPException(422,'Duplicate revealed NPCs')
    for aid in cfg.npcs:
        if actor(conn,wid,aid).kind!='npc':
            raise HTTPException(422,'Select only revealed NPCs')
