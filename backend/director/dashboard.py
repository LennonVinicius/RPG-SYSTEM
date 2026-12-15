"""Read-only master overview. No public snapshots, mutations or model calls."""
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.world.sandbox import BASE, world
from backend.world.clock import current as clock, time_info
from backend.world.journey import active
from backend.events.story import Definition, blockers
from backend.combat.tracker import combat, sheet

router = APIRouter()


@router.get('/studio', include_in_schema=False)
def page():
    return FileResponse(ROOT/'dashboard.html', headers=HEADERS)


@router.get('/live/assets/dashboard.js', include_in_schema=False)
def script():
    return FileResponse(ROOT/'dashboard.js', headers=HEADERS)


@router.get('/live/assets/navigation.js', include_in_schema=False)
def navigation():
    return FileResponse(ROOT/'navigation.js', headers=HEADERS)


@router.get(BASE+'/{wid}/overview')
def overview(request: Request, wid: str):
    local_only(request)
    try:
        with request.app.state.engine.connect() as conn:
            sid=master(conn,request)
            world(conn,wid)
            def rows(sql):
                return [dict(r._mapping) for r in conn.execute(text(sql),{'w':wid})]
            minute,revision,_=clock(conn,wid)
            visit=active(conn,wid)
            encounter=combat(conn,wid)
            actors=rows("SELECT id,name,kind FROM world_actors WHERE world_id=:w ORDER BY name,id")
            names={a['id']:a['name'] for a in actors}
            xp={r['actor_id']:r['xp'] for r in rows('SELECT actor_id,sum(xp) AS xp FROM world_rewards WHERE world_id=:w GROUP BY actor_id')}
            party=[]
            for a in actors:
                if a['kind']!='pc':
                    continue
                profile=sheet(conn,wid,a['id'])
                party.append({'name':a['name'],'xp':xp.get(a['id'],0),'hp':profile['hp'] if profile else None,
                              'max_hp':profile['max_hp'] if profile else None,
                              'hero_points':profile['hero_points'] if profile else None,
                              'conditions':profile['conditions'] if profile else []})
            battles=None
            if encounter and encounter['active']:
                turn=encounter['order'][encounter['index']]['actor_id']
                battles={'name':encounter['name'],'round':encounter['round'],'turn':names.get(turn,'?')}
            sessions=rows('SELECT number,title,started_minute FROM world_campaign_sessions WHERE world_id=:w AND ended_minute IS NULL')
            events=rows('SELECT id,definition,status FROM world_story_events WHERE world_id=:w')
            statuses={e['id']:e['status'] for e in events}
            eligible=0
            for e in events:
                definition=Definition.model_validate_json(e['definition']).model_dump()
                if not blockers({**definition,'status':e['status']},minute,visit,statuses):
                    eligible+=1
            quests=rows("SELECT definition,progress,status FROM world_quests WHERE world_id=:w AND status IN ('offered','active')")
            journal=[]
            for q in quests:
                definition=json.loads(q['definition'])
                progress=[p for p in json.loads(q['progress']) if p['visible']]
                journal.append({'title':definition['title'],'status':q['status'],'revealed':len(progress),'done':sum(p['done'] for p in progress)})
            displays=[{'target':r.target,'revision':r.revision,'kind':json.loads(r.snapshot)['kind']} for r in conn.execute(text('SELECT target,revision,snapshot FROM director_displays WHERE session_id=:sid ORDER BY target'),{'sid':sid})]
            discovered=sum(bool(json.loads(r['revealed'])) for r in rows('SELECT revealed FROM world_documents WHERE world_id=:w'))
            return reply({'world':rows('SELECT id,name FROM world_runs WHERE id=:w')[0],
                          'clock':{**time_info(minute),'revision':revision},'session':sessions[0] if sessions else None,
                          'location':{'name':visit['name'],'entered':visit['entered']} if visit else None,
                          'party':party,'combat':battles,'quests':journal,'eligible_events':eligible,
                          'discovered_documents':discovered,'displays':displays})
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable') from None

@router.get('/api/v1/director/sample-package')
def sample_package(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
    from scripts.preview import package
    return reply(package())
