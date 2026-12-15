from test_world_clock import client,setup,BASE
from test_operator import issue
from test_guided_combat import cmd
from test_quests import create as quest,command as quest_command
from test_handouts import create as document,command as doc_command
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/table'


def test_table_revealed_materials_and_session_resume(tmp_path):
    s=Settings(tmp_path/'table.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        q=quest(c,h,w).json()['quest_id']
        hidden=quest(c,h,w,title='HIDDEN_QUEST').json()['quest_id']
        assert quest_command(c,h,w+'/quests/'+q,1,'offer').status_code==200
        assert quest_command(c,h,w+'/quests/'+q,2,'reveal',objective=0).status_code==200
        d=document(c,h,w).json()['document_id']
        hidden_doc=document(c,h,w,title='HIDDEN_DOCUMENT').json()['document_id']
        assert doc_command(c,h,w+'/documents/'+d,1,'reveal',section=0).status_code==200
        assert c.get(OP,headers=v).status_code==401
        assert c.get(OP,headers=h).status_code==401
        data=c.get(OP,headers=op).json()
        assert data['quests'][0]['objectives']==[dict(text='Encontrar mapa',done=False)]
        assert len(data['documents'])==1
        assert all(x not in str(data) for x in ['SECRET_OBJECTIVE','SECRET_SECTION','PRIVATE_NOTE','HIDDEN_QUEST','HIDDEN_DOCUMENT',hidden,hidden_doc])
        assert c.post(OP+'/present',headers=op,json=cmd(kind='quest',item_id=hidden,revision=1)).status_code==404
        assert c.post(OP+'/present',headers=op,json=cmd(kind='document',item_id=hidden_doc,revision=1)).status_code==404
        assert c.post(OP+'/present',headers=op,json=cmd(kind='document',item_id=d,revision=1)).status_code==409
        assert c.post(OP+'/present',headers=op,json=cmd(kind='document',item_id=d,revision=2)).status_code==200
        out=c.get(OP,headers=op).json()['output']
        assert out['handoff']['targets']==['tv']
        assert c.post('/api/v1/operator/publish',headers=op,json=dict(revision=out['revision'],target='tv',confirmed=True)).status_code==200
        assert c.get(BASE+'/display/tv',headers=v).json()['snapshot']['document_view']['sections']==data['documents'][0]['sections']
        assert c.get(BASE+'/displays',headers=h).json()['projector']['revision']==0
        b=cmd()
        r=c.post(OP+'/start',headers=op,json=b);assert r.status_code==201,r.text
        sid=r.json()['session_id']
        assert c.post(OP+'/start',headers=op,json=b).json()['replayed']
        assert c.post(OP+'/start',headers=op,json=cmd()).status_code==409
        before=c.get(OP,headers=op).json()
        end=cmd(session_id=sid,public_summary='Encontramos uma carta.')
        r=c.post(OP+'/finish',headers=op,json=end);assert r.status_code==200,r.text
        assert c.post(OP+'/finish',headers=op,json=end).json()['replayed']
        data=c.get(OP,headers=op).json()
        assert data['clock']==before['clock'] and data['party']==before['party']
        assert data['session'] is None and data['previous']['public_summary']=='Encontramos uma carta.'
    with client(s) as c:
        assert c.get(OP,headers=op).json()['previous']['id']==sid
        assert c.post(OP+'/start',headers=op,json=cmd()).json()['number']==2


def test_table_pending_and_printed_profile(tmp_path):
    s=Settings(tmp_path/'table.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',display_mode='printed_tablet',confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        sid=c.post(OP+'/start',headers=op,json=cmd()).json()['session_id']
        d=c.get('/api/v1/operator/campaign',headers=op).json()
        assert c.post('/api/v1/operator/campaign/attempt',headers=op,json=dict(revision=d['revision'],request_id=cmd()['request_id'],actor_id='hero',attempt='Olá')).status_code==200
        assert c.post(OP+'/finish',headers=op,json=cmd(session_id=sid,public_summary='Resumo')).status_code==409
        assert c.post(OP+'/present',headers=op,json=cmd(kind='recap',item_id=sid,revision=0)).status_code==403
        assert c.get(OP,headers=op).json()['pending']
        assert c.get('/operator/table').status_code==200


def test_prepared_quest_reward_revealed_only_after_completion_and_claimed_once(tmp_path):
    s=Settings(tmp_path/'table-reward.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)).status_code==200
        eid=c.post(w+'/story-events',headers=h,json=cmd(title='Evento',private_plan='PRIVATE_PLAN')).json()['event_id']
        reward=dict(actor_id='hero',xp=3,source='merchant',item='map',quantity=1)
        r=quest(c,h,w,objectives=['Concluir'],completion_paths=[dict(event_id=eid,objective=0)],planned_rewards=[reward]);assert r.status_code==201,r.text
        qid=r.json()['quest_id'];path=w+'/quests/'+qid
        assert c.get(OP,headers=op).json()['rewards']==[]
        assert c.post(OP+'/claim-reward',headers=op,json=cmd(quest_id=qid,actor_id='hero',revision=1)).status_code==409
        assert quest_command(c,h,path,1,'offer').status_code==200
        assert quest_command(c,h,path,2,'accept').status_code==200
        assert c.get(OP,headers=op).json()['rewards']==[]
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=cmd(decision='fire',private_result='Concluído')).status_code==200
        data=c.get(OP,headers=op).json()
        assert len(data['rewards'])==1
        available=data['rewards'][0]
        assert available['item']=='Mapa antigo' and available['xp']==3
        assert 'source' not in available and 'PRIVATE_PLAN' not in str(data)
        b=cmd(quest_id=qid,actor_id='hero',revision=available['revision'])
        assert c.post(OP+'/claim-reward',headers=v,json=b).status_code==401
        assert c.post(OP+'/claim-reward',headers=op,json=b|{'xp':999}).status_code==422
        r=c.post(OP+'/claim-reward',headers=op,json=b);assert r.status_code==200,r.text
        assert r.json()['total_xp']==3
        assert c.post(OP+'/claim-reward',headers=op,json=b).json()['replayed']
        assert c.post(OP+'/claim-reward',headers=op,json=b|{'request_id':cmd()['request_id']}).status_code==409
        assert c.get(OP,headers=op).json()['rewards']==[]
        from test_guided_effects import stock
        assert stock(c,h,w,'hero','map')==1 and stock(c,h,w,'merchant','map')==0
    with client(s) as c:
        assert c.get(OP,headers=op).json()['party'][0]['xp']==3
        assert c.get(OP,headers=op).json()['rewards']==[]
