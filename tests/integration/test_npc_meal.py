
from test_campaign_import import package,PATH,OP,client,setup,BASE,issue,cmd,Settings,upgrade_database
from test_guided_effects import stock

def test_meal_consumes_owned_food_and_updates_subjective_inventory(tmp_path):
    s=Settings(tmp_path/'meal.db');upgrade_database(s)
    with client(s) as c:
        h,v,old=setup(c);op=issue(c,h)
        p=package()
        p['items'].append(dict(id='bread',name='Pão'))
        p['stock'].append(dict(actor_id='merchant',item_id='bread',quantity=2))
        p['configuration'].update(npc_initiatives=True,npc_daily_mode='manual',npc_food_items=['bread'])
        r=c.post(PATH,headers=h,json=cmd(package=p));assert r.status_code==201,r.text
        wid=r.json()['world_id'];w=BASE+'/worlds/'+wid
        cfg=c.get(BASE+'/guided/'+wid,headers=h).json()['configuration']
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True,npc_food_items=['coin'])).status_code==422
        assert c.put(BASE+'/guided',headers=h,json=cfg|dict(world_id=wid,confirmed=True)).status_code==200
        assert c.post(w+'/actors/merchant/needs',headers=h,json=cmd(revision=0,expected_minute=600,operation='enable')).status_code==200
        clock=c.get(w+'/clock',headers=h).json()
        assert c.post(w+'/clock/advance',headers=h,json=cmd(revision=clock['revision'],minutes=720)).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['npc_meal']==[]
        r=c.post(OP+'/initiative',headers=op,json=cmd(revision=d['revision'],initiative_id=d['initiatives'][0]['id']));assert r.status_code==200,r.text
        d=r.json();meal=d['npc_meal'][0]
        assert meal['foods']==[{'id':'bread','name':'Pão'}]
        assert stock(c,h,w,'merchant','bread')==2
        b=cmd(revision=d['revision'],source_id=meal['source_id'],item_id='bread')
        assert c.post(OP+'/npc-meal',headers=v,json=b).status_code==401
        assert c.post(OP+'/npc-meal',headers=op,json=b|{'item_id':'map'}).status_code==409
        r=c.post(OP+'/npc-meal',headers=op,json=b);assert r.status_code==200,r.text
        d=r.json();assert d['npc_meal']==[]
        assert stock(c,h,w,'merchant','bread')==1
        assert c.get(w+'/actors/merchant/needs',headers=h).json()['needs']['hunger']==0
        assert c.post(OP+'/npc-meal',headers=op,json=b).json()==d
        assert c.post(OP+'/npc-meal',headers=op,json=cmd(revision=d['revision'],source_id=meal['source_id'],item_id='bread')).status_code==409
        r=c.post(w+'/inspect',headers=h,json=cmd(actor_id='merchant',item='bread')).json()
        assert r['expected_quantity']==r['observed_quantity']==1
    with client(s) as c:
        assert stock(c,h,w,'merchant','bread')==1
        assert c.get(OP,headers=op).json()['npc_meal']==[]
