"""Allowlisted, master-approved inventory effects. No private stock in operator projections."""
from typing import Annotated, Literal
from uuid import UUID, uuid5

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from backend.inventory.capacity import ensure_tradeable
from backend.world.sandbox import Identifier, MAX_QUANTITY, actor, item_name, move_stock, append_event


class Opportunity(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    id:Identifier
    actor_id:Identifier
    kind:Literal['purchase','theft','gift']
    label:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
    counterparty_id:Identifier
    item_id:Identifier
    quantity:int=Field(ge=1,le=MAX_QUANTITY)
    unit_price:int|None=Field(default=None,ge=1,le=MAX_QUANTITY)
    witnesses:list[Identifier]=Field(default_factory=list,max_length=12)

    @model_validator(mode='after')
    def shape(self):
        if self.actor_id==self.counterparty_id or len(set(self.witnesses))!=len(self.witnesses):
            raise ValueError('Invalid participants')
        if self.kind=='purchase':
            if self.item_id=='coin' or self.unit_price is None or self.quantity*self.unit_price>MAX_QUANTITY:
                raise ValueError('Invalid purchase terms')
        elif self.unit_price is not None:
            raise ValueError('Only purchases have a price')
        return self


def validate_opportunities(conn,wid,actors,opportunities):
    if len({o.id for o in opportunities})!=len(opportunities):
        raise HTTPException(422,'Duplicate interaction id')
    for o in opportunities:
        if o.actor_id not in actors:
            raise HTTPException(422,'Interaction actor not authorized')
        actor(conn,wid,o.counterparty_id)
        item_name(conn,wid,o.item_id)
        for aid in o.witnesses:
            actor(conn,wid,aid)


def public_opportunity(o):
    p={'id':o.id,'actor_id':o.actor_id,'kind':o.kind,'label':o.label,'quantity':o.quantity}
    if o.kind=='purchase':
        p['total']=o.quantity*o.unit_price
    return p


def resolve_effect(conn,wid,action_id,o,success):
    # This event is separate from the final narration; both the effect and
    # pending-state transition commit atomically. UUID is deterministic.
    rid=str(uuid5(UUID(action_id),'guided-inventory-v1'))
    initiator=actor(conn,wid,o.actor_id)
    other=actor(conn,wid,o.counterparty_id)
    name=item_name(conn,wid,o.item_id)
    result={'status':'failed','label':o.label}
    if success:
        try:
            with conn.begin_nested():
                if o.kind=='purchase':
                    ensure_tradeable(conn,wid,o.item_id)
                    move_stock(conn,wid,o.actor_id,o.counterparty_id,'coin',o.quantity*o.unit_price)
                    move_stock(conn,wid,o.counterparty_id,o.actor_id,o.item_id,o.quantity)
                else:
                    source,destination=(o.actor_id,o.counterparty_id) if o.kind=='gift' else (o.counterparty_id,o.actor_id)
                    move_stock(conn,wid,source,destination,o.item_id,o.quantity)
            result['status']='applied'
        except HTTPException as exc:
            if exc.status_code!=409:
                raise
            # Do not expose private stock or balances. Roll back both legs.
            result['status']='blocked'
    applied=result['status']=='applied'
    if o.kind=='purchase' and applied:
        total=o.quantity*o.unit_price
        request={'kind':'purchase','buyer':o.actor_id,'seller':o.counterparty_id,'item':o.item_id,'quantity':o.quantity,'unit_price':o.unit_price,'witnesses':sorted(o.witnesses)}
        event={'kind':'purchase','request':request,'result':{'success':True,'total':total}}
        description=f'{initiator.name} comprou {o.quantity} de {name} de {other.name} por {total} moedas.'
        observers=set(o.witnesses)|{o.actor_id,o.counterparty_id}
    elif o.kind!='purchase' and applied:
        source,destination=(o.actor_id,o.counterparty_id) if o.kind=='gift' else (o.counterparty_id,o.actor_id)
        event={'kind':'guided_transfer','request':{'kind':o.kind,'source':source,'destination':destination,'item':o.item_id,'quantity':o.quantity},'result':{'success':True}}
        description=f'{initiator.name} entregou {o.quantity} de {name} a {other.name}.' if o.kind=='gift' else f'{initiator.name} furtou {o.quantity} de {name} de {other.name}.'
        observers=set(o.witnesses)|{o.actor_id}
        if o.kind=='gift':
            observers.add(o.counterparty_id)
    else:
        event={'kind':'guided_effect_failed','request':{'kind':o.kind,'actor_id':o.actor_id,'opportunity_id':o.id},'result':{'success':False}}
        description='A interação tentada não transferiu nenhum item.'
        # Only the actor learns that the transfer did not happen. No implicit
        # detection or knowledge of the reason for a blocked transfer.
        observers={o.actor_id}
    append_event(conn,wid,rid,event,{aid:description for aid in observers})
    return result

