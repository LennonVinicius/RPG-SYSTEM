"""Explicitly witnessed transmission of a subjective report, not objective world truth."""
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import text
from backend.world.sandbox import Identifier, ResolvedAction, actor, checked_uuid, previous_event, append_event

MAX_HOPS = 4


class Relay(ResolvedAction):
    recipient_id: Identifier
    evidence_id: str = Field(min_length=36,max_length=36)


def provenance(conn,wid,rid):
    # Read only the metadata of a report, never the payload of its original event.
    return conn.execute(text(
        "SELECT json_extract(payload,'$.result.root_id') AS root_id,"
        "json_extract(payload,'$.result.hops') AS hops "
        "FROM world_events WHERE world_id=:w AND request_id=:r "
        "AND json_extract(payload,'$.kind')='npc_rumor'"
    ),{'w':wid,'r':rid}).mappings().one_or_none()


def already_received(conn,wid,aid,root):
    return conn.execute(text(
        "SELECT 1 FROM world_perceptions p JOIN world_events e "
        "ON e.world_id=p.world_id AND e.request_id=p.request_id "
        "WHERE p.world_id=:w AND p.actor_id=:a AND (p.request_id=:r OR "
        "(json_extract(e.payload,'$.kind')='npc_rumor' AND "
        "json_extract(e.payload,'$.result.root_id')=:r)) LIMIT 1"
    ),{'w':wid,'a':aid,'r':root}).scalar_one_or_none() is not None


def sources(conn,wid,aid):
    rows=conn.execute(text(
        'SELECT p.request_id,p.description,e.sequence FROM world_perceptions p '
        'JOIN world_events e ON e.world_id=p.world_id AND e.request_id=p.request_id '
        'WHERE p.world_id=:w AND p.actor_id=:a ORDER BY e.sequence DESC LIMIT 50'
    ),{'w':wid,'a':aid}).mappings().all()
    result=[]
    for row in rows:
        origin=provenance(conn,wid,row['request_id'])
        hops=origin['hops'] if origin else 0
        if hops<MAX_HOPS:
            result.append({'id':row['request_id'],'description':row['description'][:1100],
                           'sequence':row['sequence'],'hops':hops})
    return result


def relay(conn,wid,aid,body):
    checked_uuid(body.request_id)
    checked_uuid(body.evidence_id)
    source=actor(conn,wid,aid)
    recipient=actor(conn,wid,body.recipient_id)
    if source.kind!='npc' or recipient.kind!='npc' or aid==recipient.id:
        raise HTTPException(422,'Choose distinct NPCs')
    proposed={'kind':'npc_rumor','source_id':aid,**body.model_dump()}
    replay=previous_event(conn,wid,body.request_id,proposed)
    if replay is not None:
        return replay
    description=conn.execute(text(
        'SELECT description FROM world_perceptions WHERE world_id=:w AND actor_id=:a AND request_id=:r'
    ),{'w':wid,'a':aid,'r':body.evidence_id}).scalar_one_or_none()
    if description is None:
        raise HTTPException(422,'Source did not perceive this report')
    origin=provenance(conn,wid,body.evidence_id)
    root=origin['root_id'] if origin else body.evidence_id
    hops=(origin['hops'] if origin else 0)+1
    if hops>MAX_HOPS or already_received(conn,wid,recipient.id,root):
        raise HTTPException(409,'Report already known or relay limit reached')
    # The immediate speaker is identified; prior wording remains quoted, not verified.
    report=f'Relato indireto, não confirmado, de {source.name}: «{description[:850]}».'
    result={'root_id':root,'hops':hops,'recipient_id':recipient.id}
    return append_event(conn,wid,body.request_id,{'kind':'npc_rumor','request':proposed,'result':result},
                        {recipient.id:report})
