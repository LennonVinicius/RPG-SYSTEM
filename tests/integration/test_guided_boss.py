from test_guided_combat import cmd,OP,ADMIN
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database

def test_boss_phase_private_persistent_and_current_attack_locked(tmp_path):
    settings=Settings(tmp_path/'boss.db');upgrade_database(settings)
    with client(settings) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        for aid,hp in [('hero',5),('merchant',5)]:
            assert c.put(fight+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=hp,max_hp=hp)).status_code==200
        boss=dict(actor_id='merchant',attack=dict(name='Golpe inicial',test=dict(pool=1,difficulty=0,threshold=4)),phases=[
            dict(at_or_below_percent=60,name='Fúria',narration='O adversário muda de postura.',attack=dict(name='Golpe intenso',test=dict(pool=3,difficulty=1,threshold=4))),
            dict(at_or_below_percent=20,name='SECRET_PHASE',narration='SECRET_NARRATION',attack=dict(name='SECRET_ATTACK',test=dict(pool=4,difficulty=1,threshold=4)))])
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True,combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado',bosses=[boss]))
        assert c.put(ADMIN,headers=h,json=cfg|{'combat_access':cfg['combat_access']|{'bosses':[boss|{'phases':boss['phases'][::-1]}]}}).status_code==422
        assert c.put(ADMIN,headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        d=c.get(OP,headers=op).json()
        assert 'SECRET_' not in str(d) and 'Fúria' not in str(d)
        b=cmd(revision=1,attacker_id='hero',target_id='merchant',attack=dict(pool=2,initial=[6,6],difficulty=0),extra_damage=1)
        r=c.post(OP+'/attack',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['boss_phase']==dict(actor_id='merchant',name='Fúria',narration='O adversário muda de postura.')
        assert r.json()['damage']==2 and 'hp_after' not in r.json() and 'threshold' not in str(r.json())
        assert c.post(OP+'/attack',headers=op,json=b).json()['replayed']
        assert 'O adversário muda de postura.' in str(c.get('/api/v1/operator',headers=op).json())
        d=c.post(OP+'/advance',headers=op,json=cmd(revision=2)).json()
        assert d['boss_attack']['name']=='Golpe intenso' and d['boss_attack']['test']['pool']==3
        assert 'SECRET_' not in str(d) and 'at_or_below_percent' not in str(d)
        assert c.get(OP,headers=v).status_code==401
    with client(settings) as c:
        d=c.get(OP,headers=op).json()
        assert d['boss_attack']['name']=='Golpe intenso'
        b=cmd(revision=d['revision'],attacker_id='merchant',target_id='hero',attack=dict(pool=3,initial=[4,4,1],difficulty=1))
        assert c.post(OP+'/attack',headers=op,json=b|{'attack':dict(pool=1,initial=[6],difficulty=0)}).status_code==422
        r=c.post(OP+'/attack',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['damage']==1
        assert c.post(OP+'/attack',headers=op,json=b).json()['replayed']
        d=c.get(OP,headers=op).json()
        assert d['boss_turn'] and d['boss_attack'] is None
        assert c.post(OP+'/attack',headers=op,json=b|{'revision':d['revision'],'request_id':cmd()['request_id']}).status_code==409
        # Healing after a transition never restores the previous phase.
        assert c.post(fight+'/command',headers=h,json=cmd(revision=d['revision'],operation='health',actor_id='merchant',delta=2)).status_code==200
        d=c.get(OP,headers=op).json()
        assert next(p for p in d['participants'] if p['id']=='merchant')['boss_phase']=='Fúria'
        assert 'SECRET_' not in str(d)
