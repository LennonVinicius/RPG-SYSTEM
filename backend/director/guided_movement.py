"""Restricted exploration over an explicitly revealed subset of a location map."""
import hashlib
import json
from uuid import UUID, uuid5

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from backend.director.live import PublicSnapshot
from backend.maps.layout import AreaId
from backend.maps.tracker import current, save
from backend.maps.floor_art import approved_art
from backend.combat.tracker import combat
from backend.world.journey import active
from backend.world.sandbox import Identifier, actor, append_event


class Exploration(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    location_id:Identifier
    areas:list[AreaId]=Field(min_length=1,max_length=16)


def token(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def validate_exploration(conn,wid,cfg):
    if cfg is None:
        return
    _,revision,layout,_=current(conn,wid,cfg.location_id)
    if revision==0 or len(set(cfg.areas))!=len(cfg.areas) or not set(cfg.areas)<={a.id for a in layout.areas}:
        raise HTTPException(422,'Select distinct revealed areas of a saved map')


def scoped(conn,wid,cfg):
    if cfg is None:
        return None
    visit=active(conn,wid)
    if not visit or visit['location_id']!=cfg.location_id:
        return None
    positions,revision,layout,custom=current(conn,wid,cfg.location_id)
    if revision==0 or not set(cfg.areas)<={a.id for a in layout.areas}:
        return None
    return visit,positions,revision,layout,custom


def exploration_view(conn,wid,cfg,actors):
    scope=scoped(conn,wid,cfg)
    if scope is None:
        return None
    visit,positions,revision,layout,_=scope
    revealed=set(cfg.areas)
    view={'name':visit['name'],'areas':[a.model_dump() for a in layout.areas if a.id in revealed],
          'edges':[list(e) for e in layout.edges if set(e)<=revealed],
          'markers':[{'name':actor(conn,wid,aid).name,'area':positions[aid]} for aid in actors if positions.get(aid) in revealed]}
    floor=approved_art(conn,wid,cfg.location_id,layout,revealed)
    if floor:
        view['floor_art']=floor
    view['token']=token([visit['id'],revision,view])
    return view


def movement_options(conn,wid,cfg,actors):
    scope=scoped(conn,wid,cfg)
    if scope is None:
        return []
    fight=combat(conn,wid)
    if fight and fight['active']:
        return []
    visit,positions,revision,layout,_=scope
    revealed=set(cfg.areas)
    names={a.id:a.name for a in layout.areas}
    result=[]
    for aid in actors:
        origin=positions.get(aid)
        if origin not in revealed:
            continue
        for edge in layout.edges:
            if origin not in edge or not set(edge)<=revealed:
                continue
            dest=next(a for a in edge if a!=origin)
            # The opaque id locks this exact visit, map revision and move.
            oid=token(['move',wid,visit['id'],revision,aid,origin,dest])[:32]
            result.append({'public':{'id':oid,'actor_id':aid,'kind':'move','label':'Ir para '+names[dest]},
                           'origin':origin,'destination':dest})
    return result


def resolve_movement(conn,wid,cfg,actors,p,success):
    selected=p['opportunity']
    result={'status':'failed','label':selected['label']}
    data={'actor_id':p['actor_id'],'opportunity_id':selected['id']}
    if success:
        match=next((x for x in movement_options(conn,wid,cfg,actors) if x['public']==selected),None)
        if match is None:
            result['status']='blocked'
        else:
            _,positions,revision,layout,custom=scoped(conn,wid,cfg)
            positions[p['actor_id']]=match['destination']
            save(conn,wid,cfg.location_id,revision,positions,layout.model_dump_json() if custom else None)
            data.update(location_id=cfg.location_id,origin=match['origin'],destination=match['destination'])
            result['status']='applied'
    rid=str(uuid5(UUID(p['request_id']),'guided-movement-v1'))
    description=selected['label']+(' · deslocamento confirmado.' if result['status']=='applied' else ' · deslocamento não realizado.')
    append_event(conn,wid,rid,{'kind':'guided_movement','request':data,'result':result},{p['actor_id']:description})
    return result


def publish_map(conn,row,cfg,actors,expected,target):
    view=exploration_view(conn,row['world_id'],cfg,actors)
    if view is None or view['token']!=expected:
        raise HTTPException(409,'Revealed map changed; refresh')
    projection={k:view[k] for k in ('areas','edges','markers')}
    if target=='projector' and view.get('floor_art'):
        projection['floor_art']=view['floor_art']
    snapshot=PublicSnapshot(kind='map',map_view=projection,
                            content={'name':view['name'],'npc':'','items':[]})
    conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'),
                 {'s':snapshot.model_dump_json(exclude_none=True),'sid':row['session_id'],'t':target})
    return {'status':'published'}
