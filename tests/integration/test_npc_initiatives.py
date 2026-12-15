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
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True)).status_code==200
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
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True)).status_code==200
        d=c.get(OP,headers=op).json()
        body=cmd(revision=d['revision'],initiative_id=d['initiatives'][0]['id'])
        _,pending=begin(c,op)
        assert pending['initiatives']==[]
        assert c.post(OP+'/initiative',headers=op,json=body).status_code==409
