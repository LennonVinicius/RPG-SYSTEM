from uuid import uuid4
from test_world_clock import client, setup
from backend.core.config import Settings
from backend.core.database import upgrade_database


def confirmed(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_hero_bonus_recovery_activation_and_turn_limit(tmp_path):
    s=Settings(tmp_path/'hero.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/combat'
        for aid,hp,ph in [('hero',2,4),('merchant',5,0)]:
            assert c.put(p+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=hp,max_hp=5,hero_points=ph)).status_code==200
        ability=c.post(w+'/equipment/abilities',headers=h,json=confirmed(actor_id='hero',name='Passo mágico',attribute='Esperteza',weight=1,effect='Deslocamento',cost='1 PH')).json()['ability_id']
        assert c.post(p+'/start',headers=h,json=confirmed(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        b=dict(revision=1,attacker_id='hero',target_id='merchant',attack=dict(pool=4,initial=[1,2,4,5],difficulty=0),attack_base_pool=2)
        assert c.post(p+'/attack-preview',headers=h,json=b|{'attack_base_pool':1}).status_code==422
        before=c.get(p,headers=h).json()
        assert c.post(p+'/attack-preview',headers=h,json=b).status_code==200
        assert c.get(p,headers=h).json()==before
        attack=confirmed(**b)
        assert c.post(p+'/attack',headers=h,json=attack).status_code==200
        assert c.post(p+'/attack',headers=h,json=attack).json()['replayed']
        assert c.post(p+'/attack-preview',headers=h,json=b|{'revision':2}).status_code==409
        recover=confirmed(revision=2,actor_id='hero',use='recover')
        r=c.post(p+'/hero',headers=h,json=recover)
        assert r.status_code==200 and r.json()['hp']==4 and r.json()['hero_points']==2
        assert c.post(p+'/hero',headers=h,json=recover).json()['replayed']
        assert c.post(p+'/hero',headers=h,json=confirmed(revision=3,actor_id='hero',use='recover')).status_code==409
        activate=confirmed(revision=3,actor_id='hero',use='activate',ability_id=ability)
        assert c.post(p+'/hero',headers=v,json=activate).status_code==401
        r=c.post(p+'/hero',headers=h,json=activate)
        assert r.status_code==200 and r.json()['hero_points']==1
        assert c.post(p+'/command',headers=h,json=confirmed(revision=4,operation='advance')).status_code==200
        r=c.post(p+'/hero',headers=h,json=confirmed(revision=5,actor_id='hero',use='recover'))
        assert r.status_code==200 and r.json()['hp']==5 and r.json()['hero_points']==0
        assert c.post(p+'/hero',headers=h,json=confirmed(revision=6,actor_id='hero',use='activate',ability_id=ability)).status_code==409
    with client(s) as c:
        d=c.get(p,headers=h).json()
        assert next(a for a in d['actors'] if a['id']=='hero')['sheet']['hero_points']==0


def test_hero_defense_cost_on_failed_attack_and_npc_rejection(tmp_path):
    s=Settings(tmp_path/'hero.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/combat'
        for aid in ['hero','merchant']:
            assert c.put(p+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=5,max_hp=5,hero_points=1)).status_code==200
        assert c.post(p+'/start',headers=h,json=confirmed(revision=0,name='Encontro',participants=[dict(actor_id='merchant',initiative=2),dict(actor_id='hero',initiative=1)])).status_code==200
        b=dict(revision=1,attacker_id='merchant',target_id='hero',attack=dict(pool=3,initial=[1,2,4],difficulty=0),reaction=dict(pool=3,initial=[4,5,6],difficulty=0),reaction_base_pool=1)
        assert c.post(p+'/attack-preview',headers=h,json=b|{'attack_base_pool':1}).status_code==422
        r=c.post(p+'/attack',headers=h,json=confirmed(**b))
        assert r.status_code==200 and r.json()['damage']==0
        d=c.get(p,headers=h).json()
        hero=next(a for a in d['actors'] if a['id']=='hero')['sheet']
        assert hero['hp']==5 and hero['hero_points']==0
