"""Confirmed physical movement with a preapproved, bounded ability."""
from sqlalchemy import text
from fastapi import HTTPException
from backend.director.guided_movement import scoped, token
from backend.director.combat_access import get_ability
from backend.combat.tracker import sheet
from backend.maps.tracker import save
from backend.world.sandbox import qty

def candidates(conn,wid,cfg,state):
    aid=state['order'][state['index']]['actor_id']
    if aid not in cfg.actors or 'activate' in state.get('hero_uses',{}).get(aid,[]):
        return []
    profile=sheet(conn,wid,aid)
    if not profile or profile['hero_points']<1 or any(c.strip().casefold()=='para baixo' for c in profile['conditions']):
        return []
    scope=scoped(conn,wid,cfg.exploration)
    if scope is None:
        return []
    visit,positions,revision,layout,custom=scope
    origin=positions.get(aid)
    revealed=set(cfg.exploration.areas)
    if origin not in revealed:
        return []
    names={a.id:a.name for a in layout.areas}
    edges=[set(e) for e in layout.edges if set(e)<=revealed]
    result=[]
    for rule in cfg.combat_access.movement:
        if rule.actor_id!=aid:
            continue
        if rule.required_equipment:
            iid=rule.required_equipment
            equipped=conn.execute(text('SELECT 1 FROM world_loadout WHERE world_id=:w AND actor_id=:a AND item_id=:i LIMIT 1'),{'w':wid,'a':aid,'i':iid}).scalar_one_or_none()
            if not equipped or qty(conn,wid,aid,iid)!=1:
                continue
        reached={origin}
        for _ in range(rule.range_areas):
            reached |= set().union(*(e for e in edges if e & reached))
        for dest in sorted(reached-{origin}):
            public={'id':token(['combat-move',wid,visit['id'],revision,state['id'],state['revision'],rule.model_dump(),origin,dest]),
                    'ability_id':rule.ability_id,'name':get_ability(conn,wid,aid,rule.ability_id).name,
                    'actor_id':aid,'destination':dest,'label':names[dest],'combine_attack':rule.combine_attack}
            # Only revealed NPC positions are considered, and only on revealed areas.
            targets=[p['actor_id'] for p in state['order'] if p['actor_id'] in cfg.combat_access.npcs and positions.get(p['actor_id'])==dest]
            result.append((public,scope,targets))
    return result

def resolve(conn,wid,cfg,state,oid,ability_id=None,target_id=None):
    choice=next((r for r in candidates(conn,wid,cfg,state) if r[0]['id']==oid),None)
    if choice is None:
        raise HTTPException(409,'Movement unavailable; refresh')
    public,scope,targets=choice
    if ability_id is not None and (not public['combine_attack'] or public['ability_id']!=ability_id or target_id not in targets):
        raise HTTPException(409,'Combined attack unavailable')
    return choice

def apply(conn,wid,cfg,choice):
    public,scope,_=choice
    _,positions,revision,layout,custom=scope
    positions[public['actor_id']]=public['destination']
    save(conn,wid,cfg.exploration.location_id,revision,positions,layout.model_dump_json() if custom else None)
    return {'destination':public['destination'],'label':public['label']}
