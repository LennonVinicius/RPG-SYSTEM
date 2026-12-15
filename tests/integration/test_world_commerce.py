from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app

BASE = '/api/v1/director'
W = BASE + '/worlds'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def setup(c):
    s = c.post(BASE + '/sessions', json={}).json()
    h = {'Authorization': 'Bearer ' + s['master_token']}
    viewer = {'Authorization': 'Bearer ' + s['viewers']['tv']}
    path = W + '/' + c.post(W, headers=h, json={'name': 'Mercado'}).json()['id']
    return h, viewer, path


def body(**kw):
    return {'request_id': str(uuid4()), 'confirmed': True} | kw


def purchase(**kw):
    return body(buyer='hero', seller='merchant', item='map', quantity=1, unit_price=15, witnesses=[]) | kw


def theft(**kw):
    return body(kind='theft', source='merchant', destination='hero', item='coin', quantity=30, success=True, witnesses=[]) | kw


def stock(c,h,path):
    return {(r['actor_id'], r['item_id']): r['quantity'] for r in c.get(path,headers=h).json()['inventory']}


def knowledge(c,h,path,aid):
    return c.get(path+'/knowledge/'+aid,headers=h).json()['observations']


def test_purchase_atomic_and_idempotent(tmp_path):
    s=Settings(tmp_path/'world.db'); upgrade_database(s)
    with client(s) as c:
        h,viewer,path=setup(c)
        b=purchase()
        assert c.post(path+'/purchase',headers=h,json=b).json()=={'sequence':1,'replayed':False,'success':True,'total':15}
        q=stock(c,h,path)
        assert q['hero','coin']==5 and q['merchant','coin']==115
        assert q['hero','map']==1 and q['merchant','map']==0
        assert c.post(path+'/purchase',headers=h,json=b).json()['replayed'] is True
        assert c.post(path+'/purchase',headers=h,json=b|{'unit_price':14}).status_code==409
        assert stock(c,h,path)==q
        assert len(knowledge(c,h,path,'merchant'))==1
        assert len(knowledge(c,h,path,'hero'))==1
        assert knowledge(c,h,path,'witness')==[]
        assert c.post(path+'/purchase',headers=viewer,json=purchase()).status_code==401
    with client(s) as c:
        assert stock(c,h,path)==q


def test_purchase_failures_rollback_both_legs(tmp_path):
    s=Settings(tmp_path/'world.db'); upgrade_database(s)
    with client(s) as c:
        h,_,path=setup(c); initial=stock(c,h,path)
        for b,code in [(purchase(quantity=2,unit_price=1),409),(purchase(unit_price=21),409),(purchase(item='coin'),422),(purchase(unit_price=0),422),(purchase(witnesses=['missing']),404),(purchase(confirmed=False),422)]:
            assert c.post(path+'/purchase',headers=h,json=b).status_code==code
            assert stock(c,h,path)==initial
            assert not c.get(path,headers=h).json()['events']


def test_inspection_detects_hidden_loss_without_blame(tmp_path):
    s=Settings(tmp_path/'world.db'); upgrade_database(s)
    with client(s) as c:
        h,viewer,path=setup(c)
        assert c.post(path+'/transfer',headers=h,json=theft()).status_code==200
        assert not knowledge(c,h,path,'merchant')
        assert c.post(path+'/purchase',headers=h,json=purchase()).status_code==200
        before=stock(c,h,path)
        b=body(actor_id='merchant',item='coin')
        expected={'observed_quantity':85,'expected_quantity':115,'difference':-30}
        r=c.post(path+'/inspect',headers=h,json=b)
        assert r.json()=={'sequence':3,'replayed':False,**expected}
        observation=knowledge(c,h,path,'merchant')[-1]
        assert 'Diferença de -30' in observation and 'não identifica sua causa' in observation
        assert 'Viajante' not in observation and 'furt' not in observation
        assert not knowledge(c,h,path,'witness')
        assert stock(c,h,path)==before
        assert c.post(path+'/inspect',headers=h,json=b).json()=={'sequence':3,'replayed':True,**expected}
        assert c.post(path+'/inspect',headers=h,json=b|{'item':'map'}).status_code==409
        assert c.post(path+'/inspect',headers=h,json=body(actor_id='merchant',item='coin')).json()['difference']==0
        assert c.post(path+'/inspect',headers=viewer,json=b).status_code==401
        assert c.post(path+'/purchase',headers=h,json=purchase(request_id=b['request_id'])).status_code==409


def test_seen_theft_and_later_gift_adjust_expected_quantity(tmp_path):
    s=Settings(tmp_path/'world.db'); upgrade_database(s)
    with client(s) as c:
        h,_,path=setup(c)
        assert c.post(path+'/transfer',headers=h,json=theft(witnesses=['merchant'])).status_code==200
        assert c.post(path+'/transfer',headers=h,json=theft(kind='gift',source='hero',destination='merchant',quantity=5)).status_code==200
        r=c.post(path+'/inspect',headers=h,json=body(actor_id='merchant',item='coin'))
        assert r.json()['observed_quantity']==75 and r.json()['expected_quantity']==75
        assert r.json()['difference']==0


def test_competing_purchases_do_not_double_sell(tmp_path):
    s=Settings(tmp_path/'world.db'); upgrade_database(s)
    with client(s) as c:
        h,_,path=setup(c)
        orders=[purchase(unit_price=1),purchase(unit_price=1)]
        def buy(order):
            with client(s) as worker:
                return worker.post(path+'/purchase',headers=h,json=order).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(buy,orders))
        assert results.count(200)==1
        assert all(code in (200,409,503) for code in results)
        loser=orders[next(i for i,code in enumerate(results) if code!=200)]
        assert buy(loser)==409
        q=stock(c,h,path)
        assert q['merchant','map']==0 and q['hero','map']==1
        assert q['merchant','coin']==101 and q['hero','coin']==19
        assert len(c.get(path,headers=h).json()['events'])==1
