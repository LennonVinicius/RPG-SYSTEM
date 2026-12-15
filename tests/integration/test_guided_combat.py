from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from test_guided_movement import prepare
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/combat'
ADMIN=BASE+'/guided'


def cmd(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_restricted_attack_preserves_floor_and_hides_npc_health(tmp_path):
    s=Settings(tmp_path/'combat.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,p,q=prepare(c);fight=w+'/combat'
        cfg=c.get(ADMIN+'/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.get(OP,headers=op).status_code==403
        cfg.update(world_id=w.rsplit('/',1)[1],confirmed=True,combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado'))
        assert c.put(ADMIN,headers=h,json=cfg).status_code==200
        for aid,hp,ph in [('hero',5,2),('merchant',3,0)]:
            assert c.put(fight+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=hp,max_hp=hp,hero_points=ph,attributes={'Teimosia':5})).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Privado',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        d=c.get('/api/v1/operator/campaign',headers=op).json()
        assert c.post('/api/v1/operator/campaign/map',headers=op,json=dict(token=d['exploration']['token'],target='projector',confirmed=True)).status_code==200
        before=c.get(BASE+'/displays',headers=h).json()['projector']
        state=c.get(OP,headers=op).json()
        npc=next(x for x in state['participants'] if x['id']=='merchant')
        assert npc==dict(id='merchant',kind='npc',name='Mercador')
        assert 'Privado' not in str(state) and 'Teimosia' not in str(state)
        assert c.get(OP,headers=h).status_code==401
        assert c.get(OP,headers=v).status_code==401
        b=cmd(revision=1,attacker_id='hero',target_id='merchant',attack=dict(pool=3,initial=[4,6,6],difficulty=0),attack_base_pool=1,extra_damage=1)
        r=c.post(OP+'/attack',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['damage']==2 and not r.json()['defeat_required'] and 'hp_after' not in r.json()
        assert c.post(OP+'/attack',headers=op,json=b).json()['replayed']
        assert c.post(OP+'/attack',headers=op,json=cmd(**{k:v for k,v in b.items() if k not in ('request_id','confirmed')})).status_code==409
        d=c.get(fight,headers=h).json()
        assert next(a for a in d['actors'] if a['id']=='merchant')['sheet']['hp']==1
        assert next(a for a in d['actors'] if a['id']=='hero')['sheet']['hero_points']==1
        handoff=c.get('/api/v1/operator',headers=op).json()
        assert handoff['handoff']['targets']==['tv']
        assert c.post('/api/v1/operator/publish',headers=op,json=dict(revision=handoff['revision'],target='tv',confirmed=True)).status_code==200
        assert c.get(BASE+'/displays',headers=h).json()['projector']==before
        r=c.post(OP+'/advance',headers=op,json=cmd(revision=2))
        assert r.status_code==200 and r.json()['turn']=='merchant'
    with client(s) as c:
        assert c.get(OP,headers=op).json()['turn']=='merchant'


def test_hidden_participant_cannot_be_targeted_or_advanced(tmp_path):
    s=Settings(tmp_path/'combat.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Contexto público',combat_access=dict(npcs=[],defeat_condition='Derrotado'),confirmed=True)
        assert c.put(ADMIN,headers=h,json=cfg).status_code==200
        for aid in ['hero','merchant']:
            assert c.put(fight+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=5,max_hp=5)).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Privado',participants=[dict(actor_id='merchant',initiative=2),dict(actor_id='hero',initiative=1)])).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['turn'] is None and 'merchant' not in str(d)
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=1)).status_code==403
        assert c.post(OP+'/attack',headers=op,json=cmd(revision=1,attacker_id='merchant',target_id='hero',attack=dict(pool=1,initial=[6],difficulty=0))).status_code==403
        assert c.get(fight,headers=h).json()['combat']['revision']==1
