import io
import wave
import hashlib

from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.core.backup import backup_database
from backend.main import create_app

BASE = '/api/v1/director'
CUES = BASE + '/cues'


def wav(seconds=1, channels=1):
    out = io.BytesIO()
    with wave.open(out, 'wb') as w:
        w.setparams((channels, 2, 8000, 0, 'NONE', 'not compressed'))
        w.writeframes(b'\x00\x00' * 8000 * seconds * channels)
    return out.getvalue()


def client(settings):
    return TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345))


def auth(token):
    return {'Authorization': 'Bearer ' + token}


def session(c):
    s = c.post(BASE + '/sessions', json={}).json()
    return auth(s['master_token']), auth(s['viewers']['tv'])


def body(**kw):
    return dict(scene_id='bakery', character_id='baker', title='Saudação', kind='greeting', line='Olá, viajante!', condition_note='PRIVATE_SENTINEL', source='elevenlabs', rights_note='RIGHTS_SENTINEL', once_per_session=True) | kw


def create(c, h, **kw):
    r = c.post(CUES, headers=h, json=body(**kw))
    assert r.status_code == 201
    return r.json()['id']


def attach(c, h, cid, audio=None):
    return c.put(CUES + '/' + cid + '/audio', headers={**h, 'Content-Type':'audio/wav'}, content=wav() if audio is None else audio)


def publish(c, h, cid, **kw):
    return c.post(CUES + '/' + cid + '/publish', headers=h, json=dict(target='tv', confirmed=True) | kw)


def test_persist_and_backup(tmp_path):
    settings = Settings(tmp_path / 'cues.sqlite3')
    upgrade_database(settings)
    with client(settings) as c:
        h, _ = session(c)
        cid = create(c, h)
        assert publish(c, h, cid).status_code == 409
        r = attach(c, h, cid)
        assert r.status_code == 200 and r.json()['duration_ms'] == 1000
        assert r.json()['sha256'] == hashlib.sha256(wav()).hexdigest()
        assert attach(c, h, cid).status_code == 409
        assert c.get(CUES + '/' + cid + '/audio', headers=h).content == wav()
    backup = tmp_path / 'backup.sqlite3'
    backup_database(settings.database, backup)
    with client(Settings(backup)) as c:
        h, _ = session(c)
        assert c.get(CUES, headers=h).json()[0]['size_bytes'] == len(wav())
        assert c.get(CUES + '/' + cid + '/audio', headers=h).content == wav()


def test_confirm_once_and_private_projection(tmp_path):
    settings = Settings(tmp_path / 'cues.sqlite3')
    upgrade_database(settings)
    with client(settings) as c:
        h, viewer = session(c)
        cid = create(c, h)
        attach(c, h, cid)
        assert publish(c, h, cid, confirmed=False).status_code == 422
        assert publish(c, h, cid).json()['uses'] == 1
        view = c.get(BASE + '/display/tv', headers=viewer)
        assert view.json()['snapshot']['line'] == 'Olá, viajante!'
        assert view.json()['snapshot']['content']['npc'] == 'Biscoitão'
        assert all(s not in view.text for s in ['PRIVATE_SENTINEL', 'RIGHTS_SENTINEL', 'sha256', cid])
        assert publish(c, h, cid, target='projector').status_code == 409
        assert c.get(BASE + '/displays', headers=h).json()['projector']['revision'] == 0
        assert c.get(CUES + '/' + cid + '/audio', headers=viewer).status_code == 401
        assert c.get(CUES, headers=viewer).status_code == 401
        assert publish(c, viewer, cid).status_code == 401
        other, _ = session(c)
        assert publish(c, other, cid).json()['uses'] == 1


def test_repeatable_narration_and_validation(tmp_path, monkeypatch):
    from backend.voice import cues
    settings = Settings(tmp_path / 'cues.sqlite3')
    upgrade_database(settings)
    with client(settings) as c:
        h, viewer = session(c)
        assert c.post(CUES, headers=h, json=body(scene_id='missing')).status_code == 404
        assert c.post(CUES, headers=h, json=body(character_id='missing')).status_code == 404
        assert c.post(CUES, headers=h, json=body(secret='hidden')).status_code == 422
        cid = create(c, h, character_id=None, once_per_session=False)
        assert attach(c, viewer, cid).status_code == 401
        assert attach(c, h, cid, b'invalid').status_code == 422
        assert attach(c, h, cid, wav(121)).status_code == 422
        assert attach(c, h, cid, wav(channels=3)).status_code == 422
        assert c.put(CUES + '/' + cid + '/audio', headers={**h, 'Content-Type':'audio/mp3'}, content=wav()).status_code == 415
        with monkeypatch.context() as mp:
            mp.setattr(cues, 'MAX_BYTES', 100)
            assert attach(c, h, cid).status_code == 413
        with monkeypatch.context() as mp:
            mp.setattr(cues, 'MAX_TOTAL', 100)
            assert attach(c, h, cid).status_code == 409
        assert attach(c, h, cid).status_code == 200
        assert publish(c, h, cid).status_code == 200
        assert publish(c, h, cid).json()['uses'] == 2
        assert c.get(BASE + '/display/tv', headers=viewer).json()['snapshot']['content']['npc'] == 'Narrador'
        assert c.get('/studio/audio').status_code == 200
        assert c.get('/live/assets/cues.js').status_code == 200
