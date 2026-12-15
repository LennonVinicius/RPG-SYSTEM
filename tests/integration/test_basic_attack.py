from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def confirmed(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def roll(faces,difficulty=0):
    return dict(pool=len(faces),initial=faces,difficulty=difficulty)


def test_attack_damage_zero_health_defeat_and_replay(tmp_path):
    s=Settings(tmp_path/'attack.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/combat'
        for aid,hp in [('hero',5),('merchant',2)]:
            assert c.put(p+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=hp,max_hp=hp)).status_code==200
        assert c.post(p+'/start',headers=h,json=confirmed(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        b=dict(revision=1,attacker_id='hero',target_id='merchant',attack=roll([4,6,6]),reaction=roll([4]),extra_damage=1)
        before=c.get(p,headers=h).json()
        assert c.post(p+'/attack-preview',headers=h,json=b).json()['hp_after']==0
        assert c.get(p,headers=h).json()==before
        assert c.post(p+'/attack-preview',headers=v,json=b).status_code==401
        assert c.post(p+'/attack-preview',headers=h,json=b|{'extra_damage':3}).status_code==422
        first=confirmed(**b)
        r=c.post(p+'/attack',headers=h,json=first);assert r.status_code==200,r.text
        assert r.json()['damage']==2 and not r.json()['defeat_required']
        assert c.post(p+'/attack',headers=h,json=first).json()['replayed']
        assert c.post(p+'/attack',headers=h,json=confirmed(**b)).status_code==409
        b.update(revision=2,extra_damage=0)
        assert c.post(p+'/attack',headers=h,json=confirmed(**b)).status_code==422
        r=c.post(p+'/attack',headers=h,json=confirmed(**b,defeat_condition='Inconsciente'))
        assert r.status_code==200 and r.json()['defeat_required']
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
    with client(s) as c:
        d=c.get(p,headers=h).json()
        target=next(a for a in d['actors'] if a['id']=='merchant')
        assert target['sheet']['hp']==0 and target['sheet']['conditions']==['Inconsciente']
        assert d['combat']['revision']==3
