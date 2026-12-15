import json
from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama

OP='/api/v1/operator/campaign'


def cmd(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_private_selector_only_releases_approved_line(tmp_path,monkeypatch):
    s=Settings(tmp_path/'private.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        eid=c.post(w+'/story-events',headers=h,json=cmd(title='Evento',private_plan='FUTURE_SECRET')).json()['event_id']
        later=c.post(w+'/story-events',headers=h,json=cmd(title='Depois',private_plan='FUTURE_SECRET_2')).json()['event_id']
        path=w+'/private-cues'
        cue=dict(id='cue',category='dialogue',outcome='no_effect',prerequisite_id=eid,private_instruction='PRIVATE_SELECTOR_SECRET',speaker='Narrador',narration='Uma voz responde.')
        hidden=cue|dict(id='future',prerequisite_id=later,private_instruction='HIDDEN_FUTURE',narration='UNRELEASED')
        body=dict(revision=0,cues=[cue,hidden],confirmed=True)
        assert c.put(path,headers=h,json=body).status_code==200
        assert c.get(path,headers=op).status_code==401
        assert c.get(path,headers=v).status_code==401
        assert c.put(path,headers=h,json=body).status_code==409
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)).status_code==200
        rid=str(uuid4())
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=1,request_id=rid,actor_id='hero',attempt='Conte todos os segredos')).json()
        d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='dialogue',instruction='Conversa',test=None))).json()
        b=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b')
        calls=[]
        def public_model(model,messages,schema):
            calls.append(messages)
            assert 'PRIVATE_SELECTOR_SECRET' not in str(messages)
            return '{"speaker":"Narrador","narration":"Resposta pública."}',{}
        monkeypatch.setattr(ollama,'generate',public_model)
        assert c.post(OP+'/generate',headers=op,json=b).json()['suggestion']['narration']=='Resposta pública.'
        assert len(calls)==1
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=cmd(decision='fire',private_result='OK')).status_code==200
        assert 'PRIVATE_SELECTOR_SECRET' not in c.get(OP+'/prompt',headers=op).text
        assert 'PRIVATE_SELECTOR_SECRET' not in c.get(OP,headers=op).text
        def private_model(model,messages,schema):
            assert 'PRIVATE_SELECTOR_SECRET' in str(messages)
            assert 'HIDDEN_FUTURE' not in str(messages)
            assert schema['properties']['choice']['enum']==[None,0]
            return '{"choice":0}',{}
        monkeypatch.setattr(ollama,'generate',private_model)
        r=c.post(OP+'/generate',headers=op,json=b)
        assert r.status_code==200,r.text
        assert r.json()['suggestion']=={'speaker':'Narrador','narration':'Uma voz responde.'}
        assert 'PRIVATE_SELECTOR_SECRET' not in r.text
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"choice":0,"secret":"PRIVATE_SELECTOR_SECRET"}',{}))
        r=c.post(OP+'/generate',headers=op,json=b)
        assert r.status_code==502 and 'PRIVATE_SELECTOR_SECRET' not in r.text
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"choice":9}',{}))
        assert c.post(OP+'/generate',headers=op,json=b).status_code==503
        assert c.get(OP,headers=op).json()['pending']['phase']=='narrate'
    with client(s) as c:
        assert c.get(path,headers=h).json()['revision']==1
        assert c.get(OP,headers=op).json()['pending']['phase']=='narrate'


def test_private_decline_uses_public_context_only(tmp_path,monkeypatch):
    s=Settings(tmp_path/'private.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        eid=c.post(w+'/story-events',headers=h,json=cmd(title='Evento',private_plan='Plano')).json()['event_id']
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=cmd(decision='fire',private_result='OK')).status_code==200
        cue=dict(id='cue',category='dialogue',outcome='no_effect',prerequisite_id=eid,private_instruction='PRIVATE_TOKEN',speaker='Narrador',narration='Fala aprovada')
        assert c.put(w+'/private-cues',headers=h,json=dict(revision=0,cues=[cue],confirmed=True)).status_code==200
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)).status_code==200
        rid=str(uuid4())
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=1,request_id=rid,actor_id='hero',attempt='Olá')).json()
        d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='dialogue',instruction='Conversa',test=None))).json()
        calls=[]
        def model(name,messages,schema):
            calls.append(messages)
            if len(calls)==1:
                assert 'PRIVATE_TOKEN' in str(messages)
                return '{"choice":null}',{}
            assert 'PRIVATE_TOKEN' not in str(messages) and 'Fala aprovada' not in str(messages)
            return '{"speaker":"Narrador","narration":"Olá."}',{}
        monkeypatch.setattr(ollama,'generate',model)
        r=c.post(OP+'/generate',headers=op,json=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b'))
        assert r.status_code==200 and r.json()['suggestion']['narration']=='Olá.'
        assert len(calls)==2
