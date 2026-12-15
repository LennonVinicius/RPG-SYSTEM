"""Bounded, explicitly authorized NPC initiatives at the current visit."""
import hashlib
import json
from fastapi import HTTPException
from pydantic import Field
from backend.memory import needs
from backend.director import contextual_initiatives
from sqlalchemy import text
from backend.world.sandbox import ResolvedAction
from backend.world.journey import active
from backend.combat.tracker import combat
from backend.director.guided_dialogue import contacts

LINES = {'eat':'Vou fazer uma pausa para comer.',
         'rest':'Preciso descansar um pouco.',
         'socialize':'Gostaria de conversar um pouco.'}


class Initiative(ResolvedAction):
    revision: int = Field(ge=1)
    initiative_id: str = Field(pattern=r'^[a-f0-9]{64}$')


def used(conn,wid,aid,revision,action):
    return conn.execute(text("SELECT 1 FROM world_events WHERE world_id=:w AND json_extract(payload,'$.kind')='npc_initiative' AND json_extract(payload,'$.result.npc_id')=:a AND json_extract(payload,'$.result.need_revision')=:r AND json_extract(payload,'$.result.action')=:op LIMIT 1"),{'w':wid,'a':aid,'r':revision,'op':action}).scalar_one_or_none() is not None


def candidates(conn,wid,cfg,revision):
    if not cfg.npc_initiatives:
        return []
    visit=active(conn,wid)
    fight=combat(conn,wid)
    if not visit or (fight and fight['active']):
        return []
    rows=[]
    for contact in contacts(conn,wid,cfg.contacts):
        st=needs.state(conn,wid,contact['id'])
        for rule in cfg.initiative_rules:
            if rule.npc_id!=contact['id'] or rule.location_id!=visit['location_id'] or not contextual_initiatives.match(conn,wid,rule):
                continue
            action='rule:'+rule.id
            if used(conn,wid,contact['id'],-1,action):
                continue
            key=hashlib.sha256(json.dumps([wid,visit['id'],revision,contact['id'],rule.model_dump(),st['minute']],sort_keys=True).encode()).hexdigest()
            rows.append((rule.priority,contact,{'revision':-1},action,{'id':key,'speaker':contact['name'],'line':rule.line}))
        action=st['suggestion']
        if action is None:
            continue
        if used(conn,wid,contact['id'],st['revision'],action):
            continue
        # No private goals, numeric needs or hidden NPCs cross this boundary.
        key=hashlib.sha256(json.dumps([wid,visit['id'],revision,contact['id'],st['revision'],st['minute'],action]).encode()).hexdigest()
        rows.append((st['needs'][needs.ACTIONS[action][0]],contact,st,action,
                     {'id':key,'speaker':contact['name'],'line':LINES[action]}))
    return sorted(rows,key=lambda x:(-x[0],x[1]['id']))[:1]


def options(conn,wid,cfg,revision):
    return [r[4] for r in candidates(conn,wid,cfg,revision)]


def resolve(conn,row,cfg,body):
    wid=row['world_id']
    selected=next((r for r in candidates(conn,wid,cfg,row['revision']) if r[4]['id']==body.initiative_id),None)
    if selected is None:
        raise HTTPException(409,'Initiative no longer available')
    _,contact,st,action,public=selected
    # Announcing an intention is not eating, sleeping or socializing.
    # A private master still confirms actual satisfaction separately.
    return contact,public,action,st
