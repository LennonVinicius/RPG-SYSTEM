import json
from test_world_dialogue import client,auth,new,context
from test_story_events import definition,resolution,command
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_goal_progress_is_perceived_and_private(tmp_path):
    s=Settings(tmp_path/'goals.db');upgrade_database(s)
    with client(s) as c:
        h,v=auth(c);w=new(c,h);other=new(c,h)
        path=w+'/actors/merchant/goals'
        first=c.post(w+'/story-events',headers=h,json=definition(earliest_minute=600)).json()['event_id']
        second=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        body=command(title='Construir uma biblioteca',share_with_actor=True,milestones=[dict(label='Obter livros',event_id=first),dict(label='SECRET_FUTURE',event_id=second)])
        assert c.post(path,headers=v,json=body).status_code==401
        assert c.get(path,headers=v).status_code==401
        assert c.post(other+'/actors/merchant/goals',headers=h,json=body).status_code==404
        r=c.post(path,headers=h,json=body)
        assert r.status_code==201,r.text
        assert c.post(path,headers=h,json=body).json()['replayed'] is True
        assert c.get(path,headers=h).json()[0]['completed']==0
        before=context(c,h,w)
        assert 'SECRET_FUTURE' not in str(before)
        assert 'Construir uma biblioteca' in str(before)
        assert 'Construir uma biblioteca' not in str(context(c,h,w,'witness'))
        assert c.post(w+'/story-events/'+second+'/resolve',headers=h,json=resolution(observations=[dict(actor_id='witness',description='Ouvi uma notícia.')])).status_code==200
        assert context(c,h,w)==before
        authz=command(enabled=True,private_result='PRIVATE_RESULT',observations=[dict(actor_id='merchant',description='Recebi os livros.')])
        assert c.post(w+'/story-events/'+first+'/timed',headers=h,json=authz).status_code==200
        assert c.post(w+'/clock/advance',headers=h,json=command(revision=0,minutes=120)).status_code==200
        g=c.get(path,headers=h).json()[0]
        assert g['completed']==1 and g['total']==2
        data=json.loads(context(c,h,w)['messages'][1]['content'])
        assert data['objetivos_pessoais'][0]['etapas_concluidas']==['Obter livros']
        assert 'SECRET_FUTURE' not in str(data) and 'PRIVATE_RESULT' not in str(data)
    with client(s) as c:
        assert c.get(path,headers=h).json()[0]==g
