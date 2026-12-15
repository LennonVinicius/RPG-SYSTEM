"""Operator combat gateway; shares private engine without returning enemy sheets."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.combat.tracker import AttackInput, apply_attack_core, combat, sheet, save_combat, expire_conditions
from backend.director.guided import bound, config, pending, encode
from backend.director.live import ROOT, HEADERS, PublicSnapshot, reply
from backend.world.sandbox import ResolvedAction, checked_uuid, actor, previous_event, append_event
from pydantic import Field

router=APIRouter()
PATH='/api/v1/operator/combat'


class Attack(ResolvedAction, AttackInput):
    pass


class Advance(ResolvedAction):
    revision:int=Field(ge=1)


def access(conn,request,write=False):
    row=bound(conn,request);cfg=config(row)
    if cfg.combat_access is None:
        raise HTTPException(403,'Combat access not enabled')
    if write and pending(row):
        raise HTTPException(409,'Finish current narrative action first')
    return row,cfg


def allowed(cfg):
    return set(cfg.actors)|set(cfg.combat_access.npcs)


def view(conn,row,cfg):
    wid=row['world_id'];state=combat(conn,wid)
    if not state or not state['active']:
        return {'active':False,'participants':[],'turn':None,'revision':None,'round':None,'blocked':False}
    visible=allowed(cfg);participants=[]
    for p in state['order']:
        aid=p['actor_id']
        if aid not in visible:
            continue
        a=actor(conn,wid,aid)
        public={'id':aid,'name':a.name,'kind':a.kind}
        if aid in cfg.actors:
            s=sheet(conn,wid,aid)
            public['sheet']={k:s[k] for k in ('hp','max_hp','hero_points','conditions')}
        participants.append(public)
    aid=state['order'][state['index']]['actor_id']
    return {'active':True,'participants':participants,'turn':aid if aid in visible else None,
            'revision':state['revision'],'round':state['round'],'blocked':bool(pending(row))}


@router.get('/operator/combat',include_in_schema=False)
def page():
    return FileResponse(ROOT/'guided-combat.html',headers=HEADERS)


@router.get('/live/assets/guided-combat.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'guided-combat.js',headers=HEADERS)


@router.get(PATH)
def read(request:Request):
    with request.app.state.engine.connect() as conn:
        row,cfg=access(conn,request)
        return reply(view(conn,row,cfg))


def public_result(result,replayed=False):
    return {k:result[k] for k in ('success','damage','defeat_required','remaining_magnificent','revision')}|{'replayed':replayed}


def handoff(conn,row,cfg,line):
    snapshot=PublicSnapshot(scene=cfg.scene,kind='dialogue',line=line,
        content={'name':'Combate','npc':'Narrador','items':[]})
    targets={'tv_projector':['tv'],'projector_only':['projector'],'printed_tablet':[]}[cfg.display_mode]
    value=encode({'title':'Resultado do ataque','targets':targets,'snapshot':snapshot.model_dump(exclude_none=True)}) if targets else None
    conn.execute(text("UPDATE director_operators SET handoff=:h,used='[]',revision=revision+1 WHERE session_id=:sid"),
                 {'h':value,'sid':row['session_id']})


@router.post(PATH+'/attack')
def attack(request:Request,body:Attack):
    checked_uuid(body.request_id)
    proposed={'operation':'guided_basic_attack',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row,cfg=access(conn,request,True);wid=row['world_id']
            if not {body.attacker_id,body.target_id}<=allowed(cfg):
                raise HTTPException(403,'Participant not revealed')
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(public_result(replay,True))
            result=apply_attack_core(conn,wid,body,cfg.combat_access.defeat_condition,automatic=True)
            a=actor(conn,wid,body.attacker_id).name;b=actor(conn,wid,body.target_id).name
            line=f'{a} atacou {b}. '+(f'Acertou e causou {result["damage"]} de dano.' if result['success'] else 'O ataque falhou.')
            if result['defeat_required']:
                line+=' O alvo foi derrotado.'
            line=line[:500]
            append_event(conn,wid,body.request_id,{'kind':'combat','request':proposed,'result':result},{body.attacker_id:line,body.target_id:line})
            handoff(conn,row,cfg,line)
            return reply(public_result(result))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request id') from None


@router.post(PATH+'/advance')
def advance(request:Request,body:Advance):
    checked_uuid(body.request_id)
    proposed={'operation':'guided_advance',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row,cfg=access(conn,request,True);wid=row['world_id']
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(view(conn,row,cfg))
            current=combat(conn,wid)
            if not current or not current['active'] or current['revision']!=body.revision:
                raise HTTPException(409,'Combat changed')
            state={k:v for k,v in current.items() if k!='revision'}
            aid=state['order'][state['index']]['actor_id']
            if aid not in allowed(cfg):
                raise HTTPException(403,'Current turn requires master')
            expired=expire_conditions(conn,wid,state,completed_actor=aid)
            state.pop('hero_uses',None)
            state['index']+=1
            if state['index']==len(state['order']):
                state['index']=0;state['round']+=1
            save_combat(conn,wid,state,body.revision)
            append_event(conn,wid,body.request_id,{'kind':'combat','request':proposed,'result':{'revision':body.revision+1,'expired_conditions':expired}}, {})
            return reply(view(conn,row,cfg))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request id') from None
