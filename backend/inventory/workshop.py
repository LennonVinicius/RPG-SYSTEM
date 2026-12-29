"""Private, world-local inventory and explicitly approved physical-dice recipes."""
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.combat.tracker import Sheet, combat, save_combat, save_sheet, sheet
from backend.director.live import local_only, master, reply
from backend.inventory.capacity import capacity, ensure_space, used
from backend.rules.dice import Roll, evaluate
from backend.world.sandbox import (BASE, MAX_QUANTITY, Identifier, ResolvedAction, Short,
    actor, append_event, checked_uuid, item_name, previous_event, qty, world)

router = APIRouter()
PATH = BASE + '/{wid}/inventory'
Category = Literal['weapon','equipment','accessory','potion','food','ammo','ingredient','material','treasure','artifact','quest','personal','tool','recipe','collectible','other']
Note = Annotated[str, StringConstraints(strip_whitespace=True,max_length=1000)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=240)]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Recovery(Strict):
    kind: Literal['heal']
    hp: int = Field(ge=1,le=100)


class Condition(Strict):
    kind: Literal['condition']
    name: Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=40)]
    duration: Literal['turns','combat_end']
    turns: int | None = Field(default=None,ge=1,le=100)

    @model_validator(mode='after')
    def duration_shape(self):
        if (self.duration == 'turns') != (self.turns is not None):
            raise ValueError('Specify turns only for turn-based duration')
        return self


class Detail(Strict):
    category: Category
    description: Note = ''
    spaces: int = Field(default=1,ge=0,le=100)
    effect: Annotated[Recovery | Condition,Field(discriminator='kind')] | None = None

    @model_validator(mode='after')
    def effect_category(self):
        if self.effect and self.category not in ('potion','food'):
            raise ValueError('Only explicit consumables can have these effects')
        return self


class Register(ResolvedAction, Detail):
    name: Short
    item_id: Identifier | None = None


class Limit(ResolvedAction):
    actor_id: Identifier
    spaces: int | None = Field(ge=0,le=MAX_QUANTITY)


class Acquisition(ResolvedAction):
    actor_id: Identifier
    item_id: Identifier
    quantity: int = Field(ge=1,le=MAX_QUANTITY)
    source: Literal['loot','gather','fishing','reward','other']
    reason: Reason


class Discard(ResolvedAction):
    actor_id: Identifier
    item_id: Identifier
    quantity: int = Field(ge=1,le=MAX_QUANTITY)


class Test(Strict):
    pool: int = Field(ge=1,le=100)
    difficulty: int = Field(ge=0,le=200)
    threshold: Literal[3,4,5] = 4


class Material(Strict):
    item_id: Identifier
    quantity: int = Field(ge=1,le=1000)


class Recipe(Strict):
    name: Short
    output_id: Identifier
    quantity: int = Field(ge=1,le=1000)
    materials: list[Material] = Field(min_length=1,max_length=12)
    known_by: list[Identifier] = Field(min_length=1,max_length=32)
    test: Test | None
    consume_on_failure: bool
    notes: Note = ''

    @model_validator(mode='after')
    def shape(self):
        ids = [m.item_id for m in self.materials]
        if len(ids)!=len(set(ids)) or self.output_id in ids or len(self.known_by)!=len(set(self.known_by)):
            raise ValueError('Duplicate or circular recipe references')
        if 'coin' in ids or self.output_id=='coin':
            raise ValueError('Currency is not a crafting material')
        return self


class RegisterRecipe(ResolvedAction, Recipe):
    pass


class Craft(ResolvedAction):
    actor_id: Identifier
    recipe_id: Identifier
    safe_scene: Literal[True]
    roll: Roll | None


class Use(ResolvedAction):
    actor_id: Identifier
    target_id: Identifier
    item_id: Identifier
    combat_revision: int | None = Field(default=None,ge=1)


def detail(conn,wid,iid):
    val=conn.execute(text('SELECT definition FROM world_item_details WHERE world_id=:w AND item_id=:i'),{'w':wid,'i':iid}).scalar_one_or_none()
    return Detail.model_validate_json(val) if val is not None else None


def unique_equipment(conn,wid,iid):
    return conn.execute(text('SELECT 1 FROM world_equipment WHERE world_id=:w AND item_id=:i'),{'w':wid,'i':iid}).scalar_one_or_none() is not None


def mutable_stock(conn,wid,iid):
    item_name(conn,wid,iid)
    if iid=='coin' or unique_equipment(conn,wid,iid):
        raise HTTPException(409,'Moeda e equipamento único exigem operação própria.')


