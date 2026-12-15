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
