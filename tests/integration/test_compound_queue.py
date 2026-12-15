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


def test_replan_preserves_completed_outcome_and_requires_confirmation(tmp_path,monkeypatch):
    from backend.intelligence import ollama
    s=Settings(tmp_path/'replan.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        d=c.get(OP,headers=op).json()
        steps=[dict(attempt='Distraio guarda',category='social',requires_previous_success=False),dict(attempt='Pego chave',category='theft',requires_previous_success=True)]
        d=c.post(OP+'/compound/create',headers=op,json=cmd(d,actor_id='hero',steps=steps)).json()
        d=c.post(OP+'/compound/next',headers=op,json=cmd(d)).json()
        d=c.post(OP+'/cancel-attempt',headers=op,json=dict(revision=d['revision'],request_id=d['pending']['request_id'],confirmed=True)).json()
        assert d['compound_queue']['status']=='blocked'
        before=d
        def model(name,messages,schema):
            assert 'cancelled' in str(messages)
            assert 'Praça conhecida' not in str(messages)
            return '{"clarification":null,"steps":[{"attempt":"Peço a chave","category":"dialogue","requires_previous_success":false}]}',{}
        monkeypatch.setattr(ollama,'generate',model)
        query=dict(revision=d['revision'],model='qwen3:1.7b')
        assert c.post(OP+'/compound/suggest-replan',headers=v,json=query).status_code==401
        r=c.post(OP+'/compound/suggest-replan',headers=op,json=query);assert r.status_code==200,r.text
        replacement=r.json()['draft']['steps']
        assert c.get(OP,headers=op).json()==before
        b=cmd(d,steps=replacement)
        assert c.post(OP+'/compound/replan',headers=op,json=b|{'confirmed':False}).status_code==422
        assert c.post(OP+'/compound/replan',headers=op,json=b|{'steps':replacement*4}).status_code==422
        r=c.post(OP+'/compound/replan',headers=op,json=b);assert r.status_code==200,r.text
        d=r.json()
        assert d['compound_queue']['status']=='ready'
        assert d['compound_queue']['steps'][0]==before['compound_queue']['steps'][0]
        assert d['compound_queue']['steps'][1]['attempt']=='Peço a chave'
        assert c.post(OP+'/compound/replan',headers=op,json=b).json()==d
        assert stock(c,h,w,'merchant','map')==1
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        assert d['compound_queue']['steps'][0]['outcome']=='cancelled'
        r=c.post(OP+'/compound/next',headers=op,json=cmd(d));assert r.status_code==200,r.text
        assert r.json()['pending']['attempt']=='Peço a chave'


def test_compound_step_ai_selection_purchase_then_independent_step(tmp_path,monkeypatch):
    from backend.intelligence import ollama
    s=Settings(tmp_path/'queue-integrated.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,opportunities=[option('purchase',unit_price=5)])).status_code==200
        d=c.get(OP,headers=op).json()
        steps=[dict(attempt='Compro mapa',category='commerce',requires_previous_success=False),dict(attempt='Examino mapa',category='inspection',requires_previous_success=True)]
        r=c.post(OP+'/compound/create',headers=op,json=cmd(d,actor_id='hero',steps=steps));assert r.status_code==200,r.text
        r=c.post(OP+'/compound/next',headers=op,json=cmd(r.json()));assert r.status_code==200,r.text
        d=r.json();rid=d['pending']['request_id']
        query=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b')
        def model(name,messages,schema):
            assert 'Compro mapa' in str(messages)
            assert 'counterparty_id' not in str(messages)
            return '{"kind":"opportunity","option_id":"offer"}',{}
        monkeypatch.setattr(ollama,'generate',model)
        assert c.post(OP+'/suggest-pending-interaction',headers=v,json=query).status_code==401
        r=c.post(OP+'/suggest-pending-interaction',headers=op,json=query);assert r.status_code==200,r.text
        assert r.json()['suggestion']['option_id']=='offer'
        assert c.get(OP,headers=op).json()==d
        assert stock(c,h,w,'hero','coin')==20
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"kind":"opportunity","option_id":"invented"}',{}))
        assert c.post(OP+'/suggest-pending-interaction',headers=op,json=query).status_code==502
        b=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Compro mapa',opportunity_id='offer',confirmed=True)
        r=c.post(OP+'/revise-attempt',headers=op,json=b);assert r.status_code==200,r.text
        d=r.json()
        assert c.post(OP+'/suggest-pending-interaction',headers=op,json=query).status_code==409
        r=c.post(OP+'/routine-plan',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True));assert r.status_code==200,r.text
        d=r.json();assert d['pending']['effect']['status']=='applied'
        r=c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='Mapa comprado.')));assert r.status_code==200,r.text
        d=r.json();assert d['compound_queue']['status']=='ready'
        assert d['compound_queue']['steps'][0]['outcome']=='success'
        assert stock(c,h,w,'hero','coin')==15
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        r=c.post(OP+'/compound/next',headers=op,json=cmd(d));assert r.status_code==200,r.text
        assert r.json()['pending']['attempt']=='Examino mapa'
        assert stock(c,h,w,'hero','coin')==15