def unlocked(conn,wid,*,allow_combat=False):
    pending=conn.execute(text('SELECT pending FROM world_guided_play WHERE world_id=:w'),{'w':wid}).scalar_one_or_none()
    if pending and json.loads(pending):
        raise HTTPException(409,'Conclua a ação pendente antes de alterar o inventário.')
    fight=combat(conn,wid)
    if not allow_combat and fight and fight['active']:
        raise HTTPException(409,'Conclua o combate antes desta operação.')
    return fight


def add_stock(conn,wid,aid,iid,n):
    if qty(conn,wid,aid,iid)+n > MAX_QUANTITY:
        raise HTTPException(409,'Limite de quantidade excedido.')
    ensure_space(conn,wid,aid,{iid:n})
    conn.execute(text('INSERT INTO world_inventory VALUES (:w,:a,:i,:q) ON CONFLICT(world_id,actor_id,item_id) DO UPDATE SET quantity=quantity+excluded.quantity'),{'w':wid,'a':aid,'i':iid,'q':n})


def remove_stock(conn,wid,aid,iid,n):
    updated=conn.execute(text('UPDATE world_inventory SET quantity=quantity-:q WHERE world_id=:w AND actor_id=:a AND item_id=:i AND quantity>=:q'),{'w':wid,'a':aid,'i':iid,'q':n})
    if updated.rowcount!=1:
        raise HTTPException(409,'Quantidade insuficiente no inventário.')


def register_detail(conn,wid,iid,definition):
    conn.execute(text('INSERT INTO world_item_details VALUES (:w,:i,:c,:s,:d)'),{'w':wid,'i':iid,'c':definition.category,'s':definition.spaces,'d':definition.model_dump_json()})


def validate_recipe(conn,wid,r):
    mutable_stock(conn,wid,r.output_id)
    if detail(conn,wid,r.output_id) is None:
        raise HTTPException(422,'Cadastre o produto da receita antes.')
    if detail(conn,wid,r.output_id).category=='quest':
        raise HTTPException(422,'Objeto de missão não é produto fabricável nesta oficina.')
    for m in r.materials:
        mutable_stock(conn,wid,m.item_id)
        d=detail(conn,wid,m.item_id)
        if d is None or d.category not in ('ingredient','material'):
            raise HTTPException(422,'Selecione ingredientes ou materiais cadastrados.')
    for aid in r.known_by:
        actor(conn,wid,aid)


def save_recipe(conn,wid,rid,r):
    validate_recipe(conn,wid,r)
    conn.execute(text('INSERT INTO world_recipes VALUES (:w,:i,:d)'),{'w':wid,'i':rid,'d':r.model_dump_json()})


def recipe(conn,wid,rid):
    v=conn.execute(text('SELECT definition FROM world_recipes WHERE world_id=:w AND id=:i'),{'w':wid,'i':rid}).scalar_one_or_none()
    if v is None:
        raise HTTPException(404,'Receita não encontrada.')
    return Recipe.model_validate_json(v)


def rehearsal_available(conn,wid):
    name=conn.execute(text('SELECT name FROM world_runs WHERE id=:w'),{'w':wid}).scalar_one()
    imported=conn.execute(text('SELECT 1 FROM world_campaign_imports WHERE world_id=:w'),{'w':wid}).scalar_one_or_none()
    seeded=conn.execute(text("SELECT 1 FROM world_events WHERE world_id=:w AND json_extract(payload,'$.kind')='workshop_rehearsal' LIMIT 1"),{'w':wid}).scalar_one_or_none()
    return name=='Bebox RPG — ensaio fictício' and bool(imported) and seeded is None


def record(conn,wid,body,kind,result,observers=None):
    return reply(append_event(conn,wid,body.request_id,{'kind':kind,'request':body.model_dump()|{'kind':kind},'result':result},observers or {}))


def guard(request,conn,wid,body,kind):
    master(conn,request);world(conn,wid);checked_uuid(body.request_id)
    return previous_event(conn,wid,body.request_id,body.model_dump()|{'kind':kind})


