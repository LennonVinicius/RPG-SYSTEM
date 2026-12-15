from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/campaign'


def cmd(**kw):return dict(request_id=str(uuid4()),confirmed=True)|kw


def turn(c,op):
    d=c.get(OP,headers=op).json();rid=str(uuid4())
    d=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Olá')).json()
    d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='dialogue',instruction='Conversa',test=None))).json()
    b=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='Conversa concluída.'))
    r=c.post(OP+'/finish',headers=op,json=b);assert r.status_code==200,r.text
    assert c.post(OP+'/finish',headers=op,json=b).status_code==409
    return r.json()


def test_conditional_events_one_shot_and_filtered_projection(tmp_path):
    s=Settings(tmp_path/'automatic.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        path=w+'/story-events'
        first=c.post(path,headers=h,json=cmd(title='PRIVATE_FIRST',private_plan='PRIVATE_PLAN',earliest_minute=600)).json()['event_id']
        second=c.post(path,headers=h,json=cmd(title='PRIVATE_SECOND',private_plan='PRIVATE_PLAN_2',prerequisite_id=first)).json()['event_id']
        rule=dict(event_id=first,category='dialogue',outcome='no_effect',private_result='PRIVATE_RESULT',announcement=dict(speaker='Narrador',narration='Um sino toca.'),observations=[dict(actor_id='hero',description='Ouvi um sino.')])
        hidden=dict(event_id=second,category='dialogue',outcome='no_effect',private_result='HIDDEN_RESULT',observations=[dict(actor_id='merchant',description='Iniciei minha tarefa.')])
        rules=dict(revision=0,rules=[rule,hidden],confirmed=True)
        assert c.put(w+'/automatic-events',headers=h,json=rules).status_code==200
        assert c.get(w+'/automatic-events',headers=op).status_code==401
        assert c.get(w+'/automatic-events',headers=v).status_code==401
        assert c.put(w+'/automatic-events',headers=h,json=rules).status_code==409
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)).status_code==200
        d=turn(c,op)
        assert 'announcements' not in d['history'][-1]
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=0,minutes=120)).status_code==200
        d=turn(c,op)
        assert d['history'][-1]['announcements']==[rule['announcement']]
        assert 'PRIVATE_' not in str(d) and 'HIDDEN_RESULT' not in str(d)
        events={e['id']:e for e in c.get(path,headers=h).json()['events']}
        assert events[first]['status']=='fired' and events[second]['status']=='pending'
        body=dict(revision=d['revision'],sequence=d['history'][-1]['sequence'],confirmed=True)
        assert c.post(OP+'/announcement',headers=v,json=body).status_code==401
        assert c.post(OP+'/announcement',headers=op,json=body).status_code==200
        handoff=c.get('/api/v1/operator',headers=op).json()
        assert handoff['handoff']['line']=='Um sino toca.' and handoff['handoff']['targets']==['tv']
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0
        d=turn(c,op)
        assert 'announcements' not in d['history'][-1] and 'HIDDEN_RESULT' not in str(d)
        assert c.post(OP+'/announcement',headers=op,json=body).status_code==409
        assert 'Iniciei minha tarefa.' in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert 'Iniciei minha tarefa.' not in str(c.get(w+'/knowledge/hero',headers=h).json())
        assert c.get(w+'/knowledge/witness',headers=h).json()['observations']==[]
        d=turn(c,op)
        assert sum(len(t.get('announcements',[])) for t in d['history'])==1
    with client(s) as c:
        events={e['id']:e for e in c.get(path,headers=h).json()['events']}
        assert events[first]['status']==events[second]['status']=='fired'
        assert c.get(w+'/automatic-events',headers=h).json()['revision']==1
