"""Restricted tabletop hub: revealed journal, party resources and session continuity."""
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.director.live import ROOT, HEADERS, PublicSnapshot, reply
from backend.director.guided import bound, config, pending, encode
from backend.director.operator import status as operator_status, admin_row
from backend.combat.tracker import sheet, combat
from backend.campaigns.rewards import total_xp, Grant, grant_core, MAX_XP
from backend.campaigns.quests import decode as quest_decode, public_entry, get as quest_get
from backend.documents.handouts import decode as doc_decode, projection
from backend.campaigns.sessions import Start, Finish, Summary, start_core, finish_core
from backend.world.clock import current, time_info
from backend.world.sandbox import ResolvedAction, Identifier, actor, checked_uuid, previous_event, qty, item_name, MAX_QUANTITY

router=APIRouter()
PATH='/api/v1/operator/table'


class End(ResolvedAction):
    session_id:str=Field(min_length=36,max_length=36)
    public_summary:Summary


class Present(ResolvedAction):
    kind:Literal['quest','document','recap']
    item_id:str=Field(min_length=1,max_length=36)
    revision:int=Field(ge=0)


def session_rows(conn,wid):
    return conn.execute(text('SELECT id,number,started_minute,ended_minute,public_summary FROM world_campaign_sessions WHERE world_id=:w ORDER BY number DESC'),{'w':wid}).mappings().all()


def journals(conn,wid):
    quests=[{'id':q['id'],'revision':q['revision'],**public_entry(q)} for r in conn.execute(text("SELECT id,definition,status,progress,revision FROM world_quests WHERE world_id=:w AND status!='hidden' ORDER BY id"),{'w':wid}) for q in [quest_decode(r)]]
    docs=[{'id':d['id'],'revision':d['revision'],**projection(d)} for r in conn.execute(text('SELECT id,definition,revealed,revision FROM world_documents WHERE world_id=:w ORDER BY id'),{'w':wid}) for d in [doc_decode(r)] if d['revealed']]
    return quests,docs


class Claim(ResolvedAction):
    quest_id: Identifier
    actor_id: Identifier
    revision: int = Field(ge=1)


def available_rewards(conn,wid,actors):
    rows=conn.execute(text("SELECT id,definition,status,progress,revision FROM world_quests WHERE world_id=:w AND status='completed' ORDER BY id"),{'w':wid}).all()
    claimed={(r.quest_id,r.actor_id) for r in conn.execute(text('SELECT quest_id,actor_id FROM world_rewards WHERE world_id=:w AND quest_id IS NOT NULL'),{'w':wid})}
    result=[]
    for row in rows:
        q=quest_decode(row)
        for reward in q['planned_rewards']:
            aid=reward['actor_id']
            if aid not in actors or (q['id'],aid) in claimed:
                continue
            if total_xp(conn,wid,aid)+reward['xp']>MAX_XP:
                continue
            if reward['quantity'] and (qty(conn,wid,reward['source'],reward['item'])<reward['quantity'] or qty(conn,wid,aid,reward['item'])+reward['quantity']>MAX_QUANTITY):
                continue
            result.append({'quest_id':q['id'],'revision':q['revision'],'quest':q['title'],'actor_id':aid,'actor':actor(conn,wid,aid).name,'xp':reward['xp'],'quantity':reward['quantity'],'item':item_name(conn,wid,reward['item']) if reward['quantity'] else None})
    return result


def table_view(conn,row,cfg):
    wid=row['world_id']
    party=[]
    for aid in cfg.actors:
        s=sheet(conn,wid,aid)
        inventory=[{'name':r.name,'quantity':r.quantity} for r in conn.execute(text('SELECT i.name,s.quantity FROM world_inventory s JOIN world_items i ON i.world_id=s.world_id AND i.id=s.item_id WHERE s.world_id=:w AND s.actor_id=:a AND s.quantity>0 ORDER BY i.name,i.id'),{'w':wid,'a':aid})]
        party.append({'name':actor(conn,wid,aid).name,'xp':total_xp(conn,wid,aid),'inventory':inventory,
                      'sheet':{k:s[k] for k in ('hp','max_hp','hero_points','conditions')} if s else None})
    sessions=session_rows(conn,wid)
    active=next((dict(x) for x in sessions if x['ended_minute'] is None),None)
    previous=next((dict(x) for x in sessions if x['ended_minute'] is not None),None)
    quests,docs=journals(conn,wid)
    fight=combat(conn,wid)
    return {'display_mode':cfg.display_mode,'party':party,'clock':time_info(current(conn,wid)[0]),
            'session':active,'previous':previous,'quests':quests,'documents':docs,'rewards':available_rewards(conn,wid,cfg.actors),
            'pending':bool(pending(row)),'combat_active':bool(fight and fight['active']),
            'output':operator_status(conn,admin_row(conn,row['session_id']))}


