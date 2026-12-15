from uuid import uuid4
from test_world_clock import client,setup,BASE
from test_operator import issue
from backend.core.config import Settings
from backend.core.database import upgrade_database

OP='/api/v1/operator/campaign'
ADMIN=BASE+'/guided'


def test_three_physical_profiles_keep_narration_separate(tmp_path):
    s=Settings(tmp_path/'profiles.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);op=issue(c,h)
        for mode,targets in [('tv_projector',['tv']),('printed_tablet',[]),('projector_only',['projector'])]:
            cfg=dict(world_id=w.rsplit('/',1)[1],actors=['hero'],context='Contexto público',display_mode=mode,confirmed=True)
            assert c.put(ADMIN,headers=h,json=cfg).status_code==200
            d=c.get(OP,headers=op).json();assert d['display_mode']==mode
            rid=str(uuid4())
            d=c.post(OP+'/attempt',headers=op,json=dict(revision=d['revision'],request_id=rid,actor_id='hero',attempt='Olá')).json()
            d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='dialogue',instruction='Conversa',test=None))).json()
            r=c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='Olá.')))
            assert r.status_code==200,r.text
            handoff=c.get('/api/v1/operator',headers=op).json()
            if targets:
                assert handoff['handoff']['targets']==targets
            else:
                assert handoff['handoff'] is None
            if mode=='printed_tablet':
                assert c.post(OP+'/map',headers=op,json=dict(token='a'*64,target='projector',confirmed=True)).status_code==403
        assert c.get('/live/assets/floor.js').status_code==200
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0


def test_dual_profile_narration_preserves_projector_map(tmp_path):
    from test_guided_movement import prepare
    s=Settings(tmp_path/'dual.db');upgrade_database(s)
    with client(s) as c:
        h,v,w,op,p,q=prepare(c)
        state=c.get(OP,headers=op).json()
        assert c.post(OP+'/map',headers=op,json=dict(token=state['exploration']['token'],target='projector',confirmed=True)).status_code==200
        before=c.get(BASE+'/displays',headers=h).json()['projector']
        assert before['snapshot']['kind']=='map'
        rid=str(uuid4())
        d=c.post(OP+'/attempt',headers=op,json=dict(revision=state['revision'],request_id=rid,actor_id='hero',attempt='Olá')).json()
        d=c.post(OP+'/plan',headers=op,json=dict(revision=d['revision'],request_id=rid,plan=dict(category='dialogue',instruction='Conversa',test=None))).json()
        r=c.post(OP+'/finish',headers=op,json=dict(revision=d['revision'],request_id=rid,confirmed=True,narration=dict(speaker='Narrador',narration='Olá.')))
        assert r.status_code==200,r.text
        handoff=c.get('/api/v1/operator',headers=op).json()
        body=dict(revision=handoff['revision'],target='tv',confirmed=True)
        assert c.post('/api/v1/operator/publish',headers=op,json=body|{'target':'projector'}).status_code==403
        assert c.post('/api/v1/operator/publish',headers=op,json=body).status_code==200
        displays=c.get(BASE+'/displays',headers=h).json()
        assert displays['projector']==before
        assert displays['tv']['snapshot']['line']=='Olá.'
