from uuid import uuid4
from test_world_clock import client,setup,schedule,advance,BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_opt_in_routines_persist_without_publication(tmp_path):
    s=Settings(tmp_path/'routines.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);p=w+'/clock'
        assert c.put(p+'/schedule',headers=h,json=schedule()).status_code==200
        b=advance(simulate_routines=True)
        r=c.post(p+'/advance',headers=h,json=b)
        assert r.status_code==200,r.text
        assert len(r.json()['routine_transitions'])==1
        assert r.json()['routine_transitions'][0]['after']['activity']=='Descansando'
        assert c.post(p+'/advance',headers=h,json=b).json()['replayed']
        obs=c.get(w+'/knowledge/merchant',headers=h).json()['observations']
        assert len(obs)==1 and 'Descansando' in str(obs)
        assert c.get(w+'/knowledge/hero',headers=h).json()['observations']==[]
        assert c.get(w+'/knowledge/witness',headers=h).json()['observations']==[]
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        assert c.post(p+'/advance',headers=v,json=advance(revision=2,minutes=480,simulate_routines=True)).status_code==401
        assert c.post(p+'/advance',headers=h,json=advance(revision=2,minutes=480,simulate_routines=True)).status_code==200
        assert 'Encerrei' in str(c.get(w+'/knowledge/merchant',headers=h).json())
    with client(s) as c:
        assert c.get(p,headers=h).json()['revision']==3
        assert len(c.get(w+'/knowledge/merchant',headers=h).json()['observations'])==2
        assert len(c.get(w,headers=h).json()['events'])==2
