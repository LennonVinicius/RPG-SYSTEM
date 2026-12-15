from test_world_clock import client,BASE
from test_art_assets import session,create,attach,png
from test_location_maps import location
from test_guided_movement import cmd
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_floor_art_requires_full_disclosure_and_current_layout(tmp_path):
    settings=Settings(tmp_path/'floor.db');upgrade_database(settings)
    with client(settings) as c:
        h,tv,projector=session(c)
        w=BASE+'/worlds/'+c.post(BASE+'/worlds',headers=h,json={'name':'Mapa teste'}).json()['id']
        lid=location(c,h,w,'Loja')
        assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=lid)).status_code==200
        p=w+'/map';q='?location_id='+lid;url=w+'/floor-art/'+lid
        layout=dict(revision=0,confirmed=True,areas=[dict(id='a',name='Entrada',x=125,y=225),dict(id='b',name='Salão',x=400,y=225)],edges=[['a','b']])
        assert c.put(p+'/layout'+q,headers=h,json=layout).status_code==200
        aid=create(c,h)
        assert attach(c,h,aid,png((160,90))).status_code==200
        wrong=create(c,h,title='Proporção errada')
        assert attach(c,h,wrong,png()).status_code==200
        body=dict(revision=0,map_revision=1,asset_id=aid,confirmed=True)
        assert c.put(url,headers=tv,json=body).status_code==401
        assert c.put(url,headers=h,json=body|{'asset_id':wrong}).status_code==422
        r=c.put(url,headers=h,json=body);assert r.status_code==200,r.text
        assert r.json()['valid']
        assert c.put(url,headers=h,json=body).status_code==409
        pub=dict(revision=1,target='projector',visible=[],visible_areas=['a'],confirmed=True)
        assert c.post(p+'/publish'+q,headers=h,json=pub).status_code==200
        snap=c.get(BASE+'/display/projector',headers=projector).json()
        assert 'floor_art' not in snap['snapshot']['map_view']
        img=lambda rev:BASE+'/display/projector/art/'+aid+'?revision='+str(rev)
        assert c.get(img(snap['revision']),headers=projector).status_code==404
        printed=c.post(w+'/print/map'+q,headers=h,json=dict(revision=1,areas=['a'],confirmed=True))
        assert printed.status_code==200 and 'data:image/png;base64' not in printed.text
        assert c.post(p+'/publish'+q,headers=h,json=pub|{'visible_areas':['a','b']}).status_code==200
        snap=c.get(BASE+'/display/projector',headers=projector).json()
        assert snap['snapshot']['map_view']['floor_art']==aid
        assert c.get(img(snap['revision']),headers=projector).status_code==200
        assert c.get(img(snap['revision']),headers=tv).status_code==401
        assert c.get(img(snap['revision']-1),headers=projector).status_code==404
        assert c.get(BASE+'/display/tv',headers=tv).json()['revision']==0
        printed=c.post(w+'/print/map'+q,headers=h,json=dict(revision=1,areas=['a','b'],confirmed=True))
        assert printed.status_code==200 and 'data:image/png;base64' in printed.text
        # Placement changes map revision but not the approved geometry.
        assert c.put(p+'/position'+q,headers=h,json=dict(revision=1,actor_id='hero',area='a',operation='place',confirmed=True)).status_code==200
        assert c.get(url,headers=h).json()['valid']
        op=issue(c,h)
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',exploration=dict(location_id=lid,areas=['a','b']),confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        op_path='/api/v1/operator/campaign'
        state=c.get(op_path,headers=op).json()
        assert state['exploration']['floor_art']==aid
        assert c.post(op_path+'/map',headers=op,json=dict(token=state['exploration']['token'],target='projector',confirmed=True)).status_code==200
        layout['areas'][1]['name']='Salão alterado'
        assert c.put(p+'/layout'+q,headers=h,json=layout|{'revision':2}).status_code==200
        assert not c.get(url,headers=h).json()['valid']
        assert c.post(op_path+'/map',headers=op,json=dict(token=state['exploration']['token'],target='projector',confirmed=True)).status_code==409
        assert c.post(p+'/publish'+q,headers=h,json=pub|{'revision':3,'visible_areas':['a','b']}).status_code==200
        snap=c.get(BASE+'/display/projector',headers=projector).json()
        assert 'floor_art' not in snap['snapshot']['map_view']
        assert c.get(img(snap['revision']),headers=projector).status_code==404
    with client(settings) as c:
        assert c.get(url,headers=h).json()['asset_id']==aid
        assert not c.get(url,headers=h).json()['valid']
