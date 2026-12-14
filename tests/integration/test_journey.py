from uuid import uuid4
from test_audio_cues import client, session, create, attach, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def setup(c,h):
    wid=c.post(BASE+'/worlds',headers=h,json={'name':'Jornada'}).json()['id']
    return BASE+'/worlds/'+wid+'/journey'


def cmd(operation,value,**kw):
    return dict(request_id=str(uuid4()),operation=operation,value=value,confirmed=True)|kw


def send(c,h,path,operation,value,**kw):
    return c.post(path,headers=h,json=cmd(operation,value,**kw))


def test_first_visit_greeting_and_persistence(tmp_path):
    settings=Settings(tmp_path/'journey.db');upgrade_database(settings)
    with client(settings) as c:
        h,viewer=session(c);path=setup(c,h)
        assert c.put(path.removesuffix('/journey')+'/actors/merchant/binding',headers=h,json={'template_id':'baker'}).status_code==200
        greeting=create(c,h);alternate=create(c,h,title='Outra saudação');intro=create(c,h,character_id=None,kind='scene_intro')
        for cue in (greeting,alternate,intro):assert attach(c,h,cue).status_code==200
        b=cmd('create_location','bakery',name='Padaria real')
        r=c.post(path,headers=h,json=b);assert r.status_code==200
        lid=r.json()['location_id'];assert c.post(path,headers=h,json=b).json()['location_id']==lid
        v=send(c,h,path,'enter',lid).json();assert v['first_visit'] is True
        vid=v['visit_id'];assert {x['id'] for x in c.get(path,headers=h).json()['cues']}=={intro}
        assert send(c,h,path,'cue',greeting,npc_id='merchant',target='tv',visit_id=vid).status_code==409
        assert send(c,h,path,'encounter','merchant',visit_id=vid).json()['first_encounter'] is True
        assert send(c,h,path,'encounter','merchant',visit_id=vid).json()['first_encounter'] is False
        assert {x['id'] for x in c.get(path,headers=h).json()['cues']}=={intro,greeting,alternate}
        b=cmd('cue',greeting,npc_id='merchant',target='tv',visit_id=vid)
        assert c.post(path,headers=h,json=b).status_code==200
        public=c.get(BASE+'/display/tv',headers=viewer).json();assert public['snapshot']['content']['npc']=='Mercador'
        assert 'PRIVATE_SENTINEL' not in str(public) and greeting not in str(public)
        assert c.post(path,headers=h,json=b).json()['replayed'] is True
        assert c.get(BASE+'/display/tv',headers=viewer).json()==public
        assert send(c,h,path,'cue',alternate,npc_id='merchant',target='tv',visit_id=vid).status_code==409
        assert send(c,h,path,'cue',intro,target='tv',visit_id=vid).status_code==200
        assert c.post(path.removesuffix('/journey')+'/clock/advance',headers=h,json={'request_id':str(uuid4()),'revision':0,'minutes':60,'confirmed':True}).status_code==200
        assert send(c,h,path,'leave',lid,visit_id=vid).status_code==200
        assert c.delete(BASE+'/sessions/current',headers=h).status_code==200
    with client(settings) as c:
        h,_=session(c);v=send(c,h,path,'enter',lid).json();assert v['first_visit'] is False
        assert send(c,h,path,'encounter','merchant',visit_id=v['visit_id']).json()['first_encounter'] is False
        d=c.get(path,headers=h).json();assert d['cues']==[] and len(d['visits'])==2 and len(d['encounters'])==1
        assert d['visits'][1]['departed']==540 and d['visits'][0]['entered']==540
        assert send(c,h,path,'leave',lid,visit_id=vid).status_code==409


def test_isolation_permissions_and_validation(tmp_path):
    settings=Settings(tmp_path/'journey.db');upgrade_database(settings)
    with client(settings) as c:
        h,viewer=session(c);a,b=setup(c,h),setup(c,h)
        assert c.get(a,headers=viewer).status_code==401
        assert send(c,viewer,a,'create_location','bakery',name='x').status_code==401
        assert send(c,h,a,'create_location','missing',name='x').status_code==404
        assert send(c,h,a,'create_location','bakery').status_code==422
        lid=send(c,h,a,'create_location','bakery',name='A').json()['location_id']
        assert send(c,h,b,'enter',lid).status_code==404
        v=send(c,h,a,'enter',lid).json()['visit_id']
        assert send(c,h,a,'enter',lid).status_code==409
        assert send(c,h,a,'encounter','hero',visit_id=v).status_code==422
        assert send(c,h,a,'encounter','missing',visit_id=v).status_code==404
        assert send(c,h,a,'leave',lid).status_code==422
        assert c.get(b,headers=h).json()['active'] is None
        assert c.get('/studio/journey').status_code==200 and c.get('/live/assets/journey.js').status_code==200
