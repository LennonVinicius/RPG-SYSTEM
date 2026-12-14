"""Confirmed XP and transfers from existing stock; no automatic rule progression."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.campaigns.quests import get as quest
from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.world.sandbox import BASE, Identifier, ResolvedAction, actor, world, checked_uuid, previous_event, append_event, item_name, move_stock, MAX_QUANTITY

router = APIRouter()
PATH = BASE + '/{wid}/rewards'
MAX_XP = 1_000_000


class Grant(ResolvedAction):
    actor_id: Identifier
    quest_id: Identifier | None = None
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    xp: int = Field(default=0, ge=0, le=100000)
    source: Identifier | None = None
    item: Identifier | None = None
    quantity: int = Field(default=0, ge=0, le=MAX_QUANTITY)

    @model_validator(mode='after')
    def validate_reward(self):
        if self.quantity:
            if not self.source or not self.item or self.source == self.actor_id:
                raise ValueError('Reward requires a distinct source and item')
        elif self.source is not None or self.item is not None:
            raise ValueError('Unexpected transfer fields')
        if not self.xp and not self.quantity:
            raise ValueError('Empty reward')
        return self


def total_xp(conn,wid,aid):
    return conn.execute(text('SELECT coalesce(sum(xp),0) FROM world_rewards WHERE world_id=:w AND actor_id=:a'), {'w':wid,'a':aid}).scalar_one()


@router.get('/studio/rewards', include_in_schema=False)
def page():
    return FileResponse(ROOT/'rewards.html', headers=HEADERS)


@router.get('/live/assets/rewards.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'rewards.js', headers=HEADERS)


@router.get(PATH)
def listing(request: Request,wid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request);world(conn,wid)
        actors = [dict(r._mapping) for r in conn.execute(text('SELECT id,name,kind FROM world_actors WHERE world_id=:w ORDER BY name,id'), {'w':wid})]
        return reply({'actors':[{**a,'xp':total_xp(conn,wid,a['id'])} for a in actors if a['kind']=='pc'],
                      'grants':[dict(r._mapping) for r in conn.execute(text('SELECT id,actor_id,quest_id,xp FROM world_rewards WHERE world_id=:w ORDER BY rowid DESC LIMIT 100'), {'w':wid})]})


@router.post(PATH)
def grant(request: Request,wid: str,body: Grant):
    local_only(request);checked_uuid(body.request_id)
    proposed = {**body.model_dump(),'kind':'reward_grant'}
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request);world(conn,wid)
            replay = previous_event(conn,wid,body.request_id,proposed)
            if replay is not None:
                return reply(replay)
            recipient = actor(conn,wid,body.actor_id)
            if recipient.kind != 'pc':
                raise HTTPException(422,'Select a player character')
            if body.quest_id:
                if quest(conn,wid,body.quest_id)['status'] != 'completed':
                    raise HTTPException(409,'Quest not completed')
                if conn.execute(text('SELECT 1 FROM world_rewards WHERE world_id=:w AND actor_id=:a AND quest_id=:q'), {'w':wid,'a':body.actor_id,'q':body.quest_id}).scalar_one_or_none():
                    raise HTTPException(409,'Quest reward already granted to actor')
            xp = total_xp(conn,wid,body.actor_id)+body.xp
            if xp > MAX_XP:
                raise HTTPException(409,'XP limit reached')
            observations = {}
            if body.quantity:
                source = actor(conn,wid,body.source)
                name = item_name(conn,wid,body.item)
                move_stock(conn,wid,body.source,body.actor_id,body.item,body.quantity)
                description = f'{source.name} entregou {body.quantity} de {name} a {recipient.name} como recompensa.'
                observations = {body.source:description,body.actor_id:description}
            conn.execute(text('INSERT INTO world_rewards VALUES (:w,:id,:a,:q,:xp)'), {'w':wid,'id':body.request_id,'a':body.actor_id,'q':body.quest_id,'xp':body.xp})
            result = {'actor_id':body.actor_id,'xp_added':body.xp,'total_xp':xp,'quantity':body.quantity}
            return reply(append_event(conn,wid,body.request_id,{'kind':'reward_grant','request':proposed,'result':result},observations))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
