from uuid import uuid4

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = '/api/v1/director'
W = BASE + '/worlds'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def auth(c):
    s = c.post(BASE + '/sessions', json={}).json()
    return ({'Authorization': 'Bearer ' + s['master_token']}, {'Authorization': 'Bearer ' + s['viewers']['tv']})


def make(c,h):
    r=c.post(W,headers=h,json={'name':'Teste'})
    assert r.status_code==201
    return W+'/'+r.json()['id']


def action(**changes):
    return dict(request_id=str(uuid4()),kind='theft',source='merchant',destination='hero',item='coin',quantity=30,success=True,witnesses=[],confirmed=True) | changes


def stock(c,h,path):
    return {(r['actor_id'],r['item_id']):r['quantity'] for r in c.get(path,headers=h).json()['inventory']}


def test_hidden_theft_persists_and_does_not_update_victim_knowledge(tmp_path):
    s=Settings(tmp_path/'world.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,_=auth(c);path=make(c,h)
        before=c.get(path+'/knowledge/merchant',headers=h).json()
        body=action()
        r=c.post(path+'/transfer',headers=h,json=body)
        assert r.status_code==200 and r.json()['sequence']==1
        assert stock(c,h,path)['merchant','coin']==70
        assert stock(c,h,path)['hero','coin']==50
        assert c.get(path+'/knowledge/merchant',headers=h).json()==before
        assert c.get(path+'/knowledge/witness',headers=h).json()['observations']==[]
        assert len(c.get(path+'/knowledge/hero',headers=h).json()['observations'])==1
        assert c.post(path+'/transfer',headers=h,json=body).json()['replayed'] is True
        assert c.post(path+'/transfer',headers=h,json=body|{'quantity':31}).status_code==409
    with client(s) as c:
        h,_=auth(c)
        assert stock(c,h,path)['merchant','coin']==70
        assert len(c.get(path,headers=h).json()['events'])==1
        assert c.get(path+'/knowledge/merchant',headers=h).json()==before


def test_observed_failure_and_gift(tmp_path):
    s=Settings(tmp_path/'world.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,_=auth(c);path=make(c,h)
        original=stock(c,h,path)
        r=c.post(path+'/transfer',headers=h,json=action(success=False,witnesses=['witness']))
        assert r.status_code==200 and stock(c,h,path)==original
        assert 'falhou' in c.get(path+'/knowledge/witness',headers=h).json()['observations'][0]
        assert not c.get(path+'/knowledge/merchant',headers=h).json()['observations']
        assert c.post(path+'/transfer',headers=h,json=action(kind='gift',item='map',quantity=1)).status_code==200
        assert stock(c,h,path)['hero','map']==1
        assert stock(c,h,path)['merchant','map']==0
        assert len(c.get(path+'/knowledge/merchant',headers=h).json()['observations'])==1
        assert len(c.get(path+'/knowledge/hero',headers=h).json()['observations'])==2


def test_no_overdraw_permissions_or_cross_world_effect(tmp_path):
    s=Settings(tmp_path/'world.sqlite3');upgrade_database(s)
    with client(s) as c:
        h,viewer=auth(c);a,b=make(c,h),make(c,h)
        before=stock(c,h,a)
        for body,code in [(action(quantity=101),409),(action(quantity=-1),422),(action(witnesses=['missing']),404),(action(source='hero',destination='hero'),422),(action(confirmed=False),422)]:
            assert c.post(a+'/transfer',headers=h,json=body).status_code==code
        assert stock(c,h,a)==before and not c.get(a,headers=h).json()['events']
        assert c.get(a,headers=viewer).status_code==401
        assert c.get(a+'/knowledge/merchant',headers=viewer).status_code==401
        assert c.post(a+'/transfer',headers=viewer,json=action()).status_code==401
        assert c.post(a+'/transfer',headers=h,json=action()).status_code==200
        assert stock(c,h,b)==before
        assert c.get(b+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert c.get('/studio/world').status_code==200
        assert c.get('/live/assets/world.js').status_code==200
