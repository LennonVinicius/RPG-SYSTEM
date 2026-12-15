from test_world_clock import client,setup,BASE
from test_operator import issue
from test_guided_combat import cmd
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/combat'


def test_recovery_and_authorized_heal_share_hero_ledger(tmp_path):
    s=Settings(tmp_path/'hero.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        ally=c.post(fight+'/actors',headers=h,json=cmd(name='Aliado',kind='pc',sheet=dict(hp=1,max_hp=5))).json()['actor_id']
        assert c.put(fight+'/sheets/hero',headers=h,json=dict(revision=0,hp=1,max_hp=5,hero_points=4)).status_code==200
        assert c.put(fight+'/sheets/merchant',headers=h,json=dict(revision=0,hp=3,max_hp=5)).status_code==200
        aid=c.post(w+'/equipment/abilities',headers=h,json=cmd(actor_id='hero',name='Cura teste',attribute='Teimosia',weight=1,effect='Cura de ensaio',cost='1 PH')).json()['ability_id']
        test=dict(pool=2,difficulty=1,threshold=4)
        rule=dict(actor_id='hero',ability_id=aid,amount=3,target='party',test=test)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero',ally],context='Público',combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado',healing=[rule]),confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Privado',participants=[dict(actor_id='hero',initiative=3),dict(actor_id=ally,initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        d=c.get(OP,headers=op).json()
        assert len(d['hero_options'])==2
        assert c.get(OP,headers=v).status_code==401
        recover=cmd(revision=1,actor_id='hero',target_id='hero',use='recover')
        r=c.post(OP+'/hero',headers=op,json=recover);assert r.status_code==200,r.text
        assert r.json()['recovered']==2 and r.json()['hero_points']==3
        assert c.post(OP+'/hero',headers=op,json=recover).json()['replayed']
        assert c.post(fight+'/hero',headers=h,json=cmd(revision=2,actor_id='hero',use='recover')).status_code==409
        b=cmd(revision=2,actor_id='hero',target_id=ally,use='activate',ability_id=aid,roll={**test,'initial':[4,6]})
        assert c.post(OP+'/hero',headers=op,json=b|{'target_id':'merchant'}).status_code==403
        assert c.post(OP+'/hero',headers=op,json=b|{'roll':{**test,'difficulty':0,'initial':[4,6]}}).status_code==422
        r=c.post(OP+'/hero',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['recovered']==3 and r.json()['target_hp']==4 and r.json()['hero_points']==2
        assert c.post(OP+'/hero',headers=op,json=b).json()['replayed']
        assert c.post(fight+'/hero',headers=h,json=cmd(revision=3,actor_id='hero',use='activate',ability_id=aid)).status_code==409
        assert c.get(BASE+'/displays',headers=h).json()['projector']['revision']==0
        assert c.get('/api/v1/operator',headers=op).json()['handoff']['targets']==['tv']
        for rev in (3,4,5):
            assert c.post(OP+'/advance',headers=op,json=cmd(revision=rev)).status_code==200
        fail=cmd(revision=6,actor_id='hero',target_id=ally,use='activate',ability_id=aid,roll={**test,'initial':[1,4]})
        r=c.post(OP+'/hero',headers=op,json=fail);assert r.status_code==200,r.text
        assert not r.json()['success'] and r.json()['recovered']==0 and r.json()['target_hp']==4 and r.json()['hero_points']==1
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        assert next(x for x in d['participants'] if x['id']==ally)['sheet']['hp']==4
        assert next(x for x in d['participants'] if x['id']=='hero')['sheet']['hero_points']==1


def test_blocked_hero_use_and_unapproved_ability(tmp_path):
    s=Settings(tmp_path/'blocked.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        assert c.put(fight+'/sheets/hero',headers=h,json=dict(revision=0,hp=1,max_hp=5,hero_points=2,conditions=['Para baixo'])).status_code==200
        assert c.put(fight+'/sheets/merchant',headers=h,json=dict(revision=0,hp=5,max_hp=5)).status_code==200
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado'),confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        assert c.get(OP,headers=op).json()['hero_options']==[]
        b=cmd(revision=1,actor_id='hero',target_id='hero',use='recover')
        assert c.post(OP+'/hero',headers=op,json=b).status_code==409
        assert c.post(OP+'/hero',headers=op,json=b|{'use':'activate','ability_id':'missing'}).status_code==409
        assert c.get(fight,headers=h).json()['combat']['revision']==1


def test_authorized_condition_ability_uses_shared_ledger_and_expires(tmp_path):
    s=Settings(tmp_path/'condition-ability.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        assert c.put(fight+'/sheets/hero',headers=h,json=dict(revision=0,hp=3,max_hp=5,hero_points=3)).status_code==200
        assert c.put(fight+'/sheets/merchant',headers=h,json=dict(revision=0,hp=5,max_hp=5)).status_code==200
        aid=c.post(w+'/equipment/abilities',headers=h,json=cmd(actor_id='hero',name='Vínculo de ensaio',attribute='Teimosia',weight=1,effect='Condição temporária',cost='1 PH')).json()['ability_id']
        test=dict(pool=2,difficulty=1,threshold=4)
        rule=dict(actor_id='hero',ability_id=aid,condition='Imobilizado',target='enemy',duration='turns',turns=1,test=test)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado',conditions=[rule]),confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg|{'combat_access':cfg['combat_access']|{'conditions':[rule|{'condition':'Derrotado'}]}}).status_code==422
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        d=c.get(OP,headers=op).json()
        option=next(x for x in d['hero_options'] if x['ability_id']==aid)
        assert option['targets']==['merchant'] and option['condition']=='Imobilizado'
        assert 'sheet' not in next(x for x in d['participants'] if x['id']=='merchant')
        b=cmd(revision=1,actor_id='hero',target_id='merchant',use='activate',ability_id=aid,roll={**test,'initial':[4,4]})
        assert c.post(OP+'/hero',headers=v,json=b).status_code==401
        assert c.post(OP+'/hero',headers=op,json=b|{'target_id':'witness'}).status_code==403
        assert c.post(OP+'/hero',headers=op,json=b|{'roll':{**test,'difficulty':0,'initial':[4,4]}}).status_code==422
        r=c.post(OP+'/hero',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['applied_condition']=='Imobilizado' and r.json()['hero_points']==2
        assert 'target_hp' not in r.json()
        assert c.post(OP+'/hero',headers=op,json=b).json()['replayed']
        assert c.post(fight+'/hero',headers=h,json=cmd(revision=2,actor_id='hero',use='activate',ability_id=aid)).status_code==409
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=2)).status_code==200
    with client(s) as c:
        d=c.get(OP,headers=op).json();assert d['turn']=='merchant'
        r=c.post(OP+'/advance',headers=op,json=cmd(revision=d['revision']));assert r.status_code==200,r.text
        d=r.json();assert d['turn']=='hero'
        assert c.get(fight,headers=h).json()['combat'].get('timed_conditions',[])==[]
        fail=cmd(revision=d['revision'],actor_id='hero',target_id='merchant',use='activate',ability_id=aid,roll={**test,'initial':[1,4]})
        r=c.post(OP+'/hero',headers=op,json=fail);assert r.status_code==200,r.text
        assert not r.json()['success'] and r.json()['applied_condition'] is None and r.json()['hero_points']==1
        assert c.get(fight,headers=h).json()['combat'].get('timed_conditions',[])==[]


def test_offensive_ability_validates_dice_and_combined_hero_cost(tmp_path):
    s=Settings(tmp_path/'offensive.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        assert c.put(fight+'/sheets/hero',headers=h,json=dict(revision=0,hp=5,max_hp=5,hero_points=2)).status_code==200
        assert c.put(fight+'/sheets/merchant',headers=h,json=dict(revision=0,hp=5,max_hp=5)).status_code==200
        aid=c.post(w+'/equipment/abilities',headers=h,json=cmd(actor_id='hero',name='Golpe de ensaio',attribute='Confusão',weight=1,effect='Ataque de ensaio',cost='1 PH')).json()['ability_id']
        test=dict(pool=2,difficulty=1,threshold=4)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado',offensive=[dict(actor_id='hero',ability_id=aid,test=test)]),confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['offensive_options']==[dict(id=aid,name='Golpe de ensaio',test=test,targets=['merchant'])]
        b=cmd(revision=1,attacker_id='hero',target_id='merchant',ability_id=aid,attack=dict(**test,initial=[4,4]))
        assert c.post(OP+'/attack',headers=v,json=b).status_code==401
        assert c.post(OP+'/attack',headers=op,json=b|{'ability_id':'missing'}).status_code==409
        assert c.post(OP+'/attack',headers=op,json=b|{'attack':dict(pool=1,difficulty=1,threshold=4,initial=[4])}).status_code==422
        assert c.get(OP,headers=op).json()==d
        # Defence cancels the attack; activation and bonus still cost 2 PH.
        b=b|dict(attack=dict(pool=4,difficulty=1,threshold=4,initial=[4,4,1,1]),attack_base_pool=2,reaction=dict(pool=2,difficulty=0,initial=[4,4]))
        r=c.post(OP+'/attack',headers=op,json=b);assert r.status_code==200,r.text
        assert not r.json()['success'] and r.json()['damage']==0 and 'hp_after' not in r.json()
        assert c.post(OP+'/attack',headers=op,json=b).json()['replayed']
        d=c.get(OP,headers=op).json()
        assert d['offensive_options']==[]
        assert next(x for x in d['participants'] if x['id']=='hero')['sheet']['hero_points']==0
        assert c.post(OP+'/attack',headers=op,json=cmd(revision=2,attacker_id='hero',target_id='merchant',ability_id=aid,attack=dict(**test,initial=[4,4]))).status_code==409
        assert next(x for x in c.get(fight,headers=h).json()['actors'] if x['id']=='merchant')['sheet']['hp']==5
    with client(s) as c:
        assert next(x for x in c.get(OP,headers=op).json()['participants'] if x['id']=='hero')['sheet']['hero_points']==0


def test_transformation_restores_only_attributes_and_preserves_resources(tmp_path):
    s=Settings(tmp_path/'form.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);fight=w+'/combat'
        base={'Teimosia':5,'Confusão':2}
        assert c.put(fight+'/sheets/hero',headers=h,json=dict(revision=0,hp=5,max_hp=5,hero_points=2,attributes=base)).status_code==200
        assert c.put(fight+'/sheets/merchant',headers=h,json=dict(revision=0,hp=5,max_hp=5)).status_code==200
        rule=dict(actor_id='hero',name='Forma de ensaio',attributes={'Teimosia':2,'Confusão':5},hero_cost=1)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado',transformations=[rule]),confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Encontro',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['form_options'][0]['attributes']==rule['attributes']
        b=cmd(revision=1,actor_id='hero',operation='transform')
        assert c.post(OP+'/form',headers=v,json=b).status_code==401
        assert c.post(OP+'/form',headers=op,json=b|{'actor_id':'merchant'}).status_code==403
        assert c.post(OP+'/form',headers=op,json=b|{'attributes':{'Confusão':99}}).status_code==422
        r=c.post(OP+'/form',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['attributes']==rule['attributes'] and r.json()['hero_points']==1
        assert c.post(OP+'/form',headers=op,json=b).json()['replayed']
        assert c.post(OP+'/form',headers=op,json=cmd(revision=2,actor_id='hero',operation='revert')).status_code==409
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=2)).status_code==200
        assert c.post(fight+'/command',headers=h,json=cmd(revision=3,operation='health',actor_id='hero',delta=-2)).status_code==200
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=4)).status_code==200
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        assert d['form_options'][0]['operation']=='revert'
        assert next(x for x in d['participants'] if x['id']=='hero')['form']['attributes']==rule['attributes']
        r=c.post(OP+'/form',headers=op,json=cmd(revision=5,actor_id='hero',operation='revert'));assert r.status_code==200,r.text
        assert r.json()['attributes']==base and r.json()['hero_points']==1
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=6)).status_code==200
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=7)).status_code==200
        r=c.post(OP+'/form',headers=op,json=cmd(revision=8,actor_id='hero',operation='transform'));assert r.status_code==200,r.text
        assert c.post(fight+'/command',headers=h,json=cmd(revision=9,operation='end')).status_code==200
        s2=next(x for x in c.get(fight,headers=h).json()['actors'] if x['id']=='hero')['sheet']
        assert s2['attributes']==base and s2['hp']==3 and s2['hero_points']==0
        assert c.get(OP,headers=op).json()['form_options']==[]
