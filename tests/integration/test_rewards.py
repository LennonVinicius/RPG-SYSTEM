from uuid import uuid4
from test_world_clock import client, setup, BASE
from test_quests import create, command
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):
    return dict(request_id=str(uuid4()),confirmed=True,actor_id='hero',reason='Aventura',xp=3)|kw


def test_reward_atomic_quest_and_beliefs(tmp_path):
    s=Settings(tmp_path/'rewards.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);path=w+'/rewards';qid=create(c,h,w,objectives=['Concluir']).json()['quest_id'];q=w+'/quests/'+qid
        b=body(quest_id=qid,source='merchant',item='coin',quantity=10)
        assert c.post(path,headers=h,json=b).status_code==409
        for rev,op,extra in [(1,'offer',{}),(2,'accept',{}),(3,'reveal',{'objective':0}),(4,'check',{'objective':0}),(5,'complete',{})]:
            assert command(c,h,q,rev,op,**extra).status_code==200
        assert c.post(path,headers=h,json=b|{'quantity':101}).status_code==409
        assert c.get(path,headers=h).json()['actors'][0]['xp']==0
        r=c.post(path,headers=h,json=b);assert r.status_code==200 and r.json()['total_xp']==3
        assert c.post(path,headers=h,json=b).json()['replayed'] is True
        assert c.post(path,headers=h,json=b|{'xp':4}).status_code==409
        assert c.post(path,headers=h,json=b|{'request_id':str(uuid4())}).status_code==409
        for aid,expected in [('hero',30),('merchant',90)]:
            r=c.post(w+'/inspect',headers=h,json={'request_id':str(uuid4()),'confirmed':True,'actor_id':aid,'item':'coin'}).json()
            assert r['observed_quantity']==r['expected_quantity']==expected
        assert c.get(w+'/knowledge/witness',headers=h).json()['observations']==[]
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
    with client(s) as c:
        assert c.get(path,headers=h).json()['actors'][0]['xp']==3
        assert len(c.get(path,headers=h).json()['grants'])==1


def test_manual_rewards_scope_and_validation(tmp_path):
    s=Settings(tmp_path/'rewards.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c);path=w+'/rewards'
        for invalid in [body(xp=0),body(xp=-1),body(actor_id='merchant'),body(source='hero',item='coin',quantity=1),body(quantity=1),body(source='merchant')]:
            assert c.post(path,headers=h,json=invalid).status_code==422
        assert c.post(path,headers=h,json=body(actor_id='missing')).status_code==404
        assert c.post(path,headers=v,json=body()).status_code==401
        assert c.get(path,headers=v).status_code==401
        assert c.post(path,headers=h,json=body()).json()['total_xp']==3
        assert c.post(path,headers=h,json=body()).json()['total_xp']==6
        assert c.get(other+'/rewards',headers=h).json()['actors'][0]['xp']==0
        assert c.get('/studio/rewards').status_code==200
        assert c.get('/live/assets/rewards.js').status_code==200
