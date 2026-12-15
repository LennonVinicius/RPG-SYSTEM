from test_world_maps import client, setup, move, publish, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def layout(**changes):
    return dict(revision=0, confirmed=True, areas=[
        dict(id='gate',name='Portão',x=125,y=225),
        dict(id='room',name='Salão',x=400,y=225),
        dict(id='secret',name='Câmara secreta',x=675,y=225)],
        edges=[['gate','room'],['room','secret']]) | changes


def test_custom_layout_reveal_and_persistence(tmp_path):
    s=Settings(tmp_path/'layout.sqlite3'); upgrade_database(s)
    with client(s) as c:
        h,viewer,path=setup(c)
        assert c.put(path+'/layout',headers=h,json=layout()).status_code==200
        assert move(c,h,path,1,area='gate').status_code==200
        assert move(c,h,path,2,area='secret',operation='move').status_code==409
        assert move(c,h,path,2,area='room',operation='move').status_code==200
        assert move(c,h,path,3,aid='merchant',area='secret').status_code==200
        assert publish(c,h,path,4,['hero']).status_code==422
        p=dict(revision=4,target='projector',visible=['hero'],visible_areas=['gate','room'],confirmed=True)
        assert c.post(path+'/publish',headers=h,json=p|{'visible':['merchant']}).status_code==422
        assert c.post(path+'/publish',headers=h,json=p).status_code==200
        frozen=c.get(BASE+'/display/projector',headers=viewer).json()
        assert 'secret' not in str(frozen) and 'Mercador' not in str(frozen)
        assert frozen['snapshot']['map_view']['edges']==[['gate','room']]
        assert frozen['snapshot']['map_view']['markers']==[{'name':'Viajante','area':'room'}]
        edited=layout(revision=4);edited['areas'][1]['name']='Salão reformado'
        assert c.put(path+'/layout',headers=h,json=edited).status_code==200
        assert c.get(BASE+'/display/projector',headers=viewer).json()==frozen
    with client(s) as c:
        result=c.get(path,headers=h).json()
        assert result['areas']['room']=='Salão reformado' and result['positions']['merchant']=='secret'


def test_layout_validation_and_occupied_area(tmp_path):
    s=Settings(tmp_path/'layout.sqlite3'); upgrade_database(s)
    with client(s) as c:
        h,viewer,path=setup(c)
        b=layout()
        for bad in [layout(areas=b['areas']+[b['areas'][0]]),layout(edges=[['gate','missing']]),layout(edges=[['gate','gate']]),layout(edges=[['gate','room'],['room','gate']]),layout(areas=[b['areas'][0],dict(id='overlap',name='Overlap',x=130,y=225)]),layout(confirmed=False)]:
            assert c.put(path+'/layout',headers=h,json=bad).status_code==422
        assert c.put(path+'/layout',headers=viewer,json=b).status_code==401
        assert move(c,h,path,0).status_code==200
        assert c.put(path+'/layout',headers=h,json=b).status_code==409
        assert c.put(path+'/layout',headers=h,json=b|{'revision':1}).status_code==409
        assert c.get(path,headers=h).json()['positions']=={'hero':'entrance'}
        assert c.get(path,headers=h).json()['revision']==1
