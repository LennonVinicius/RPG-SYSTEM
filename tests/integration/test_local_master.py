from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama

OP='/api/v1/operator/campaign'

def init(c,mode='local'):
    h,v,w=setup(c);op=issue(c,h)
    assert c.put(w+'/combat/sheets/hero',headers=h,json=dict(revision=0,hp=4,max_hp=4,attributes={'Esperteza':3})).status_code==200
    cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Praça conhecida',master_mode=mode,confirmed=True)
    assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
    return h,v,w,op

def attempt(c,op):
    d=c.get(OP,headers=op).json()
    r=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=str(uuid4()),actor_id='hero',attempt='Examino a porta'))
    assert r.status_code==200,r.text
    return r.json()

def step(d):
    return dict(revision=d['revision'],request_id=d['pending']['request_id'],model='qwen3:1.7b')

def test_local_master_stops_for_physical_dice_and_finishes(tmp_path,monkeypatch):
    s=Settings(tmp_path/'local.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c)
        d=attempt(c,op);b=step(d)
        def model(name,messages,schema):
            assert 'Esperteza' in str(messages)
            return '{"category":"inspection","instruction":"Examine a porta.","test":{"pool":3,"difficulty":1,"threshold":4}}',{}
        monkeypatch.setattr(ollama,'generate',model)
        assert c.post(OP+'/advance-ai',headers=v,json=b).status_code==401
        r=c.post(OP+'/advance-ai',headers=op,json=b);assert r.status_code==200,r.text
        d=r.json();assert d['pending']['phase']=='roll'
        assert c.post(OP+'/advance-ai',headers=op,json=b).status_code==409
        assert c.post(OP+'/advance-ai',headers=op,json=step(d)).status_code==409
        r=c.post(OP+'/roll',headers=op,json=dict(revision=d['revision'],request_id=b['request_id'],confirmed=True,roll=dict(pool=3,difficulty=1,threshold=4,initial=[4,4,2])))
        assert r.status_code==200,r.text
        d=r.json()
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"speaker":"Narrador","narration":"A porta tem marcas."}',{}))
        r=c.post(OP+'/advance-ai',headers=op,json=step(d));assert r.status_code==200,r.text
        assert r.json()['pending'] is None and r.json()['history'][-1]['outcome']=='success'
        assert c.get('/api/v1/operator',headers=op).json()['handoff']['targets']==['tv']
        assert c.get(BASE+'/displays',headers=h).json()['projector']['revision']==0
        assert c.post(OP+'/advance-ai',headers=op,json=step(d)).status_code==409
    with client(s) as c:
        assert c.get(OP,headers=op).json()['history'][-1]['narration']['narration']=='A porta tem marcas.'

def test_auto_policy_failure_and_manual_fallback(tmp_path,monkeypatch):
    s=Settings(tmp_path/'policy.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c);d=attempt(c,op);b=step(d)
        for suggestion in ['{"category":"inspection","instruction":"Teste","test":{"pool":90,"difficulty":1}}','{"category":"magic","instruction":"Magia","test":null}']:
            monkeypatch.setattr(ollama,'generate',lambda *args: (suggestion,{}))
            assert c.post(OP+'/advance-ai',headers=op,json=b).status_code==422
            assert c.get(OP,headers=op).json()==d
        def unavailable(*args):
            raise ollama.ModelError('model_unavailable')
        monkeypatch.setattr(ollama,'generate',unavailable)
        assert c.post(OP+'/advance-ai',headers=op,json=b).status_code==503
        assert c.get(OP,headers=op).json()==d
        assert c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=b['request_id'],plan=dict(category='inspection',instruction='Observe',test=None))).status_code==200

def test_manual_mode_cannot_auto_commit(tmp_path):
    s=Settings(tmp_path/'manual.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual');d=attempt(c,op)
        assert c.post(OP+'/advance-ai',headers=op,json=step(d)).status_code==403
        assert c.get(OP,headers=op).json()==d


