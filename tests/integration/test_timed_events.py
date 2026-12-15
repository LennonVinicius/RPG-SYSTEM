from test_story_events import client,setup,BASE,command,definition
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_timed_event_private_and_no_cascade(tmp_path):
    s=Settings(tmp_path/'timed.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);path=w+'/story-events'
        first=c.post(path,headers=h,json=definition(earliest_minute=600)).json()['event_id']
        second=c.post(path,headers=h,json=definition(earliest_minute=600,prerequisite_id=first)).json()['event_id']
        authorization=command(enabled=True,private_result='SECRET_PRIVATE',observations=[dict(actor_id='merchant',description='Ouvi o sino distante.')])
        assert c.post(path+'/'+first+'/timed',headers=v,json=authorization).status_code==401
        assert c.post(path+'/'+first+'/timed',headers=h,json=authorization|{'observations':[dict(actor_id='hero',description='x')]}).status_code==422
        for eid in (first,second):
            assert c.post(path+'/'+eid+'/timed',headers=h,json=authorization|{'request_id':command()['request_id']}).status_code==200
        b=command(revision=0,minutes=120)
        r=c.post(w+'/clock/advance',headers=h,json=b)
        assert r.status_code==200,r.text
        assert r.json()['timed_events']==[first]
        assert c.post(w+'/clock/advance',headers=h,json=b).json()['replayed'] is True
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==['Ouvi o sino distante.']
        assert c.get(w+'/knowledge/hero',headers=h).json()['observations']==[]
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        r=c.post(w+'/clock/advance',headers=h,json=command(revision=1,minutes=1))
        assert r.json()['timed_events']==[second]
    with client(s) as c:
        events=c.get(path,headers=h).json()['events']
        assert all(e['status']=='fired' for e in events)
