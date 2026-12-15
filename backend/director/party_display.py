"""Opt-in, live, viewer-scoped party status; no enemy or private campaign data."""
from sqlalchemy import text
from time import time
import hashlib
import json
from backend.world.journey import active
from backend.combat.tracker import sheet
from backend.world.sandbox import actor,qty

def party_view(conn,sid,target,snapshot):
    from backend.director.guided import config
    if snapshot['kind']=='blank' or (target=='projector' and snapshot['kind'] not in ('map','combat')):
        return []
    row=conn.execute(text('SELECT g.* FROM world_guided_play g JOIN director_operators o ON o.session_id=g.session_id AND o.token_hash=g.credential_hash WHERE g.session_id=:s'),{'s':sid}).mappings().one_or_none()
    if not row:
        return []
    cfg=config(row)
    if not cfg.seats or cfg.display_mode=='printed_tablet' or (target=='tv' and cfg.display_mode!='tv_projector'):
        return []
    wid=row['world_id'];result=[];trade=None
    if target=='projector':
        visit=active(conn,wid)
        if visit:
            scope=hashlib.sha256(f"{wid}:{visit['id']}:{row['revision']}".encode()).hexdigest()
            latest=conn.execute(text("SELECT payload FROM world_events WHERE world_id=:w AND json_extract(payload,'$.kind')='purchase' AND json_extract(payload,'$.request.token')=:t AND json_extract(payload,'$.result.trade_at')>=:since ORDER BY sequence DESC LIMIT 1"),{'w':wid,'t':scope,'since':int(time())-15}).scalar_one_or_none()
            if latest:
                value=json.loads(latest);r=value['result']
                if r.get('success') and r.get('direction') in ('buy','sell'):
                    trade=(value['request']['actor_id'],{k:r[k] for k in ('direction','item','quantity','coins','balance_before')})
    for index,aid in enumerate(cfg.seats):
        if aid is None:
            continue
        s=sheet(conn,wid,aid)
        entry={'seat':index,'name':actor(conn,wid,aid).name,'hp':s['hp'] if s else None,'max_hp':s['max_hp'] if s else None,'hero_points':s['hero_points'] if s else None,'conditions':s['conditions'] if s else []}
        if aid in cfg.hero_portraits:
            entry['portrait']=cfg.hero_portraits[aid]
        if target=='projector':
            entry['coins']=qty(conn,wid,aid,'coin')
            rows=conn.execute(text("SELECT i.name,s.quantity FROM world_inventory s JOIN world_items i ON i.world_id=s.world_id AND i.id=s.item_id WHERE s.world_id=:w AND s.actor_id=:a AND s.item_id!='coin' AND s.quantity>0 ORDER BY i.name,i.id LIMIT 5"),{'w':wid,'a':aid}).all()
            entry['inventory']=[{'name':r.name,'quantity':r.quantity} for r in rows[:4]]
            entry['more_items']=len(rows)>4
            if trade and trade[0]==aid:
                entry['trade']=trade[1]
        result.append(entry)
    return result
