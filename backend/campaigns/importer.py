"""Versioned, private campaign starter package. Never seeds demo actors."""
import hashlib
import json
import secrets
from typing import Annotated, Literal
from uuid import UUID, uuid5

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import ROOT, HEADERS, local_only, master, reply
from backend.director.guided import Config, encode
from backend.director.npc_meal import validate_food
from backend.director.guided_effects import validate_opportunities
from backend.director.guided_movement import validate_exploration
from backend.director.guided_dialogue import validate_contacts
from backend.director.travel import validate_routes
from backend.director.combat_access import validate_access
from backend.world.sandbox import Short, Identifier, ResolvedAction, checked_uuid, append_event, MAX_QUANTITY
from backend.combat.tracker import Sheet, save_sheet
from backend.characters.studio import Profile, insert as insert_character
from backend.cinema.library import get as get_scene
from backend.maps.layout import Layout, AreaId
from backend.maps.tracker import save as save_map
from backend.world.clock import Schedule, MAX_MINUTE, store as save_clock
from backend.events.story import Definition as EventDefinition
from backend.campaigns.quests import Definition as QuestDefinition
from backend.documents.handouts import Definition as DocumentDefinition

router=APIRouter()
PATH='/api/v1/director/campaign-import'
Key=Annotated[str,StringConstraints(pattern=r'^[a-z][a-z0-9_-]{0,31}$')]
Belief=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=240)]


class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)


class ImportedActor(Strict):
    id:Key
    name:Short
    kind:Literal['pc','npc']
    sheet:Sheet|None=None
    profile:Profile|None=None
    beliefs:list[Belief]=Field(default_factory=list,max_length=12)

    @model_validator(mode='after')
    def shape(self):
        if self.kind=='pc' and self.profile is not None:
            raise ValueError('NPC profile is for NPCs only')
        return self


class Item(Strict):
    id:Key
    name:Short


class Stock(Strict):
    actor_id:Key
    item_id:Key
    quantity:int=Field(ge=1,le=MAX_QUANTITY)


class Location(Strict):
    id:Key
    name:Short
    scene_id:Identifier
    layout:Layout|None=None
    positions:dict[Key,AreaId]=Field(default_factory=dict,max_length=32)

    @model_validator(mode='after')
    def shape(self):
        if self.positions and (self.layout is None or not set(self.positions.values())<={a.id for a in self.layout.areas}):
            raise ValueError('Positions require existing map areas')
        return self


class Event(EventDefinition):
    id:Key


class Quest(QuestDefinition):
    id:Key


class Document(DocumentDefinition):
    id:Key


class Package(Strict):
    version:Literal[1]
    name:Short
    actors:list[ImportedActor]=Field(min_length=1,max_length=32)
    items:list[Item]=Field(default_factory=list,max_length=200)
    stock:list[Stock]=Field(default_factory=list,max_length=500)
    locations:list[Location]=Field(default_factory=list,max_length=80)
    events:list[Event]=Field(default_factory=list,max_length=200)
    quests:list[Quest]=Field(default_factory=list,max_length=100)
    documents:list[Document]=Field(default_factory=list,max_length=100)
    start_minute:int=Field(default=480,ge=0,le=MAX_MINUTE)
    start_location:Key|None=None
    schedule:Schedule=Field(default_factory=Schedule)
    configuration:Config

    @model_validator(mode='after')
    def references(self):
        for group in (self.actors,self.items,self.locations,self.events,self.quests,self.documents):
            if len({x.id for x in group})!=len(group):
                raise ValueError('Duplicate identifier in package')
        actors={a.id:a for a in self.actors}
        players={a.id for a in self.actors if a.kind=='pc'}
        items={i.id for i in self.items}
        locations={l.id:l for l in self.locations}
        events={e.id for e in self.events}
        if not players or not set(self.configuration.actors)<=players or len(set(self.configuration.actors))!=len(self.configuration.actors):
            raise ValueError('Select distinct existing player characters')
        if self.start_location is not None and self.start_location not in locations:
            raise ValueError('Unknown starting location')
        if len({(s.actor_id,s.item_id) for s in self.stock})!=len(self.stock):
            raise ValueError('Duplicate initial stock')
        if any(s.actor_id not in actors or s.item_id not in items for s in self.stock):
            raise ValueError('Unknown inventory reference')
        if any(not set(l.positions)<=actors.keys() for l in self.locations):
            raise ValueError('Unknown map actor')
        seen=set()
        for e in self.events:
            if e.location_id is not None and e.location_id not in locations:
                raise ValueError('Unknown event location')
            if e.prerequisite_id is not None and e.prerequisite_id not in seen:
                raise ValueError('List event prerequisites before their dependents')
            seen.add(e.id)
        if any(x.prerequisite_id is not None and x.prerequisite_id not in events for x in [*self.quests,*self.documents]):
            raise ValueError('Unknown prerequisite')
        if any(path.event_id not in events for q in self.quests for path in q.completion_paths):
            raise ValueError('Unknown quest completion event')
        if any(reward.actor_id not in players or (reward.quantity and (reward.source not in actors or reward.item not in items)) for q in self.quests for reward in q.planned_rewards):
            raise ValueError('Unknown quest reward reference')
        if any(r.actor_id not in actors or actors[r.actor_id].kind!='npc' for r in self.schedule.routines):
            raise ValueError('Routine must refer to an NPC')
        if any(o.kind=='purchase' for o in self.configuration.opportunities) and 'coin' not in items:
            raise ValueError('Commerce requires a currency item with id coin')
        return self


class Import(ResolvedAction):
    package:Package


