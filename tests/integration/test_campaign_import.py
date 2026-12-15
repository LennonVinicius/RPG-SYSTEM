from copy import deepcopy
from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from test_guided_combat import cmd
from backend.core.config import Settings
from backend.core.database import upgrade_database

PATH=BASE+'/campaign-import'
OP='/api/v1/operator/campaign'


def package():
    return dict(version=1,name='Campanha de ensaio',
        actors=[dict(id='hero',name='Protagonista',kind='pc',sheet=dict(hp=4,max_hp=4,hero_points=5)),
                dict(id='scout',name='Companheiro',kind='pc'),
                dict(id='merchant',name='Artesão',kind='npc',profile=dict(name='Artesão',private_notes='PRIVATE_NPC'),beliefs=['Conheço a praça.'])],
        items=[dict(id='coin',name='Moedas'),dict(id='map',name='Carta')],
        stock=[dict(actor_id='hero',item_id='coin',quantity=7),dict(actor_id='merchant',item_id='coin',quantity=12),dict(actor_id='merchant',item_id='map',quantity=1)],
        locations=[dict(id='square',name='Praça',scene_id='bakery',layout=dict(areas=[dict(id='a',name='Entrada',x=125,y=225),dict(id='b',name='PRIVATE_AREA',x=400,y=225)],edges=[['a','b']]),positions={'hero':'a','merchant':'b'})],
        events=[dict(id='event',title='PRIVATE_EVENT',private_plan='PRIVATE_PLAN',location_id='square')],
        quests=[dict(id='quest',title='PRIVATE_QUEST',description='Uma busca',private_notes='PRIVATE_NOTE',objectives=['PRIVATE_OBJECTIVE'],prerequisite_id='event')],
        documents=[dict(id='letter',title='PRIVATE_LETTER',category='letter',sections=['PRIVATE_SECTION'],prerequisite_id='event')],
        start_minute=600,start_location='square',
        configuration=dict(actors=['hero','scout'],context='A praça está aberta.',exploration=dict(location_id='square',areas=['a']),contacts=[dict(actor_id='merchant',location_id='square')]))


def test_import_persistent_world_no_demo_seed_and_secret_boundary(tmp_path):
    s=Settings(tmp_path/'import.db');upgrade_database(s)
    with client(s) as c:
        h,v,old=setup(c);op=issue(c,h)
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=old.rsplit('/',1)[1],actors=['hero'],context='Sandbox',confirmed=True)).status_code==200
        p=package();b=cmd(package=p)
        assert c.get(PATH+'/schema',headers=op).status_code==401
        assert c.get(PATH+'/schema',headers=h).status_code==200
        assert c.post(PATH,headers=v,json=b).status_code==401
        r=c.post(PATH,headers=h,json=b);assert r.status_code==201,r.text
        data=r.json();wid=data['world_id'];w=BASE+'/worlds/'+wid
        assert data['counts']['players']==2
        assert c.post(PATH,headers=h,json=b).json()['replayed']
        assert c.post(PATH,headers=h,json=b|{'package':p|{'name':'Alterado'}}).status_code==409
        world=c.get(w,headers=h).json()
        assert {a['id'] for a in world['actors']}=={'hero','scout','merchant'}
        assert c.get(OP,headers=op).json()['context']=='Sandbox'
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        cfg=c.get(BASE+'/guided/'+wid,headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True)).status_code==200
        view=c.get(OP,headers=op).json()
        assert view['actors']==[dict(id='hero',name='Protagonista'),dict(id='scout',name='Companheiro')]
        assert 'PRIVATE_' not in str(view)
        assert view['contacts']==[dict(id='merchant',name='Artesão')]
        assert c.get('/api/v1/operator/table',headers=op).json()['quests']==[]
        assert c.get('/api/v1/operator/table',headers=op).json()['documents']==[]
        assert c.get(w+'/clock',headers=h).json()['minute']==600
        # Initial beliefs reflect the imported inventory, not the legacy demo.
        r=c.post(w+'/inspect',headers=h,json=cmd(actor_id='hero',item='coin')).json()
        assert r['expected_quantity']==r['observed_quantity']==7
        assert c.post(w+'/transfer',headers=h,json=cmd(kind='theft',source='merchant',destination='hero',item='coin',quantity=3,success=True,witnesses=[])).status_code==200
        r=c.post(w+'/inspect',headers=h,json=cmd(actor_id='merchant',item='coin')).json()
        assert r['expected_quantity']==12 and r['observed_quantity']==9 and r['difference']==-3
    with client(s) as c:
        assert c.get(OP,headers=op).json()['context']=='A praça está aberta.'
        assert c.get(w+'/quests',headers=h).json()[0]['status']=='hidden'
        assert c.get(w+'/story-events',headers=h).json()['events'][0]['status']=='pending'
        assert c.get(w+'/documents',headers=h).json()[0]['revealed']==[]


def test_import_invalid_reference_rolls_back_and_can_retry(tmp_path):
    s=Settings(tmp_path/'import.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c)
        before=c.get(BASE+'/worlds',headers=h).json()
        profiles=c.get(BASE+'/characters',headers=h).json()
        p=package()
        invalid=deepcopy(p);invalid['configuration']['contacts'][0]['location_id']='missing'
        b=cmd(package=invalid)
        assert c.post(PATH,headers=h,json=b).status_code==422
        assert c.get(BASE+'/worlds',headers=h).json()==before
        assert c.get(BASE+'/characters',headers=h).json()==profiles
        invalid=deepcopy(p);invalid['events'][0]['prerequisite_id']='event'
        assert c.post(PATH,headers=h,json=cmd(package=invalid)).status_code==422
        assert c.post(PATH,headers=h,json=b|{'package':p}).status_code==201
        assert len(c.get(BASE+'/worlds',headers=h).json())==len(before)+1
