from uuid import uuid4
from test_world_clock import client, setup
from backend.core.config import Settings
from backend.core.database import upgrade_database


def confirmed(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def start(c,h,w):
    p=w+'/combat'
    for aid in ['hero','merchant']:
        assert c.put(p+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=5,max_hp=5,conditions=['Permanente'])).status_code==200
    assert c.post(p+'/start',headers=h,json=confirmed(revision=0,name='Teste',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
    return p


def test_condition_ticks_target_turn_and_survives_restart(tmp_path):
    s=Settings(tmp_path/'timed.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=start(c,h,w)
        b=confirmed(revision=1,actor_id='merchant',condition='Preso',duration='turns',turns=1)
        assert c.post(p+'/timed-condition',headers=v,json=b).status_code==401
        assert c.post(p+'/timed-condition',headers=h,json=b).status_code==200
        assert c.post(p+'/timed-condition',headers=h,json=b).json()['replayed']
        assert c.post(p+'/command',headers=h,json=confirmed(revision=2,operation='advance')).status_code==200
        d=c.get(p,headers=h).json()
        assert d['combat']['timed_conditions'][0]['remaining_turns']==1
    with client(s) as c:
        advance=confirmed(revision=3,operation='advance')
        r=c.post(p+'/command',headers=h,json=advance)
        assert r.status_code==200 and r.json()['expired_conditions']==[{'actor_id':'merchant','condition':'Preso'}]
        assert c.post(p+'/command',headers=h,json=advance).json()['replayed']
        d=c.get(p,headers=h).json()
        assert not d['combat'].get('timed_conditions')
        assert next(a for a in d['actors'] if a['id']=='merchant')['sheet']['conditions']==['Permanente']


def test_early_removal_and_combat_end_preserve_other_conditions(tmp_path):
    s=Settings(tmp_path/'timed.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=start(c,h,w)
        b=confirmed(revision=1,actor_id='hero',condition='Lento',duration='combat_end')
        assert c.post(p+'/timed-condition',headers=h,json=b|{'turns':1}).status_code==422
        assert c.post(p+'/timed-condition',headers=h,json=b).status_code==200
        assert c.post(p+'/timed-condition',headers=h,json=confirmed(revision=2,actor_id='hero',condition='Lento',duration='combat_end')).status_code==409
        assert c.post(p+'/command',headers=h,json=confirmed(revision=2,actor_id='hero',operation='remove_condition',condition='Lento')).status_code==200
        assert c.post(p+'/command',headers=h,json=confirmed(revision=3,actor_id='hero',operation='add_condition',condition='Lento')).status_code==200
        assert c.post(p+'/timed-condition',headers=h,json=confirmed(revision=4,actor_id='hero',condition='Preso',duration='turns',turns=3)).status_code==200
        r=c.post(p+'/command',headers=h,json=confirmed(revision=5,operation='end'))
        assert r.status_code==200 and r.json()['expired_conditions']==[{'actor_id':'hero','condition':'Preso'}]
        d=c.get(p,headers=h).json()
        assert next(a for a in d['actors'] if a['id']=='hero')['sheet']['conditions']==['Permanente','Lento']
        assert not d['combat'].get('timed_conditions')
