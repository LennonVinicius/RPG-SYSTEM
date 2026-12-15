from uuid import uuid4
from test_world_clock import client, setup, BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama

ADMIN=BASE+'/rehearsal'
OP='/api/v1/operator/rehearsal'


def setup_demo(c,h):
    r=c.put(ADMIN,headers=h,json={'context':'Padaria pública','scene':'bakery','confirmed':True})
    assert r.status_code==200,r.text


def test_rehearsal_external_roundtrip_and_persistence(tmp_path):
    s=Settings(tmp_path/'rehearsal.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert c.get(OP,headers=op).status_code==409
        setup_demo(c,h)
        assert c.get(OP,headers=v).status_code==401
        assert c.get(OP,headers=h).status_code==401
        assert c.put(ADMIN,headers=op,json={'context':'x','confirmed':True}).status_code==401
        before=c.get(w,headers=h).json()
        b={'revision':1,'request_id':str(uuid4()),'action':'Cumprimento o padeiro'}
        assert c.post(OP+'/action',headers=op,json=b).status_code==200
        assert c.post(OP+'/action',headers=op,json=b).json()['revision']==2
        assert c.post(OP+'/action',headers=op,json=b|{'request_id':str(uuid4())}).status_code==409
        p=c.get(OP+'/prompt',headers=op).json()
        assert 'Padaria pública' in str(p) and 'Cumprimento o padeiro' in str(p)
        assert 'merchant' not in str(p)
        ans={'revision':2,'request_id':b['request_id'],'response':{'speaker':'Padeiro','narration':'Bom dia!','roll_request':''}}
        assert c.post(OP+'/answer',headers=op,json=ans|{'response':ans['response']|{'private_plan':'secret'}}).status_code==422
        r=c.post(OP+'/answer',headers=op,json=ans);assert r.status_code==200,r.text
        assert r.json()['pending'] is None and len(r.json()['history'])==1
        assert c.post(OP+'/answer',headers=op,json=ans).json()==r.json()
        handoff=c.get('/api/v1/operator',headers=op).json()
        assert handoff['handoff']['line']=='Bom dia!'
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        assert c.post('/api/v1/operator/publish',headers=op,json={'revision':handoff['revision'],'target':'tv','confirmed':True}).status_code==200
        assert c.get(BASE+'/display/tv',headers=v).json()['snapshot']['line']=='Bom dia!'
        assert c.get(w,headers=h).json()==before
    with client(s) as c:
        assert c.get(OP,headers=op).json()['history'][0]['response']['narration']=='Bom dia!'
        other=issue(c,h)
        assert c.get(OP,headers=op).status_code==401
        assert c.get(OP,headers=other).status_code==409


def test_rehearsal_local_failure_and_validated_generation(tmp_path,monkeypatch):
    s=Settings(tmp_path/'rehearsal.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);setup_demo(c,h)
        b={'revision':1,'request_id':str(uuid4()),'action':'Tento abrir a porta'}
        assert c.post(OP+'/action',headers=op,json=b).status_code==200
        g={'revision':2,'request_id':b['request_id'],'model':'qwen3:1.7b'}
        def fail(*args):raise ollama.ModelError('model_unavailable')
        monkeypatch.setattr(ollama,'generate',fail)
        assert c.post(OP+'/generate',headers=op,json=g).status_code==503
        assert c.get(OP,headers=op).json()['pending']['action']==b['action']
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"narration":"x","hidden":"secret"}',{}))
        assert c.post(OP+'/generate',headers=op,json=g).status_code==502
        def success(model,messages,schema):
            assert 'Tento abrir a porta' in str(messages)
            assert 'Padaria pública' in str(messages)
            return '{"speaker":"Narrador","narration":"A porta está emperrada.","roll_request":"Faça um teste físico."}',{}
        monkeypatch.setattr(ollama,'generate',success)
        r=c.post(OP+'/generate',headers=op,json=g)
        assert r.status_code==200,r.text
        assert r.json()['history'][0]['response']['roll_request']=='Faça um teste físico.'
        assert c.get(OP,headers=op).json()['pending'] is None
        monkeypatch.setattr(ollama,'generate',fail)
        assert c.post(OP+'/generate',headers=op,json=g).status_code==200
        assert c.get('/operator/play').status_code==200 and c.get('/studio/rehearsal').status_code==200
