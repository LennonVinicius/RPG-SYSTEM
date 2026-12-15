import json
import pytest
from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.intelligence import ollama
from backend.main import create_app

BASE = '/api/v1/director'
LAB = BASE + '/laboratory'


@pytest.fixture
def lab(tmp_path):
    settings = Settings(tmp_path / 'lab.sqlite3')
    upgrade_database(settings)
    with TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345)) as c:
        s = c.post(BASE + '/sessions', json={}).json()
        yield c, {'Authorization': 'Bearer ' + s['master_token']}, {'Authorization': 'Bearer ' + s['viewers']['tv']}


def draft(**overrides):
    return json.dumps(dict(npc_id='baker', modo='fala', fala='Pão quente!', expressao='neutro', emocao='feliz', acao_proposta=None) | overrides)


def generate(c, h):
    return c.post(LAB + '/generate', headers=h, json={'character_id': 'baker', 'model': 'qwen3:4b', 'player_line': 'Olá'})


def test_draft_requires_explicit_publication(lab, monkeypatch):
    c, h, viewer = lab
    def fake(model, messages, schema):
        assert model == 'qwen3:4b'
        assert json.loads(messages[1]['content'])['npc_id'] == 'baker'
        assert schema['additionalProperties'] is False
        return draft(), {'elapsed_ms': 10, 'tokens_per_second': 2}
    monkeypatch.setattr(ollama, 'generate', fake)
    r = generate(c, h)
    assert r.status_code == 200 and r.json()['draft']['fala'] == 'Pão quente!'
    assert c.get(BASE + '/display/tv', headers=viewer).json()['revision'] == 0
    body = dict(character_id='baker', profile_revision=1, scene_id='bakery', scene_revision=1, target='tv', line='Fala revisada')
    assert c.post(LAB + '/publish', headers=h, json=body).status_code == 200
    v = c.get(BASE + '/display/tv', headers=viewer).json()['snapshot']
    assert v['line'] == 'Fala revisada' and v['content']['npc'] == 'Biscoitão'
    assert c.get(BASE + '/displays', headers=h).json()['projector']['revision'] == 0
    assert c.post(LAB + '/publish', headers=h, json=body | {'profile_revision': 2}).status_code == 409


@pytest.mark.parametrize('raw', ['invalid', draft(npc_id='other'), draft(expressao='unknown'), draft(acao_proposta={'money': 10}), draft(modo='silencio'), draft(extra='secret')])
def test_reject_invalid_draft(lab, monkeypatch, raw):
    c, h, viewer = lab
    monkeypatch.setattr(ollama, 'generate', lambda *args: (raw, {}))
    assert generate(c, h).status_code == 502
    assert c.get(BASE + '/display/tv', headers=viewer).json()['revision'] == 0


def test_unavailable_permissions_and_manual(lab, monkeypatch):
    c, h, viewer = lab
    def fail(*args):
        raise ollama.ModelError('model_unavailable')
    monkeypatch.setattr(ollama, 'installed', fail)
    monkeypatch.setattr(ollama, 'generate', fail)
    assert c.get(LAB + '/models', headers=h).json()['available'] is False
    assert generate(c, h).status_code == 503
    assert generate(c, viewer).status_code == 401
    assert c.get(LAB + '/models', headers=viewer).status_code == 401
    body = dict(character_id='baker', profile_revision=1, scene_id='bakery', scene_revision=1, target='tv', line='Manual')
    assert c.post(LAB + '/publish', headers=viewer, json=body).status_code == 401
    assert c.post(LAB + '/publish', headers=h, json=body).status_code == 200
    assert c.get('/laboratory').status_code == 200
    assert c.get('/live/assets/laboratory.js').status_code == 200


def test_adapter_payload_and_filter(monkeypatch):
    calls = []
    def fake(method, path, payload=None, timeout=5):
        calls.append((method, path, payload))
        if path == '/api/tags':
            return {'models': [{'name': 'qwen3:4b'}, {'name': 'remote:cloud'}]}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': draft(), 'thinking': 'ignored'}, 'eval_count': 10, 'eval_duration': 2000000000}
    monkeypatch.setattr(ollama, 'request', fake)
    assert ollama.installed() == ['qwen3:4b']
    raw, metrics = ollama.generate('qwen3:4b', [], {})
    assert raw == draft() and metrics['tokens_per_second'] == 5
    payload = calls[-1][2]
    assert payload['stream'] is False and payload['think'] is False and payload['options']['num_gpu'] == 0
    with pytest.raises(ollama.ModelError):
        ollama.generate('remote:cloud', [], {})
    with pytest.raises(ollama.ModelError):
        ollama.generate('qwen3:8b', [], {})
