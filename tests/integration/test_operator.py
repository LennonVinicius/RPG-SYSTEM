from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database

ADMIN=BASE+'/operator'
OP='/api/v1/operator'


def issue(c,h):
    r=c.post(ADMIN,headers=h,json={})
    assert r.status_code==201,r.text
    return {'Authorization':'Bearer '+r.json()['operator_token']}


def stage(c,h,rev,**kw):
    body=dict(revision=rev,title='Chegada',targets=['tv'],speaker='Mercador',line='Bem-vindos!',confirmed=True)|kw
    return c.put(ADMIN+'/handoff',headers=h,json=body)


def test_operator_only_approved_content_and_revocation(tmp_path):
    s=Settings(tmp_path/'operator.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert c.get(OP,headers=op).json()['handoff'] is None
        assert c.get(w,headers=op).status_code==401
        assert c.get(w+'/overview',headers=op).status_code==401
        assert c.get(BASE+'/scenes',headers=op).status_code==401
        assert c.get(ADMIN,headers=op).status_code==401
        assert c.get(OP,headers=v).status_code==401
        assert c.get(OP,headers=h).status_code==401
        assert stage(c,op,0).status_code==401
        assert stage(c,h,0,confirmed=False).status_code==422
        r=stage(c,h,0);assert r.status_code==200,r.text
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        d=c.get(OP,headers=op).json()
        assert d['handoff']==dict(title='Chegada',kind='dialogue',line='Bem-vindos!',speaker='Mercador',targets=['tv'],used=[])
        assert c.post(OP+'/publish',headers=op,json=dict(revision=1,target='projector',confirmed=True)).status_code==403
        b=dict(revision=1,target='tv',confirmed=True)
        assert c.post(OP+'/publish',headers=op,json=b|{'line':'Injected'}).status_code==422
        assert c.post(OP+'/publish',headers=op,json=b).status_code==200
        display=c.get(BASE+'/display/tv',headers=v).json()
        assert display['snapshot']['line']=='Bem-vindos!' and display['revision']==1
        assert c.post(OP+'/publish',headers=op,json=b).json()['status']=='already_published'
        assert c.get(BASE+'/display/tv',headers=v).json()==display
        assert c.post(OP+'/hide',headers=op,json={'target':'tv'}).status_code==200
        assert c.get(BASE+'/display/tv',headers=v).json()['snapshot']['kind']=='blank'
        assert c.post(OP+'/publish',headers=op,json=b).json()['status']=='already_published'
        assert stage(c,h,1,line='Nova fala').status_code==200
        assert c.post(OP+'/publish',headers=op,json=b).status_code==409
        assert c.post(ADMIN+'/clear',headers=h,json={'revision':2}).status_code==200
        assert c.get(OP,headers=op).json()['handoff'] is None
        new=issue(c,h)
        assert c.get(OP,headers=op).status_code==401
        assert c.get(OP,headers=new).status_code==200
        assert c.delete(BASE+'/sessions/current',headers=h).status_code==200
        assert c.get(OP,headers=new).status_code==401


def test_operator_copy_snapshot_and_session_isolation(tmp_path):
    s=Settings(tmp_path/'operator.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);h2,v2,w2=setup(c)
        op=issue(c,h);other=issue(c,h2)
        assert c.put(BASE+'/displays',headers=h,json={'targets':['tv'],'snapshot':{'kind':'dialogue','scene':'bakery','line':'Fala pública'}}).status_code==200
        b=dict(revision=0,title='Copiar',targets=['projector'],source='tv',source_revision=0,confirmed=True)
        assert c.put(ADMIN+'/handoff',headers=h,json=b).status_code==409
        assert c.put(ADMIN+'/handoff',headers=h,json=b|{'source_revision':1}).status_code==200
        assert c.get(OP,headers=other).json()['handoff'] is None
        assert c.post(OP+'/publish',headers=other,json={'revision':1,'target':'projector','confirmed':True}).status_code==409
        assert c.put(BASE+'/displays',headers=h,json={'targets':['tv'],'snapshot':{'kind':'dialogue','line':'Mudança posterior'}}).status_code==200
        assert c.get(OP,headers=op).json()['handoff']['line']=='Fala pública'
        assert c.post(OP+'/publish',headers=op,json={'revision':1,'target':'projector','confirmed':True}).status_code==200
        assert c.get(BASE+'/display/tv',headers=v2).json()['revision']==0
        assert c.delete(ADMIN,headers=h).status_code==200
        assert c.get(OP,headers=op).status_code==401
        assert c.get(OP,headers=other).status_code==200
        for path in ['/operator','/studio/operator','/live/assets/operator.js']:
            assert c.get(path).status_code==200
