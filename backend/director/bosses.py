"""Preapproved boss phases; never expose thresholds, upcoming phases or private HP."""
from fastapi import HTTPException
from backend.combat.tracker import sheet, mark_hero

def rule_for(cfg,aid):
    return next((r for r in cfg.combat_access.bosses if r.actor_id==aid),None)

def attack_option(conn,wid,cfg,state):
    aid=state['order'][state['index']]['actor_id']
    rule=rule_for(cfg,aid)
    if rule is None:
        return None
    profile=sheet(conn,wid,aid)
    defeated=cfg.combat_access.defeat_condition.strip().casefold()
    if not profile or any(c.strip().casefold() in {defeated,'para baixo'} for c in profile['conditions']) or 'boss_attack' in state.get('hero_uses',{}).get(aid,[]):
        return None
    phase=state.get('boss_phases',{}).get(aid)
    attack=phase['attack'] if phase else rule.attack.model_dump()
    targets=[p['actor_id'] for p in state['order'] if p['actor_id'] in cfg.actors]
    return {'actor_id':aid,**attack,'targets':targets} if targets else None

def after_attack(conn,wid,cfg,body,state,result):
    if rule_for(cfg,body.attacker_id):
        mark_hero(state,body.attacker_id,'boss_attack')
    if not result['damage'] or result['defeat_required']:
        return
    rule=rule_for(cfg,body.target_id)
    if rule is None:
        return
    profile=sheet(conn,wid,body.target_id)
    if any(c.strip().casefold()==cfg.combat_access.defeat_condition.strip().casefold() for c in profile['conditions']):
        return
    old=state.get('boss_phases',{}).get(body.target_id)
    previous=old['threshold'] if old else 100
    choices=[p for p in rule.phases if p.at_or_below_percent<previous and profile['hp']*100<=profile['max_hp']*p.at_or_below_percent]
    if not choices:
        return
    # Heavy damage may skip intermediate phases. Never go backwards on healing.
    phase=choices[-1]
    state.setdefault('boss_phases',{})[body.target_id]={'threshold':phase.at_or_below_percent,'name':phase.name,'attack':phase.attack.model_dump()}
    result['boss_phase']={'actor_id':body.target_id,'name':phase.name,'narration':phase.narration}