def counts(p):
    return {'players':sum(a.kind=='pc' for a in p.actors),'npcs':sum(a.kind=='npc' for a in p.actors),
            'items':len(p.items),'locations':len(p.locations),'events':len(p.events),
            'quests':len(p.quests),'documents':len(p.documents)}


def check_scenes(conn,p):
    ids={l.scene_id for l in p.locations}|{r.scene_id for r in [*p.schedule.hours,*p.schedule.routines]}
    for sid in ids:
        get_scene(conn,sid)


def install(conn,p,wid,request_id,fingerprint):
    conn.execute(text('INSERT INTO world_runs VALUES (:w,:n)'),{'w':wid,'n':p.name})
    for a in p.actors:
        conn.execute(text('INSERT INTO world_actors VALUES (:w,:i,:n,:k,:b)'),{'w':wid,'i':a.id,'n':a.name,'k':a.kind,'b':encode(a.beliefs)})
        if a.sheet is not None:
            save_sheet(conn,wid,a.id,a.sheet,0)
        if a.profile is not None:
            template=insert_character(conn,a.profile)['id']
            conn.execute(text('INSERT INTO world_actor_bindings VALUES (:w,:a,:t)'),{'w':wid,'a':a.id,'t':template})
    for i in p.items:
        conn.execute(text('INSERT INTO world_items VALUES (:w,:i,:n)'),{'w':wid,'i':i.id,'n':i.name})
    initial={}
    for s in p.stock:
        conn.execute(text('INSERT INTO world_inventory VALUES (:w,:a,:i,:q)'),{'w':wid,'a':s.actor_id,'i':s.item_id,'q':s.quantity})
        initial.setdefault(s.actor_id,{})[s.item_id]=s.quantity
    conn.execute(text('INSERT INTO world_campaign_imports VALUES (:w,:r,:d,:s)'),{'w':wid,'r':request_id,'d':fingerprint,'s':encode(initial)})
    for l in p.locations:
        conn.execute(text('INSERT INTO world_locations VALUES (:w,:i,:s,:n)'),{'w':wid,'i':l.id,'s':l.scene_id,'n':l.name})
        if l.layout is not None:
            save_map(conn,wid,l.id,0,l.positions,l.layout.model_dump_json())
    save_clock(conn,wid,p.start_minute,0,p.schedule)
    if p.start_location is not None:
        visit=str(uuid5(UUID(request_id),'initial-visit'))
        conn.execute(text('INSERT INTO world_visits VALUES (:w,:i,:l,:m,NULL)'),{'w':wid,'i':visit,'l':p.start_location,'m':p.start_minute})
    for e in p.events:
        conn.execute(text("INSERT INTO world_story_events (world_id,id,definition,status,resolved_minute) VALUES (:w,:i,:d,'pending',NULL)"),{'w':wid,'i':e.id,'d':encode(e.model_dump(exclude={'id'}))})
    for q in p.quests:
        progress=[{'visible':False,'done':False} for _ in q.objectives]
        conn.execute(text("INSERT INTO world_quests VALUES (:w,:i,:d,'hidden',:p,1)"),{'w':wid,'i':q.id,'d':encode(q.model_dump(exclude={'id'})),'p':encode(progress)})
    for d in p.documents:
        conn.execute(text("INSERT INTO world_documents VALUES (:w,:i,:d,'[]',1)"),{'w':wid,'i':d.id,'d':encode(d.model_dump(exclude={'id'}))})
    cfg=p.configuration
    validate_opportunities(conn,wid,cfg.actors,cfg.opportunities)
    validate_exploration(conn,wid,cfg.exploration)
    validate_access(conn,wid,cfg.combat_access,cfg.actors)
    validate_contacts(conn,wid,cfg.contacts)
    from backend.director import shops
    shops.validate(conn,wid,cfg)
    from backend.director import contextual_art
    contextual_art.validate(conn,wid,cfg.visual_rules)
    contextual_art.validate_hero_portraits(conn,cfg.actors,cfg.hero_portraits)
    validate_food(conn,wid,cfg.npc_food_items)
    validate_routes(conn,wid,cfg.actors,cfg.routes)
    # Do not replace a running operator's world, publish secrets or issue credentials.
    conn.execute(text('INSERT INTO world_guided_play VALUES (:w,NULL,:h,:c,1,NULL)'),{'w':wid,'h':'0'*64,'c':cfg.model_dump_json()})


@router.get('/studio/import',include_in_schema=False)
def page():
    return FileResponse(ROOT/'campaign-import.html',headers=HEADERS)


@router.get('/live/assets/campaign-import.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'campaign-import.js',headers=HEADERS)


@router.get(PATH+'/schema')
def schema(request:Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        return reply(Package.model_json_schema())


@router.post(PATH,status_code=201)
def import_campaign(request:Request,body:Import):
    local_only(request);checked_uuid(body.request_id)
    p=body.package
    fingerprint=hashlib.sha256(encode(p.model_dump(mode='json')).encode()).hexdigest()
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            existing=conn.execute(text('SELECT world_id,digest FROM world_campaign_imports WHERE request_id=:r'),{'r':body.request_id}).one_or_none()
            if existing:
                if existing.digest!=fingerprint:raise HTTPException(409,'Import request already used for different package')
                return reply({'world_id':existing.world_id,'counts':counts(p),'replayed':True},201)
            check_scenes(conn,p)
            wid=secrets.token_hex(16)
            install(conn,p,wid,body.request_id,fingerprint)
            result={'world_id':wid,'counts':counts(p)}
            append_event(conn,wid,body.request_id,{'kind':'campaign_import','request':{'version':p.version},'result':result},{})
            return reply({**result,'replayed':False},201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry same import request') from None