@router.get(PATH)
def listing(request:Request,wid:str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        items=[]
        for r in conn.execute(text('SELECT id,name FROM world_items WHERE world_id=:w ORDER BY name,id'),{'w':wid}):
            d=detail(conn,wid,r.id)
            eq=conn.execute(text('SELECT definition FROM world_equipment WHERE world_id=:w AND item_id=:i'),{'w':wid,'i':r.id}).scalar_one_or_none()
            equipment=json.loads(eq) if eq else None
            fallback='weapon' if equipment and equipment['slot']=='weapon' else 'accessory' if equipment and equipment['slot']=='accessory' else 'equipment' if equipment else 'other'
            items.append({'id':r.id,'name':r.name,'classified':d is not None,'equipment':equipment,**(d.model_dump() if d else {'category':fallback,'spaces':0 if r.id=='coin' else 1,'description':'','effect':None})})
        def rows(query): return [dict(r._mapping) for r in conn.execute(text(query),{'w':wid})]
        actors=rows('SELECT id,name,kind FROM world_actors WHERE world_id=:w ORDER BY name,id')
        return reply({'items':items,'actors':[{**a,'used':used(conn,wid,a['id']),'capacity':capacity(conn,wid,a['id'])} for a in actors],
            'stock':rows('SELECT actor_id,item_id,quantity FROM world_inventory WHERE world_id=:w AND quantity>0'),
            'loadout':rows('SELECT actor_id,item_id,slot FROM world_loadout WHERE world_id=:w'),
            'recipes':[{'id':r.id,**Recipe.model_validate_json(r.definition).model_dump()} for r in conn.execute(text('SELECT id,definition FROM world_recipes WHERE world_id=:w ORDER BY id'),{'w':wid})],
            'rehearsal_available':rehearsal_available(conn,wid)})


@router.post(PATH+'/items')
def register(request:Request,wid:str,body:Register):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'inventory_register')
            if replay is not None:return reply(replay)
            unlocked(conn,wid)
            iid=body.item_id or secrets.token_hex(16)
            if body.item_id:
                mutable_stock(conn,wid,iid)
                if detail(conn,wid,iid) is not None:
                    raise HTTPException(409,'Definição já cadastrada; crie uma nova versão de item.')
                if item_name(conn,wid,iid)!=body.name:
                    raise HTTPException(409,'Nome do item existente não pode ser alterado.')
            else:
                if conn.execute(text('SELECT count(*) FROM world_items WHERE world_id=:w'),{'w':wid}).scalar_one()>=1000:
                    raise HTTPException(409,'Limite de catálogo.')
                conn.execute(text('INSERT INTO world_items VALUES (:w,:i,:n)'),{'w':wid,'i':iid,'n':body.name})
            d=Detail.model_validate(body.model_dump(include=set(Detail.model_fields)))
            register_detail(conn,wid,iid,d)
            for aid in conn.execute(text('SELECT actor_id FROM world_inventory WHERE world_id=:w AND item_id=:i AND quantity>0'),{'w':wid,'i':iid}).scalars():
                ensure_space(conn,wid,aid,{})
            return record(conn,wid,body,'inventory_register',{'item_id':iid})
    except SQLAlchemyError:
        raise HTTPException(503,'Operação não confirmada; repita com mesmo identificador.') from None


@router.post(PATH+'/capacity')
def set_limit(request:Request,wid:str,body:Limit):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'inventory_capacity')
            if replay is not None:return reply(replay)
            unlocked(conn,wid);actor(conn,wid,body.actor_id)
            p={'w':wid,'a':body.actor_id,'n':body.spaces}
            if body.spaces is None:
                conn.execute(text('DELETE FROM world_inventory_limits WHERE world_id=:w AND actor_id=:a'),p)
            else:
                if used(conn,wid,body.actor_id)>body.spaces:raise HTTPException(409,'Limite menor que os espaços já ocupados.')
                conn.execute(text('INSERT INTO world_inventory_limits VALUES (:w,:a,:n) ON CONFLICT(world_id,actor_id) DO UPDATE SET spaces=excluded.spaces'),p)
            return record(conn,wid,body,'inventory_capacity',{'capacity':body.spaces})
    except SQLAlchemyError:
        raise HTTPException(503,'Operação não confirmada.') from None


@router.post(PATH+'/acquire')
def acquire(request:Request,wid:str,body:Acquisition):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'inventory_acquire')
            if replay is not None:return reply(replay)
            unlocked(conn,wid);a=actor(conn,wid,body.actor_id);mutable_stock(conn,wid,body.item_id)
            if detail(conn,wid,body.item_id) is None:raise HTTPException(422,'Cadastre o item antes de adquirir.')
            add_stock(conn,wid,body.actor_id,body.item_id,body.quantity)
            name=item_name(conn,wid,body.item_id)
            return record(conn,wid,body,'inventory_acquire',{'item_id':body.item_id,'quantity':body.quantity,'actor_id':body.actor_id},{body.actor_id:f'{a.name} recebeu {body.quantity} × {name}.'})
    except SQLAlchemyError:
        raise HTTPException(503,'Aquisição não confirmada.') from None


