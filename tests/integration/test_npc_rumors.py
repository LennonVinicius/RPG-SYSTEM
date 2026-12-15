import json
from uuid import uuid4
from test_world_dialogue import client,auth,new,context,confirm_body
from backend.core.config import Settings
from backend.core.database import upgrade_database


def cmd(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_rumor_transmission_is_subjective_private_and_idempotent(tmp_path):
    s=Settings(tmp_path/'rumor.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);other=new(c,h)
        source=w+'/actors/witness';recipient=w+'/actors/merchant'
        hidden=cmd(kind='theft',source='merchant',destination='hero',item='coin',quantity=3,success=True,witnesses=['witness'])
        assert c.post(w+'/transfer',headers=h,json=hidden).status_code==200
        before=context(c,h,w)
        assert c.get(source+'/rumor-sources',headers=v).status_code==401
        assert c.get(recipient+'/rumor-sources',headers=h).json()==[]
        assert c.get(other+'/actors/witness/rumor-sources',headers=h).json()==[]
        rows=c.get(source+'/rumor-sources',headers=h).json()
        assert rows[0]['id']==hidden['request_id'] and rows[0]['hops']==0
        body=cmd(recipient_id='merchant',evidence_id=hidden['request_id'])
        assert c.post(source+'/rumors',headers=v,json=body).status_code==401
        assert c.post(other+'/actors/witness/rumors',headers=h,json=body).status_code==422
        assert c.post(recipient+'/rumors',headers=h,json=cmd(recipient_id='witness',evidence_id=hidden['request_id'])).status_code==422
        r=c.post(source+'/rumors',headers=h,json=body)
        assert r.status_code==200,r.text
        assert r.json()['hops']==1
        assert c.post(source+'/rumors',headers=h,json=body).json()['replayed'] is True
        assert c.post(source+'/rumors',headers=h,json=body|{'request_id':str(uuid4())}).status_code==409
        assert c.post(recipient+'/rumors',headers=h,json=cmd(recipient_id='witness',evidence_id=body['request_id'])).status_code==409
        after=context(c,h,w)
        assert after['context_token']!=before['context_token']
        observed=json.loads(after['messages'][1]['content'])['observacoes_recentes']
        assert 'Relato indireto, não confirmado, de Visitante' in observed[-1]
        assert 'furtar 3' in observed[-1]
        assert c.post(recipient+'/dialogue',headers=h,json=confirm_body(before['context_token'])).status_code==409
        assert c.get(recipient+'/rumor-sources',headers=h).json()[0]['hops']==1
        # The rumor does not update expected or actual inventory.
        r=c.post(w+'/inspect',headers=h,json=cmd(actor_id='merchant',item='coin'))
        assert r.status_code==200 and r.json()['difference']==-3
        assert 'Relato indireto' not in str(c.get(w+'/knowledge/hero',headers=h).json())
    with client(s) as c:
        assert any('Relato indireto' in x for x in c.get(w+'/knowledge/merchant',headers=h).json()['observations'])
