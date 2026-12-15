from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama

ADMIN=BASE+'/guided'
OP='/api/v1/operator/campaign'


def test_guided_roll_history_and_rebind(tmp_path):
    s=Settings(tmp_path/'guided.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Praça pública',confirmed=True)
        assert c.put(ADMIN,headers=h,json=cfg).status_code==200
        assert c.get(OP,headers=v).status_code==401
        assert c.get(OP,headers=h).status_code==401
        rid=str(uuid4());a=dict(revision=1,request_id=rid,actor_id='hero',attempt='Tento abrir a porta')
        assert c.post(OP+'/attempt',headers=op,json=a|{'actor_id':'merchant'}).status_code==403
        assert c.post(OP+'/attempt',headers=op,json=a).status_code==200
        assert c.post(OP+'/attempt',headers=op,json=a).json()['revision']==2
        p=c.get(OP+'/prompt',headers=op).json()
        assert 'Praça pública' in str(p) and 'merchant' not in str(p)
        plan=dict(category='environment',instruction='Faça um teste',test=dict(pool=2,difficulty=1,threshold=4))
        assert c.post(OP+'/plan',headers=op,json=dict(revision=2,request_id=rid,plan=plan)).status_code==200
        assert c.put(ADMIN,headers=h,json=cfg|{'context':'Outro'}).status_code==409
        roll=dict(pool=2,difficulty=1,threshold=4,initial=[1,4])
        assert c.post(OP+'/roll',headers=op,json=dict(revision=3,request_id=rid,confirmed=True,roll=roll|{'difficulty':0})).status_code==422
        r=c.post(OP+'/roll',headers=op,json=dict(revision=3,request_id=rid,confirmed=True,roll=roll))
        assert r.status_code==200 and r.json()['pending']['outcome']=='failure'
        before=c.get(w,headers=h).json()['inventory']
        assert c.delete(BASE+'/sessions/current',headers=h).status_code==200
    with client(s) as c:
        new=c.post(BASE+'/sessions',json={}).json()
        h={'Authorization':'Bearer '+new['master_token']}
        op2=issue(c,h)
        assert c.get(OP,headers=op).status_code==401
        assert c.put(ADMIN,headers=h,json=cfg).status_code==200
        state=c.get(OP,headers=op2).json()
        assert state['pending']['outcome']=='failure'
        b=dict(revision=state['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='A porta não cede.'))
        r=c.post(OP+'/finish',headers=op2,json=b)
        assert r.status_code==200,r.text
        assert r.json()['pending'] is None and r.json()['history'][0]['outcome']=='failure'
        assert c.post(OP+'/finish',headers=op2,json=b).status_code==409
        world=c.get(w,headers=h).json()
        assert world['inventory']==before and world['events'][0]['kind']=='guided_action'
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert c.get('/api/v1/operator',headers=op2).json()['handoff']['line']=='A porta não cede.'


def test_guided_model_only_proposes(tmp_path,monkeypatch):
    s=Settings(tmp_path/'guided.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert c.put(ADMIN,headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Contexto conhecido',confirmed=True)).status_code==200
        rid=str(uuid4())
        assert c.post(OP+'/attempt',headers=op,json=dict(revision=1,request_id=rid,actor_id='hero',attempt='Olá')).status_code==200
        def generate(model,messages,schema):
            assert 'Contexto conhecido' in str(messages)
            return '{"category":"dialogue","instruction":"Cumprimente.","test":null}',{}
        monkeypatch.setattr(ollama,'generate',generate)
        b=dict(revision=2,request_id=rid,model='qwen3:1.7b')
        before=c.get(OP,headers=op).json()
        r=c.post(OP+'/generate',headers=op,json=b)
        assert r.status_code==200 and r.json()['suggestion']['test'] is None
        assert c.get(OP,headers=op).json()==before
        assert c.post(OP+'/plan',headers=op,json=dict(revision=2,request_id=rid,plan=r.json()['suggestion'])).status_code==200
        assert c.get(OP,headers=op).json()['pending']['outcome']=='no_effect'
        assert c.get('/operator/campaign').status_code==200
