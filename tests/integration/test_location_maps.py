from uuid import uuid4
from test_world_clock import client,setup,BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def cmd(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def location(c,h,w,name):
    r=c.post(w+'/journey',headers=h,json=cmd(operation='create_location',value='bakery',name=name))
    assert r.status_code==200,r.text
    return r.json()['location_id']


def test_separate_location_layout_positions_and_print(tmp_path):
    s=Settings(tmp_path/'maps.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c)
        a=location(c,h,w,'Loja A');b=location(c,h,w,'Loja B')
        p=w+'/map'
        qa='?location_id='+a;qb='?location_id='+b
        assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=a)).status_code==200
        assert c.get(p,headers=h).json()['active_location_id']==a
        layout={'revision':0,'confirmed':True,'areas':[{'id':'a','name':'Área A','x':125,'y':225}],'edges':[]}
        assert c.put(p+'/layout'+qa,headers=h,json=layout).status_code==200
        assert c.put(p+'/position'+qa,headers=h,json=dict(revision=1,confirmed=True,actor_id='hero',area='a',operation='place')).status_code==200
        assert c.get(p+qb,headers=h).json()['revision']==0
        assert c.get(p,headers=h).json()['revision']==0
        layout['areas'][0]['name']='SECRET_B'
        assert c.put(p+'/layout'+qb,headers=h,json=layout).status_code==200
        assert c.get(p+qb,headers=h).json()['positions']=={}
        assert c.get(other+'/map'+qa,headers=h).status_code==404
        assert c.get(p+qa,headers=v).status_code==401
        pub=dict(revision=2,confirmed=True,target='tv',visible=['hero'],visible_areas=['a'])
        assert c.post(p+'/publish'+qa,headers=h,json=pub).status_code==200
        assert 'SECRET_B' not in str(c.get(BASE+'/display/tv',headers=v).json())
        r=c.post(w+'/print/map'+qa,headers=h,json=dict(revision=2,areas=['a'],confirmed=True))
        assert r.status_code==200 and 'Área A' in r.text and 'SECRET_B' not in r.text
    with client(s) as c:
        assert c.get(p+qa,headers=h).json()['positions']=={'hero':'a'}
        assert c.get(p+qb,headers=h).json()['areas']=={'a':'SECRET_B'}
