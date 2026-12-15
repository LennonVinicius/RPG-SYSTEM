"""Coarse, opt-in NPC maintenance on fictional clock advances, never player chores."""
import json
from uuid import UUID,uuid5
from sqlalchemy import text
from backend.combat.tracker import combat
from backend.memory import needs
from backend.world.sandbox import append_event,expected_quantity

INTERVAL=360

def tick(conn,wid,before,after,request_id):
    # Coarse sampling: at most one routine activity per enabled NPC per
    # clock command crossing a six-hour boundary, regardless of skipped days.
    if before//INTERVAL==after//INTERVAL:
        return
    raw=conn.execute(text('SELECT configuration FROM world_guided_play WHERE world_id=:w'),{'w':wid}).scalar_one_or_none()
    if not raw:
        return
    cfg=json.loads(raw)
    if cfg.get('npc_daily_mode','ambient')!='ambient':
        return
    fight=combat(conn,wid)
    if fight and fight['active']:
        return
    foods=set(cfg.get('npc_food_items',[])) - {'coin'}
    actors=conn.execute(text("SELECT n.npc_id FROM world_npc_needs n JOIN world_actors a ON a.world_id=n.world_id AND a.id=n.npc_id WHERE n.world_id=:w AND a.kind='npc' ORDER BY n.npc_id LIMIT 32"),{'w':wid}).scalars().all()
    for aid in actors:
        st=needs.state(conn,wid,aid)
        if not st['enabled']:
            continue
        values=st['needs']
        food=None
        if foods and values['hunger']>=20:
            rows=conn.execute(text('SELECT i.id,i.name FROM world_items i JOIN world_inventory s ON s.world_id=i.world_id AND s.item_id=i.id WHERE i.world_id=:w AND s.actor_id=:a AND s.quantity>0 ORDER BY i.id'),{'w':wid,'a':aid})
            # No knowledge of other inventories; no automatic discovery of theft.
            food=next((r for r in rows if r.id in foods and expected_quantity(conn,wid,aid,r.id)>0),None)
        operation='eat' if food and values['hunger']>=max(20,values['fatigue']) else 'rest' if values['fatigue']>=20 else 'eat' if food else None
        if not operation:
            continue
        child=str(uuid5(UUID(request_id),'daily-need:'+aid))
        if operation=='eat':
            changed=conn.execute(text('UPDATE world_inventory SET quantity=quantity-1 WHERE world_id=:w AND actor_id=:a AND item_id=:i AND quantity>=1'),{'w':wid,'a':aid,'i':food.id})
            if changed.rowcount!=1:
                continue
        needs.change(conn,wid,aid,needs.NeedChange(request_id=child,confirmed=True,revision=st['revision'],expected_minute=after,operation=operation))
        if operation=='eat':
            rid=str(uuid5(UUID(request_id),'daily-meal:'+aid))
            result={'actor_id':aid,'item_id':food.id,'quantity':1,'line':'Comeu '+food.name+'.'}
            append_event(conn,wid,rid,{'kind':'npc_meal','request':{'operation':'ambient_meal'},'result':result},{aid:result['line']})
