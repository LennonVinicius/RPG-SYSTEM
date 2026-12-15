from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from test_location_maps import location
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/campaign'
ADMIN=BASE+'/guided'


def cmd(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def prepare(c):
    h,v,w=setup(c);op=issue(c,h)
    lid=location(c,h,w,'Praça')
    assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=lid)).status_code==200
    p=w+'/map';q='?location_id='+lid
    layout=dict(revision=0,confirmed=True,areas=[dict(id='a',name='Entrada',x=125,y=225),dict(id='b',name='Salão',x=400,y=225),dict(id='c',name='SECRET_ROOM',x=675,y=225)],edges=[['a','b'],['b','c']])
    assert c.put(p+'/layout'+q,headers=h,json=layout).status_code==200
    assert c.put(p+'/position'+q,headers=h,json=dict(revision=1,confirmed=True,actor_id='hero',area='a',operation='place')).status_code==200
    assert c.put(p+'/position'+q,headers=h,json=dict(revision=2,confirmed=True,actor_id='merchant',area='c',operation='place')).status_code==200
    cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Contexto público',confirmed=True,exploration=dict(location_id=lid,areas=['a','b']))
    assert c.put(ADMIN,headers=h,json=cfg).status_code==200
    return h,v,w,op,p,q


def test_movement_public_map_and_persistence(tmp_path):
    s=Settings(tmp_path/'move.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,p,q=prepare(c)
        d=c.get(OP,headers=op).json()
        assert 'SECRET_ROOM' not in str(d) and 'merchant' not in str(d)
        assert d['exploration']['edges']==[['a','b']]
        assert d['exploration']['markers']==[{'name':'Viajante','area':'a'}]
        assert len(d['opportunities'])==1
        move=d['opportunities'][0];assert move['label']=='Ir para Salão'
        old=d['exploration']['token']
        assert c.post(OP+'/map',headers=v,json=dict(token=old,target='tv',confirmed=True)).status_code==401
        assert c.post(OP+'/map',headers=op,json=dict(token=old,target='tv',confirmed=True)).status_code==200
        snapshot=c.get(BASE+'/display/tv',headers=v).json()['snapshot']
        assert snapshot['kind']=='map' and 'SECRET_ROOM' not in str(snapshot)
        rid=str(uuid4());a=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Vou ao salão',opportunity_id=move['id'])
        assert c.post(OP+'/attempt',headers=op,json=a|{'opportunity_id':'hidden'}).status_code==403
        d=c.post(OP+'/attempt',headers=op,json=a).json()
        b=dict(revision=d['revision'],request_id=rid,plan=dict(category='movement',instruction='Ande',test=None))
        r=c.post(OP+'/plan',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['pending']['effect']['status']=='applied'
        assert c.post(OP+'/plan',headers=op,json=b).status_code==409
        assert c.get(p+q,headers=h).json()['positions']=={'hero':'b','merchant':'c'}
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert c.post(OP+'/map',headers=op,json=dict(token=old,target='tv',confirmed=True)).status_code==409
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        assert d['pending']['effect']['status']=='applied'
        assert d['exploration']['markers'][0]['area']=='b'
        assert [m['label'] for m in d['opportunities']]==['Ir para Entrada']


def test_movement_stale_map_and_failed_roll(tmp_path):
    s=Settings(tmp_path/'move.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,p,q=prepare(c)
        d=c.get(OP,headers=op).json();rid=str(uuid4())
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Vou ao salão',opportunity_id=d['opportunities'][0]['id'])).json()
        test=dict(pool=1,difficulty=0,threshold=4)
        d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='movement',instruction='Teste',test=test))).json()
        # A master correction invalidates the previously selected movement.
        assert c.put(p+'/position'+q,headers=h,json=dict(revision=3,confirmed=True,actor_id='hero',area='a',operation='place')).status_code==200
        r=c.post(OP+'/roll',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,roll={**test,'initial':[6]}))
        assert r.status_code==200,r.text
        assert r.json()['pending']['effect']['status']=='blocked'
        assert c.get(p+q,headers=h).json()['positions']['hero']=='a'
        d=r.json()
        assert c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='Não foi possível avançar.'))).status_code==200
        d=c.get(OP,headers=op).json();rid=str(uuid4())
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Tento novamente',opportunity_id=d['opportunities'][0]['id'])).json()
        d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='movement',instruction='Teste',test=test))).json()
        r=c.post(OP+'/roll',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,roll={**test,'initial':[1]}))
        assert r.json()['pending']['effect']['status']=='failed'
        assert c.get(p+q,headers=h).json()['positions']['hero']=='a'
