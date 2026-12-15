"""Explicitly revealed group routes, atomic visit changes and physical presentation."""
import json
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from fastapi import HTTPException
from sqlalchemy import text

from backend.director.live import PublicSnapshot
from backend.director.guided_movement import Exploration,validate_exploration,exploration_view,publish_map,token
from backend.director.guided_effects import Opportunity,validate_opportunities
from backend.director.combat_access import CombatAccess,validate_access
from backend.combat.tracker import combat
from backend.world.journey import active
from backend.world.clock import current,store,MAX_MINUTE,time_info,routine_transitions,routine_observations
from backend.events.story import statuses
from backend.director import encounters, contextual_art
from backend.cinema.library import get as scene
from backend.maps.layout import AreaId
from backend.maps.tracker import current as map_current,save as map_save
from backend.world.sandbox import Identifier,ResolvedAction,append_event

Label=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=100)]
Context=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=1200)]


class Route(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    id:Identifier
    origin_id:Identifier
    destination_id:Identifier
    label:Label
    minutes:int=Field(ge=0,le=7*1440)
    context:Context
    prerequisite_id:Identifier|None=None
    exploration:Exploration|None=None
    entry_area:AreaId|None=None
    opportunities:list[Opportunity]=Field(default_factory=list,max_length=40)
    combat_access:CombatAccess|None=None

    @model_validator(mode='after')
    def shape(self):
        if self.origin_id==self.destination_id:
            raise ValueError('Route requires distinct locations')
        if self.exploration and self.exploration.location_id!=self.destination_id:
            raise ValueError('Exploration must belong to destination')
        if self.entry_area is not None and (not self.exploration or self.entry_area not in self.exploration.areas):
            raise ValueError('Entry area must be revealed')
        return self


class Travel(ResolvedAction):
    revision:int=Field(ge=1)
    route_id:Annotated[str,StringConstraints(pattern=r'^[0-9a-f]{32}$')]


def location(conn,wid,lid):
    row=conn.execute(text('SELECT id,name,scene_id FROM world_locations WHERE world_id=:w AND id=:i'),{'w':wid,'i':lid}).mappings().one_or_none()
    if row is None:
        raise HTTPException(422,'Unknown route location')
    return row


def current_location(conn,wid):
    v=active(conn,wid)
    return {'name':v['name']} if v else None


def validate_routes(conn,wid,actors,routes):
    if len({r.id for r in routes})!=len(routes):
        raise HTTPException(422,'Duplicate route identifier')
    states=statuses(conn,wid)
    for r in routes:
        location(conn,wid,r.origin_id);location(conn,wid,r.destination_id)
        if r.prerequisite_id is not None and r.prerequisite_id not in states:
            raise HTTPException(422,'Unknown route prerequisite')
        validate_exploration(conn,wid,r.exploration)
        validate_opportunities(conn,wid,actors,r.opportunities)
        validate_access(conn,wid,r.combat_access,actors)


def available(conn,wid,routes,revision):
    if not routes:
        return []
    visit=active(conn,wid);fight=combat(conn,wid)
    if not visit or (fight and fight['active']):
        return []
    states=statuses(conn,wid)
    result=[]
    for r in routes:
        if r.origin_id!=visit['location_id'] or (r.prerequisite_id is not None and states.get(r.prerequisite_id)!='fired'):
            continue
        key=token(['travel',wid,visit['id'],revision,r.model_dump()])[:32]
        result.append((r,{'id':key,'label':r.label,'minutes':r.minutes}))
    return result


def travel_options(conn,wid,routes,revision):
    return [p for _,p in available(conn,wid,routes,revision)]


def travel_core(conn,row,cfg,body,proposed):
    wid=row['world_id']
    route=next((r for r,p in available(conn,wid,cfg.routes,row['revision']) if p['id']==body.route_id),None)
    if route is None:
        raise HTTPException(409,'Route no longer available')
    validate_routes(conn,wid,cfg.actors,[route])
    visit=active(conn,wid)
    dest=location(conn,wid,route.destination_id)
    art=scene(conn,dest['scene_id'])['art']
    minute,clock_rev,schedule=current(conn,wid)
    arrival=minute+route.minutes
    if arrival>MAX_MINUTE:
        raise HTTPException(409,'Clock limit exceeded')
    transitions=routine_transitions(schedule,minute,arrival) if route.minutes else []
    observations=routine_observations(conn,wid,transitions)
    if route.minutes:
        store(conn,wid,arrival,clock_rev,schedule)
        from backend.events.timed import tick
        tick(conn,wid,arrival,body.request_id)
        from backend.director.npc_daily import tick as daily_tick
        daily_tick(conn,wid,minute,arrival,body.request_id)
    changed=conn.execute(text('UPDATE world_visits SET departed=:m WHERE world_id=:w AND id=:i AND departed IS NULL'),{'m':minute,'w':wid,'i':visit['id']})
    if changed.rowcount!=1:
        raise HTTPException(409,'Active visit changed')
    conn.execute(text('INSERT INTO world_visits VALUES (:w,:i,:l,:m,NULL)'),{'w':wid,'i':body.request_id,'l':route.destination_id,'m':arrival})
    if route.entry_area is not None:
        positions,rev,layout,custom=map_current(conn,wid,route.destination_id)
        for aid in cfg.actors:
            positions[aid]=route.entry_area
        map_save(conn,wid,route.destination_id,rev,positions,layout.model_dump_json() if custom else None)
    # Every destination gets its own approved context. Old location's stock
    # interactions and combat permissions are not carried over.
    new=cfg.model_copy(update={'context':route.context,'scene':art,'exploration':route.exploration,
                                'opportunities':route.opportunities,'combat_access':route.combat_access})
    changed=conn.execute(text('UPDATE world_guided_play SET configuration=:c,revision=revision+1 WHERE world_id=:w AND revision=:r AND pending IS NULL'),{'c':new.model_dump_json(),'w':wid,'r':row['revision']})
    if changed.rowcount!=1:
        raise HTTPException(409,'Campaign changed')
    # Invalidate staged material and both old snapshots. A new TV scene contains
    # only the explicitly approved arrival context; no scene-library NPC/items.
    conn.execute(text("UPDATE director_operators SET handoff=NULL,used='[]',revision=revision+1 WHERE session_id=:sid"),{'sid':row['session_id']})
    blank=PublicSnapshot().model_dump_json(exclude_none=True)
    conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid'),{'s':blank,'sid':row['session_id']})
    if new.display_mode=='tv_projector':
        light='night' if time_info(arrival)['phase']=='night' else 'day'
        snap=PublicSnapshot(scene=art,kind='scene',light=light,art_view=contextual_art.select(conn,wid,new.visual_rules),content={'name':dest['name'],'npc':'','items':[]})
        conn.execute(text("UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target='tv'"),{'s':snap.model_dump_json(exclude_none=True),'sid':row['session_id']})
    if new.display_mode!='printed_tablet':
        v=exploration_view(conn,wid,new.exploration,new.actors)
        if v:
            publish_map(conn,row,new.exploration,new.actors,v['token'],'projector')
    encounter=encounters.selected(conn,wid,cfg.encounter_table,route.destination_id,arrival)
    for aid in cfg.actors:
        observations[aid]='O grupo chegou a '+dest['name']+'.'
        if encounter:
            observations[aid]+=' '+encounter.speaker+': '+encounter.narration
    append_event(conn,wid,body.request_id,{'kind':'guided_travel','request':proposed,'result':{
        'location_id':route.destination_id,'origin_id':route.origin_id,'minute':arrival,'routine_transitions':transitions,
        **({'encounter':{'entry_id':encounter.id,'speaker':encounter.speaker,'narration':encounter.narration}} if encounter else {})}},observations)
