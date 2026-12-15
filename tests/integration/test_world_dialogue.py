import json
from uuid import uuid4

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama
from backend.main import create_app

BASE = '/api/v1/director'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def auth(c):
    s = c.post(BASE+'/sessions', json={}).json()
    return {'Authorization':'Bearer '+s['master_token']}, {'Authorization':'Bearer '+s['viewers']['tv']}


def new(c,h):
    w = BASE+'/worlds/'+c.post(BASE+'/worlds',headers=h,json={'name':'Teste'}).json()['id']
    for a,t in [('merchant','smith'),('witness','baker')]:
        assert c.put(w+'/actors/'+a+'/binding',headers=h,json={'template_id':t}).status_code==200
    return w


def turn():
    return {'speaker_id':'hero','player_line':'Bom dia!'}


def context(c,h,w,aid='merchant'):
    r=c.post(w+'/actors/'+aid+'/dialogue-context',headers=h,json=turn())
    assert r.status_code==200
    return r.json()


def theft(c,h,w,seen):
    r=c.post(w+'/transfer',headers=h,json=dict(request_id=str(uuid4()),kind='theft',source='merchant',destination='hero',item='coin',quantity=30,success=True,witnesses=seen,confirmed=True))
    assert r.status_code==200


def confirm_body(token,**kw):
    return {**turn(),'request_id':str(uuid4()),'confirmed':True,'line':'A loja abre cedo.','context_token':token}|kw


def test_hidden_theft_and_private_inspection_context(tmp_path):
    s=Settings(tmp_path/'world.db');upgrade_database(s)
    with client(s) as c:
        h,_=auth(c);w=new(c,h);other=new(c,h)
        before=context(c,h,w)
        theft(c,h,w,['witness'])
        assert context(c,h,w)==before
        witness=context(c,h,w,'witness')
        assert 'furtar 30' in witness['messages'][1]['content']
        assert context(c,h,other,'witness')['messages'][1]['content'] != witness['messages'][1]['content']
        r=c.post(w+'/inspect',headers=h,json=dict(request_id=str(uuid4()),confirmed=True,actor_id='merchant',item='coin'))
        assert r.json()['difference']==-30
        data=json.loads(context(c,h,w)['messages'][1]['content'])
        assert 'Diferença de -30' in data['observacoes_recentes'][0]
        assert 'furtar' not in data['observacoes_recentes'][0] and 'Viajante' not in data['observacoes_recentes'][0]
        assert 'inventory' not in data and 'private_notes' not in data


