"""One bounded random encounter per visit, from approved public narrative entries."""
import secrets
from typing import Annotated, Literal
from pydantic import BaseModel,ConfigDict,Field,StringConstraints,model_validator
from fastapi import HTTPException
from sqlalchemy import text
from backend.world.sandbox import Identifier
from backend.events.story import statuses
from backend.world.journey import active
from backend.world.clock import current

class Entry(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    id:Identifier
    location_id:Identifier
    speaker:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
    narration:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=500)]
    weight:int=Field(default=1,ge=1,le=100)
    prerequisite_id:Identifier|None=None
    phase:Literal['dawn','day','dusk','night']|None=None

class Table(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    chance:int=Field(default=30,ge=0,le=100)
    entries:list[Entry]=Field(default_factory=list,max_length=80)

    @model_validator(mode='after')
    def distinct(self):
        if len({e.id for e in self.entries})!=len(self.entries):
            raise ValueError('Duplicate encounter entries')
        return self

def validate(conn,wid,table):
    states=statuses(conn,wid)
    for e in table.entries:
        if not conn.execute(text('SELECT 1 FROM world_locations WHERE world_id=:w AND id=:i'),{'w':wid,'i':e.location_id}).scalar_one_or_none():
            raise HTTPException(422,'Unknown encounter location')
        if e.prerequisite_id is not None and e.prerequisite_id not in states:
            raise HTTPException(422,'Unknown encounter prerequisite')

def selected(conn,wid,table,lid,minute):
    from backend.world.clock import time_info
    if not table or not table.chance:
        return None
    states=statuses(conn,wid)
    phase=time_info(minute)['phase']
    entries=[e for e in table.entries if e.location_id==lid
             and (e.prerequisite_id is None or states.get(e.prerequisite_id)=='fired')
             and (e.phase is None or e.phase==phase)
             and not used(conn,wid,e.id)]
    if not entries or secrets.randbelow(100)>=table.chance:
        return None
    roll=secrets.randbelow(sum(e.weight for e in entries))
    for e in entries:
        if roll<e.weight:
            return e
        roll-=e.weight
    raise RuntimeError('Invalid encounter weights')

def used(conn,wid,eid):
    return conn.execute(text(
        "SELECT 1 FROM world_events WHERE world_id=:w AND json_extract(payload,'$.kind')='guided_travel' "
        "AND json_extract(payload,'$.result.encounter.entry_id')=:e LIMIT 1"
    ),{'w':wid,'e':eid}).scalar_one_or_none() is not None

def public_current(conn,wid):
    visit=active(conn,wid)
    if not visit:
        return None
    row=conn.execute(text(
        "SELECT json_extract(payload,'$.result.encounter.speaker') AS speaker,"
        "json_extract(payload,'$.result.encounter.narration') AS narration FROM world_events "
        "WHERE world_id=:w AND request_id=:r AND json_extract(payload,'$.kind')='guided_travel'"
    ),{'w':wid,'r':visit['id']}).mappings().one_or_none()
    return dict(row) if row and row['narration'] is not None else None
