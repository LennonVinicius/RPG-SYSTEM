from uuid import uuid4
from test_guided_npc import setup_contact,begin,OP,cmd,client,BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_initiative_opt_in_revealed_only_and_idempotent(tmp_path):
    s=Settings(tmp_path/'initiative.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        for aid in ('merchant','witness'):
            assert c.post(w+'/actors/'+aid+'/needs',headers=h,json=cmd(revision=0,expected_minute=480,operation='enable')).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=720)).status_code==200
        assert c.get(OP,headers=op).json()['initiatives']==[]
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True,npc_daily_mode='manual')).status_code==200
        d=c.get(OP,headers=op).json()
        assert len(d['initiatives'])==1
        option=d['initiatives'][0]
        assert set(option)=={'id','speaker','line'} and option['speaker']=='Mercador'
        body=cmd(revision=d['revision'],initiative_id=option['id'])
        assert c.post(OP+'/initiative',headers=v,json=body).status_code==401
        assert c.post(OP+'/initiative',headers=op,json=body|{'initiative_id':'0'*64}).status_code==409
        result=c.post(OP+'/initiative',headers=op,json=body)
        assert result.status_code==200,result.text
        assert result.json()['initiatives']==[]
        assert result.json()['initiative_history']==[{'speaker':option['speaker'],'line':option['line']}]
        assert c.post(OP+'/initiative',headers=op,json=body).json()==result.json()
        assert c.get(w+'/actors/merchant/needs',headers=h).json()['needs']['hunger']==24
        assert option['line'] in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert option['line'] not in str(c.get(w+'/knowledge/witness',headers=h).json())
    with client(s) as c:
        assert c.get(OP,headers=op).json()['initiatives']==[]
        assert c.get(OP,headers=op).json()['initiative_history']==[{'speaker':option['speaker'],'line':option['line']}]


def test_pending_action_suppresses_initiatives(tmp_path):
    s=Settings(tmp_path/'pending.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        assert c.post(w+'/actors/merchant/needs',headers=h,json=cmd(revision=0,expected_minute=480,operation='enable')).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=720)).status_code==200
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True,npc_daily_mode='manual')).status_code==200
        d=c.get(OP,headers=op).json()
        body=cmd(revision=d['revision'],initiative_id=d['initiatives'][0]['id'])
        _,pending=begin(c,op)
        assert pending['initiatives']==[]
        assert c.post(OP+'/initiative',headers=op,json=body).status_code==409


def test_npc_ai_selects_own_eligible_alternative_or_silence(tmp_path,monkeypatch):
    from backend.intelligence import ollama
    import json
    s=Settings(tmp_path/'initiative-ai.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        for aid in ('merchant','witness'):
            assert c.post(w+'/actors/'+aid+'/needs',headers=h,json=cmd(revision=0,expected_minute=480,operation='enable')).status_code==200
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True,npc_daily_mode='manual')).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=1800)).status_code==200
        d=c.get(OP,headers=op).json()
        query=dict(revision=d['revision'],model='qwen3:1.7b')
        def model(name,messages,schema):
            data=json.loads(messages[1]['content'])
            assert data['perfil']['name']=='Mercador'
            assert len(data['opcoes'])>=2
            assert 'witness' not in messages[1]['content']
            assert 'fala_jogador' not in data
            return '{"option":2}',{}
        monkeypatch.setattr(ollama,'generate',model)
        assert c.post(OP+'/suggest-initiative',headers=v,json=query).status_code==401
        r=c.post(OP+'/suggest-initiative',headers=op,json=query);assert r.status_code==200,r.text
        picked=r.json()
        assert picked['suggestion']['id']!=d['initiatives'][0]['id']
        assert set(picked['suggestion'])=={'id','speaker','line'}
        assert c.get(OP,headers=op).json()==d
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"option":null}',{}))
        assert c.post(OP+'/suggest-initiative',headers=op,json=query).json()=={'suggestion':None}
        monkeypatch.setattr(ollama,'generate',lambda *args: ('{"option":1,"line":"PRIVATE"}',{}))
        assert c.post(OP+'/suggest-initiative',headers=op,json=query).status_code==502
        b=cmd(revision=d['revision'],initiative_id=picked['suggestion']['id'])
        assert c.post(OP+'/initiative',headers=op,json=b).status_code==409
        b['decision_token']=picked['decision_token']
        r=c.post(OP+'/initiative',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['initiative_history']==[{'speaker':picked['suggestion']['speaker'],'line':picked['suggestion']['line']}]
        assert c.post(OP+'/initiative',headers=op,json=b).json()==r.json()
        assert picked['suggestion']['line'] not in str(c.get(w+'/knowledge/witness',headers=h).json())


def test_confirm_announced_rest_changes_need_once(tmp_path,monkeypatch):
    from backend.intelligence import ollama
    s=Settings(tmp_path/'rest.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        assert c.post(w+'/actors/merchant/needs',headers=h,json=cmd(revision=0,expected_minute=480,operation='enable')).status_code==200
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True,npc_daily_mode='manual')).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=1800)).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['npc_rest']==[]
        import json
        def choose_rest(name,messages,schema):
            choices=json.loads(messages[1]['content'])['opcoes']
            number=next(x['numero'] for x in choices if x['fala']=='Preciso descansar um pouco.')
            return json.dumps({'option':number}),{}
        monkeypatch.setattr(ollama,'generate',choose_rest)
        r=c.post(OP+'/suggest-initiative',headers=op,json=dict(revision=d['revision'],model='qwen3:1.7b'))
        assert r.status_code==200,r.text
        selected=r.json()
        assert selected['suggestion']['line']=='Preciso descansar um pouco.'
        body=cmd(revision=d['revision'],initiative_id=selected['suggestion']['id'],decision_token=selected['decision_token'])
        r=c.post(OP+'/initiative',headers=op,json=body);assert r.status_code==200,r.text
        d=r.json();assert len(d['npc_rest'])==1
        old=c.get(w+'/actors/merchant/needs',headers=h).json()['needs']
        b=cmd(revision=d['revision'],source_id=d['npc_rest'][0]['source_id'])
        assert c.post(OP+'/npc-rest',headers=v,json=b).status_code==401
        r=c.post(OP+'/npc-rest',headers=op,json=b);assert r.status_code==200,r.text
        d=r.json()
        assert d['npc_rest']==[]
        new=c.get(w+'/actors/merchant/needs',headers=h).json()['needs']
        assert new['fatigue']==max(0,old['fatigue']-35) and new['hunger']==old['hunger']
        assert c.post(OP+'/npc-rest',headers=op,json=b).json()==d
        assert c.post(OP+'/npc-rest',headers=op,json=cmd(revision=d['revision'],source_id=b['source_id'])).status_code==409
        assert 'Descansei.' in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert 'Descansei.' not in str(c.get(w+'/knowledge/witness',headers=h).json())
    with client(s) as c:
        assert c.get(OP,headers=op).json()['npc_rest']==[]
