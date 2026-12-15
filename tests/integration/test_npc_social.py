import json
from uuid import uuid4
from test_world_dialogue import client, auth, new, context, confirm_body
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_social_state_requires_perceived_evidence_and_is_private(tmp_path):
    s=Settings(tmp_path/'social.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);other=new(c,h)
        path=w+'/actors/merchant'
        old=context(c,h,w)
        hidden=dict(request_id=str(uuid4()),kind='theft',source='merchant',destination='hero',item='coin',quantity=1,success=True,witnesses=[],confirmed=True)
        assert c.post(w+'/transfer',headers=h,json=hidden).status_code==200
        assert context(c,h,w)==old
        body=dict(request_id=str(uuid4()),evidence_id=hidden['request_id'],subject_id='hero',relationship_revision=0,mood_revision=0,trust_delta=10,affection_delta=5,mood='joy',intensity=30,confirmed=True)
        assert c.post(path+'/social',headers=h,json=body).status_code==422
        turn=confirm_body(old['context_token'])
        assert c.post(path+'/dialogue',headers=h,json=turn).status_code==200
        before=context(c,h,w)
        body['evidence_id']=turn['request_id']
        assert c.post(path+'/social',headers=v,json=body).status_code==401
        assert c.get(path+'/social/hero',headers=v).status_code==401
        r=c.post(path+'/social',headers=h,json=body)
        assert r.status_code==200,r.text
        result=r.json()
        assert result['relationship']['trust']==10
        assert result['mood']['mood']=='joy'
        assert c.post(path+'/social',headers=h,json=body).json()['replayed'] is True
        assert c.post(path+'/social',headers=h,json=body|{'request_id':str(uuid4())}).status_code==409
        assert c.post(path+'/dialogue',headers=h,json=confirm_body(before['context_token'])).status_code==409
        data=json.loads(context(c,h,w)['messages'][1]['content'])
        assert data['relacao_com_interlocutor']['trust']==10
        assert data['estado_emocional']['mood']=='joy'
        for world,aid in [(w,'witness'),(other,'merchant')]:
            private=json.loads(context(c,h,world,aid)['messages'][1]['content'])
            assert private['relacao_com_interlocutor']['trust']==0
            assert private['estado_emocional']['mood']=='neutral'
        state=c.get(path+'/social/hero',headers=h).json()
        assert state['relationship']['revision']==1
    with client(s) as c:
        assert c.get(path+'/social/hero',headers=h).json()==state


def test_social_revision_and_bounds(tmp_path):
    s=Settings(tmp_path/'bounds.db');upgrade_database(s)
    with client(s) as c:
        h,_=auth(c);w=new(c,h);path=w+'/actors/merchant'
        def evidence():
            t=confirm_body(context(c,h,w)['context_token'])
            assert c.post(path+'/dialogue',headers=h,json=t).status_code==200
            return t['request_id']
        for i in range(5):
            body=dict(request_id=str(uuid4()),evidence_id=evidence(),subject_id='hero',relationship_revision=i,mood_revision=i,trust_delta=-25,fear_delta=25,mood='fear',intensity=80,confirmed=True)
            if i:
                assert c.post(path+'/social',headers=h,json=body|{'mood_revision':0}).status_code==409
            assert c.post(path+'/social',headers=h,json=body).status_code==200
        r=c.get(path+'/social/hero',headers=h).json()['relationship']
        assert r['trust']==-100 and r['fear']==100 and r['revision']==5


def test_social_evidence_list_is_private_and_removes_adjudicated_rows(tmp_path):
    s=Settings(tmp_path/'evidence.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);other=new(c,h)
        path=w+'/actors/merchant'
        hidden=dict(request_id=str(uuid4()),kind='theft',source='merchant',destination='hero',item='coin',quantity=1,success=True,witnesses=['witness'],confirmed=True)
        assert c.post(w+'/transfer',headers=h,json=hidden).status_code==200
        assert c.get(path+'/social-evidence',headers=h).json()==[]
        assert c.get(path+'/social-evidence',headers=v).status_code==401
        assert c.get(other+'/actors/merchant/social-evidence',headers=h).json()==[]
        witness=c.get(w+'/actors/witness/social-evidence',headers=h).json()
        assert witness[0]['id']==hidden['request_id']
        t=confirm_body(context(c,h,w)['context_token'])
        assert c.post(path+'/dialogue',headers=h,json=t).status_code==200
        rows=c.get(path+'/social-evidence',headers=h).json()
        assert len(rows)==1 and rows[0]['id']==t['request_id']
        assert set(rows[0])=={'id','sequence','description'}
        body=dict(request_id=str(uuid4()),evidence_id=t['request_id'],subject_id='hero',relationship_revision=0,mood_revision=0,mood='calm',intensity=10,confirmed=True)
        assert c.post(path+'/social',headers=h,json=body).status_code==200
        assert c.get(path+'/social-evidence',headers=h).json()==[]
        assert c.get(w+'/actors/witness/social-evidence',headers=h).json()==witness
