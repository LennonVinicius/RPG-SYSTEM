"""Shared carrying-capacity checks, including existing shop/transfer paths."""
from fastapi import HTTPException
from sqlalchemy import text


def footprint(conn, wid, iid):
    if iid == 'coin':
        return 0
    spaces = conn.execute(text('SELECT spaces FROM world_item_details WHERE world_id=:w AND item_id=:i'), {'w':wid,'i':iid}).scalar_one_or_none()
    return 1 if spaces is None else spaces


def used(conn, wid, aid):
    return conn.execute(text("""SELECT coalesce(sum(s.quantity * CASE WHEN s.item_id='coin' THEN 0 ELSE coalesce(d.spaces,1) END),0)
        FROM world_inventory s LEFT JOIN world_item_details d ON d.world_id=s.world_id AND d.item_id=s.item_id
        WHERE s.world_id=:w AND s.actor_id=:a"""), {'w':wid,'a':aid}).scalar_one()


def capacity(conn, wid, aid):
    return conn.execute(text('SELECT spaces FROM world_inventory_limits WHERE world_id=:w AND actor_id=:a'), {'w':wid,'a':aid}).scalar_one_or_none()


def ensure_space(conn, wid, aid, changes):
    limit = capacity(conn, wid, aid)
    if limit is not None and used(conn,wid,aid) + sum(footprint(conn,wid,i)*n for i,n in changes.items()) > limit:
        raise HTTPException(409, 'Inventário sem espaço suficiente.')


def ensure_tradeable(conn,wid,iid):
    if conn.execute(text('SELECT category FROM world_item_details WHERE world_id=:w AND item_id=:i'), {'w':wid,'i':iid}).scalar_one_or_none() == 'quest':
        raise HTTPException(409, 'Objeto de missão não pode ser negociado.')
