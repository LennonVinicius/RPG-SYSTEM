import io
import json
import sys
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app
from backend.voice import stt

BASE = '/api/v1/director/speech'


def wav(seconds=1, channels=1):
    out = io.BytesIO()
    with wave.open(out, 'wb') as w:
        w.setparams((channels, 2, 8000, 0, 'NONE', 'not compressed'))
        w.writeframes(b'\x00\x00' * 8000 * seconds * channels)
    return out.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    s = Settings(tmp_path / 'speech.sqlite3')
    upgrade_database(s)
    monkeypatch.setenv('BEBOX_WHISPER_PYTHON', sys.executable)
    monkeypatch.setenv('BEBOX_WHISPER_MODEL', str(tmp_path))
    for name in ('model.bin', 'config.json', 'tokenizer.json'):
        (tmp_path / name).touch()
    with TestClient(create_app(s), base_url='http://localhost', client=('127.0.0.1', 12345)) as c:
        session = c.post('/api/v1/director/sessions', json={}).json()
        yield c, {'Authorization': 'Bearer ' + session['master_token'], 'Content-Type': 'audio/wav'}, {'Authorization': 'Bearer ' + session['viewers']['tv'], 'Content-Type': 'audio/wav'}


def test_transcript_and_cleanup(client, monkeypatch):
    c, h, viewer = client
    paths = []
    def run(args, **kwargs):
        paths.append(Path(args[-2]))
        assert kwargs['timeout'] == 60 and kwargs['env']['HF_HUB_OFFLINE'] == '1'
        assert stt.validate_wav(paths[-1].read_bytes()) == 1
        Path(args[-1]).write_text(json.dumps({'text': 'Olá, padeiro!'}), encoding='utf-8')
    monkeypatch.setattr(stt.subprocess, 'run', run)
    assert c.get(BASE + '/status', headers=h).json()['configured']
    r = c.post(BASE + '/transcribe', headers=h, content=wav())
    assert r.status_code == 200 and r.json()['text'] == 'Olá, padeiro!'
    assert not paths[0].exists()
    assert c.get('/api/v1/director/display/tv', headers=viewer).json()['revision'] == 0


def test_audio_limits_and_permissions(client):
    c, h, viewer = client
    assert c.post(BASE + '/transcribe', headers=viewer, content=wav()).status_code == 401
    assert c.post(BASE + '/transcribe', headers=h, content=b'bad').status_code == 422
    assert c.post(BASE + '/transcribe', headers=h, content=wav(21)).status_code == 422
    assert c.post(BASE + '/transcribe', headers=h, content=wav(channels=2)).status_code == 422
    assert c.post(BASE + '/transcribe', headers=h, content=b'x' * (stt.MAX_BYTES+1)).status_code == 413
    assert c.post(BASE + '/transcribe', headers={**h, 'Content-Type':'audio/mp3'}, content=wav()).status_code == 415
    assert c.get('/laboratory/speech').status_code == 200
    assert c.get('/live/assets/capture.js').status_code == 200


def test_failure_and_manual_fallback(client, monkeypatch):
    c, h, _ = client
    monkeypatch.setattr(stt.subprocess, 'run', lambda *a, **k: None)
    assert c.post(BASE + '/transcribe', headers=h, content=wav()).json()['detail'] == 'stt_invalid_result'
    monkeypatch.delenv('BEBOX_WHISPER_PYTHON')
    assert c.get(BASE + '/status', headers=h).json()['configured'] is False
    assert c.post(BASE + '/transcribe', headers=h, content=wav()).status_code == 503
    assert c.get('/laboratory').status_code == 200
