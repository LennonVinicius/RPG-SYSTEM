"""Manual, isolated synthetic world runs. No rules or AI adjudication yet."""
import json
import secrets
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.inventory.capacity import ensure_space, ensure_tradeable

router = APIRouter()
BASE = '/api/v1/director/worlds'
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=32)]
MAX_QUANTITY = 1_000_000


class NewWorld(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    name: Short


class Transfer(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    kind: Literal['theft', 'gift']
    source: Identifier
    destination: Identifier
    item: Identifier
    quantity: int = Field(ge=1, le=MAX_QUANTITY)
    success: bool
    witnesses: list[Identifier] = Field(max_length=12)
    confirmed: Literal[True]


def world(conn, wid):
    if conn.execute(text('SELECT id FROM world_runs WHERE id=:id'), {'id': wid}).scalar_one_or_none() is None:
        raise HTTPException(404, 'World not found')


def actor(conn, wid, aid):
    row = conn.execute(text('SELECT id,name,kind,initial_knowledge FROM world_actors WHERE world_id=:w AND id=:a'), {'w': wid, 'a': aid}).one_or_none()
    if row is None:
        raise HTTPException(404, 'Actor not found')
    return row


def qty(conn, wid, aid, item):
    return conn.execute(text('SELECT quantity FROM world_inventory WHERE world_id=:w AND actor_id=:a AND item_id=:i'), {'w':wid,'a':aid,'i':item}).scalar_one_or_none() or 0


@router.get('/studio/world', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'world.html', headers=HEADERS)


@router.get('/live/assets/world.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'world.js', headers=HEADERS)


@router.get(BASE)
def listing(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        return reply([dict(r._mapping) for r in conn.execute(text('SELECT id,name FROM world_runs ORDER BY name,id'))])


@router.post(BASE, status_code=201)
def create(request: Request, body: NewWorld):
    local_only(request)
    wid = secrets.token_hex(16)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            conn.execute(text('INSERT INTO world_runs VALUES (:id,:name)'), {'id': wid, 'name': body.name})
            actors = [('hero','Viajante','pc',['Começou com 20 moedas.']), ('merchant','Mercador','npc',['Acredita possuir 100 moedas e um mapa.']), ('witness','Visitante','npc',['Está visitando a loja.'])]
            for aid, name, kind, knowledge in actors:
                conn.execute(text('INSERT INTO world_actors VALUES (:w,:a,:n,:k,:knowledge)'), {'w':wid,'a':aid,'n':name,'k':kind,'knowledge':json.dumps(knowledge, ensure_ascii=False)})
            for iid, name in [('coin','Moedas'), ('map','Mapa antigo')]:
                conn.execute(text('INSERT INTO world_items VALUES (:w,:i,:n)'), {'w':wid,'i':iid,'n':name})
            for aid, iid, quantity in [('hero','coin',20),('merchant','coin',100),('merchant','map',1)]:
                conn.execute(text('INSERT INTO world_inventory VALUES (:w,:a,:i,:q)'), {'w':wid,'a':aid,'i':iid,'q':quantity})
        return reply({'id':wid, 'name':body.name}, 201)
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


@router.get(BASE + '/{wid}')
def state(request: Request, wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        world(conn, wid)
        actors = [dict(r._mapping) for r in conn.execute(text('SELECT id,name,kind FROM world_actors WHERE world_id=:w ORDER BY id'), {'w':wid})]
        items = [dict(r._mapping) for r in conn.execute(text('SELECT id,name FROM world_items WHERE world_id=:w ORDER BY id'), {'w':wid})]
        stock = [dict(r._mapping) for r in conn.execute(text('SELECT actor_id,item_id,quantity FROM world_inventory WHERE world_id=:w ORDER BY actor_id,item_id'), {'w':wid})]
        events = [{'sequence':r.sequence, **json.loads(r.payload)} for r in conn.execute(text('SELECT sequence,payload FROM world_events WHERE world_id=:w ORDER BY sequence DESC LIMIT 50'), {'w':wid})]
        return reply({'actors':actors,'items':items,'inventory':stock,'events':events})


@router.get(BASE + '/{wid}/knowledge/{aid}')
def knowledge(request: Request, wid: str, aid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        world(conn, wid)
        a = actor(conn, wid, aid)
        observed = [r.description for r in conn.execute(text('SELECT p.description FROM world_perceptions p JOIN world_events e ON e.world_id=p.world_id AND e.request_id=p.request_id WHERE p.world_id=:w AND p.actor_id=:a ORDER BY e.sequence'), {'w':wid,'a':aid})]
        # Never read objective inventory here. Initial beliefs may be stale.
        return reply({'actor_id':aid,'name':a.name,'initial_beliefs':json.loads(a.initial_knowledge),'observations':observed})


@router.post(BASE + '/{wid}/transfer')
def transfer(request: Request, wid: str, body: Transfer):
    local_only(request)
    try:
        if str(UUID(body.request_id)) != body.request_id:
            raise ValueError()
    except ValueError:
        raise HTTPException(422, 'Invalid request id') from None
    if body.source == body.destination or len(set(body.witnesses)) != len(body.witnesses):
        raise HTTPException(422, 'Invalid participants')
    data = body.model_dump()
    data['witnesses'] = sorted(data['witnesses'])
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            old = conn.execute(text('SELECT sequence,payload FROM world_events WHERE world_id=:w AND request_id=:r'), {'w':wid,'r':body.request_id}).one_or_none()
            if old:
                if old.payload != encoded:
                    raise HTTPException(409, 'Request id already used for different action')
                return reply({'sequence':old.sequence,'replayed':True,'success':body.success})
            source = actor(conn,wid,body.source)
            destination = actor(conn,wid,body.destination)
            item = conn.execute(text('SELECT name FROM world_items WHERE world_id=:w AND id=:i'), {'w':wid,'i':body.item}).scalar_one_or_none()
            if item is None:
                raise HTTPException(404, 'Item not found')
            for aid in body.witnesses:
                actor(conn,wid,aid)
            if body.success:
                ensure_space(conn,wid,body.destination,{body.item:body.quantity})
                if qty(conn,wid,body.destination,body.item) + body.quantity > MAX_QUANTITY:
                    raise HTTPException(409, 'Destination quantity limit')
                updated = conn.execute(text('UPDATE world_inventory SET quantity=quantity-:q WHERE world_id=:w AND actor_id=:a AND item_id=:i AND quantity>=:q'), {'w':wid,'a':body.source,'i':body.item,'q':body.quantity})
                if updated.rowcount != 1:
                    raise HTTPException(409, 'Insufficient inventory')
                conn.execute(text('INSERT INTO world_inventory VALUES (:w,:a,:i,:q) ON CONFLICT(world_id,actor_id,item_id) DO UPDATE SET quantity=quantity+excluded.quantity'), {'w':wid,'a':body.destination,'i':body.item,'q':body.quantity})
            sequence = conn.execute(text('SELECT coalesce(max(sequence),0)+1 FROM world_events WHERE world_id=:w'), {'w':wid}).scalar_one()
            conn.execute(text('INSERT INTO world_events VALUES (:w,:r,:s,:p)'), {'w':wid,'r':body.request_id,'s':sequence,'p':encoded})
            # Initiator knows their own resolved action. A gift is assumed explicit to recipient
            # only if successful; a theft victim is never added automatically.
            initiator = body.destination if body.kind == 'theft' else body.source
            observers = set(body.witnesses) | {initiator}
            if body.kind == 'gift' and body.success:
                observers.add(body.destination)
            if body.kind == 'theft':
                description = f'{destination.name} tentou furtar {body.quantity} de {item} de {source.name}. '
            else:
                description = f'{source.name} tentou entregar {body.quantity} de {item} a {destination.name}. '
            description += 'A ação teve sucesso.' if body.success else 'A ação falhou.'
            for aid in sorted(observers):
                conn.execute(text('INSERT INTO world_perceptions VALUES (:w,:a,:r,:d)'), {'w':wid,'a':aid,'r':body.request_id,'d':description})
            return reply({'sequence':sequence,'replayed':False,'success':body.success})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


class ResolvedAction(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    request_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    confirmed: Literal[True]


class Purchase(ResolvedAction):
    buyer: Identifier
    seller: Identifier
    item: Identifier
    quantity: int = Field(ge=1, le=MAX_QUANTITY)
    unit_price: int = Field(ge=1, le=MAX_QUANTITY)
    witnesses: list[Identifier] = Field(default_factory=list, max_length=12)


class Inspection(ResolvedAction):
    actor_id: Identifier
    item: Identifier


def checked_uuid(value):
    try:
        if str(UUID(value)) == value:
            return
    except ValueError:
        pass
    raise HTTPException(422, 'Invalid request id')


def previous_event(conn, wid, rid, expected):
    row = conn.execute(text('SELECT sequence,payload FROM world_events WHERE world_id=:w AND request_id=:r'), {'w': wid, 'r': rid}).one_or_none()
    if row:
        data = json.loads(row.payload)
        if data.get('request') != expected:
            raise HTTPException(409, 'Request id already used for different action')
        return {'sequence': row.sequence, 'replayed': True, **data['result']}
    return None


def append_event(conn, wid, rid, payload, observers):
    sequence = conn.execute(text('SELECT coalesce(max(sequence),0)+1 FROM world_events WHERE world_id=:w'), {'w': wid}).scalar_one()
    conn.execute(text('INSERT INTO world_events VALUES (:w,:r,:s,:p)'), {'w': wid, 'r': rid, 's': sequence, 'p': json.dumps(payload, ensure_ascii=False, sort_keys=True)})
    for aid, description in observers.items():
        conn.execute(text('INSERT INTO world_perceptions VALUES (:w,:a,:r,:d)'), {'w': wid, 'a': aid, 'r': rid, 'd': description})
    return {'sequence': sequence, 'replayed': False, **payload['result']}


def item_name(conn, wid, iid):
    name = conn.execute(text('SELECT name FROM world_items WHERE world_id=:w AND id=:i'), {'w': wid, 'i': iid}).scalar_one_or_none()
    if name is None:
        raise HTTPException(404, 'Item not found')
    return name


def move_stock(conn, wid, source, destination, item, quantity):
    ensure_space(conn,wid,destination,{item:quantity})
    if qty(conn, wid, destination, item) + quantity > MAX_QUANTITY:
        raise HTTPException(409, 'Destination quantity limit')
    changed = conn.execute(text('UPDATE world_inventory SET quantity=quantity-:q WHERE world_id=:w AND actor_id=:a AND item_id=:i AND quantity>=:q'), {'w': wid, 'a': source, 'i': item, 'q': quantity})
    if changed.rowcount != 1:
        raise HTTPException(409, 'Insufficient inventory')
    conn.execute(text('INSERT INTO world_inventory VALUES (:w,:a,:i,:q) ON CONFLICT(world_id,actor_id,item_id) DO UPDATE SET quantity=quantity+excluded.quantity'), {'w': wid, 'a': destination, 'i': item, 'q': quantity})


@router.post(BASE + '/{wid}/purchase')
def purchase(request: Request, wid: str, body: Purchase):
    local_only(request)
    checked_uuid(body.request_id)
    total = body.quantity * body.unit_price
    if body.buyer == body.seller or body.item == 'coin' or total > MAX_QUANTITY or len(set(body.witnesses)) != len(body.witnesses):
        raise HTTPException(422, 'Invalid purchase')
    proposed = {**body.model_dump(), 'kind': 'purchase', 'witnesses': sorted(body.witnesses)}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            buyer, seller = actor(conn, wid, body.buyer), actor(conn, wid, body.seller)
            name = item_name(conn, wid, body.item)
            for aid in body.witnesses:
                actor(conn, wid, aid)
            ensure_tradeable(conn,wid,body.item)
            # Both legs and the event use a single transaction. An error rolls back both.
            move_stock(conn, wid, body.buyer, body.seller, 'coin', total)
            move_stock(conn, wid, body.seller, body.buyer, body.item, body.quantity)
            description = f'{buyer.name} comprou {body.quantity} de {name} de {seller.name} por {total} moedas.'
            return reply(append_event(conn, wid, body.request_id, {'kind': 'purchase', 'request': proposed, 'result': {'success': True, 'total': total}}, {aid: description for aid in set(body.witnesses) | {body.buyer, body.seller}}))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


def expected_quantity(conn, wid, aid, iid):
    # Imported worlds use their immutable starting stock; legacy test worlds
    # retain their original fixed seed. Never infer beliefs from current stock.
    initial = conn.execute(text('SELECT initial_stock FROM world_campaign_imports WHERE world_id=:w'), {'w':wid}).scalar_one_or_none()
    if initial is None:
        expected = {('hero', 'coin'): 20, ('merchant', 'coin'): 100, ('merchant', 'map'): 1}.get((aid, iid), 0)
    else:
        expected = json.loads(initial).get(aid, {}).get(iid, 0)
    rows = conn.execute(text('SELECT e.payload FROM world_perceptions p JOIN world_events e ON e.world_id=p.world_id AND e.request_id=p.request_id WHERE p.world_id=:w AND p.actor_id=:a ORDER BY e.sequence'), {'w': wid, 'a': aid})
    for row in rows:
        event = json.loads(row.payload)
        kind = event['kind']
        if kind == 'inspection':
            if event['request']['item'] == iid and event['request']['actor_id'] == aid:
                expected = event['result']['observed_quantity']
        elif kind == 'purchase':
            p = event['request']
            if iid == 'coin':
                delta = -event['result']['total'] if aid == p['buyer'] else event['result']['total'] if aid == p['seller'] else 0
            elif iid == p['item']:
                delta = p['quantity'] if aid == p['buyer'] else -p['quantity'] if aid == p['seller'] else 0
            else:
                delta = 0
            expected += delta
        elif kind == 'npc_meal' and event['result']['actor_id']==aid and event['result']['item_id']==iid:
            expected -= event['result']['quantity']
        elif kind == 'equipment_create' and event['result']['item_id'] == iid:
            if event['request']['owner_id'] == aid:
                expected += 1
        elif kind == 'reward_grant' and event['request']['item'] == iid:
            p = event['request']
            expected += p['quantity'] if aid == p['actor_id'] else -p['quantity'] if aid == p['source'] else 0
        elif kind == 'guided_transfer' and event['result']['success'] and event['request']['item'] == iid:
            p = event['request']
            expected += p['quantity'] if aid == p['destination'] else -p['quantity'] if aid == p['source'] else 0
        elif kind in ('gift', 'theft') and event['success'] and event['item'] == iid:
            expected += event['quantity'] if aid == event['destination'] else -event['quantity'] if aid == event['source'] else 0
    return expected


@router.post(BASE + '/{wid}/inspect')
def inspect_inventory(request: Request, wid: str, body: Inspection):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind': 'inspection'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            world(conn, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            a = actor(conn, wid, body.actor_id)
            name = item_name(conn, wid, body.item)
            expected = expected_quantity(conn, wid, body.actor_id, body.item)
            actual = qty(conn, wid, body.actor_id, body.item)
            difference = actual - expected
            description = f'{a.name} conferiu os próprios pertences: {name}, quantidade observada {actual}, esperada {expected}.'
            if difference:
                description += f' Diferença de {difference:+d}; a conferência não identifica sua causa.'
            result = {'observed_quantity': actual, 'expected_quantity': expected, 'difference': difference}
            return reply(append_event(conn, wid, body.request_id, {'kind': 'inspection', 'request': proposed, 'result': result}, {body.actor_id: description}))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None

