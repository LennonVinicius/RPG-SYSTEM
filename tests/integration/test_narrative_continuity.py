import json
from uuid import uuid4
from test_campaign_import import package,PATH,OP,client,setup,BASE,issue,cmd,Settings,upgrade_database
from backend.intelligence import ollama

def begin(c,op,aid,line):
    d=c.get(OP,headers=op).json()
    r=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=str(uuid4()),actor_id=aid,attempt=line))
    assert r.status_code==200,r.text
    return r.json()

def finish(c,op,d,line):
    rid=d['pending']['request_id']
    r=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='inspection',instruction='Observe',test=None)))
    assert r.status_code==200,r.text
    r=c.post(OP+'/finish',headers=op,json=dict(revision=r.json()['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration=line)))
    assert r.status_code==200,r.text

def test_master_recalls_only_acting_character_perceptions(tmp_path,monkeypatch):
    s=Settings(tmp_path/'continuity.db');upgrade_database(s)
    with client(s) as c:
        h,v,old=setup(c);op=issue(c,h)
        r=c.post(PATH,headers=h,json=cmd(package=package()));assert r.status_code==201,r.text
        wid=r.json()['world_id'];w=BASE+'/worlds/'+wid
        cfg=c.get(BASE+'/guided/'+wid,headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True)).status_code==200
        finish(c,op,begin(c,op,'hero','Examino a porta de cristal'),'A porta de cristal tem uma runa azul.')
        for n in range(7):
            finish(c,op,begin(c,op,'hero','Observo o chão'),f'Pedras comuns número {n}.')
        finish(c,op,begin(c,op,'scout','Investigo sozinho'),'SEGREDO_DO_COMPANHEIRO')
        d=begin(c,op,'hero','Volto à porta de cristal')
        r=c.get(OP+'/prompt',headers=op);assert r.status_code==200,r.text
        data=json.loads(r.json()['messages'][1]['content'])
        assert 'A porta de cristal tem uma runa azul.' in data['lembrancas_relevantes']
        assert 'SEGREDO_DO_COMPANHEIRO' not in r.text
        assert 'PRIVATE_' not in r.text
        assert len(data['observacoes_recentes'])<=4
        assert sum(map(len,data['observacoes_recentes']+data['lembrancas_relevantes']))<=1800
        def model(name,messages,schema):
            assert 'runa azul' in str(messages)
            assert 'SEGREDO_DO_COMPANHEIRO' not in str(messages)
            return '{"category":"inspection","instruction":"Investigue a runa.","test":null}',{}
        monkeypatch.setattr(ollama,'generate',model)
        r=c.post(OP+'/generate',headers=op,json=dict(revision=d['revision'],request_id=d['pending']['request_id'],model='qwen3:1.7b'))
        assert r.status_code==200,r.text
        finish(c,op,d,'A runa continua azul.')
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True,actors=['hero'])).status_code==200
        assert 'SEGREDO_DO_COMPANHEIRO' not in c.get(OP,headers=op).text

def test_preview_rejected_when_perceived_context_changes(tmp_path,monkeypatch):
    s=Settings(tmp_path/'stale.db');upgrade_database(s)
    with client(s) as c:
        h,v,old=setup(c);op=issue(c,h)
        r=c.post(PATH,headers=h,json=cmd(package=package()));assert r.status_code==201,r.text
        wid=r.json()['world_id'];w=BASE+'/worlds/'+wid
        cfg=c.get(BASE+'/guided/'+wid,headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True)).status_code==200
        d=begin(c,op,'hero','Examino a carta')
        def model(*args):
            # A separate master operation supplies a newly perceived fact
            # without changing the guided action revision.
            r=c.post(w+'/inspect',headers=h,json=cmd(actor_id='hero',item='coin'))
            assert r.status_code==200,r.text
            return '{"category":"inspection","instruction":"Observe.","test":null}',{}
        monkeypatch.setattr(ollama,'generate',model)
        r=c.post(OP+'/generate',headers=op,json=dict(revision=d['revision'],request_id=d['pending']['request_id'],model='qwen3:1.7b'))
        assert r.status_code==409,r.text
        assert c.get(OP,headers=op).json()['pending']==d['pending']
