import json
from uuid import uuid4

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama
from backend.main import create_app

BASE = '/api/v1/director'


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def setup(c):
    s = c.post(BASE + '/sessions', json={}).json()
    h = {'Authorization': 'Bearer ' + s['master_token']}
    viewer = {'Authorization': 'Bearer ' + s['viewers']['tv']}
    w = c.post(BASE + '/worlds', headers=h, json={'name': 'Teste'}).json()['id']
    return h, viewer, BASE + '/worlds/' + w


def resolution(**kw):
    return dict(request_id=str(uuid4()), actor_id='hero', attempt='Danço para distrair o mercador', category='other', outcome='partial', private_result='PRIVATE_SENTINEL', observations=[{'actor_id':'merchant','description':'Vi uma dança engraçada.'}], confirmed=True) | kw


def test_free_action_records_individual_perceptions_and_retry(tmp_path):
    settings = Settings(tmp_path / 'actions.sqlite3'); upgrade_database(settings)
    with client(settings) as c:
        h, viewer, path = setup(c)
        before = c.get(path, headers=h).json()['inventory']
        data = resolution()
        r = c.post(path + '/actions/resolve', headers=h, json=data)
        assert r.status_code == 200 and r.json()['sequence'] == 1
        assert c.post(path + '/actions/resolve', headers=h, json=data).json()['replayed'] is True
        assert c.post(path + '/actions/resolve', headers=h, json=data | {'outcome':'failure'}).status_code == 409
        assert c.get(path, headers=h).json()['inventory'] == before
        assert c.get(path + '/knowledge/merchant', headers=h).json()['observations'] == ['Vi uma dança engraçada.']
        assert c.get(path + '/knowledge/witness', headers=h).json()['observations'] == []
        assert c.get(path + '/knowledge/hero', headers=h).json()['observations'] == []
        assert c.get(path, headers=h).json()['events'][0]['request']['private_result'] == 'PRIVATE_SENTINEL'
        assert c.get(BASE + '/display/tv', headers=viewer).json()['revision'] == 0
        assert c.post(path + '/actions/resolve', headers=viewer, json=resolution()).status_code == 401
        assert c.put(path + '/actors/merchant/binding', headers=h, json={'template_id':'baker'}).status_code == 200
        context = c.post(path + '/actors/merchant/dialogue-context', headers=h, json={'speaker_id':'hero','player_line':'Olá'}).json()
        assert 'Vi uma dança engraçada.' in context['messages'][1]['content']
        assert 'PRIVATE_SENTINEL' not in context['messages'][1]['content']
    with client(settings) as c:
        assert len(c.get(path, headers=h).json()['events']) == 1
        assert c.get(path + '/knowledge/merchant', headers=h).json()['observations'] == ['Vi uma dança engraçada.']


def test_invalid_resolution_does_not_change_world(tmp_path):
    settings = Settings(tmp_path / 'actions.sqlite3'); upgrade_database(settings)
    with client(settings) as c:
        h, _, path = setup(c)
        before = c.get(path, headers=h).json()
        for data, code in [(resolution(confirmed=False),422), (resolution(actor_id='merchant'),422), (resolution(actor_id='missing'),404), (resolution(observations=[{'actor_id':'missing','description':'x'}]),404), (resolution(observations=[{'actor_id':'merchant','description':'a'},{'actor_id':'merchant','description':'b'}]),422), (resolution(hp=10),422), (resolution(attempt=' '),422)]:
            assert c.post(path + '/actions/resolve', headers=h, json=data).status_code == code
            assert c.get(path, headers=h).json() == before


def test_optional_ai_parser_has_no_private_world_context_or_writes(tmp_path, monkeypatch):
    settings = Settings(tmp_path / 'actions.sqlite3'); upgrade_database(settings)
    with client(settings) as c:
        h, viewer, path = setup(c)
        assert c.post(path + '/actions/resolve', headers=h, json=resolution()).status_code == 200
        before = c.get(path, headers=h).json()
        body = {'actor_id':'hero','attempt':'Quero dançar em cima da mesa','model':'qwen3:4b'}
        def fake(model,messages,schema):
            assert model == 'qwen3:4b'
            assert json.loads(messages[1]['content']) == {'tentativa':body['attempt']}
            assert schema['additionalProperties'] is False
            return json.dumps({'category':'environment','summary':'Dançar em cima da mesa','clarification':''}), {'elapsed_ms':1}
        monkeypatch.setattr(ollama,'generate',fake)
        r = c.post(path + '/actions/parse', headers=h, json=body)
        assert r.status_code == 200 and r.json()['suggestion']['category'] == 'environment'
        assert c.get(path, headers=h).json() == before
        assert c.post(path + '/actions/parse', headers=viewer, json=body).status_code == 401
        monkeypatch.setattr(ollama,'generate',lambda *a: ('{"category":"environment","summary":"x","clarification":"","success":true}', {}))
        assert c.post(path + '/actions/parse', headers=h, json=body).status_code == 502
        def unavailable(*a):
            raise ollama.ModelError('model_unavailable')
        monkeypatch.setattr(ollama,'generate',unavailable)
        assert c.post(path + '/actions/parse', headers=h, json=body).status_code == 503
        assert c.get(path, headers=h).json() == before
        assert c.post(path + '/actions/resolve', headers=h, json=resolution(observations=[])).status_code == 200
        assert c.get('/studio/actions').status_code == 200
        assert c.get('/live/assets/actions.js').status_code == 200