def test_routine_purchase_resolves_without_model_and_only_once(tmp_path,monkeypatch):
    from test_guided_effects import option,stock
    s=Settings(tmp_path/'routine.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,opportunities=[option('purchase',unit_price=5)])).status_code==200
        d=c.get(OP,headers=op).json()
        r=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=str(uuid4()),actor_id='hero',attempt='Compro o mapa',opportunity_id='offer'))
        assert r.status_code==200,r.text
        d=r.json();assert d['routine_plan_available'] is True
        def fail(*args):
            raise AssertionError('Routine cannot invoke model')
        monkeypatch.setattr(ollama,'generate',fail)
        body=dict(revision=d['revision'],request_id=d['pending']['request_id'],confirmed=True)
        assert c.post(OP+'/routine-plan',headers=v,json=body).status_code==401
        r=c.post(OP+'/routine-plan',headers=op,json=body);assert r.status_code==200,r.text
        assert r.json()['pending']['effect']['status']=='applied'
        assert r.json()['routine_plan_available'] is False
        assert c.post(OP+'/routine-plan',headers=op,json=body).status_code==409
        assert stock(c,h,w,'hero','coin')==15
        assert stock(c,h,w,'hero','map')==1
    with client(s) as c:
        assert c.get(OP,headers=op).json()['pending']['phase']=='narrate'
        assert stock(c,h,w,'hero','coin')==15


def test_routine_never_bypasses_free_action_or_theft(tmp_path):
    from test_guided_effects import option,stock
    s=Settings(tmp_path/'routine-block.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c)
        d=attempt(c,op)
        assert d['routine_plan_available'] is False
        body=dict(revision=d['revision'],request_id=d['pending']['request_id'],confirmed=True)
        assert c.post(OP+'/routine-plan',headers=op,json=body).status_code==422
        assert c.get(OP,headers=op).json()==d
        d=c.post(OP+'/plan',headers=op,json=dict(revision=body['revision'],request_id=body['request_id'],plan=dict(category='inspection',instruction='Observe',test=None))).json()
        assert c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=body['request_id'],confirmed=True,narration=dict(speaker='Narrador',narration='Nada acontece.'))).status_code==200
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,opportunities=[option()])).status_code==200
        d=c.get(OP,headers=op).json()
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=str(uuid4()),actor_id='hero',attempt='Tento furtar',opportunity_id='offer')).json()
        assert d['routine_plan_available'] is False
        assert c.post(OP+'/routine-plan',headers=op,json=dict(revision=d['revision'],request_id=d['pending']['request_id'],confirmed=True)).status_code==422
        assert stock(c,h,w,'merchant','map')==1


def test_model_suggests_only_authorized_interaction_without_effect(tmp_path,monkeypatch):
    from test_guided_effects import option,stock
    s=Settings(tmp_path/'intent.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,opportunities=[option('purchase',unit_price=5)])).status_code==200
        d=c.get(OP,headers=op).json()
        body=dict(revision=d['revision'],actor_id='hero',attempt='Compro o mapa',model='qwen3:1.7b')
        def model(name,messages,schema):
            assert 'Interagir com mapa' in str(messages)
            assert 'counterparty_id' not in str(messages)
            assert 'item_id' not in str(messages)
            return '{"kind":"opportunity","option_id":"offer"}',{}
        monkeypatch.setattr(ollama,'generate',model)
        assert c.post(OP+'/suggest-interaction',headers=v,json=body).status_code==401
        r=c.post(OP+'/suggest-interaction',headers=op,json=body)
        assert r.status_code==200,r.text
        assert r.json()['suggestion']['option_id']=='offer'
        assert c.get(OP,headers=op).json()==d
        assert stock(c,h,w,'hero','coin')==20
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"kind":"opportunity","option_id":"invented"}',{}))
        assert c.post(OP+'/suggest-interaction',headers=op,json=body).status_code==502
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"kind":"free","option_id":null}',{}))
        assert c.post(OP+'/suggest-interaction',headers=op,json=body).json()['suggestion']['kind']=='free'
        assert c.get(OP,headers=op).json()==d
        assert c.post(OP+'/suggest-interaction',headers=op,json=body|{'actor_id':'merchant'}).status_code==403


