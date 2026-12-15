"""Physical-table combat tracker with verified basic attack calculation."""
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import ROOT, HEADERS, local_only, master, reply
from backend.rules.dice import Roll
from backend.rules.group import InitialReroll, validate_reroll
from backend.rules.attack import evaluate_attack
from backend.world.sandbox import BASE, Identifier, Short, ResolvedAction, actor, world, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/combat'
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Sheet(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    max_hp: int = Field(ge=1, le=1000)
    hp: int = Field(ge=0, le=1000)
    attributes: dict[Label, Annotated[int, Field(ge=0, le=100)]] = Field(default_factory=dict, max_length=12)
    hero_points: int = Field(default=0, ge=0, le=1000)
    conditions: list[Label] = Field(default_factory=list, max_length=12)

    @model_validator(mode='after')
    def bounds(self):
        if self.hp > self.max_hp or len(set(self.conditions)) != len(self.conditions):
            raise ValueError('Invalid health or duplicate conditions')
        return self


class EditSheet(Sheet):
    revision: int = Field(ge=0)


class CreateActor(ResolvedAction):
    name: Short
    kind: Literal['pc', 'npc']
    sheet: Sheet


class Participant(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    actor_id: Identifier
    initiative: int = Field(ge=-1000, le=1000)


class Start(ResolvedAction):
    revision: int = Field(ge=0)
    name: Short
    participants: list[Participant] = Field(min_length=2, max_length=32)


class Command(ResolvedAction):
    revision: int = Field(ge=1)
    operation: Literal['advance', 'end', 'health', 'hero_points', 'add_condition', 'remove_condition']
    actor_id: Identifier | None = None
    delta: int | None = Field(default=None, ge=-1000, le=1000)
    condition: Label | None = None

    @model_validator(mode='after')
    def shape(self):
        if self.operation in ('advance', 'end'):
            valid = self.actor_id is None and self.delta is None and self.condition is None
        elif self.operation in ('health', 'hero_points'):
            valid = self.actor_id is not None and self.delta not in (None, 0) and self.condition is None
        else:
            valid = self.actor_id is not None and self.delta is None and self.condition is not None
        if not valid:
            raise ValueError('Invalid command fields')
        return self


def sheet(conn, wid, aid):
    row = conn.execute(text('SELECT profile,revision FROM world_sheets WHERE world_id=:w AND actor_id=:a'), {'w': wid, 'a': aid}).one_or_none()
    return {'revision': row.revision, **Sheet.model_validate_json(row.profile).model_dump()} if row else None


def save_sheet(conn, wid, aid, profile, revision):
    values = {'w': wid, 'a': aid, 'p': profile.model_dump_json(), 'r': revision}
    if revision == 0:
        conn.execute(text('INSERT INTO world_sheets VALUES (:w,:a,:p,1)'), values)
    else:
        changed = conn.execute(text('UPDATE world_sheets SET profile=:p,revision=revision+1 WHERE world_id=:w AND actor_id=:a AND revision=:r'), values)
        if changed.rowcount != 1:
            raise HTTPException(409, 'Sheet revision changed')


def combat(conn, wid):
    row = conn.execute(text('SELECT state,revision FROM world_combats WHERE world_id=:w'), {'w': wid}).one_or_none()
    return {'revision': row.revision, **json.loads(row.state)} if row else None


def save_combat(conn, wid, state, revision):
    values = {'w': wid, 's': json.dumps(state, ensure_ascii=False), 'r': revision}
    if revision == 0:
        conn.execute(text('INSERT INTO world_combats VALUES (:w,:s,1)'), values)
    else:
        changed = conn.execute(text('UPDATE world_combats SET state=:s,revision=revision+1 WHERE world_id=:w AND revision=:r'), values)
        if changed.rowcount != 1:
            raise HTTPException(409, 'Combat revision changed')


def record(conn, wid, body, proposed, result):
    return reply(append_event(conn, wid, body.request_id, {'kind': 'combat', 'request': proposed, 'result': result}, {}))


def auth(conn, request, wid):
    master(conn, request)
    world(conn, wid)


@router.get('/studio/combat', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'combat.html', headers=HEADERS)


@router.get('/live/assets/combat.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'combat.js', headers=HEADERS)


@router.get(PATH)
def state(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        auth(conn, request, wid)
        actors = [dict(r._mapping) for r in conn.execute(text('SELECT id,name,kind FROM world_actors WHERE world_id=:w ORDER BY name,id'), {'w': wid})]
        return reply({'combat': combat(conn, wid), 'actors': [{**a, 'sheet': sheet(conn, wid, a['id'])} for a in actors]})


@router.post(PATH + '/actors')
def create_actor(request: Request, wid: str, body: CreateActor):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {'operation': 'create_actor', **body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            if conn.execute(text('SELECT count(*) FROM world_actors WHERE world_id=:w'), {'w': wid}).scalar_one() >= 32:
                raise HTTPException(409, 'Actor limit reached')
            aid = secrets.token_hex(16)
            conn.execute(text('INSERT INTO world_actors VALUES (:w,:a,:n,:k,:beliefs)'), {'w': wid, 'a': aid, 'n': body.name, 'k': body.kind, 'beliefs': '[]'})
            save_sheet(conn, wid, aid, body.sheet, 0)
            return record(conn, wid, body, proposed, {'actor_id': aid})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


@router.put(PATH + '/sheets/{aid}')
def edit_sheet(request: Request, wid: str, aid: str, body: EditSheet):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            actor(conn, wid, aid)
            old = sheet(conn, wid, aid)
            if body.revision != (old['revision'] if old else 0):
                raise HTTPException(409, 'Sheet revision changed')
            current = combat(conn, wid)
            if current and current['active'] and aid in [p['actor_id'] for p in current['order']]:
                raise HTTPException(409, 'Use combat commands for active participants')
            save_sheet(conn, wid, aid, Sheet.model_validate(body.model_dump(exclude={'revision'})), body.revision)
            return reply(sheet(conn, wid, aid))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


@router.post(PATH + '/start')
def start(request: Request, wid: str, body: Start):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {'operation': 'start', **body.model_dump()}
    ids = [p.actor_id for p in body.participants]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, 'Duplicate participants')
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            old = combat(conn, wid)
            if body.revision != (old['revision'] if old else 0) or (old and old['active']):
                raise HTTPException(409, 'Combat active or revision changed')
            for aid in ids:
                actor(conn, wid, aid)
                if not sheet(conn, wid, aid):
                    raise HTTPException(409, 'Participant requires a sheet')
            # Higher initiative first; ties preserve master-supplied order.
            order = [p.model_dump() for p in sorted(body.participants, key=lambda p: -p.initiative)]
            state = {'id': secrets.token_hex(16), 'name': body.name, 'active': True, 'round': 1, 'index': 0, 'order': order}
            save_combat(conn, wid, state, body.revision)
            return record(conn, wid, body, proposed, {'combat_id': state['id'], 'revision': body.revision + 1})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


def expire_conditions(conn, wid, state, completed_actor=None, ending=False):
    """Tick only the actor whose turn just ended; combat-bound effects end with combat."""
    remaining, expired = [], []
    for effect in state.get('timed_conditions', []):
        effect = dict(effect)
        if not ending and effect['actor_id'] == completed_actor and effect['remaining_turns'] is not None:
            effect['remaining_turns'] -= 1
        if ending or effect['remaining_turns'] == 0:
            expired.append(effect)
        else:
            remaining.append(effect)
    grouped = {}
    for effect in expired:
        grouped.setdefault(effect['actor_id'], set()).add(effect['condition'])
    for aid, labels in grouped.items():
        old = sheet(conn, wid, aid)
        values = {k:v for k,v in old.items() if k != 'revision'}
        values['conditions'] = [c for c in values['conditions'] if c not in labels]
        save_sheet(conn, wid, aid, Sheet.model_validate(values), old['revision'])
    if remaining:
        state['timed_conditions'] = remaining
    else:
        state.pop('timed_conditions', None)
    return [{'actor_id':e['actor_id'],'condition':e['condition']} for e in expired]


def restore_form(conn,wid,state,aid):
    form=state.get('forms',{}).get(aid)
    if form is None:
        raise HTTPException(409,'No active transformation')
    old=sheet(conn,wid,aid)
    values={k:v for k,v in old.items() if k!='revision'}
    values['attributes']=form['original_attributes']
    save_sheet(conn,wid,aid,Sheet.model_validate(values),old['revision'])
    del state['forms'][aid]
    if not state['forms']:
        state.pop('forms')


class TimedCondition(ResolvedAction):
    revision: int = Field(ge=1)
    actor_id: Identifier
    condition: Label
    duration: Literal['turns','combat_end']
    turns: int | None = Field(default=None, ge=1, le=100)

    @model_validator(mode='after')
    def shape(self):
        if (self.duration == 'turns') != (self.turns is not None):
            raise ValueError('Specify turns only for turn-based duration')
        return self


@router.post(PATH + '/timed-condition')
def timed_condition(request: Request, wid: str, body: TimedCondition):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {'operation':'timed_condition', **body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            current = combat(conn, wid)
            if not current or not current['active'] or current['revision'] != body.revision:
                raise HTTPException(409, 'Combat inactive or revision changed')
            if body.actor_id not in [p['actor_id'] for p in current['order']]:
                raise HTTPException(422, 'Actor not in combat')
            old = sheet(conn, wid, body.actor_id)
            values = {k:v for k,v in old.items() if k != 'revision'}
            if body.condition in values['conditions'] or len(values['conditions']) >= 12:
                raise HTTPException(409, 'Condition already present or limit reached')
            values['conditions'].append(body.condition)
            state = {k:v for k,v in current.items() if k != 'revision'}
            state.setdefault('timed_conditions', []).append({'actor_id':body.actor_id,
                'condition':body.condition,'remaining_turns':body.turns})
            save_sheet(conn, wid, body.actor_id, Sheet.model_validate(values), old['revision'])
            save_combat(conn, wid, state, body.revision)
            return record(conn, wid, body, proposed, {'combat_id':state['id'],'revision':body.revision+1})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


@router.post(PATH + '/command')
def command(request: Request, wid: str, body: Command):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = body.model_dump()
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            current = combat(conn, wid)
            if not current or not current['active'] or current['revision'] != body.revision:
                raise HTTPException(409, 'Combat inactive or revision changed')
            state = {k: v for k, v in current.items() if k != 'revision'}
            op = body.operation
            expired = []
            if op == 'advance':
                expired = expire_conditions(conn, wid, state, completed_actor=state['order'][state['index']]['actor_id'])
                state.pop('hero_uses', None)
                state['index'] += 1
                if state['index'] == len(state['order']):
                    state['index'] = 0
                    state['round'] += 1
            elif op == 'end':
                expired = expire_conditions(conn, wid, state, ending=True)
                for aid in list(state.get('forms',{})):
                    restore_form(conn,wid,state,aid)
                state['active'] = False
            else:
                if body.actor_id not in [p['actor_id'] for p in state['order']]:
                    raise HTTPException(422, 'Actor not in combat')
                old = sheet(conn, wid, body.actor_id)
                values = {k: v for k, v in old.items() if k != 'revision'}
                if op in ('health', 'hero_points'):
                    key = 'hp' if op == 'health' else 'hero_points'
                    values[key] += body.delta
                    limit = values['max_hp'] if key == 'hp' else 1000
                    if not 0 <= values[key] <= limit:
                        raise HTTPException(409, 'Value outside sheet bounds')
                elif op == 'add_condition':
                    if body.condition in values['conditions'] or len(values['conditions']) >= 12:
                        raise HTTPException(409, 'Condition already present or limit reached')
                    values['conditions'].append(body.condition)
                else:
                    if body.condition not in values['conditions']:
                        raise HTTPException(409, 'Condition not present')
                    values['conditions'].remove(body.condition)
                    remaining = [e for e in state.get('timed_conditions', []) if not (e['actor_id'] == body.actor_id and e['condition'] == body.condition)]
                    if remaining:
                        state['timed_conditions'] = remaining
                    else:
                        state.pop('timed_conditions', None)
                save_sheet(conn, wid, body.actor_id, Sheet.model_validate(values), old['revision'])
            save_combat(conn, wid, state, body.revision)
            result = {'combat_id':state['id'],'revision':body.revision+1}
            if expired:
                result['expired_conditions'] = expired
            return record(conn, wid, body, proposed, result)
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


class AttackInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=1)
    attacker_id: Identifier
    target_id: Identifier
    attack: Roll
    reaction: Roll | None = None
    extra_damage: int = Field(default=0, ge=0, le=200)
    attack_base_pool: int | None = Field(default=None, ge=1, le=98)
    reaction_base_pool: int | None = Field(default=None, ge=1, le=98)
    attack_reroll: InitialReroll | None = None
    reaction_reroll: InitialReroll | None = None

    @model_validator(mode='after')
    def distinct(self):
        if self.attacker_id == self.target_id:
            raise ValueError('Choose a distinct target')
        if self.reaction is not None and self.reaction.difficulty != 0:
            raise ValueError('Reaction difficulty must be zero')
        if self.attack_base_pool is not None and self.attack.pool != self.attack_base_pool + 2:
            raise ValueError('Hero bonus requires exactly two additional initial dice')
        if self.reaction_base_pool is not None and (self.reaction is None or self.reaction.pool != self.reaction_base_pool + 2):
            raise ValueError('Hero reaction bonus requires exactly two additional initial dice')
        if self.attack_reroll is not None:
            validate_reroll(self.attack, self.attack_reroll)
        if self.reaction_reroll is not None:
            if self.reaction is None:
                raise ValueError('Reaction reroll requires reaction')
            validate_reroll(self.reaction, self.reaction_reroll)
        return self


class Attack(ResolvedAction, AttackInput):
    defeat_condition: Label | None = None


def attack_plan(conn, wid, body):
    current = combat(conn, wid)
    if not current or not current['active'] or current['revision'] != body.revision:
        raise HTTPException(409, 'Combat inactive or revision changed')
    ids = [p['actor_id'] for p in current['order']]
    if body.attacker_id != ids[current['index']] or body.target_id not in ids:
        raise HTTPException(409, 'Select current attacker and combat target')
    target = sheet(conn, wid, body.target_id)
    if body.attack_base_pool is not None:
        check_hero(conn, wid, current, body.attacker_id, 'add_dice')
    if body.reaction_base_pool is not None:
        check_hero(conn, wid, current, body.target_id, 'add_dice')
    if body.attack_reroll is not None:
        check_hero(conn, wid, current, body.attacker_id, 'reroll')
    if body.reaction_reroll is not None:
        check_hero(conn, wid, current, body.target_id, 'reroll')
    for aid, bonus, reroll in ((body.attacker_id, body.attack_base_pool, body.attack_reroll), (body.target_id, body.reaction_base_pool, body.reaction_reroll)):
        if bonus is not None and reroll is not None and sheet(conn, wid, aid)['hero_points'] < 2:
            raise HTTPException(409, 'Two Hero points required for bonus and reroll')
    result = evaluate_attack(body.attack, body.reaction)
    if body.extra_damage > result['remaining_magnificent'] or (not result['success'] and body.extra_damage):
        raise HTTPException(422, 'Extra damage exceeds available magnificent successes')
    damage = 1 + body.extra_damage if result['success'] else 0
    return current, target, {**result, 'damage': damage, 'hp_before': target['hp'],
                            'hp_after': max(0, target['hp'] - damage),
                            'defeat_required': damage > target['hp'],
                            'unspent_magnificent': result['remaining_magnificent'] - body.extra_damage}


@router.post(PATH + '/attack-preview')
def preview_attack(request: Request, wid: str, body: AttackInput):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        auth(conn, request, wid)
        _, _, result = attack_plan(conn, wid, body)
        return reply(result)


def apply_attack_core(conn, wid, body, defeat_condition, automatic=False, activate=False, after_damage=None):
    """Apply validated attack inside caller's transaction; caller records event."""
    current, target, result = attack_plan(conn, wid, body)
    if automatic:
        defeat_condition = defeat_condition if result['defeat_required'] else None
    if result['defeat_required'] != (defeat_condition is not None):
        raise HTTPException(422, 'Confirm a defeat condition only when damage exceeds remaining health')
    state = {k: v for k, v in current.items() if k != 'revision'}
    if activate or body.attack_base_pool is not None or body.attack_reroll is not None:
        attacker = check_hero(conn,wid,current,body.attacker_id,'activate') if activate else sheet(conn, wid, body.attacker_id)
        if activate and attacker['hero_points'] < 1+int(body.attack_base_pool is not None)+int(body.attack_reroll is not None):
            raise HTTPException(409,'Insufficient Hero points for combined uses')
        values = {k: v for k, v in attacker.items() if k != 'revision'}
        for use, value in (('activate', True if activate else None), ('add_dice', body.attack_base_pool), ('reroll', body.attack_reroll)):
            if value is not None:
                values['hero_points'] -= 1
                mark_hero(state, body.attacker_id, use)
        save_sheet(conn, wid, body.attacker_id, Sheet.model_validate(values), attacker['revision'])
    if result['damage'] or body.reaction_base_pool is not None or body.reaction_reroll is not None:
        values = {k: v for k, v in target.items() if k != 'revision'}
        for use, value in (('add_dice', body.reaction_base_pool), ('reroll', body.reaction_reroll)):
            if value is not None:
                values['hero_points'] -= 1
                mark_hero(state, body.target_id, use)
        values['hp'] = result['hp_after']
        if defeat_condition and defeat_condition not in values['conditions']:
            if len(values['conditions']) >= 12:
                raise HTTPException(409, 'Condition limit reached')
            values['conditions'].append(defeat_condition)
        save_sheet(conn, wid, body.target_id, Sheet.model_validate(values), target['revision'])
    if after_damage is not None:
        after_damage(state,result)
    save_combat(conn, wid, state, body.revision)
    return {**result, 'combat_id':state['id'], 'revision':body.revision+1, 'defeat_condition':defeat_condition}


@router.post(PATH + '/attack')
def apply_attack(request: Request, wid: str, body: Attack):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {'operation': 'basic_attack', **body.model_dump()}
    # Preserve replay of attacks recorded before Hero point integration.
    for key in ('attack_base_pool', 'reaction_base_pool', 'attack_reroll', 'reaction_reroll'):
        if proposed[key] is None:
            proposed.pop(key)
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            result = apply_attack_core(conn, wid, body, body.defeat_condition)
            return record(conn, wid, body, proposed, result)
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


def check_hero(conn, wid, current, aid, use):
    if aid not in [p['actor_id'] for p in current['order']]:
        raise HTTPException(422, 'Actor not in combat')
    if actor(conn, wid, aid).kind != 'pc':
        raise HTTPException(422, 'Hero points are for player characters')
    profile = sheet(conn, wid, aid)
    if profile is None or profile['hero_points'] < 1:
        raise HTTPException(409, 'Insufficient Hero points')
    if any(c.strip().casefold() == 'para baixo' for c in profile['conditions']):
        raise HTTPException(409, 'Condition prevents Hero point expenditure')
    if use in current.get('hero_uses', {}).get(aid, []):
        raise HTTPException(409, 'Hero point use already spent this turn')
    return profile


def mark_hero(state, aid, use):
    state.setdefault('hero_uses', {}).setdefault(aid, []).append(use)


class HeroUse(ResolvedAction):
    revision: int = Field(ge=1)
    actor_id: Identifier
    use: Literal['recover', 'activate']
    ability_id: Identifier | None = None

    @model_validator(mode='after')
    def shape(self):
        if (self.use == 'activate') != (self.ability_id is not None):
            raise ValueError('Select the ability to activate')
        return self


@router.post(PATH + '/hero')
def spend_hero(request: Request, wid: str, body: HeroUse):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {'operation': 'hero_use', **body.model_dump()}
    try:
        with request.app.state.engine.begin() as conn:
            auth(conn, request, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            current = combat(conn, wid)
            if not current or not current['active'] or current['revision'] != body.revision:
                raise HTTPException(409, 'Combat inactive or revision changed')
            profile = check_hero(conn, wid, current, body.actor_id, body.use)
            values = {k:v for k,v in profile.items() if k != 'revision'}
            ability = None
            if body.use == 'recover':
                if values['hp'] == values['max_hp']:
                    raise HTTPException(409, 'Health already full')
                values['hp'] = min(values['max_hp'], values['hp'] + 2)
            else:
                raw = conn.execute(text('SELECT definition FROM world_abilities WHERE world_id=:w AND actor_id=:a AND id=:i'),
                                   {'w':wid,'a':body.actor_id,'i':body.ability_id}).scalar_one_or_none()
                if raw is None:
                    raise HTTPException(404, 'Ability not registered for actor')
                # Costs and effects are descriptive. Master explicitly confirms
                # this activation requires exactly one Hero point; no magic execution.
                ability = json.loads(raw)['name']
            values['hero_points'] -= 1
            state = {k:v for k,v in current.items() if k != 'revision'}
            mark_hero(state, body.actor_id, body.use)
            save_sheet(conn, wid, body.actor_id, Sheet.model_validate(values), profile['revision'])
            save_combat(conn, wid, state, body.revision)
            return record(conn, wid, body, proposed, {'combat_id':state['id'],'revision':body.revision+1,
                'hero_points':values['hero_points'],'hp':values['hp'],'ability':ability})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None