@router.post(PATH+'/discard')
def discard(request:Request,wid:str,body:Discard):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'inventory_discard')
            if replay is not None:return reply(replay)
            unlocked(conn,wid);actor(conn,wid,body.actor_id);mutable_stock(conn,wid,body.item_id)
            d=detail(conn,wid,body.item_id)
            if d is None or d.category=='quest':raise HTTPException(409,'Item protegido ou não classificado.')
            remove_stock(conn,wid,body.actor_id,body.item_id,body.quantity)
            return record(conn,wid,body,'inventory_discard',{'quantity':body.quantity})
    except SQLAlchemyError:
        raise HTTPException(503,'Descarte não confirmado.') from None


@router.post(PATH+'/recipes')
def register_recipe(request:Request,wid:str,body:RegisterRecipe):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'recipe_register')
            if replay is not None:return reply(replay)
            unlocked(conn,wid)
            if conn.execute(text('SELECT count(*) FROM world_recipes WHERE world_id=:w'),{'w':wid}).scalar_one()>=200:raise HTTPException(409,'Limite de receitas.')
            rid=secrets.token_hex(16)
            save_recipe(conn,wid,rid,Recipe.model_validate(body.model_dump(include=set(Recipe.model_fields))))
            return record(conn,wid,body,'recipe_register',{'recipe_id':rid})
    except SQLAlchemyError:
        raise HTTPException(503,'Receita não confirmada.') from None


@router.post(PATH+'/craft')
def craft(request:Request,wid:str,body:Craft):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'inventory_craft')
            if replay is not None:return reply(replay)
            unlocked(conn,wid); a=actor(conn,wid,body.actor_id)
            r=recipe(conn,wid,body.recipe_id);validate_recipe(conn,wid,r)
            if body.actor_id not in r.known_by:raise HTTPException(409,'Receita não conhecida pelo fabricante.')
            if (r.test is None)!=(body.roll is None) or (r.test and r.test.model_dump()!=body.roll.model_dump(include=set(Test.model_fields))):
                raise HTTPException(422,'Dados não correspondem ao teste aprovado da receita.')
            for m in r.materials:
                if qty(conn,wid,body.actor_id,m.item_id)<m.quantity:raise HTTPException(409,'Material insuficiente.')
            # Check the complete successful exchange before resolving; a full bag
            # can still fabricate if using materials frees enough space.
            ensure_space(conn,wid,body.actor_id,{**{m.item_id:-m.quantity for m in r.materials},r.output_id:r.quantity})
            if qty(conn,wid,body.actor_id,r.output_id)+r.quantity>MAX_QUANTITY:raise HTTPException(409,'Limite de quantidade excedido.')
            evaluation=evaluate(body.roll) if body.roll else None
            success=evaluation is None or evaluation['success']
            if success or r.consume_on_failure:
                for m in r.materials:remove_stock(conn,wid,body.actor_id,m.item_id,m.quantity)
            if success:add_stock(conn,wid,body.actor_id,r.output_id,r.quantity)
            name=item_name(conn,wid,r.output_id)
            result={'success':success,'item_id':r.output_id,'item':name,'quantity':r.quantity if success else 0,'actor_id':body.actor_id,'materials_consumed':success or r.consume_on_failure,'evaluation':evaluation}
            obs=f'{a.name} fabricou {r.quantity} × {name}.' if success else f'{a.name} não conseguiu fabricar {name}.'
            return record(conn,wid,body,'inventory_craft',result,{body.actor_id:obs})
    except SQLAlchemyError:
        raise HTTPException(503,'Fabricação não confirmada; repita com o mesmo identificador.') from None


