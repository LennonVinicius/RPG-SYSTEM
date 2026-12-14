from uuid import uuid4

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = '/api/v1/director'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def setup(c):
    s = c.post(BASE + '/sessions', json={}).json()
    h = {'Authorization': 'Bearer ' + s['master_token']}
    v = {'Authorization': 'Bearer ' + s['viewers']['tv']}
    w = c.post(BASE + '/worlds', headers=h, json={'name':'Teste'}).json()['id']
    return h, v, BASE + '/worlds/' + w + '/combat'


def req(**kw):
    return {'request_id':str(uuid4()), 'confirmed':True} | kw


def profile(**kw):
    return {'max_hp':5,'hp':5,'attributes':{'Teimosia':3},'hero_points':2,'conditions':[]} | kw


def init(c,h,p):
    for a in ('hero','merchant'):
        assert c.put(p+'/sheets/'+a,headers=h,json=profile(revision=0)).status_code==200
    b=req(revision=0,name='Teste',participants=[{'actor_id':'merchant','initiative':2},{'actor_id':'hero','initiative':5}])
    assert c.post(p+'/start',headers=h,json=b).status_code==200
    return b


def state(c,h,p):
    return c.get(p,headers=h).json()


def sheet(c,h,p,aid):
    return next(a['sheet'] for a in state(c,h,p)['actors'] if a['id']==aid)


def command(c,h,p,**kw):
    return c.post(p+'/command',headers=h,json=req(**kw))


def test_combat_turns_health_conditions_and_restart(tmp_path):
    settings=Settings(tmp_path/'combat.db');upgrade_database(settings)
    with client(settings) as c:
        h,v,p=setup(c);start=init(c,h,p)
        assert c.post(p+'/start',headers=h,json=start).json()['replayed'] is True
        assert state(c,h,p)['combat']['order'][0]['actor_id']=='hero'
        damage=req(revision=1,operation='health',actor_id='hero',delta=-2)
        assert c.post(p+'/command',headers=h,json=damage).status_code==200
        assert c.post(p+'/command',headers=h,json=damage).json()['replayed'] is True
        assert sheet(c,h,p,'hero')['hp']==3
        assert command(c,h,p,revision=2,operation='add_condition',actor_id='hero',condition='Preso').status_code==200
        assert command(c,h,p,revision=3,operation='hero_points',actor_id='hero',delta=-1).status_code==200
        assert command(c,h,p,revision=4,operation='advance').status_code==200
        assert command(c,h,p,revision=5,operation='advance').status_code==200
        assert state(c,h,p)['combat']['round']==2
        assert c.get(p,headers=v).status_code==401
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
    with client(settings) as c:
        assert sheet(c,h,p,'hero')['conditions']==['Preso']
        assert sheet(c,h,p,'hero')['hero_points']==1
        assert state(c,h,p)['combat']['round']==2
        assert command(c,h,p,revision=6,operation='end').status_code==200
        assert not state(c,h,p)['combat']['active']
        assert sheet(c,h,p,'hero')['hp']==3
        assert sheet(c,h,p,'hero')['conditions']==['Preso']
        assert c.post(p+'/start',headers=h,json=req(revision=7,name='Outro',participants=start['participants'])).status_code==200
        assert state(c,h,p)['combat']['round']==1 and sheet(c,h,p,'hero')['hp']==3


def test_new_actor_and_sheet_validation(tmp_path):
    settings=Settings(tmp_path/'combat.db');upgrade_database(settings)
    with client(settings) as c:
        h,v,p=setup(c)
        body=req(name='Aventureira',kind='pc',sheet=profile())
        r=c.post(p+'/actors',headers=h,json=body)
        assert r.status_code==200
        aid=r.json()['actor_id']
        assert c.post(p+'/actors',headers=h,json=body).json()['actor_id']==aid
        assert sheet(c,h,p,aid)['hp']==5
        assert c.put(p+'/sheets/'+aid,headers=h,json=profile(revision=1,hp=6)).status_code==422
        assert c.put(p+'/sheets/'+aid,headers=h,json=profile(revision=0)).status_code==409
        assert c.put(p+'/sheets/'+aid,headers=h,json=profile(revision=1,hp=4)).status_code==200
        assert sheet(c,h,p,aid)['hp']==4
        assert c.post(p+'/actors',headers=v,json=body).status_code==401
        assert c.get('/studio/combat').status_code==200 and c.get('/live/assets/combat.js').status_code==200


def test_invalid_commands_preserve_state(tmp_path):
    settings=Settings(tmp_path/'combat.db');upgrade_database(settings)
    with client(settings) as c:
        h,v,p=setup(c);init(c,h,p);before=state(c,h,p)
        for fields,code in [({'revision':1,'operation':'health','actor_id':'hero','delta':-6},409),({'revision':1,'operation':'health','actor_id':'hero','delta':1},409),({'revision':2,'operation':'advance'},409),({'revision':1,'operation':'health','actor_id':'witness','delta':-1},422),({'revision':1,'operation':'advance','delta':1},422),({'revision':1,'operation':'remove_condition','actor_id':'hero','condition':'Preso'},409)]:
            assert command(c,h,p,**fields).status_code==code
            assert state(c,h,p)==before
        assert c.put(p+'/sheets/hero',headers=h,json=profile(revision=1,hp=2)).status_code==409
        assert command(c,v,p,revision=1,operation='advance').status_code==401
        assert state(c,h,p)==before
