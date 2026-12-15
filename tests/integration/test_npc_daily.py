from test_campaign_import import package,PATH,OP,client,setup,BASE,issue,cmd,Settings,upgrade_database
from test_guided_effects import stock

def test_ambient_daily_routine_is_private_optional_and_idempotent(tmp_path):
    s=Settings(tmp_path/'daily.db');upgrade_database(s)
    with client(s) as c:
        h,v,old=setup(c);op=issue(c,h)
        p=package()
        p['items'].append(dict(id='bread',name='Pão'))
        p['stock'].append(dict(actor_id='merchant',item_id='bread',quantity=1))
        p['configuration'].update(npc_initiatives=True,npc_food_items=['bread'])
        r=c.post(PATH,headers=h,json=cmd(package=p));assert r.status_code==201,r.text
        wid=r.json()['world_id'];w=BASE+'/worlds/'+wid
        cfg=c.get(BASE+'/guided/'+wid,headers=h).json()['configuration']
        assert cfg['npc_daily_mode']=='ambient'
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True)).status_code==200
        assert c.post(w+'/actors/merchant/needs',headers=h,json=cmd(revision=0,expected_minute=600,operation='enable')).status_code==200
        clock=c.get(w+'/clock',headers=h).json()
        b=cmd(revision=clock['revision'],minutes=720)
        r=c.post(w+'/clock/advance',headers=h,json=b);assert r.status_code==200,r.text
        assert stock(c,h,w,'merchant','bread')==0
        assert c.get(w+'/actors/merchant/needs',headers=h).json()['needs']['hunger']==0
        assert c.post(w+'/clock/advance',headers=h,json=b).json()['replayed']
        assert stock(c,h,w,'merchant','bread')==0
        d=c.get(OP,headers=op).json()
        assert d['initiatives']==d['npc_meal']==d['npc_rest']==[]
        assert 'Comeu Pão' not in str(d)
        assert 'Comeu Pão' in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert 'Comeu Pão' not in str(c.get(w+'/knowledge/hero',headers=h).json())
        assert stock(c,h,w,'hero','coin')==7
        r=c.post(w+'/inspect',headers=h,json=cmd(actor_id='merchant',item='bread')).json()
        assert r['expected_quantity']==r['observed_quantity']==0
        clock=c.get(w+'/clock',headers=h).json()
        r=c.post(w+'/clock/advance',headers=h,json=cmd(revision=clock['revision'],minutes=720));assert r.status_code==200,r.text
        assert c.get(w+'/actors/merchant/needs',headers=h).json()['needs']['fatigue']==0
        assert stock(c,h,w,'merchant','bread')==0
        assert c.get(OP,headers=op).json()['initiatives']==[]
    with client(s) as c:
        assert stock(c,h,w,'merchant','bread')==0
        assert c.get(OP,headers=op).json()['npc_meal']==[]

def test_ambient_travel_advances_offscreen_routine_without_player_chore(tmp_path):
    from test_location_maps import location
    s=Settings(tmp_path/'daily-travel.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        a=location(c,h,w,'Praça');b=location(c,h,w,'Bosque')
        assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=a)).status_code==200
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Praça',confirmed=True,npc_initiatives=True,routes=[dict(id='walk',origin_id=a,destination_id=b,label='Viajar',minutes=1080,context='Bosque conhecido')])
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        assert c.post(w+'/actors/merchant/needs',headers=h,json=cmd(revision=0,expected_minute=480,operation='enable')).status_code==200
        d=c.get(OP,headers=op).json()
        body=cmd(revision=d['revision'],route_id=d['routes'][0]['id'])
        r=c.post(OP+'/travel',headers=op,json=body);assert r.status_code==200,r.text
        assert r.json()['location']['name']=='Bosque'
        assert r.json()['initiatives']==[]
        assert 'Descansei.' in str(c.get(w+'/knowledge/merchant',headers=h).json())
        assert 'Descansei.' not in str(c.get(w+'/knowledge/hero',headers=h).json())
        assert c.post(OP+'/travel',headers=op,json=body).json()==r.json()
