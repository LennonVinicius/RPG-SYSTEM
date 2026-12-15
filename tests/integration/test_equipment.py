from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def create(c,h,w,**kw):
    return c.post(w+'/equipment',headers=h,json=body(name='Espada antiga',slot='weapon',properties='+1 narrativo',history='Memórias antigas',owner_id='hero')|kw)


def equip(c,h,w,iid,**kw):
    return c.post(w+'/equipment/slot',headers=h,json=body(actor_id='hero',slot='weapon',item_id=iid)|kw)


def transfer(c,h,w,iid,**kw):
    return c.post(w+'/transfer',headers=h,json=body(kind='theft',source='hero',destination='merchant',item=iid,quantity=1,success=True,witnesses=[])|kw)


def test_unique_equipment_ownership_and_hidden_transfer(tmp_path):
    s=Settings(tmp_path/'equipment.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/equipment'
        b=body(name='Espada antiga',slot='weapon',properties='+1',history='Memórias',owner_id='hero')
        r=c.post(p,headers=h,json=b);assert r.status_code==201
        iid=r.json()['item_id']
        assert c.post(p,headers=h,json=b).json()['item_id']==iid
        assert equip(c,h,w,iid,actor_id='merchant').status_code==409
        assert equip(c,h,w,iid,slot='armor').status_code==409
        assert equip(c,h,w,iid).status_code==200
        assert c.get(p,headers=h).json()['loadout']==[{'actor_id':'hero','slot':'weapon','item_id':iid}]
        assert transfer(c,h,w,iid,quantity=2).status_code==409
        assert transfer(c,h,w,iid).status_code==200
        d=c.get(p,headers=h).json()
        assert d['loadout']==[]
        assert [r for r in d['inventory'] if r['item_id']==iid]==[{'actor_id':'merchant','item_id':iid,'quantity':1}]
        assert equip(c,h,w,iid).status_code==409
        assert equip(c,h,w,iid,actor_id='merchant').status_code==200
        r=c.post(w+'/inspect',headers=h,json=body(actor_id='hero',item=iid)).json()
        assert r['expected_quantity']==1 and r['observed_quantity']==0
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
    with client(s) as c:
        d=c.get(p,headers=h).json()
        assert d['items'][0]['history']=='Memórias'
        assert d['loadout'][0]['actor_id']=='merchant'


def test_ability_registration_and_equipment_reward(tmp_path):
    s=Settings(tmp_path/'equipment.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c);p=w+'/equipment'
        b=body(actor_id='hero',name='Passo mágico',attribute='Esperteza',weight=1,effect='Deslocamento',cost='1 PH',reference='Adaptação')
        r=c.post(p+'/abilities',headers=h,json=b);assert r.status_code==201
        assert c.post(p+'/abilities',headers=h,json=b).json()['replayed'] is True
        assert c.post(p+'/abilities',headers=h,json=b|{'weight':2}).status_code==409
        assert c.post(p+'/abilities',headers=v,json=b).status_code==401
        assert c.post(p+'/abilities',headers=h,json=b|{'request_id':str(uuid4()),'weight':-1}).status_code==422
        iid=create(c,h,w,owner_id='merchant').json()['item_id']
        assert equip(c,h,w,iid,actor_id='merchant').status_code==200
        assert c.post(w+'/rewards',headers=h,json=body(actor_id='hero',reason='Prêmio',source='merchant',item=iid,quantity=1,xp=1)).status_code==200
        d=c.get(p,headers=h).json()
        assert d['loadout']==[] and len(d['abilities'])==1
        assert equip(c,h,w,iid).status_code==200
        assert c.get(other+'/equipment',headers=h).json()['items']==[]
        assert equip(c,h,other,iid).status_code==404
        assert c.get(p,headers=v).status_code==401
        assert c.get('/studio/equipment').status_code==200 and c.get('/live/assets/equipment.js').status_code==200
