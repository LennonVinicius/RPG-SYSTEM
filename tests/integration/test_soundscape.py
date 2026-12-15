from test_world_clock import client,setup,BASE
from test_operator import issue
from test_audio_cues import wav
from test_story_events import command,definition,resolution
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/soundtracks'


def test_audio_release_and_gates_without_display_changes(tmp_path):
    s=Settings(tmp_path/'sound.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);p=w+'/soundtracks'
        loc=c.post(w+'/journey',headers=h,json=command(operation='create_location',value='bakery',name='Padaria')).json()['location_id']
        eid=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)).status_code==200
        body=dict(label='Som autorizado',channel='ambient',location_id=loc,prerequisite_id=eid,rights_note='PRIVATE_RIGHTS')
        assert c.post(p,headers=v,json=body).status_code==401
        r=c.post(p,headers=h,json=body);assert r.status_code==201,r.text
        tid=r.json()['id'];url=p+'/'+tid;audio=url+'/audio'
        assert c.put(url+'/release',headers=h,json=dict(revision=1,enabled=True,confirmed=True)).status_code==409
        assert c.put(audio,headers=h|{'Content-Type':'audio/wav'},content=b'bad').status_code==422
        assert c.put(audio,headers=h|{'Content-Type':'audio/wav'},content=wav()).status_code==200
        assert c.put(audio,headers=h|{'Content-Type':'audio/wav'},content=wav()).status_code==409
        assert c.put(url+'/release',headers=h,json=dict(revision=2,enabled=True,confirmed=True)).status_code==200
        assert c.get(OP,headers=op).json()=={'tracks':[]}
        assert c.get(OP+'/'+tid+'/audio',headers=op).status_code==404
        visit=c.post(w+'/journey',headers=h,json=command(operation='enter',value=loc)).json()['visit_id']
        assert c.get(OP,headers=op).json()=={'tracks':[]}
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=resolution()).status_code==200
        data=c.get(OP,headers=op).json()
        assert data=={'tracks':[dict(id=tid,label='Som autorizado',channel='ambient',duration_ms=1000)]}
        assert c.get(OP+'/'+tid+'/audio',headers=op).content==wav()
        assert c.get(OP+'/'+tid+'/audio',headers=v).status_code==401
        assert c.get(p,headers=op).status_code==401
        assert c.get(BASE+'/displays',headers=h).json()['projector']['revision']==0
        assert c.get(BASE+'/displays',headers=h).json()['tv']['revision']==0
        assert c.post(w+'/journey',headers=h,json=command(operation='leave',value=loc,visit_id=visit)).status_code==200
        assert c.get(OP+'/'+tid+'/audio',headers=op).status_code==404
        assert c.put(url+'/release',headers=h,json=dict(revision=2,enabled=False,confirmed=True)).status_code==409
        assert c.put(url+'/release',headers=h,json=dict(revision=3,enabled=False,confirmed=True)).status_code==200
    with client(s) as c:
        assert c.get(p,headers=h).json()[0]['ready']
        assert not c.get(p,headers=h).json()[0]['enabled']
        assert c.get(OP,headers=op).json()=={'tracks':[]}


def test_automatic_soundscape_is_opt_in_gated_and_deterministic(tmp_path):
    s=Settings(tmp_path/'sound-follow.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h);p=w+'/soundtracks'
        loc=c.post(w+'/journey',headers=h,json=command(operation='create_location',value='bakery',name='Padaria')).json()['location_id']
        eid=c.post(w+'/story-events',headers=h,json=definition()).json()['event_id']
        assert c.put(BASE+'/guided',headers=h,json=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Público',confirmed=True)).status_code==200
        def track(label,channel='music',automatic=True,**gate):
            r=c.post(p,headers=h,json=dict(label=label,channel=channel,rights_note='PRIVATE_RIGHTS',automatic=automatic,**gate))
            assert r.status_code==201,r.text
            tid=r.json()['id'];url=p+'/'+tid
            assert c.put(url+'/audio',headers=h|{'Content-Type':'audio/wav'},content=wav()).status_code==200
            assert c.put(url+'/release',headers=h,json=dict(revision=2,enabled=True,confirmed=True)).status_code==200
            return tid
        fallback=track('Música geral')
        local=track('Música local',location_id=loc)
        reveal=track('SECRET_LOOP',location_id=loc,prerequisite_id=eid)
        amb=track('Ambiente geral','ambient')
        effect=track('Efeito manual','effect',False)
        manual=track('Outra música','music',False)
        assert c.post(p,headers=h,json=dict(label='Inválido',channel='effect',rights_note='Teste',automatic=True)).status_code==422
        data=c.get(OP,headers=op).json()
        assert data['automatic']=={'music':fallback,'ambient':amb}
        assert 'SECRET_' not in str(data) and 'PRIVATE_RIGHTS' not in str(data)
        assert effect in {x['id'] for x in data['tracks']} and manual in {x['id'] for x in data['tracks']}
        assert c.get(OP+'/'+reveal+'/audio',headers=op).status_code==404
        visit=c.post(w+'/journey',headers=h,json=command(operation='enter',value=loc)).json()['visit_id']
        assert c.get(OP,headers=op).json()['automatic']['music']==local
        assert c.post(w+'/story-events/'+eid+'/resolve',headers=h,json=resolution()).status_code==200
        assert c.get(OP,headers=op).json()['automatic']['music']==reveal
        assert c.get(OP+'/'+reveal+'/audio',headers=op).content==wav()
        assert c.put(p+'/'+reveal+'/release',headers=h,json=dict(revision=3,enabled=False,confirmed=True)).status_code==200
        assert c.get(OP,headers=op).json()['automatic']['music']==local
        assert c.post(w+'/journey',headers=h,json=command(operation='leave',value=loc,visit_id=visit)).status_code==200
        assert c.get(OP,headers=op).json()['automatic']['music']==fallback
        assert c.get(OP+'/'+local+'/audio',headers=op).status_code==404
        assert c.get(OP,headers=v).status_code==401
    with client(s) as c:
        assert c.get(OP,headers=op).json()['automatic']=={'music':fallback,'ambient':amb}
