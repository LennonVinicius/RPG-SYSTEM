from uuid import uuid4

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = '/api/v1/director'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def setup(c):
    s = c.post(BASE+'/sessions', json={}).json()
    h, viewer = ({'Authorization':'Bearer '+t} for t in (s['master_token'],s['viewers']['tv']))
    w = c.post(BASE+'/worlds',headers=h,json={'name':'Relógio teste'}).json()['id']
    return h, viewer, BASE+'/worlds/'+w


def schedule(**kw):
    return dict(revision=0,confirmed=True,hours=[dict(scene_id='bakery',start=480,end=1080),dict(scene_id='tavern',start=1080,end=120)],routines=[dict(actor_id='merchant',scene_id='bakery',start=480,end=1080,activity='Atendendo'),dict(actor_id='merchant',scene_id='tavern',start=1080,end=120,activity='Descansando')]) | kw


def advance(**kw):
    return dict(request_id=str(uuid4()),revision=1,minutes=600,confirmed=True) | kw


def test_clock_schedules_overnight_and_persistence(tmp_path):
    s=Settings(tmp_path/'clock.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,viewer,w=setup(c);path=w+'/clock'
        initial=c.get(path,headers=h).json()
        assert initial['day']==1 and initial['hour']==8 and initial['revision']==0
        assert initial['opening']['bakery'] is None
        r=c.put(path+'/schedule',headers=h,json=schedule()).json()
        assert r['revision']==1 and r['opening']['bakery'] is True and r['opening']['tavern'] is False
        assert r['planned']['merchant']['scene_id']=='bakery'
        before=c.get(w,headers=h).json()['inventory']
        b=advance();r=c.post(path+'/advance',headers=h,json=b)
        assert r.status_code==200 and r.json()['hour']==18 and r.json()['phase']=='dusk'
        assert c.post(path+'/advance',headers=h,json=b).json()['replayed'] is True
        assert c.post(path+'/advance',headers=h,json=b|{'minutes':601}).status_code==409
        r=c.get(path,headers=h).json()
        assert r['opening']['bakery'] is False and r['opening']['tavern'] is True
        assert r['planned']['merchant']['activity']=='Descansando'
        assert c.post(path+'/advance',headers=h,json=advance(revision=2,minutes=420)).status_code==200
        r=c.get(path,headers=h).json()
        assert r['day']==2 and r['hour']==1 and r['opening']['tavern'] is True
        assert c.post(path+'/advance',headers=h,json=advance(revision=3,minutes=60)).status_code==200
        r=c.get(path,headers=h).json()
        assert r['hour']==2 and r['opening']['tavern'] is False and r['planned']['merchant'] is None
        assert c.get(w,headers=h).json()['inventory']==before
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert c.get(BASE+'/display/tv',headers=viewer).json()['revision']==0
    with client(s) as c:
        r=c.get(path,headers=h).json()
        assert r['day']==2 and r['hour']==2 and r['revision']==4
        assert len(c.get(w,headers=h).json()['events'])==3


def test_schedule_validation_permissions_and_isolation(tmp_path):
    s=Settings(tmp_path/'clock.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,viewer,w=setup(c);path=w+'/clock';b=schedule()
        for bad,code in [(schedule(hours=b['hours']+[dict(scene_id='tavern',start=60,end=180)]),422),(schedule(routines=b['routines']+[dict(actor_id='merchant',scene_id='forest',start=1100,end=1200,activity='x')]),422),(schedule(hours=[dict(scene_id='bakery',start=480,end=480)]),422),(schedule(hours=[dict(scene_id='missing',start=0,end=1440)]),404),(schedule(routines=[dict(actor_id='hero',scene_id='bakery',start=0,end=1440,activity='x')]),422),(schedule(confirmed=False),422)]:
            assert c.put(path+'/schedule',headers=h,json=bad).status_code==code
        assert c.get(path,headers=viewer).status_code==401
        assert c.put(path+'/schedule',headers=viewer,json=b).status_code==401
        assert c.post(path+'/advance',headers=viewer,json=advance(revision=0)).status_code==401
        assert c.get(path,headers=h).json()['revision']==0
        assert c.post(path+'/advance',headers=h,json=advance(revision=0,minutes=0)).status_code==422
        assert c.post(path+'/advance',headers=h,json=advance(revision=0,minutes=10081)).status_code==422
        assert c.put(path+'/schedule',headers=h,json=b).status_code==200
        assert c.put(path+'/schedule',headers=h,json=b).status_code==409
        assert c.post(path+'/advance',headers=h,json=advance(revision=0)).status_code==409
        other=BASE+'/worlds/'+c.post(BASE+'/worlds',headers=h,json={'name':'Outro'}).json()['id']+'/clock'
        assert c.get(other,headers=h).json()['revision']==0
        assert c.get('/studio/clock').status_code==200
        assert c.get('/live/assets/clock.js').status_code==200
