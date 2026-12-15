from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_physical_roll_preview_and_record(tmp_path):
    s=Settings(tmp_path/'roll.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/actions'
        roll=dict(pool=2,difficulty=2,initial=[3,6],extra=[6,4],threshold=4)
        attempt=dict(actor_id='hero',attempt='Abrir passagem',roll=roll)
        before=c.get(w,headers=h).json()
        r=c.post(p+'/roll-preview',headers=h,json=attempt)
        assert r.status_code==200 and r.json()['success']
        assert c.get(w,headers=h).json()==before
        assert c.post(p+'/roll-preview',headers=v,json=attempt).status_code==401
        b=dict(**attempt,request_id=str(uuid4()),confirmed=True,category='environment',outcome='success',private_result='Passagem aberta',observations=[])
        assert c.post(p+'/resolve',headers=h,json=b|{'outcome':'failure'}).status_code==422
        assert c.get(w,headers=h).json()==before
        r=c.post(p+'/resolve',headers=h,json=b)
        assert r.status_code==200,r.text
        assert r.json()['roll']['remaining_normal']==1
        assert c.post(p+'/resolve',headers=h,json=b).json()['replayed']
        assert c.post(p+'/resolve',headers=h,json=b|{'roll':roll|{'difficulty':1}}).status_code==409
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
    with client(s) as c:
        event=c.get(w,headers=h).json()['events'][0]
        assert event['request']['roll']['extra']==[6,4]
        assert event['result']['roll']['rule_version']=='retropunk-2017/fixed-d6-v1'
