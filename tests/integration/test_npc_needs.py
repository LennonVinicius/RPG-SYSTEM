import json
from uuid import uuid4
from test_world_dialogue import client,auth,new,context
from backend.core.config import Settings
from backend.core.database import upgrade_database


def cmd(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_needs_follow_fictional_time_and_remain_private(tmp_path):
    s=Settings(tmp_path/'needs.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);other=new(c,h)
        path=w+'/actors/merchant/needs'
        before=context(c,h,w)
        assert c.get(path,headers=v).status_code==401
        assert c.get(path,headers=h).json()['enabled'] is False
        b=cmd(revision=0,expected_minute=480,operation='enable')
        assert c.post(path,headers=v,json=b).status_code==401
        assert c.post(path,headers=h,json=b).status_code==200
        assert c.post(path,headers=h,json=b).json()['replayed'] is True
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=720)).status_code==200
        state=c.get(path,headers=h).json()
        assert state['needs']==dict(hunger=24,fatigue=16,social=8)
        assert state['suggestion']=='eat'
        assert c.get(w+'/actors/witness/needs',headers=h).json()['enabled'] is False
        assert c.get(other+'/actors/merchant/needs',headers=h).json()['enabled'] is False
        data=json.loads(context(c,h,w)['messages'][1]['content'])
        assert data['necessidades']==state['needs']
        assert context(c,h,w)['context_token']!=before['context_token']
        meal=cmd(revision=1,expected_minute=1200,operation='eat')
        assert c.post(path,headers=h,json=meal|{'expected_minute':480}).status_code==409
        assert c.post(path,headers=h,json=meal).status_code==200
        assert c.post(path,headers=h,json=meal).json()['replayed'] is True
        after=c.get(path,headers=h).json()
        assert after['needs']['hunger']==0 and after['needs']['fatigue']==16
        assert c.get(w+'/clock',headers=h).json()['minute']==1200
        assert 'Fiz uma refeição.' in c.get(w+'/knowledge/merchant',headers=h).json()['observations']
        assert c.get(w+'/knowledge/witness',headers=h).json()['observations']==[]
    with client(s) as c:
        assert c.get(path,headers=h).json()==after