def test_confirm_memory_publication_idempotent_and_persistent(tmp_path):
    s=Settings(tmp_path/'world.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);path=w+'/actors/merchant/dialogue'
        before=context(c,h,w)
        b=confirm_body(before['context_token'],target='tv',scene_id='bakery',scene_revision=1)
        assert c.post(path,headers=v,json=b).status_code==401
        assert c.post(path,headers=h,json=b|{'scene_revision':2}).status_code==409
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        assert c.post(path,headers=h,json=b).json()=={'sequence':1,'replayed':False,'recorded':True,'published':True}
        assert c.post(path,headers=h,json=b).json()['replayed'] is True
        assert c.post(path,headers=h,json=b|{'line':'Outra fala'}).status_code==409
        assert c.post(path,headers=h,json=confirm_body(before['context_token'])).status_code==409
        assert c.get(BASE+'/display/tv',headers=v).json()['snapshot']['line']==b['line']
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==1
        assert 'context_token' not in c.get(BASE+'/display/tv',headers=v).text
        assert 'A loja abre cedo' not in context(c,h,w,'witness')['messages'][1]['content']
    with client(s) as c:
        data=json.loads(context(c,h,w)['messages'][1]['content'])
        assert data['observacoes_recentes']==['Diálogo ouvido: Viajante disse «Bom dia!»; Mercador respondeu «A loja abre cedo.».']
        assert len(c.get(w,headers=h).json()['events'])==1


def test_generation_uses_permitted_memory_and_does_not_record(tmp_path,monkeypatch):
    s=Settings(tmp_path/'world.db');upgrade_database(s)
    with client(s) as c:
        h,_=auth(c);w=new(c,h);theft(c,h,w,[])
        path=w+'/actors/merchant/dialogue-generate'
        def fake(model,messages,schema):
            data=json.loads(messages[1]['content'])
            assert data['npc_id']=='merchant' and data['perfil']['name']=='Mercador'
            assert data['observacoes_recentes']==[]
            return json.dumps(dict(npc_id='merchant',modo='fala',fala='Olá.',expressao='neutro',emocao='calmo',acao_proposta=None)),{'elapsed_ms':1}
        monkeypatch.setattr(ollama,'generate',fake)
        r=c.post(path,headers=h,json=turn()|{'model':'qwen3:4b'})
        assert r.status_code==200 and r.json()['draft']['fala']=='Olá.'
        assert len(c.get(w,headers=h).json()['events'])==1
        def changed(*args):
            result=fake(*args)
            theft(c,h,w,['merchant'])
            return result
        monkeypatch.setattr(ollama,'generate',changed)
        assert c.post(path,headers=h,json=turn()|{'model':'qwen3:4b'}).status_code==409
        assert len(c.get(w,headers=h).json()['events'])==2


def test_binding_and_manual_fallback(tmp_path,monkeypatch):
    s=Settings(tmp_path/'world.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h)
        path=w+'/actors/merchant'
        assert c.put(path+'/binding',headers=h,json={'template_id':'baker'}).status_code==409
        assert c.put(w+'/actors/hero/binding',headers=h,json={'template_id':'baker'}).status_code==422
        assert c.get(path+'/binding',headers=v).status_code==401
        assert c.post(path+'/dialogue-context',headers=v,json=turn()).status_code==401
        assert c.post(path+'/dialogue-context',headers=h,json=turn()|{'speaker_id':'witness'}).status_code==422
        def fail(*args):
            raise ollama.ModelError('model_unavailable')
        monkeypatch.setattr(ollama,'generate',fail)
        assert c.post(path+'/dialogue-generate',headers=h,json=turn()|{'model':'qwen3:4b'}).status_code==503
        assert c.post(path+'/dialogue',headers=h,json=confirm_body(context(c,h,w)['context_token'])).json()['published'] is False
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        assert c.get('/studio/world-dialogue').status_code==200
        assert c.get('/live/assets/world-dialogue.js').status_code==200


def test_relevant_older_memory_is_recalled_without_hidden_events(tmp_path):
    s=Settings(tmp_path/'recall.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);other=new(c,h)
        path=w+'/actors/merchant/dialogue'
        def speak(line, reply):
            t={'speaker_id':'hero','player_line':line}
            data=c.post(w+'/actors/merchant/dialogue-context',headers=h,json=t).json()
            body=confirm_body(data['context_token'],player_line=line,line=reply)
            assert c.post(path,headers=h,json=body).status_code==200
        speak('Onde está o cristal âmbar?', 'O cristal âmbar estava na torre.')
        for i in range(7):
            speak('Bom dia!', 'Saudação número '+str(i))
        t={'speaker_id':'hero','player_line':'Você lembra do cristal ambar?'}
        def recall(world,aid,headers=h):
            return c.post(world+'/actors/'+aid+'/dialogue-context',headers=headers,json=t)
        before=recall(w,'merchant').json()
        data=json.loads(before['messages'][1]['content'])
        assert len(data['observacoes_recentes'])==6
        assert all('cristal' not in x for x in data['observacoes_recentes'])
        assert len(data['lembrancas_relevantes'])==1
        assert 'torre' in data['lembrancas_relevantes'][0]['relato']
        theft(c,h,w,['witness'])
        assert recall(w,'merchant').json()==before
        for world,aid in [(w,'witness'),(other,'merchant')]:
            assert json.loads(recall(world,aid).json()['messages'][1]['content'])['lembrancas_relevantes']==[]
        assert recall(w,'merchant',v).status_code==401
    with client(s) as c:
        assert recall(w,'merchant').json()==before


def test_recall_does_not_disclose_global_sequence_gaps(tmp_path):
    s=Settings(tmp_path/'recall-gaps.db');upgrade_database(s)
    with client(s) as c:
        h,_=auth(c);a=new(c,h);b=new(c,h)
        theft(c,h,b,['witness'])
        for world in (a,b):
            for i in range(8):
                line='Cristal âmbar' if i==0 else 'Saudação '+str(i)
                data=c.post(world+'/actors/merchant/dialogue-context',headers=h,json=turn()|{'player_line':line}).json()
                assert c.post(world+'/actors/merchant/dialogue',headers=h,json=confirm_body(data['context_token'],player_line=line,line='Resposta '+str(i))).status_code==200
        def recall(w):
            return json.loads(c.post(w+'/actors/merchant/dialogue-context',headers=h,json=turn()|{'player_line':'Cristal âmbar'}).json()['messages'][1]['content'])
        x,y=recall(a),recall(b)
        assert x==y
        assert x['lembrancas_relevantes'] and set(x['lembrancas_relevantes'][0])=={'relato'}