def test_revise_and_cancel_before_plan_preserve_world_and_block_replay(tmp_path):
    from test_guided_effects import option,stock
    s=Settings(tmp_path/'clarify.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,opportunities=[option('purchase',unit_price=5)])).status_code==200
        initial=c.get(OP,headers=op).json()
        original=dict(revision=initial['revision'],request_id=str(uuid4()),actor_id='hero',attempt='Pego o mapa')
        d=c.post(OP+'/attempt',headers=op,json=original).json()
        b=dict(revision=d['revision'],request_id=original['request_id'],actor_id='hero',attempt='Compro o mapa',opportunity_id='offer',confirmed=True)
        assert c.post(OP+'/revise-attempt',headers=v,json=b).status_code==401
        assert c.post(OP+'/revise-attempt',headers=op,json=b|{'opportunity_id':'invented'}).status_code==403
        r=c.post(OP+'/revise-attempt',headers=op,json=b)
        assert r.status_code==200,r.text
        d=r.json();assert d['pending']['attempt']=='Compro o mapa'
        assert d['pending']['opportunity']['id']=='offer'
        assert stock(c,h,w,'hero','coin')==20
        assert c.post(OP+'/revise-attempt',headers=op,json=b).status_code==409
        cancel=dict(revision=d['revision'],request_id=b['request_id'],confirmed=True)
        r=c.post(OP+'/cancel-attempt',headers=op,json=cancel)
        assert r.status_code==200,r.text
        assert r.json()['pending'] is None
        assert c.post(OP+'/cancel-attempt',headers=op,json=cancel).json()==r.json()
        assert c.post(OP+'/attempt',headers=op,json=original|{'revision':r.json()['revision']}).status_code==409
        assert stock(c,h,w,'hero','coin')==20 and stock(c,h,w,'merchant','map')==1
    with client(s) as c:
        assert c.get(OP,headers=op).json()['pending'] is None


def test_cannot_cancel_after_effect_is_committed(tmp_path):
    from test_guided_effects import option,stock
    s=Settings(tmp_path/'clarify-effect.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,opportunities=[option('purchase',unit_price=5)])).status_code==200
        d=c.get(OP,headers=op).json()
        rid=str(uuid4())
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Compro mapa',opportunity_id='offer')).json()
        r=c.post(OP+'/routine-plan',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True))
        assert r.status_code==200,r.text
        d=r.json()
        assert c.post(OP+'/cancel-attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True)).status_code==409
        assert stock(c,h,w,'hero','map')==1 and stock(c,h,w,'hero','coin')==15
        assert c.get(OP,headers=op).json()['pending']['phase']=='narrate'


def test_compound_draft_is_read_only_and_validates_dependencies(tmp_path,monkeypatch):
    s=Settings(tmp_path/'compound.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op=init(c,'manual')
        before=c.get(OP,headers=op).json()
        body=dict(revision=before['revision'],actor_id='hero',attempt='Distraio o guarda e pego a chave',model='qwen3:1.7b')
        def model(name,messages,schema):
            assert 'Distraio o guarda' in str(messages)
            assert 'Praça conhecida' not in str(messages)
            return '{"clarification":null,"steps":[{"attempt":"Distraio o guarda","category":"social","requires_previous_success":false},{"attempt":"Pego a chave","category":"theft","requires_previous_success":true}]}',{}
        monkeypatch.setattr(ollama,'generate',model)
        assert c.post(OP+'/decompose',headers=v,json=body).status_code==401
        r=c.post(OP+'/decompose',headers=op,json=body)
        assert r.status_code==200,r.text
        assert len(r.json()['draft']['steps'])==2
        assert c.get(OP,headers=op).json()==before
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"clarification":"Comprar ou furtar?","steps":[]}',{}))
        assert c.post(OP+'/decompose',headers=op,json=body).json()['draft']['clarification']=='Comprar ou furtar?'
        for raw in ['{"steps":[{"attempt":"Pego chave","category":"theft","requires_previous_success":true}]}','{"steps":[{"attempt":"Pego chave","category":"theft","requires_previous_success":false,"success":true}]}','{"clarification":"Qual?","steps":[{"attempt":"Pego chave","category":"theft","requires_previous_success":false}]}']:
            monkeypatch.setattr(ollama,'generate',lambda *args: (raw,{}))
            assert c.post(OP+'/decompose',headers=op,json=body).status_code==502
        assert c.get(OP,headers=op).json()==before
        assert c.post(OP+'/decompose',headers=op,json=body|{'actor_id':'merchant'}).status_code==403
        attempt(c,op)
        assert c.post(OP+'/decompose',headers=op,json=body).status_code==409
