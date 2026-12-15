"""Operator combat gateway; shares private engine without returning enemy sheets."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.combat.tracker import AttackInput, apply_attack_core, combat, sheet, save_combat, expire_conditions
from backend.director.guided import bound, config, pending, encode
from backend.director.live import ROOT, HEADERS, PublicSnapshot, reply
from backend.world.sandbox import ResolvedAction, checked_uuid, actor, previous_event, append_event
from pydantic import Field, model_validator
from typing import Literal
from backend.world.sandbox import Identifier
from backend.rules.dice import Roll, evaluate
from backend.combat.tracker import Sheet, save_sheet, check_hero, mark_hero, restore_form
from backend.director.combat_access import get_ability
from backend.director import combat_movement, bosses

router=APIRouter()
PATH='/api/v1/operator/combat'


class Attack(ResolvedAction, AttackInput):
    ability_id:Identifier|None=None
    movement_id:str|None=Field(default=None,pattern=r'^[a-f0-9]{64}$')


class SpecialMove(ResolvedAction):
    revision:int=Field(ge=1)
    movement_id:str=Field(pattern=r'^[a-f0-9]{64}$')


class Advance(ResolvedAction):
    revision:int=Field(ge=1)


class FormChange(ResolvedAction):
    revision:int=Field(ge=1)
    actor_id:Identifier
    operation:Literal['transform','revert']


class Hero(ResolvedAction):
    revision:int=Field(ge=1)
    actor_id:Identifier
    target_id:Identifier
    use:Literal['recover','activate']
    ability_id:Identifier|None=None
    roll:Roll|None=None

    @model_validator(mode='after')
    def shape(self):
        if self.use=='recover' and (self.actor_id!=self.target_id or self.ability_id is not None or self.roll is not None):
            raise ValueError('Recovery is self only, without an ability or roll')
        if self.use=='activate' and self.ability_id is None:
            raise ValueError('Select an approved ability')
        return self


def access(conn,request,write=False):
    row=bound(conn,request);cfg=config(row)
    if cfg.combat_access is None:
        raise HTTPException(403,'Combat access not enabled')
    if write and pending(row):
        raise HTTPException(409,'Finish current narrative action first')
    return row,cfg


def allowed(cfg):
    return set(cfg.actors)|set(cfg.combat_access.npcs)


def hero_options(conn,wid,cfg,state):
    turn=state['order'][state['index']]['actor_id']
    if turn not in allowed(cfg):
        return []
    participants={p['actor_id'] for p in state['order']} & set(cfg.actors)
    profiles={aid:sheet(conn,wid,aid) for aid in participants}
    injured=[aid for aid in cfg.actors if aid in profiles and profiles[aid] and profiles[aid]['hp']<profiles[aid]['max_hp']]
    options=[]
    for aid in cfg.actors:
        if aid not in participants:
            continue
        profile=profiles[aid]
        if not profile or profile['hero_points']<1 or any(x.strip().casefold()=='para baixo' for x in profile['conditions']):
            continue
        uses=state.get('hero_uses',{}).get(aid,[])
        if 'recover' not in uses and aid in injured:
            options.append({'actor_id':aid,'use':'recover','ability_id':None,'name':'Recuperar saúde','amount':2,'targets':[aid],'test':None})
        if aid!=turn or 'activate' in uses:
            continue
        for rule in cfg.combat_access.healing:
            if rule.actor_id!=aid:
                continue
            targets=[t for t in injured if rule.target=='party' or t==aid]
            if targets:
                ability=get_ability(conn,wid,aid,rule.ability_id)
                options.append({'actor_id':aid,'use':'activate','ability_id':rule.ability_id,'name':ability.name,'amount':rule.amount,'targets':targets,'test':rule.test.model_dump() if rule.test else None})
        for rule in cfg.combat_access.conditions:
            if rule.actor_id!=aid:
                continue
            if rule.target=='enemy':
                targets=[p['actor_id'] for p in state['order'] if p['actor_id'] in cfg.combat_access.npcs]
            else:
                targets=[t for t in cfg.actors if t in participants and (rule.target=='party' or t==aid)]
            if targets:
                ability=get_ability(conn,wid,aid,rule.ability_id)
                options.append({'actor_id':aid,'use':'activate','ability_id':rule.ability_id,'name':ability.name,
                                'condition':rule.condition,'duration':rule.duration,'turns':rule.turns,'targets':targets,
                                'test':rule.test.model_dump() if rule.test else None})
    return options


def offensive_options(conn,wid,cfg,state):
    aid=state['order'][state['index']]['actor_id']
    if aid not in cfg.actors:
        return []
    profile=sheet(conn,wid,aid)
    if not profile or profile['hero_points']<1 or any(c.strip().casefold()=='para baixo' for c in profile['conditions']) or 'activate' in state.get('hero_uses',{}).get(aid,[]):
        return []
    targets=[p['actor_id'] for p in state['order'] if p['actor_id'] in cfg.combat_access.npcs]
    if not targets:
        return []
    combined={r.ability_id for r in cfg.combat_access.movement if r.actor_id==aid and r.combine_attack}
    moves=combat_movement.candidates(conn,wid,cfg,state) if combined else []
    options=[]
    for r in cfg.combat_access.offensive:
        if r.actor_id!=aid:
            continue
        option={'id':r.ability_id,'name':get_ability(conn,wid,aid,r.ability_id).name,'test':r.test.model_dump(),'targets':targets}
        if r.ability_id in combined:
            choices=[{**m,'targets':ts} for m,_,ts in moves if m['ability_id']==r.ability_id and ts]
            if not choices:
                continue
            option['movement']=choices
            option['targets']=[t for t in targets if any(t in m['targets'] for m in choices)]
        options.append(option)
    return options


def form_options(conn,wid,cfg,state):
    aid=state['order'][state['index']]['actor_id']
    if aid not in cfg.actors or 'form' in state.get('hero_uses',{}).get(aid,[]):
        return []
    active=state.get('forms',{}).get(aid)
    if active:
        return [{'actor_id':aid,'operation':'revert','name':active['name'],'hero_cost':0}]
    rule=next((x for x in cfg.combat_access.transformations if x.actor_id==aid),None)
    if rule is None:
        return []
    profile=sheet(conn,wid,aid)
    if not profile or any(c.strip().casefold()=='para baixo' for c in profile['conditions']):
        return []
    if not set(rule.attributes)<=set(profile['attributes']):
        return []
    if rule.hero_cost and (profile['hero_points']<1 or 'activate' in state.get('hero_uses',{}).get(aid,[])):
        return []
    return [{'actor_id':aid,'operation':'transform','name':rule.name,'hero_cost':rule.hero_cost,'attributes':rule.attributes}]


def view(conn,row,cfg):
    wid=row['world_id'];state=combat(conn,wid)
    if not state or not state['active']:
        return {'active':False,'participants':[],'turn':None,'revision':None,'round':None,'blocked':False,'hero_options':[],'offensive_options':[],'form_options':[],'movement_options':[],'boss_attack':None,'boss_turn':False}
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
            if aid in state.get('forms',{}):
                public['form']={'name':state['forms'][aid]['name'],'attributes':s['attributes']}
        if aid in state.get('boss_phases',{}):
            public['boss_phase']=state['boss_phases'][aid]['name']
        participants.append(public)
    aid=state['order'][state['index']]['actor_id']
    return {'active':True,'participants':participants,'turn':aid if aid in visible else None,
            'revision':state['revision'],'round':state['round'],'blocked':bool(pending(row)),
            'hero_options':hero_options(conn,wid,cfg,state),'offensive_options':offensive_options(conn,wid,cfg,state),'form_options':form_options(conn,wid,cfg,state),'movement_options':[m for m,_,_ in combat_movement.candidates(conn,wid,cfg,state)],
            'boss_attack':bosses.attack_option(conn,wid,cfg,state),'boss_turn':bosses.rule_for(cfg,aid) is not None}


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
    public={k:result[k] for k in ('success','damage','defeat_required','remaining_magnificent','revision')}|{'replayed':replayed}
    if 'movement' in result:
        public['movement']=result['movement']
    if 'boss_phase' in result:
        public['boss_phase']=result['boss_phase']
    return public


def handoff(conn,row,cfg,line,title='Resultado do ataque'):
    snapshot=PublicSnapshot(scene=cfg.scene,kind='dialogue',line=line,
        content={'name':'Combate','npc':'Narrador','items':[]})
    targets={'tv_projector':['tv'],'projector_only':['projector'],'printed_tablet':[]}[cfg.display_mode]
    value=encode({'title':title,'targets':targets,'snapshot':snapshot.model_dump(exclude_none=True)}) if targets else None
    conn.execute(text("UPDATE director_operators SET handoff=:h,used='[]',revision=revision+1 WHERE session_id=:sid"),
                 {'h':value,'sid':row['session_id']})


@router.post(PATH+'/attack')
def attack(request:Request,body:Attack):
    checked_uuid(body.request_id)
    proposed={'operation':'guided_basic_attack',**body.model_dump()}
    if body.ability_id is None:
        proposed.pop('ability_id')
    if body.movement_id is None:
        proposed.pop('movement_id')
    elif body.ability_id is None:
        raise HTTPException(422,'Movement requires approved combined ability')
    try:
        with request.app.state.engine.begin() as conn:
            row,cfg=access(conn,request,True);wid=row['world_id']
            if not {body.attacker_id,body.target_id}<=allowed(cfg):
                raise HTTPException(403,'Participant not revealed')
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(public_result(replay,True))
            ability=None
            move=None
            boss_attack=None
            if bosses.rule_for(cfg,body.attacker_id):
                current=combat(conn,wid)
                if not current or not current['active'] or current['revision']!=body.revision or current['order'][current['index']]['actor_id']!=body.attacker_id:
                    raise HTTPException(409,'Combat changed')
                boss_attack=bosses.attack_option(conn,wid,cfg,current)
                if boss_attack is None or body.target_id not in boss_attack['targets']:
                    raise HTTPException(409,'Boss attack unavailable')
                if body.ability_id or body.attack_base_pool is not None or body.attack_reroll is not None or {k:getattr(body.attack,k) for k in ('pool','difficulty','threshold')}!=boss_attack['test']:
                    raise HTTPException(422,'Use current boss attack test')
            if body.ability_id is not None:
                state=combat(conn,wid)
                if not state or not state['active'] or state['revision']!=body.revision:
                    raise HTTPException(409,'Combat changed')
                if body.attacker_id!=state['order'][state['index']]['actor_id']:
                    raise HTTPException(409,'Select current attacker')
                ability=next((x for x in offensive_options(conn,wid,cfg,state) if x['id']==body.ability_id and body.target_id in x['targets']),None)
                if ability is None:
                    raise HTTPException(409,'Offensive ability unavailable')
                base=body.attack_base_pool if body.attack_base_pool is not None else body.attack.pool
                if {'pool':base,'difficulty':body.attack.difficulty,'threshold':body.attack.threshold}!=ability['test']:
                    raise HTTPException(422,'Roll must match approved ability test')
                if 'movement' in ability:
                    if body.movement_id is None:
                        raise HTTPException(422,'Confirm destination for combined ability')
                    move=combat_movement.resolve(conn,wid,cfg,state,body.movement_id,body.ability_id,body.target_id)
                elif body.movement_id is not None:
                    raise HTTPException(422,'Ability has no combined movement')
            result=apply_attack_core(conn,wid,body,cfg.combat_access.defeat_condition,automatic=True,activate=ability is not None,
                after_damage=lambda state,result:bosses.after_attack(conn,wid,cfg,body,state,result))
            if move is not None:
                result['movement']=combat_movement.apply(conn,wid,cfg,move)
            a=actor(conn,wid,body.attacker_id).name;b=actor(conn,wid,body.target_id).name
            line=(f'{a} usou {ability["name"]} contra {b}. ' if ability else f'{a} usou {boss_attack["name"]} contra {b}. ' if boss_attack else f'{a} atacou {b}. ')+(f'Acertou e causou {result["damage"]} de dano.' if result['success'] else 'O ataque falhou.')
            if move is not None:
                line+=f' Deslocamento para {result["movement"]["label"]} confirmado.'
            if result['defeat_required']:
                line+=' O alvo foi derrotado.'
            line=(line[:259]+' '+result['boss_phase']['narration'] if 'boss_phase' in result else line)[:500]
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


@router.post(PATH+'/hero')
def hero(request:Request,body:Hero):
    checked_uuid(body.request_id)
    proposed={'operation':'guided_hero_use',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row,cfg=access(conn,request,True);wid=row['world_id']
            if body.actor_id not in cfg.actors or body.target_id not in allowed(cfg):
                raise HTTPException(403,'Participant not authorized')
            if body.target_id not in cfg.actors and not any(r.actor_id==body.actor_id and r.ability_id==body.ability_id and r.target=='enemy' for r in cfg.combat_access.conditions):
                raise HTTPException(403,'Target not authorized for this use')
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            current=combat(conn,wid)
            if not current or not current['active'] or current['revision']!=body.revision:
                raise HTTPException(409,'Combat changed')
            option=next((x for x in hero_options(conn,wid,cfg,current) if x['actor_id']==body.actor_id and x['use']==body.use and x['ability_id']==body.ability_id and body.target_id in x['targets']),None)
            if option is None:
                raise HTTPException(409,'Hero use unavailable or ability not authorized')
            profile=check_hero(conn,wid,current,body.actor_id,body.use)
            if option['test'] is None:
                if body.roll is not None:
                    raise HTTPException(422,'This approved use does not require dice')
                calculation=None
            else:
                if body.roll is None or {k:getattr(body.roll,k) for k in ('pool','difficulty','threshold')}!=option['test']:
                    raise HTTPException(422,'Roll must match approved ability test')
                calculation=evaluate(body.roll)
            success=calculation is None or calculation['success']
            target=profile if body.actor_id==body.target_id else sheet(conn,wid,body.target_id)
            if 'condition' in option:
                return apply_condition(conn,row,cfg,current,body,proposed,option,profile,target,calculation,success)
            if target is None or target['hp']>=target['max_hp']:
                raise HTTPException(409,'Target health changed')
            recovered=min(option['amount'],target['max_hp']-target['hp']) if success else 0
            values={k:v for k,v in profile.items() if k!='revision'}
            values['hero_points']-=1
            if body.actor_id==body.target_id:
                values['hp']+=recovered
            elif recovered:
                t={k:v for k,v in target.items() if k!='revision'}
                t['hp']+=recovered
                save_sheet(conn,wid,body.target_id,Sheet.model_validate(t),target['revision'])
            state={k:v for k,v in current.items() if k!='revision'}
            mark_hero(state,body.actor_id,body.use)
            save_sheet(conn,wid,body.actor_id,Sheet.model_validate(values),profile['revision'])
            save_combat(conn,wid,state,body.revision)
            name=actor(conn,wid,body.actor_id).name;other=actor(conn,wid,body.target_id).name
            line=f'{name} usou {option["name"]}. '+(f'{other} recuperou {recovered} de saúde.' if success else 'O efeito falhou.')
            line=line[:500]
            result={'revision':body.revision+1,'success':success,'recovered':recovered,'hero_points':values['hero_points'],
                    'target_hp':target['hp']+recovered,'line':line}
            if calculation is not None:
                result['roll']=calculation
            recorded=append_event(conn,wid,body.request_id,{'kind':'combat','request':proposed,'result':result},{body.actor_id:line,body.target_id:line})
            handoff(conn,row,cfg,line,'Recuperação ou proeza')
            return reply(recorded)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request id') from None


def apply_condition(conn,row,cfg,current,body,proposed,option,profile,target,calculation,success):
    wid=row['world_id']
    label=option['condition']
    if target is None or any(c.strip().casefold()==label.strip().casefold() for c in target['conditions']) or len(target['conditions'])>=12:
        raise HTTPException(409,'Condition unavailable for target')
    values={k:v for k,v in profile.items() if k!='revision'}
    values['hero_points']-=1
    state={k:v for k,v in current.items() if k!='revision'}
    if success:
        if body.actor_id==body.target_id:
            values['conditions'].append(label)
        else:
            t={k:v for k,v in target.items() if k!='revision'}
            t['conditions'].append(label)
            save_sheet(conn,wid,body.target_id,Sheet.model_validate(t),target['revision'])
        state.setdefault('timed_conditions',[]).append({'actor_id':body.target_id,'condition':label,'remaining_turns':option['turns']})
    mark_hero(state,body.actor_id,'activate')
    save_sheet(conn,wid,body.actor_id,Sheet.model_validate(values),profile['revision'])
    save_combat(conn,wid,state,body.revision)
    name=actor(conn,wid,body.actor_id).name;other=actor(conn,wid,body.target_id).name
    line=(f'{name} usou {option["name"]}. '+(f'{other} recebeu a condição {label}.' if success else 'O efeito falhou.'))[:500]
    result={'revision':body.revision+1,'success':success,'hero_points':values['hero_points'],
            'applied_condition':label if success else None,'line':line}
    if calculation is not None:
        result['roll']=calculation
    recorded=append_event(conn,wid,body.request_id,{'kind':'combat','request':proposed,'result':result},{body.actor_id:line,body.target_id:line})
    handoff(conn,row,cfg,line,'Resultado da proeza')
    return recorded


@router.post(PATH+'/form')
def change_form(request:Request,body:FormChange):
    checked_uuid(body.request_id)
    proposed={'operation':'guided_form_change',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row,cfg=access(conn,request,True);wid=row['world_id']
            if body.actor_id not in cfg.actors:
                raise HTTPException(403,'Actor not authorized')
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            current=combat(conn,wid)
            if not current or not current['active'] or current['revision']!=body.revision:
                raise HTTPException(409,'Combat changed')
            option=next((x for x in form_options(conn,wid,cfg,current) if x['actor_id']==body.actor_id and x['operation']==body.operation),None)
            if option is None:
                raise HTTPException(409,'Transformation unavailable')
            state={k:v for k,v in current.items() if k!='revision'}
            aid=body.actor_id
            if body.operation=='revert':
                restore_form(conn,wid,state,aid)
            else:
                old=check_hero(conn,wid,current,aid,'activate') if option['hero_cost'] else sheet(conn,wid,aid)
                values={k:v for k,v in old.items() if k!='revision'}
                state.setdefault('forms',{})[aid]={'name':option['name'],'original_attributes':old['attributes'].copy()}
                values['attributes']={**old['attributes'],**option['attributes']}
                values['hero_points']-=option['hero_cost']
                if option['hero_cost']:
                    mark_hero(state,aid,'activate')
                save_sheet(conn,wid,aid,Sheet.model_validate(values),old['revision'])
            mark_hero(state,aid,'form')
            save_combat(conn,wid,state,body.revision)
            name=actor(conn,wid,aid).name
            line=(f'{name} assumiu {option["name"]}.' if body.operation=='transform' else f'{name} retornou à forma original.')[:500]
            profile=sheet(conn,wid,aid)
            result={'revision':body.revision+1,'form':option['name'] if body.operation=='transform' else None,'attributes':profile['attributes'],'hero_points':profile['hero_points'],'line':line}
            recorded=append_event(conn,wid,body.request_id,{'kind':'combat','request':proposed,'result':result},{aid:line})
            handoff(conn,row,cfg,line,'Transformação')
            return reply(recorded)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request id') from None


@router.post(PATH+'/special-move')
def special_move(request:Request,body:SpecialMove):
    checked_uuid(body.request_id)
    proposed={'operation':'guided_special_move',**body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            row,cfg=access(conn,request,True);wid=row['world_id']
            replay=previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                if replay['actor_id'] not in cfg.actors:
                    raise HTTPException(403,'Actor not authorized')
                return reply(replay)
            current=combat(conn,wid)
            if not current or not current['active'] or current['revision']!=body.revision:
                raise HTTPException(409,'Combat changed')
            choice=combat_movement.resolve(conn,wid,cfg,current,body.movement_id)
            public=choice[0];aid=public['actor_id']
            profile=check_hero(conn,wid,current,aid,'activate')
            values={k:v for k,v in profile.items() if k!='revision'}
            values['hero_points']-=1
            state={k:v for k,v in current.items() if k!='revision'}
            mark_hero(state,aid,'activate')
            movement=combat_movement.apply(conn,wid,cfg,choice)
            save_sheet(conn,wid,aid,Sheet.model_validate(values),profile['revision'])
            save_combat(conn,wid,state,body.revision)
            line=(f'{actor(conn,wid,aid).name} usou {public["name"]} e chegou a {movement["label"]}.')[:500]
            result={'actor_id':aid,'revision':body.revision+1,'hero_points':values['hero_points'],'movement':movement,'line':line}
            record=append_event(conn,wid,body.request_id,{'kind':'combat','request':proposed,'result':result},{aid:line})
            handoff(conn,row,cfg,line,'Deslocamento especial')
            return reply(record)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same request id') from None
