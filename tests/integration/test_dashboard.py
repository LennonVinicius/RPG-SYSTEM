from uuid import uuid4
from test_world_clock import client, setup, BASE
from backend.core.config import Settings
from backend.core.database import upgrade_database


def body(**kw):
    return dict(request_id=str(uuid4()),confirmed=True)|kw


def test_dashboard_overview_is_read_only_and_world_scoped(tmp_path):
    s=Settings(tmp_path/'dashboard.db');upgrade_database(s)
    with client(s) as c:
        h,v,w=setup(c);_,_,other=setup(c)
        assert c.post(w+'/campaign-sessions',headers=h,json=body(title='Chegada')).status_code==201
        lid=c.post(w+'/journey',headers=h,json=body(operation='create_location',value='bakery',name='Padaria')).json()['location_id']
        assert c.post(w+'/journey',headers=h,json=body(operation='enter',value=lid)).status_code==200
        assert c.post(w+'/story-events',headers=h,json=body(title='Evento',private_plan='PRIVATE_EVENT')).status_code==201
        assert c.post(w+'/story-events',headers=h,json=body(title='Futuro',private_plan='Plano',earliest_minute=900)).status_code==201
        assert c.post(w+'/rewards',headers=h,json=body(actor_id='hero',reason='Prêmio',xp=4)).status_code==200
        q=c.post(w+'/quests',headers=h,json=body(title='Missão',description='Pública',private_notes='PRIVATE_QUEST',objectives=['HIDDEN_OBJECTIVE'])).json()['quest_id']
        assert c.post(w+'/quests/'+q+'/command',headers=h,json=body(revision=1,operation='offer')).status_code==200
        before=c.get(w,headers=h).json()
        d=c.get(w+'/overview',headers=h).json()
        assert d['session']['number']==1 and d['location']['name']=='Padaria'
        assert d['clock']['hour']==8 and d['eligible_events']==1
        assert d['party'][0]['xp']==4 and d['party'][0]['hp'] is None
        assert d['quests']==[{'title':'Missão','status':'offered','revealed':0,'done':0}]
        assert 'PRIVATE_EVENT' not in str(d) and 'PRIVATE_QUEST' not in str(d) and 'HIDDEN_OBJECTIVE' not in str(d)
        assert c.get(w,headers=h).json()==before
        assert c.get(w+'/overview',headers=v).status_code==401
        assert c.get(other+'/overview',headers=h).json()['session'] is None
        assert c.get(BASE+'/display/tv',headers=v).json()['revision']==0


def test_dashboard_routes(tmp_path):
    s=Settings(tmp_path/'dashboard.db');upgrade_database(s)
    with client(s) as c:
        page=c.get('/studio')
        assert page.status_code==200
        for path in ['/studio/actions','/studio/world-dialogue','/studio/journey','/studio/combat','/studio/maps','/studio/world','/studio/clock','/studio/events','/studio/campaign','/studio/quests','/studio/documents','/studio/rewards','/studio/equipment','/studio/scenes','/studio/characters','/studio/art','/studio/audio','/laboratory','/laboratory/speech']:
            assert 'href="'+path+'"' in page.text
            assert c.get(path).status_code==200
        assert c.get('/live/assets/dashboard.js').status_code==200
        assert c.get('/live/assets/navigation.js').status_code==200


def test_main_entry_no_longer_legacy_direction(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.director.game_frontend.built", lambda: False)
    s=Settings(tmp_path/'entry.db');upgrade_database(s)
    with client(s) as c:
        for route in ('/','/master'):
            r=c.get(route,follow_redirects=False)
            assert r.headers['location']=='/operator/desk'
        assert 'id="sample"' in c.get('/studio').text
        page=c.get('/')
        assert 'id="desk-sample"' in page.text and 'id="scene-cards"' in page.text and 'id="heroes"' in page.text
        assert 'Ferramentas avançadas do mestre' not in page.text
        assert c.get('/live/assets/sample-start.js').status_code==200
        assert c.get('/studio/legacy-direction').status_code==200
        h,_,_=setup(c)
        assert c.get(BASE+'/sample-package').status_code==401
        assert len(c.get(BASE+'/sample-package',headers=h).json()['configuration']['actors'])==4

