"""Subjective social state. Only a confirmed master command tied to a perception may change it."""
from typing import Literal
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import text
from backend.world.sandbox import ResolvedAction, Identifier, actor, checked_uuid, previous_event, append_event

Mood = Literal['neutral', 'joy', 'sadness', 'anger', 'fear', 'anxiety', 'calm']


class SocialChange(ResolvedAction):
    subject_id: Identifier
    evidence_id: str = Field(min_length=36, max_length=36)
    relationship_revision: int = Field(ge=0)
    mood_revision: int = Field(ge=0)
    trust_delta: int = Field(default=0, ge=-25, le=25)
    affection_delta: int = Field(default=0, ge=-25, le=25)
    fear_delta: int = Field(default=0, ge=-25, le=25)
    resentment_delta: int = Field(default=0, ge=-25, le=25)
    mood: Mood
    intensity: int = Field(ge=0, le=100)


def relationship(conn, wid, aid, subject):
    row = conn.execute(text(
        'SELECT trust,affection,fear,resentment,revision FROM world_npc_relationships '
        'WHERE world_id=:w AND npc_id=:a AND subject_id=:s'
    ), {'w':wid,'a':aid,'s':subject}).mappings().one_or_none()
    return dict(row) if row else dict(trust=0,affection=0,fear=0,resentment=0,revision=0)


def mood_state(conn, wid, aid):
    row = conn.execute(text(
        'SELECT mood,intensity,revision FROM world_npc_moods WHERE world_id=:w AND npc_id=:a'
    ), {'w':wid,'a':aid}).mappings().one_or_none()
    return dict(row) if row else dict(mood='neutral',intensity=0,revision=0)


def validate_pair(conn,wid,aid,subject):
    if aid == subject or actor(conn,wid,aid).kind != 'npc':
        raise HTTPException(422,'Invalid relationship participants')
    actor(conn,wid,subject)


def apply_change(conn,wid,aid,body):
    checked_uuid(body.request_id)
    checked_uuid(body.evidence_id)
    validate_pair(conn,wid,aid,body.subject_id)
    proposed = {'kind':'npc_social_change','npc_id':aid,**body.model_dump()}
    replay = previous_event(conn,wid,body.request_id,proposed)
    if replay is not None:
        return replay
    # A master interprets the subjective evidence; the engine never reads the
    # objective event payload to infer a culprit or an emotional reaction.
    evidence = conn.execute(text(
        'SELECT description FROM world_perceptions WHERE world_id=:w AND actor_id=:a AND request_id=:e'
    ), {'w':wid,'a':aid,'e':body.evidence_id}).scalar_one_or_none()
    if evidence is None:
        raise HTTPException(422,'NPC has not perceived this evidence')
    # One social adjudication per NPC and source perception, even with new UUIDs.
    used = conn.execute(text(
        "SELECT 1 FROM world_events WHERE world_id=:w "
        "AND json_extract(payload,'$.kind')='npc_social_change' "
        "AND json_extract(payload,'$.request.npc_id')=:a "
        "AND json_extract(payload,'$.request.evidence_id')=:e LIMIT 1"
    ), {'w':wid,'a':aid,'e':body.evidence_id}).scalar_one_or_none()
    if used:
        raise HTTPException(409,'Evidence already adjudicated for this NPC')
    old = relationship(conn,wid,aid,body.subject_id)
    old_mood = mood_state(conn,wid,aid)
    if old['revision'] != body.relationship_revision or old_mood['revision'] != body.mood_revision:
        raise HTTPException(409,'Social state changed')
    values = {k:max(-100 if k in ('trust','affection') else 0,min(100,old[k]+getattr(body,k+'_delta')))
              for k in ('trust','affection','fear','resentment')}
    params = {'w':wid,'a':aid,'s':body.subject_id,**values,'r':old['revision']+1}
    conn.execute(text(
        'INSERT INTO world_npc_relationships(world_id,npc_id,subject_id,trust,affection,fear,resentment,revision) '
        'VALUES (:w,:a,:s,:trust,:affection,:fear,:resentment,:r) '
        'ON CONFLICT(world_id,npc_id,subject_id) DO UPDATE SET trust=excluded.trust,affection=excluded.affection,'
        'fear=excluded.fear,resentment=excluded.resentment,revision=excluded.revision'
    ),params)
    conn.execute(text(
        'INSERT INTO world_npc_moods(world_id,npc_id,mood,intensity,revision) VALUES (:w,:a,:m,:i,:r) '
        'ON CONFLICT(world_id,npc_id) DO UPDATE SET mood=excluded.mood,intensity=excluded.intensity,revision=excluded.revision'
    ),{'w':wid,'a':aid,'m':body.mood,'i':body.intensity,'r':old_mood['revision']+1})
    result = {'relationship':{**values,'revision':params['r']},
              'mood':{'mood':body.mood,'intensity':body.intensity,'revision':old_mood['revision']+1}}
    # Social bookkeeping is not a new external perception. Avoid recursive evidence.
    return append_event(conn,wid,body.request_id,{'kind':'npc_social_change','request':proposed,'result':result},{})
