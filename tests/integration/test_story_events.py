from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def command(**kw):
    return dict(request_id=str(uuid4()), confirmed=True) | kw


def definition(**kw):
    return command(title='Sino', private_plan='PRIVATE_PLAN') | kw


def resolution(**kw):
    return command(decision='fire', private_result='PRIVATE_RESULT', observations=[]) | kw


def test_conditions_persistence_and_individual_perceptions(tmp_path):
    s=Settings(tmp_path/'story.db');upgrade_database(s)
    with client(s) as c:
        h,viewer,w=setup(c);path=w+'/story-events'
        lid=c.post(w+'/journey',headers=h,json=command(operation='create_location',value='bakery',name='Padaria')).json()['location_id']
        first=c.post(path,headers=h,json=definition()).json()['event_id']
        body=definition(title='Encontro',earliest_minute=600,location_id=lid,prerequisite_id=first)
        e=c.post(path,headers=h,json=body);assert e.status_code==201
        eid=e.json()['event_id'];assert c.post(path,headers=h,json=body).json()['event_id']==eid
        url=path+'/'+eid+'/resolve'
        get=lambda:next(e for e in c.get(path,headers=h).json()['events'] if e['id']==eid)
        assert set(get()['blockers'])=={'time','location','prerequisite'}
        assert c.post(url,headers=h,json=resolution()).status_code==409
        assert c.post(path+'/'+first+'/resolve',headers=h,json=resolution()).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=command(revision=0,minutes=180)).status_code==200
        assert get()['blockers']==['location']
        vid=c.post(w+'/journey',headers=h,json=command(operation='enter',value=lid)).json()['visit_id']
        assert get()['eligible'] is True
        assert c.post(w+'/journey',headers=h,json=command(operation='leave',value=lid,visit_id=vid)).status_code==200
        assert c.post(url,headers=h,json=resolution()).status_code==409
        assert c.post(w+'/journey',headers=h,json=command(operation='enter',value=lid)).status_code==200
        before=c.get(w,headers=h).json()['inventory']
        r=resolution(observations=[dict(actor_id='merchant',description='Ouvi um sino.')])
        assert c.post(url,headers=h,json=r).json()['status']=='fired'
        assert c.post(url,headers=h,json=r).json()['replayed'] is True
        assert c.post(url,headers=h,json=resolution()).status_code==409
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==['Ouvi um sino.']
        assert c.get(w+'/knowledge/witness',headers=h).json()['observations']==[]
        assert c.get(w,headers=h).json()['inventory']==before
        assert c.get(BASE+'/display/tv',headers=viewer).json()['revision']==0
        assert c.put(w+'/actors/merchant/binding',headers=h,json={'template_id':'baker'}).status_code==200
        ctx=c.post(w+'/actors/merchant/dialogue-context',headers=h,json={'speaker_id':'hero','player_line':'Olá'}).json()['messages'][1]['content']
        assert 'Ouvi um sino.' in ctx and 'PRIVATE_' not in ctx
    with client(s) as c:
        h2,_,_=setup(c)
        event=next(e for e in c.get(path,headers=h2).json()['events'] if e['id']==eid)
        assert event['status']=='fired' and event['resolved_minute']==660


def test_cancel_validation_and_isolation(tmp_path):
    s=Settings(tmp_path/'story.db');upgrade_database(s)
    with client(s) as c:
        h,viewer,w=setup(c);path=w+'/story-events'
        _,_,other=setup(c)
        assert c.get(path,headers=viewer).status_code==401
        assert c.post(path,headers=viewer,json=definition()).status_code==401
        assert c.post(path,headers=h,json=definition(earliest_minute=-1)).status_code==422
        assert c.post(path,headers=h,json=definition(location_id='missing')).status_code==404
        eid=c.post(path,headers=h,json=definition(earliest_minute=900)).json()['event_id']
        assert c.post(other+'/story-events',headers=h,json=definition(prerequisite_id=eid)).status_code==404
        dependent=c.post(path,headers=h,json=definition(prerequisite_id=eid)).json()['event_id']
        url=path+'/'+eid+'/resolve'
        assert c.post(url,headers=viewer,json=resolution()).status_code==401
        assert c.post(url,headers=h,json=resolution(decision='cancel',observations=[dict(actor_id='hero',description='x')])).status_code==422
        assert c.post(url,headers=h,json=resolution(decision='cancel')).json()['status']=='cancelled'
        assert c.post(path+'/'+dependent+'/resolve',headers=h,json=resolution()).status_code==409
        assert c.get(w+'/knowledge/hero',headers=h).json()['observations']==[]
        assert c.get(other+'/story-events',headers=h).json()['events']==[]
        assert c.get('/studio/events').status_code==200
        assert c.get('/live/assets/events.js').status_code==200