@router.get('/operator/table',include_in_schema=False)
def page():
    return FileResponse(ROOT/'table.html',headers=HEADERS)


@router.get('/live/assets/table.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'table.js',headers=HEADERS)


@router.get(PATH)
def read(request:Request):
    with request.app.state.engine.connect() as conn:
        row=bound(conn,request)
        return reply(table_view(conn,row,config(row)))


@router.post(PATH+'/start')
def start(request:Request,body:ResolvedAction):
    checked_uuid(body.request_id)
    proposed={'kind':'operator_session_start',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row=bound(conn,request);wid=row['world_id']
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:return reply(replay)
            if pending(row):raise HTTPException(409,'Finish pending action before starting a session')
            return reply(start_core(conn,wid,Start(**body.model_dump(),title='Sessão de jogo'),proposed),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request') from None


@router.post(PATH+'/finish')
def finish(request:Request,body:End):
    checked_uuid(body.request_id);checked_uuid(body.session_id)
    proposed={'kind':'operator_session_finish',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row=bound(conn,request);wid=row['world_id']
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:return reply(replay)
            if pending(row):raise HTTPException(409,'Finish pending action first')
            # Combat can resume next session with its exact turn and resources.
            return reply(finish_core(conn,wid,body.session_id,Finish(request_id=body.request_id,confirmed=True,public_summary=body.public_summary),proposed))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request') from None


@router.post(PATH+'/present')
def present(request:Request,body:Present):
    checked_uuid(body.request_id)
    try:
        with request.app.state.engine.begin() as conn:
            row=bound(conn,request);cfg=config(row);wid=row['world_id']
            targets={'tv_projector':['tv'],'projector_only':['projector'],'printed_tablet':[]}[cfg.display_mode]
            if not targets:raise HTTPException(403,'Read on the controller')
            if pending(row):raise HTTPException(409,'Finish pending action first')
            quests,docs=journals(conn,wid)
            if body.kind=='recap':
                item=next((x for x in session_rows(conn,wid) if x['id']==body.item_id and x['ended_minute'] is not None),None)
                if item is None or body.revision!=0:raise HTTPException(404,'Recap not available')
                s=PublicSnapshot(kind='document',document_view={'title':f'Sessão {item["number"]} — resumo','category':'document','sections':[item['public_summary']]})
            else:
                item=next((x for x in (quests if body.kind=='quest' else docs) if x['id']==body.item_id),None)
                if item is None:raise HTTPException(404,'Material not revealed')
                if item['revision']!=body.revision:raise HTTPException(409,'Material changed')
                value={k:v for k,v in item.items() if k not in ('id','revision')}
                s=PublicSnapshot(kind='document',**{('quest_view' if body.kind=='quest' else 'document_view'):value})
            title='Material revelado'
            handoff=encode({'title':title,'targets':targets,'snapshot':s.model_dump(exclude_none=True)})
            conn.execute(text("UPDATE director_operators SET handoff=:h,used='[]',revision=revision+1 WHERE session_id=:sid"),{'h':handoff,'sid':row['session_id']})
            return reply({'staged':True})
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None


@router.post(PATH+'/claim-reward')
def claim_reward(request:Request,body:Claim):
    checked_uuid(body.request_id)
    try:
        with request.app.state.engine.begin() as conn:
            row=bound(conn,request);wid=row['world_id'];cfg=config(row)
            if body.actor_id not in cfg.actors:
                raise HTTPException(403,'Actor not authorized')
            q=quest_get(conn,wid,body.quest_id)
            planned=next((x for x in q['planned_rewards'] if x['actor_id']==body.actor_id),None)
            if q['status']!='completed' or planned is None or q['revision']!=body.revision:
                raise HTTPException(409,'Reward not available')
            grant=Grant(request_id=body.request_id,confirmed=True,quest_id=q['id'],reason='Recompensa preparada: '+q['title'],**planned)
            proposed={**grant.model_dump(),'kind':'reward_grant'}
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            fight=combat(conn,wid)
            if pending(row) or (fight and fight['active']):
                raise HTTPException(409,'Finish current action or combat first')
            return reply(grant_core(conn,wid,grant,proposed))
    except SQLAlchemyError:
        raise HTTPException(503,'Reward not confirmed; retry same request') from None
