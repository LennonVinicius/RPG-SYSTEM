from test_guided_movement import prepare,cmd,ADMIN
from test_world_clock import client,BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/combat'

def test_special_move_and_combined_attack_are_atomic_and_private(tmp_path):
    s=Settings(tmp_path/'special-move.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,p,q=prepare(c);fight=w+'/combat'
        assert c.put(p+'/position'+q,headers=h,json=dict(revision=3,confirmed=True,actor_id='merchant',area='b',operation='place')).status_code==200
        for aid in ['hero','merchant']:
            assert c.put(fight+'/sheets/'+aid,headers=h,json=dict(revision=0,hp=5,max_hp=5,hero_points=2 if aid=='hero' else 0)).status_code==200
        aid=c.post(w+'/equipment/abilities',headers=h,json=cmd(actor_id='hero',name='Passo de ensaio',attribute='Esperteza',weight=1,effect='Deslocamento aprovado',cost='1 PH')).json()['ability_id']
        iid=c.post(w+'/equipment',headers=h,json=cmd(owner_id='hero',name='Foco de ensaio',slot='weapon',properties='',history='')).json()['item_id']
        cfg=c.get(ADMIN+'/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        test=dict(pool=2,difficulty=1,threshold=4)
        rule=dict(actor_id='hero',ability_id=aid,range_areas=1,required_equipment=iid,combine_attack=True)
        cfg.update(world_id=w.rsplit('/',1)[1],confirmed=True,combat_access=dict(npcs=['merchant'],defeat_condition='Derrotado',movement=[rule],offensive=[dict(actor_id='hero',ability_id=aid,test=test)]))
        assert c.put(ADMIN,headers=h,json=cfg).status_code==200
        assert c.post(fight+'/start',headers=h,json=cmd(revision=0,name='Ensaio',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        assert c.get(OP,headers=op).json()['movement_options']==[]
        assert c.post(w+'/equipment/slot',headers=h,json=cmd(actor_id='hero',slot='weapon',item_id=iid)).status_code==200
        d=c.get(OP,headers=op).json()
        m=d['movement_options'][0]
        assert m['destination']=='b' and len(d['movement_options'])==1
        assert 'SECRET_ROOM' not in str(d) and iid not in str(d)
        b=cmd(revision=1,attacker_id='hero',target_id='merchant',ability_id=aid,attack={**test,'initial':[4,1]})
        assert c.post(OP+'/attack',headers=op,json=b).status_code==422
        assert c.put(p+'/position'+q,headers=h,json=dict(revision=4,confirmed=True,actor_id='hero',area='a',operation='place')).status_code==200
        assert c.post(OP+'/attack',headers=op,json=b|{'movement_id':m['id']}).status_code==409
        assert c.get(p+q,headers=h).json()['positions']['hero']=='a'
        m=c.get(OP,headers=op).json()['movement_options'][0]
        b=b|{'movement_id':m['id']}
        assert c.post(OP+'/attack',headers=v,json=b).status_code==401
        r=c.post(OP+'/attack',headers=op,json=b);assert r.status_code==200,r.text
        assert not r.json()['success'] and r.json()['movement']['destination']=='b'
        assert c.post(OP+'/attack',headers=op,json=b).json()['replayed']
        assert c.get(p+q,headers=h).json()['positions']['hero']=='b'
        d=c.get(OP,headers=op).json()
        assert d['movement_options']==[]
        assert next(x for x in d['participants'] if x['id']=='hero')['sheet']['hero_points']==1
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=2)).status_code==200
        assert c.post(OP+'/advance',headers=op,json=cmd(revision=3)).status_code==200
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        m=d['movement_options'][0]
        assert m['destination']=='a'
        assert d['offensive_options']==[]
        body=cmd(revision=4,movement_id=m['id'])
        r=c.post(OP+'/special-move',headers=op,json=body);assert r.status_code==200,r.text
        assert r.json()['hero_points']==0
        assert c.post(OP+'/special-move',headers=op,json=body).json()['replayed']
        assert c.get(p+q,headers=h).json()['positions']['hero']=='a'
        assert c.get(OP,headers=op).json()['movement_options']==[]
