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


def test_contextual_art_is_gated_by_visit_speaker_and_event(tmp_path):
    from test_art_assets import create,attach,ART
    from test_story_events import definition,resolution
    s=Settings(tmp_path/'contextual-art.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        # Location helper uses bakery; verify against persisted visit.
        locs=c.get(w+'/journey',headers=h).json()['locations']
        scene_id=next(x['scene_id'] for x in locs if x['id']==lid)
        bg=create(c,h,scene_id=scene_id);future=create(c,h,scene_id=scene_id,title='PRIVATE_ART')
        portrait=create(c,h,scene_id=None,character_id='smith',expression='neutro')
        wrong=create(c,h,scene_id=None,character_id='baker',expression='neutro')
        for asset in (bg,future,portrait,wrong):
            assert attach(c,h,asset).status_code==200
        eid=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        rule=dict(location_id=lid,npc_id='merchant',background=bg,portrait=portrait)
        cfg.update(world_id=w.rsplit('/',1)[1],confirmed=True,visual_rules=[rule,rule|dict(prerequisite_id=eid,background=future)])
        assert c.put(BASE+'/guided',headers=h,json=cfg|{'visual_rules':[rule|{'portrait':wrong}]}).status_code==422
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert future not in c.get(OP,headers=op).text
        rid,d=begin(c,op)
        r=c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Mercador',narration='Olá.')))
        assert r.status_code==200,r.text
        handoff=c.get('/api/v1/operator',headers=op).json()
        assert future not in str(handoff)
        assert c.post('/api/v1/operator/publish',headers=op,json=dict(revision=handoff['revision'],target='tv',confirmed=True)).status_code==200
        display=c.get(BASE+'/display/tv',headers=v).json()
        assert display['snapshot']['art_view']==dict(background=bg,portrait=portrait)
        def url(asset,rev):
            return BASE+'/display/tv/art/'+asset+'?revision='+str(rev)
        rev=display['revision']
        assert c.get(url(future,rev),headers=v).status_code==404
        assert c.get(url(portrait,rev),headers=v).status_code==200
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=resolution()).status_code==200
        rid,d=begin(c,op)
        assert c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Mercador',narration='Agora compreendo.'))).status_code==200
        handoff=c.get('/api/v1/operator',headers=op).json()
        assert c.post('/api/v1/operator/publish',headers=op,json=dict(revision=handoff['revision'],target='tv',confirmed=True)).status_code==200
        display=c.get(BASE+'/display/tv',headers=v).json()
        assert display['snapshot']['art_view']==dict(background=future,portrait=portrait)
        assert c.get(url(bg,rev),headers=v).status_code==404
        assert c.get(url(future,display['revision']),headers=v).status_code==200
        assert 'PRIVATE_ART' not in str(display)


def test_npc_expression_uses_only_authorized_variant(tmp_path,monkeypatch):
    from test_art_assets import create,attach
    s=Settings(tmp_path/'expression.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        scene_id=next(x['scene_id'] for x in c.get(w+'/journey',headers=h).json()['locations'] if x['id']==lid)
        profile=next(x for x in c.get(BASE+'/characters',headers=h).json() if x['id']=='smith')
        edited={k:value for k,value in profile.items() if k!='id'}
        edited['expressions']=['neutro','alegre','triste']
        assert c.put(BASE+'/characters/smith',headers=h,json=edited).status_code==200
        bg=create(c,h,scene_id=scene_id)
        neutral=create(c,h,scene_id=None,character_id='smith',expression='neutro')
        happy=create(c,h,scene_id=None,character_id='smith',expression='alegre')
        hidden=create(c,h,scene_id=None,character_id='smith',expression='triste')
        for asset in (bg,neutral,happy,hidden):
            assert attach(c,h,asset).status_code==200
        rule=dict(location_id=lid,npc_id='merchant',background=bg,portrait=neutral,expressions={'alegre':happy})
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        cfg.update(world_id=w.rsplit('/',1)[1],confirmed=True,visual_rules=[rule])
        assert c.put(BASE+'/guided',headers=h,json=cfg|{'visual_rules':[rule|{'expressions':{'alegre':hidden}}]}).status_code==422
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        for expression,expected in [('alegre',happy),('triste',neutral)]:
            rid,d=begin(c,op)
            monkeypatch.setattr(ollama,'generate',lambda *args: (json.dumps(dict(npc_id='merchant',modo='fala',fala='Olá.',expressao=expression,emocao='calmo',acao_proposta=None)),{}))
            r=c.post(OP+'/generate',headers=op,json=dict(revision=d['revision'],request_id=rid,model='qwen3:1.7b'))
            assert r.status_code==200,r.text
            proposal=r.json()
            assert proposal['suggestion'].get('expression')==('alegre' if expression=='alegre' else None)
            finish=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=proposal['suggestion'],npc_context_token=proposal['npc_context_token'])
            assert c.post(OP+'/finish',headers=op,json=finish|{'narration':proposal['suggestion']|{'expression':'inventada'}}).status_code==422
            assert c.post(OP+'/finish',headers=op,json=finish).status_code==200
            handoff=c.get('/api/v1/operator',headers=op).json()
            assert hidden not in str(handoff)
            assert c.post('/api/v1/operator/publish',headers=op,json=dict(revision=handoff['revision'],target='tv',confirmed=True)).status_code==200
            display=c.get(BASE+'/display/tv',headers=v).json()
            assert display['snapshot']['art_view']==dict(background=bg,portrait=expected)
            assert c.get(BASE+'/display/tv/art/'+hidden+'?revision='+str(display['revision']),headers=v).status_code==404
