from uuid import uuid4
from test_local_master import init,OP,client,Settings,upgrade_database
from test_guided_effects import option,stock
from test_world_clock import BASE

def cmd(d,**kw):
    return dict(revision=d['revision'],request_id=str(uuid4()),confirmed=True)|kw

def test_compound_persists_and_blocks_dependency_after_failed_roll(tmp_path):
    s=Settings(tmp_path/'queue.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        d=c.get(OP,headers=op).json()
        body=cmd(d,actor_id='hero',steps=[dict(attempt='Distraio o guarda',category='social',requires_previous_success=False),dict(attempt='Pego a chave',category='theft',requires_previous_success=True)])
        assert c.post(OP+'/compound/create',headers=v,json=body).status_code==401
        r=c.post(OP+'/compound/create',headers=op,json=body);assert r.status_code==200,r.text
        d=r.json();assert d['compound_queue']['status']=='ready'
        assert c.post(OP+'/compound/create',headers=op,json=body).json()==d
        b=cmd(d);r=c.post(OP+'/compound/next',headers=op,json=b);assert r.status_code==200,r.text
        d=r.json();assert d['compound_queue']['status']=='running'
        assert c.post(OP+'/compound/next',headers=op,json=b).json()==d
    with client(s) as c:
        d=c.get(OP,headers=op).json();assert d['pending']['attempt']=='Distraio o guarda'
        rid=d['pending']['request_id']
        r=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='social',instruction='Teste',test=dict(pool=1,difficulty=1,threshold=4))))
        assert r.status_code==200,r.text
        d=r.json()
        r=c.post(OP+'/roll',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,roll=dict(pool=1,difficulty=1,threshold=4,initial=[1])))
        assert r.status_code==200,r.text
        d=r.json()
        r=c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='O guarda não se distrai.')))
        assert r.status_code==200,r.text
        d=r.json();assert d['compound_queue']['status']=='blocked'
        assert d['compound_queue']['steps'][0]['outcome']=='failure'
        assert d['compound_queue']['steps'][1]['outcome'] is None
        assert c.post(OP+'/compound/next',headers=op,json=cmd(d)).status_code==409
        assert stock(c,h,w,'merchant','map')==1
        r=c.post(OP+'/compound/abandon',headers=op,json=cmd(d));assert r.status_code==200,r.text
        assert r.json()['compound_queue']['status']=='abandoned'
