from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def create(c,h,w,**kw):
    return c.post(w+'/quests',headers=h,json=body(title='O mapa',description='Procure o mapa.',private_notes='PRIVATE_SENTINEL',objectives=['Encontrar mapa','SECRET_OBJECTIVE'])|kw)


def command(c,h,path,rev,op,**kw):
    return c.post(path+'/command',headers=h,json=body(revision=rev,operation=op)|kw)


def test_quest_journal_privacy_and_lifecycle(tmp_path):
    s=Settings(tmp_path/'quest.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);qid=create(c,h,w).json()['quest_id'];path=w+'/quests/'+qid
        assert command(c,h,path,1,'publish',target='tv').status_code==409
        assert command(c,h,path,1,'offer').json()['revision']==2
        assert command(c,h,path,2,'reveal',objective=0).status_code==200
        assert command(c,h,path,3,'accept').status_code==200
        assert command(c,h,path,4,'complete').status_code==409
        assert command(c,h,path,4,'check',objective=1).status_code==409
        assert command(c,h,path,4,'check',objective=0).status_code==200
        b=body(revision=5,operation='publish',target='tv')
        assert c.post(path+'/command',headers=h,json=b).status_code==200
        public=c.get(BASE+'/display/tv',headers=v).json()
        assert public['snapshot']['quest_view']['objectives']==[{'text':'Encontrar mapa','done':True}]
        assert 'PRIVATE_SENTINEL' not in str(public) and 'SECRET_OBJECTIVE' not in str(public) and qid not in str(public)
        assert c.post(path+'/command',headers=h,json=b).json()['replayed'] is True
        assert c.get(BASE+'/display/tv',headers=v).json()==public
        assert command(c,h,path,5,'reveal',objective=1).status_code==200
        assert command(c,h,path,6,'check',objective=1).status_code==200
        assert command(c,h,path,7,'complete').json()['status']=='completed'
        assert c.get(BASE+'/display/tv',headers=v).json()==public
    with client(s) as c:
        q=c.get(w+'/quests',headers=h).json()[0]
        assert q['status']=='completed' and q['revision']==8


def test_prerequisite_permissions_and_transitions(tmp_path):
    s=Settings(tmp_path/'quest.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c)
        event=c.post(w+'/story-events',headers=h,json=body(title='Chegada',private_plan='Plano')).json()['event_id']
        assert create(c,h,other,prerequisite_id=event).status_code==404
        qid=create(c,h,w,prerequisite_id=event).json()['quest_id'];path=w+'/quests/'+qid
        assert command(c,h,path,1,'offer').status_code==409
        assert c.post(w+'/story-events/'+event+'/resolve',headers=h,json=body(decision='fire',private_result='Ocorreu')).status_code==200
        assert command(c,h,path,1,'offer').status_code==200
        assert command(c,h,path,1,'accept').status_code==409
        assert command(c,v,path,2,'accept').status_code==401
        assert c.get(w+'/quests',headers=v).status_code==401
        assert command(c,h,path,2,'decline').json()['status']=='declined'
        assert command(c,h,path,3,'accept').status_code==409
        assert c.get(other+'/quests',headers=h).json()==[]
        assert c.get('/studio/quests').status_code==200
        assert c.get('/live/assets/quests.js').status_code==200


def test_alternative_completion_path_only_reveals_selected_outcome(tmp_path):
    s=Settings(tmp_path/'quest-branches.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c)
        events=[c.post(w+'/story-events',headers=h,json=body(title='PRIVATE_ROUTE_'+str(i),private_plan='Plano')).json()['event_id'] for i in range(2)]
        paths=[dict(event_id=e,objective=i) for i,e in enumerate(events)]
        qid=create(c,h,w,completion_paths=paths).json()['quest_id'];path=w+'/quests/'+qid
        assert command(c,h,path,1,'offer').status_code==200
        assert command(c,h,path,2,'accept').status_code==200
        b=body(decision='fire',private_result='Negociação concluída')
        r=c.post(w+'/story-events/'+events[0]+'/resolve',headers=h,json=b);assert r.status_code==200,r.text
        q=c.get(w+'/quests',headers=h).json()[0]
        assert q['status']=='completed' and q['revision']==4
        assert q['progress']==[dict(visible=True,done=True),dict(visible=False,done=False)]
        assert c.post(w+'/story-events/'+events[0]+'/resolve',headers=h,json=b).json()['replayed']
        assert c.post(w+'/story-events/'+events[1]+'/resolve',headers=h,json=body(decision='fire',private_result='Outra via')).status_code==200
        assert c.get(w+'/quests',headers=h).json()[0]==q
        assert command(c,h,path,4,'publish',target='tv').status_code==200
        public=c.get(BASE+'/display/tv',headers=v).json()
        assert public['snapshot']['quest_view']['objectives']==[dict(text='Encontrar mapa',done=True)]
        assert 'SECRET_OBJECTIVE' not in str(public) and 'PRIVATE_ROUTE' not in str(public)
    with client(s) as c:
        assert c.get(w+'/quests',headers=h).json()[0]['status']=='completed'

def test_path_does_not_accept_hidden_or_offered_quests(tmp_path):
    s=Settings(tmp_path/'quest-offered.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c)
        eid=c.post(w+'/story-events',headers=h,json=body(title='Evento',private_plan='Plano')).json()['event_id']
        assert create(c,h,w,completion_paths=[dict(event_id=eid,objective=5)]).status_code==422
        qid=create(c,h,w,completion_paths=[dict(event_id=eid,objective=0)]).json()['quest_id']
        assert command(c,h,w+'/quests/'+qid,1,'offer').status_code==200
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=body(decision='fire',private_result='Ocorreu')).status_code==200
        assert c.get(w+'/quests',headers=h).json()[0]['status']=='offered'
