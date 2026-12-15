from test_guided_npc import setup_contact,OP,cmd,client,BASE
from test_story_events import definition,resolution
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_contextual_initiative_requires_own_perceived_goal_and_is_one_shot(tmp_path):
    s=Settings(tmp_path/'context.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,lid=setup_contact(c)
        event=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        goal=c.post(w+'/actors/merchant/goals',headers=h,json=cmd(title='PRIVATE_GOAL',milestones=[dict(label='PRIVATE_STEP',event_id=event)])).json()['goal_id']
        cfg=c.get(BASE+'/guided/'+w.rsplit('/',1)[1],headers=h).json()['configuration']
        rule=dict(id='thanks',npc_id='merchant',location_id=lid,line='Tenho boas notícias!',goal_id=goal,goal_completed=1)
        config=cfg|dict(world_id=w.rsplit('/',1)[1],confirmed=True,npc_initiatives=True,initiative_rules=[rule])
        assert c.put(BASE+'/guided',headers=h,json=config|{'initiative_rules':[rule|{'npc_id':'witness'}]}).status_code==422
        assert c.put(BASE+'/guided',headers=h,json=config).status_code==200
        assert c.get(OP,headers=op).json()['initiatives']==[]
        assert c.post(w+'/story-events/'+event+'/resolve',headers=h,json=resolution(observations=[dict(actor_id='merchant',description='Recebi boas notícias.')])).status_code==200
        d=c.get(OP,headers=op).json()
        assert len(d['initiatives'])==1
        option=d['initiatives'][0]
        assert option['line']=='Tenho boas notícias!'
        assert 'PRIVATE_' not in str(d) and goal not in str(d)
        b=cmd(revision=d['revision'],initiative_id=option['id'])
        assert c.post(OP+'/initiative',headers=op,json=b).status_code==200
        assert c.get(OP,headers=op).json()['initiatives']==[]
        assert c.post(OP+'/initiative',headers=op,json=b).status_code==200
        assert c.put(BASE+'/guided',headers=h,json=config).status_code==200
        assert c.get(OP,headers=op).json()['initiatives']==[]
