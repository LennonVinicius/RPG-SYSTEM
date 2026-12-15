from test_world_clock import client,setup,BASE
from test_operator import issue
from test_location_maps import location,cmd
from test_story_events import definition,resolution
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/campaign'


def test_travel_replaces_context_map_and_old_displays(tmp_path):
    s=Settings(tmp_path/'travel.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        a=location(c,h,w,'Praça')
        b=location(c,h,w,'Floresta')
        hidden=location(c,h,w,'SECRET_LOCATION')
        event=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=a)).status_code==200
        for lid,name in [(a,'Praça'),(b,'Entrada da floresta')]:
            r=c.put(w+'/map/layout?location_id='+lid,headers=h,json=dict(revision=0,confirmed=True,areas=[dict(id='a',name=name,x=125,y=225),dict(id='b',name='SECRET_AREA',x=400,y=225)],edges=[['a','b']]))
            assert r.status_code==200,r.text
        route=dict(id='out',origin_id=a,destination_id=b,label='Ir à floresta',minutes=90,context='Chegamos à floresta.',exploration=dict(location_id=b,areas=['a']),entry_area='a')
        locked=dict(id='secret',origin_id=a,destination_id=hidden,label='SECRET_ROUTE',minutes=0,context='SECRET_CONTEXT',prerequisite_id=event)
        back=dict(id='back',origin_id=b,destination_id=a,label='Voltar à praça',minutes=15,context='De volta à praça.',exploration=dict(location_id=a,areas=['a']),entry_area='a')
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Praça conhecida.',exploration=dict(location_id=a,areas=['a']),routes=[route,locked,back],confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['location']['name']=='Praça'
        assert len(d['routes'])==1 and 'SECRET_' not in str(d)
        assert 'Chegamos à floresta.' not in str(d)
        body=cmd(revision=d['revision'],route_id=d['routes'][0]['id'])
        assert c.post(OP+'/travel',headers=v,json=body).status_code==401
        assert c.post(OP+'/travel',headers=op,json=body|{'route_id':'0'*32}).status_code==409
        r=c.post(OP+'/travel',headers=op,json=body);assert r.status_code==200,r.text
        d=r.json()
        assert d['location']['name']=='Floresta' and d['context']=='Chegamos à floresta.'
        assert d['exploration']['markers']==[dict(name='Viajante',area='a')]
        assert len(d['routes'])==1 and d['routes'][0]['label']=='Voltar à praça'
        assert 'SECRET_' not in str(d)
        assert c.post(OP+'/travel',headers=op,json=body).json()==d
        assert c.get(w+'/clock',headers=h).json()['minute']==570
        displays=c.get(BASE+'/displays',headers=h).json()
        assert displays['tv']['snapshot']['kind']=='scene'
        assert displays['tv']['snapshot']['content']['name']=='Floresta'
        assert displays['projector']['snapshot']['kind']=='map'
        assert 'SECRET_' not in str(displays)
        assert c.get('/api/v1/operator',headers=op).json()['handoff'] is None
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        assert d['location']['name']=='Floresta'
        r=c.post(OP+'/travel',headers=op,json=cmd(revision=d['revision'],route_id=d['routes'][0]['id']))
        assert r.status_code==200,r.text
        assert r.json()['location']['name']=='Praça'
        assert c.get(w+'/clock',headers=h).json()['minute']==585
        assert c.post(w+'/story-events/'+event+'/resolve',headers=h,json=resolution()).status_code==200
        assert {x['label'] for x in c.get(OP,headers=op).json()['routes']}=={'Ir à floresta','SECRET_ROUTE'}


def test_travel_blocked_during_pending_or_combat(tmp_path):
    s=Settings(tmp_path/'travel.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        a=location(c,h,w,'Praça');b=location(c,h,w,'Bosque')
        assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=a)).status_code==200
        route=dict(id='walk',origin_id=a,destination_id=b,label='Viajar',minutes=5,context='Bosque conhecido')
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Praça',display_mode='printed_tablet',routes=[route],confirmed=True)
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        d=c.get(OP,headers=op).json();key=d['routes'][0]['id']
        from uuid import uuid4
        rid=str(uuid4())
        r=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Observar'))
        assert r.status_code==200 and r.json()['routes']==[]
        d=r.json()
        assert c.post(OP+'/travel',headers=op,json=cmd(revision=d['revision'],route_id=key)).status_code==409
        d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='inspection',instruction='Observe',test=None))).json()
        d=c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='Tudo tranquilo.'))).json()
        key=d['routes'][0]['id']
        for aid in ['hero','merchant']:
            assert c.put(w+'/combat/sheets/'+aid,headers=h,json=dict(revision=0,hp=4,max_hp=4)).status_code==200
        assert c.post(w+'/combat/start',headers=h,json=cmd(revision=0,name='Combate',participants=[dict(actor_id='hero',initiative=2),dict(actor_id='merchant',initiative=1)])).status_code==200
        assert c.get(OP,headers=op).json()['routes']==[]
        assert c.post(OP+'/travel',headers=op,json=cmd(revision=d['revision'],route_id=key)).status_code==409
        assert c.get(w+'/clock',headers=h).json()['minute']==480
