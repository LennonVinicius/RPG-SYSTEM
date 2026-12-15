from uuid import uuid4
from test_world_clock import client,setup
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_group_preview_and_history(tmp_path):
    s=Settings(tmp_path/'group.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/group-test'
        b=dict(title='Busca conjunta',mode='cooperate',difficulty=2,participants=['hero','merchant'],rolls=[dict(pool=1,initial=[4],difficulty=0),dict(pool=3,initial=[4,5,6],difficulty=0)])
        before=c.get(w,headers=h).json()
        assert c.post(p+'/preview',headers=h,json=b).json()['success']
        assert c.get(w,headers=h).json()==before
        assert c.post(p+'/preview',headers=v,json=b).status_code==401
        assert c.post(p+'/preview',headers=h,json=b|{'participants':['hero','hero']}).status_code==422
        b.update(request_id=str(uuid4()),confirmed=True)
        assert c.post(p,headers=h,json=b).status_code==200
        assert c.post(p,headers=h,json=b).json()['replayed']
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]


def test_reroll_and_bonus_atomic(tmp_path):
    s=Settings(tmp_path/'reroll.db');upgrade_database(s)
    def confirm(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw
    with client(s) as c:
        h,v,w=setup(c);p=w+'/combat'
        for aid in ['hero','merchant']:
            assert c.put(p+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=5,max_hp=5,hero_points=2)).status_code==200
        assert c.post(p+'/start',headers=h,json=confirm(revision=0,name='Teste',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        b=dict(revision=1,attacker_id='hero',target_id='merchant',attack=dict(pool=4,initial=[6,4,1,1],difficulty=0),attack_base_pool=2,attack_reroll=dict(original=[1,4,1,1],indices=[0]))
        assert c.post(p+'/attack-preview',headers=h,json=b|{'attack_reroll':dict(original=[1,4,1,1],indices=[1])}).status_code==422
        b=confirm(**b)
        assert c.post(p+'/attack',headers=h,json=b).status_code==200
        assert c.post(p+'/attack',headers=h,json=b).json()['replayed']
        d=c.get(p,headers=h).json()
        assert next(a for a in d['actors'] if a['id']=='hero')['sheet']['hero_points']==0
        assert set(d['combat']['hero_uses']['hero'])=={'add_dice','reroll'}
