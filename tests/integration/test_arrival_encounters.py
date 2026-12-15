from test_guided_travel import client,setup,BASE,OP,issue,location,cmd
from test_story_events import definition
from backend.core.config import Settings
from backend.core.database import upgrade_database


def test_arrival_encounter_is_private_until_arrival_and_persistent(tmp_path):
    s=Settings(tmp_path/'encounter.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        a=location(c,h,w,'Praça');b=location(c,h,w,'Bosque')
        event=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        assert c.post(w+'/journey',headers=h,json=cmd(operation='enter',value=a)).status_code==200
        route=dict(id='walk',origin_id=a,destination_id=b,label='Viajar',minutes=5,context='Bosque conhecido')
        back=dict(id='back',origin_id=b,destination_id=a,label='Voltar',minutes=5,context='Praça')
        entry=dict(id='bird',location_id=b,speaker='Narrador',narration='Um pássaro canta uma melodia estranha.')
        locked=dict(id='hidden',location_id=b,speaker='SECRET_SPEAKER',narration='SECRET_LINE',prerequisite_id=event)
        night=dict(id='night',location_id=b,speaker='SECRET_NIGHT',narration='SECRET_NIGHT_LINE',phase='night')
        cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Praça',display_mode='printed_tablet',routes=[route,back],confirmed=True,encounter_table=dict(chance=100,entries=[entry,locked,night]))
        assert c.put(BASE+'/guided',headers=h,json=cfg).status_code==200
        d=c.get(OP,headers=op).json()
        assert d['arrival_encounter'] is None and entry['narration'] not in str(d)
        body=cmd(revision=d['revision'],route_id=d['routes'][0]['id'])
        r=c.post(OP+'/travel',headers=op,json=body)
        assert r.status_code==200,r.text
        d=r.json()
        assert d['arrival_encounter']==dict(speaker=entry['speaker'],narration=entry['narration'])
        assert 'SECRET_' not in str(d) and 'bird' not in str(d)
        assert c.post(OP+'/travel',headers=op,json=body).json()==d
        assert c.get(w+'/knowledge/merchant',headers=h).json()['observations']==[]
        assert entry['narration'] in str(c.get(w+'/knowledge/hero',headers=h).json())
    with client(s) as c:
        d=c.get(OP,headers=op).json()
        assert d['arrival_encounter']['narration']==entry['narration']
        d=c.post(OP+'/travel',headers=op,json=cmd(revision=d['revision'],route_id=d['routes'][0]['id'])).json()
        assert d['arrival_encounter'] is None
        d=c.post(OP+'/travel',headers=op,json=cmd(revision=d['revision'],route_id=d['routes'][0]['id'])).json()
        assert d['arrival_encounter'] is None
