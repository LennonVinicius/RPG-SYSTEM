import json
from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from test_location_maps import location
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama

OP='/api/v1/operator/campaign'


def cmd(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def setup_contact(c):
    h,v,w=setup(c);op=issue(c,h)
    lid=location(c,h,w,'Loja')
    assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=lid)).status_code==200
    assert c.put(w+'/actors/merchant/binding',headers=h,json={'template_id':'smith'}).status_code==200
    assert c.put(w+'/actors/witness/binding',headers=h,json={'template_id':'baker'}).status_code==200
    cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Loja conhecida',confirmed=True,contacts=[dict(actor_id='merchant',location_id=lid)])
    assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
    return h,v,w,op,lid


def begin(c,op):
    d=c.get(OP,headers=op).json();rid=str(uuid4())
    b=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Bom dia!',npc_id='merchant')
    assert c.post(OP+'/attempt',headers=op,json=b|{'npc_id':'witness'}).status_code==403
    d=c.post(OP+'/attempt',headers=op,json=b).json()
    r=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='dialogue',instruction='Conversa',test=None)))
    assert r.status_code==200,r.text
    return rid,r.json()


def test_npc_knowledge_only_and_dialogue_persists(tmp_path,monkeypatch):
    s=Settings(tmp_path/'npc.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        assert c.get(OP,headers=op).json()['contacts']==[{'id':'merchant','name':'Mercador'}]
        assert c.post(w+'/transfer',headers=h,json=cmd(kind='theft',source='merchant',destination='hero',item='coin',quantity=30,success=True,witnesses=['witness'])).status_code==200
        rid,d=begin(c,op)
        prompt=c.get(OP+'/prompt',headers=op).text
        # Public master prompt may include the acting PC's perceptions.
        # NPC-specific knowledge belongs only in the local NPC model context.
        public=json.loads(json.loads(prompt)['messages'][1]['content'])
        assert 'crencas_iniciais' not in public and 'perfil' not in public
        assert 'witness' not in prompt
        assert 'Acredita possuir 100 moedas' not in prompt
        assert 'observacoes_recentes' in public
        def fake(model,messages,schema):
            data=json.loads(messages[1]['content'])
            assert data['npc_id']=='merchant' and data['observacoes_recentes']==[]
            assert 'private_notes' not in data and 'inventory' not in data and 'witness' not in str(data)
            return json.dumps(dict(npc_id='merchant',modo='fala',fala='Olá, viajante.',expressao='neutro',emocao='calmo',acao_proposta=None)),{}
        monkeypatch.setattr(ollama,'generate',fake)
        b=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b')
        r=c.post(OP+'/generate',headers=op,json=b)
        assert r.status_code==200,r.text
        proposal=r.json()
        assert proposal['suggestion']=={'speaker':'Mercador','narration':'Olá, viajante.'}
        assert 'observacoes_recentes' not in r.text
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        finish=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=proposal['suggestion'],npc_context_token=proposal['npc_context_token'])
        assert c.post(OP+'/finish',headers=op,json=finish|{'narration':dict(speaker='Outro',narration='Oi')}).status_code==422
        assert c.post(OP+'/finish',headers=op,json=finish).status_code==200
        assert c.post(OP+'/finish',headers=op,json=finish).status_code==409
        assert 'Olá, viajante.' in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert 'Olá, viajante.' not in str(c.get(w+'/knowledge/witness',headers=h).json())
        assert c.get('/api/v1/operator',headers=op).json()['handoff']['targets']==['tv']
    with client(s) as c:
        assert c.get(OP,headers=op).json()['history'][-1]['narration']['speaker']=='Mercador'


def test_changed_memory_blocks_stale_npc_draft(tmp_path,monkeypatch):
    s=Settings(tmp_path/'npc.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c);rid,d=begin(c,op)
        monkeypatch.setattr(ollama,'generate',lambda *args: (json.dumps(dict(npc_id='merchant',modo='silencio',fala='',expressao='neutro',emocao='calmo',acao_proposta=None)),{}))
        r=c.post(OP+'/generate',headers=op,json=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b'))
        assert r.status_code==200,r.text
        proposal=r.json()
        assert proposal['suggestion']['narration']=='(Permanece em silêncio.)'
        assert c.post(w+'/inspect',headers=h,json=cmd(actor_id='merchant',item='coin')).status_code==200
        b=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=proposal['suggestion'],npc_context_token=proposal['npc_context_token'])
        assert c.post(OP+'/finish',headers=op,json=b).status_code==409
        r=c.post(OP+'/generate',headers=op,json=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b')).json()
        assert c.post(OP+'/finish',headers=op,json=b|{'npc_context_token':r['npc_context_token']}).status_code==200
        assert 'permaneceu em silêncio' in str(c.get(w+'/knowledge/merchant',headers=h).json())
