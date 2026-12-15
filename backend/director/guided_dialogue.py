"""World-scoped, explicitly revealed conversations with subjective NPC memory."""
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict
from sqlalchemy import text
from backend.world.sandbox import Identifier,actor
from backend.world.dialogue import binding,context,Turn
from backend.world.journey import active
from backend.world.clock import current
from backend.laboratory.actor import NPCReply,check_reply
from backend.intelligence import ollama


class Contact(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    actor_id:Identifier
    location_id:Identifier
    follow_schedule:bool=False


def validate_contacts(conn,wid,items):
    if len({(x.actor_id,x.location_id) for x in items})!=len(items):
        raise HTTPException(422,'Duplicate contact')
    for x in items:
        if actor(conn,wid,x.actor_id).kind!='npc' or binding(conn,wid,x.actor_id) is None:
            raise HTTPException(422,'Contact requires a bound NPC')
        if not conn.execute(text('SELECT 1 FROM world_locations WHERE world_id=:w AND id=:l'),{'w':wid,'l':x.location_id}).scalar_one_or_none():
            raise HTTPException(422,'Unknown contact location')


def contacts(conn,wid,items):
    if not items:
        return []
    visit=active(conn,wid)
    if not visit:
        return []
    minute,_,schedule=current(conn,wid)
    result=[]
    for x in items:
        if x.location_id!=visit['location_id']:
            continue
        if x.follow_schedule and not any(r.actor_id==x.actor_id and r.scene_id==visit['scene_id'] and r.active(minute%1440) for r in schedule.routines):
            continue
        result.append({'id':x.actor_id,'name':actor(conn,wid,x.actor_id).name})
    return result


def npc_context(conn,wid,items,p):
    contact=p['contact']
    if contact not in contacts(conn,wid,items):
        raise HTTPException(409,'NPC no longer available')
    return context(conn,wid,contact['id'],Turn(speaker_id=p['actor_id'],player_line=p['attempt']))


SILENCE='(Permanece em silêncio.)'


def npc_suggestion(model,data,profile,p,expressions=()):
    raw,_=ollama.generate(model,data['messages'],NPCReply.model_json_schema())
    draft=check_reply(raw,profile)
    result={'speaker':p['contact']['name'],'narration':draft.fala.strip() if draft.modo=='fala' else SILENCE}
    if draft.expressao in expressions:
        result['expression']=draft.expressao
    return result


def heard_dialogue(p,line):
    name=p['contact']['name']
    response=f'{name} permaneceu em silêncio.' if line==SILENCE else f'{name} respondeu «{line}».'
    observation=f'Diálogo ouvido: {p["actor"]} disse «{p["attempt"]}»; {response}'
    return {p['actor_id']:observation,p['contact']['id']:observation}