@router.post(PATH+'/use')
def use(request:Request,wid:str,body:Use):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'inventory_use')
            if replay is not None:return reply(replay)
            fight=unlocked(conn,wid,allow_combat=True)
            user=actor(conn,wid,body.actor_id);target=actor(conn,wid,body.target_id)
            d=detail(conn,wid,body.item_id)
            if not d or not d.effect:raise HTTPException(422,'Item sem efeito automático aprovado.')
            if fight and fight['active']:
                if fight['revision']!=body.combat_revision or fight['order'][fight['index']]['actor_id']!=body.actor_id or body.target_id not in [p['actor_id'] for p in fight['order']]:
                    raise HTTPException(409,'Selecione o titular do turno e alvo do combate atual.')
            elif body.combat_revision is not None:raise HTTPException(409,'Combate não está ativo.')
            if qty(conn,wid,body.actor_id,body.item_id)<1:raise HTTPException(409,'Consumível indisponível.')
            old=sheet(conn,wid,body.target_id)
            if old is None:raise HTTPException(422,'Alvo sem ficha.')
            values={k:v for k,v in old.items() if k!='revision'}
            if isinstance(d.effect,Recovery):
                recovered=min(d.effect.hp,values['max_hp']-values['hp'])
                if recovered<=0:raise HTTPException(409,'Alvo já está com vida completa.')
                values['hp']+=recovered
                effect={'hp_recovered':recovered,'hp':values['hp']}
                if fight and fight['active']:save_combat(conn,wid,{k:v for k,v in fight.items() if k!='revision'},fight['revision'])
            else:
                if not fight or not fight['active']:raise HTTPException(409,'Efeito temporário requer combate ativo.')
                if d.effect.name in values['conditions'] or len(values['conditions'])>=12:raise HTTPException(409,'Estado já presente ou limite atingido.')
                values['conditions'].append(d.effect.name)
                state={k:v for k,v in fight.items() if k!='revision'}
                state.setdefault('timed_conditions',[]).append({'actor_id':body.target_id,'condition':d.effect.name,'remaining_turns':d.effect.turns})
                save_combat(conn,wid,state,fight['revision'])
                effect={'condition':d.effect.name,'turns':d.effect.turns}
            remove_stock(conn,wid,body.actor_id,body.item_id,1)
            save_sheet(conn,wid,body.target_id,Sheet.model_validate(values),old['revision'])
            result={'actor_id':body.actor_id,'target_id':body.target_id,'item_id':body.item_id,**effect}
            name=item_name(conn,wid,body.item_id)
            obs=f'{user.name} utilizou {name} em {target.name}.'
            return record(conn,wid,body,'inventory_use',result,{body.actor_id:obs,body.target_id:obs})
    except SQLAlchemyError:
        raise HTTPException(503,'Uso não confirmado.') from None


@router.post(PATH+'/rehearsal-kit')
def rehearsal_kit(request:Request,wid:str,body:ResolvedAction):
    """An explicit one-time fictional workshop, never for a real campaign."""
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            replay=guard(request,conn,wid,body,'workshop_rehearsal')
            if replay is not None:return reply(replay)
            unlocked(conn,wid)
            if not rehearsal_available(conn,wid):raise HTTPException(409,'Oficina de ensaio indisponível ou já preparada.')
            players=conn.execute(text("SELECT id FROM world_actors WHERE world_id=:w AND kind='pc' ORDER BY id"),{'w':wid}).scalars().all()
            definitions=[
                ('Erva de ensaio',Detail(category='ingredient',description='Material fictício para praticar fabricação.')),
                ('Frasco de ensaio',Detail(category='material',description='Suporte fictício de fabricação.')),
                ('Tônico de ensaio',Detail(category='potion',description='Consumível demonstrativo: recupera 1 PV.',effect=Recovery(kind='heal',hp=1))),
                ('Infusão de ensaio',Detail(category='potion',description='Consumível demonstrativo: estado Foco de treino por um turno próprio, sem bônus automático.',effect=Condition(kind='condition',name='Foco de treino',duration='turns',turns=1)))]
            ids=[]
            for name,d in definitions:
                iid=secrets.token_hex(16);ids.append(iid)
                conn.execute(text('INSERT INTO world_items VALUES (:w,:i,:n)'),{'w':wid,'i':iid,'n':name})
                register_detail(conn,wid,iid,d)
            for aid in players:
                for iid in ids[:2]:add_stock(conn,wid,aid,iid,2)
            for index in (2,3):
                save_recipe(conn,wid,secrets.token_hex(16),Recipe(name=definitions[index][0],output_id=ids[index],quantity=1,materials=[Material(item_id=i,quantity=1) for i in ids[:2]],known_by=players,test=Test(pool=2,difficulty=1),consume_on_failure=False,notes='Exemplo de ensaio. Não representa a regra de poções mágicas da campanha.'))
            return record(conn,wid,body,'workshop_rehearsal',{'prepared':True})
    except SQLAlchemyError:
        raise HTTPException(503,'Oficina não confirmada.') from None
