import sys
import wave
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from backend.core.config import Settings
from backend.core.database import upgrade_database
from backend.main import create_app
from backend.voice import piper

BASE = '/api/v1/director'
VOICE = BASE + '/voice'


@pytest.fixture
def lab(tmp_path, monkeypatch):
    settings = Settings(tmp_path / 'voice.sqlite3')
    upgrade_database(settings)
    monkeypatch.setenv('BEBOX_PIPER_PYTHON', sys.executable)
    monkeypatch.setenv('BEBOX_PIPER_MODELS', str(tmp_path))
    for name in (piper.VOICES[0] + '.onnx', piper.VOICES[0] + '.onnx.json'):
        (tmp_path / name).write_text('synthetic placeholder')
    piper.CACHE.clear()
    with TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345)) as c:
        s = c.post(BASE + '/sessions', json={}).json()
        yield c, {'Authorization': 'Bearer ' + s['master_token']}, {'Authorization': 'Bearer ' + s['viewers']['tv']}, settings
    piper.CACHE.clear()


def save(c, h, revision=0, pace=1.1):
    return c.put(VOICE + '/profiles/baker', headers=h, json={'voice': piper.VOICES[0], 'pace': pace, 'revision': revision})


def speak(c, h, **changes):
    return c.post(VOICE + '/synthesize', headers=h, json=dict(character_id='baker', profile_revision=1, voice_revision=1, line='Pão quente!', approved=True) | changes)


def fake_run(args, **kwargs):
    assert kwargs['timeout'] == 45 and kwargs['check'] is True
    assert Path(args[args.index('--input-file') + 1]).read_text(encoding='utf-8') == 'Pão quente!'
    with wave.open(args[-1], 'wb') as out:
        out.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        out.writeframes(b'\x00\x00' * 1600)


def test_preset_persistence_and_revision(lab):
    c, h, _, settings = lab
    assert c.get(VOICE + '/profiles/baker', headers=h).json()['preset'] is None
    assert save(c, h).json()['preset']['revision'] == 1
    assert save(c, h).status_code == 409
    assert save(c, h, revision=1, pace=1.2).json()['preset']['revision'] == 2
    with TestClient(create_app(settings), base_url='http://localhost', client=('127.0.0.1', 12345)) as other:
        assert other.get(VOICE + '/profiles/baker', headers=h).json()['preset']['pace'] == 1.2
        assert other.get(VOICE + '/profiles/innkeeper', headers=h).json()['preset'] is None


def test_wav_cache_and_no_publication(lab):
    c, h, viewer, _ = lab
    assert c.get(VOICE + '/models', headers=h).json()['installed'] == [piper.VOICES[0]]
    assert save(c, h).status_code == 200
    with patch.object(piper.subprocess, 'run', side_effect=fake_run) as run:
        first, second = speak(c, h), speak(c, h)
        assert first.status_code == second.status_code == 200
        assert first.headers['content-type'] == 'audio/wav'
        assert first.headers['x-voice-cached'] == 'false'
        assert second.headers['x-voice-cached'] == 'true'
        assert first.content == second.content and first.content.startswith(b'RIFF')
        assert run.call_count == 1
    assert c.get(BASE + '/display/tv', headers=viewer).json()['revision'] == 0


def test_permission_and_approval(lab):
    c, h, viewer, _ = lab
    assert save(c, h).status_code == 200
    assert c.get(VOICE + '/models', headers=viewer).status_code == 401
    assert save(c, viewer).status_code == 401
    assert speak(c, viewer).status_code == 401
    assert speak(c, h, approved=False).status_code == 422
    assert speak(c, h, voice_revision=2).status_code == 409
    assert speak(c, h, line=' ').status_code == 422
    assert c.put(VOICE + '/profiles/baker', headers=h, json={'voice': '../escape', 'pace': 1, 'revision': 1}).status_code == 422


def test_missing_engine_and_bad_output(lab, monkeypatch):
    c, h, _, _ = lab
    assert save(c, h).status_code == 200
    with patch.object(piper.subprocess, 'run', return_value=None):
        assert speak(c, h).json()['detail'] == 'voice_invalid_audio'
    assert not piper.CACHE
    with patch.object(piper.subprocess, 'run', side_effect=TimeoutError):
        assert speak(c, h).json()['detail'] == 'voice_failed'
    monkeypatch.delenv('BEBOX_PIPER_PYTHON')
    assert speak(c, h).json()['detail'] == 'voice_unconfigured'
    assert c.get(VOICE + '/models', headers=h).json()['installed'] == []


def test_profile_change_during_synthesis(lab, monkeypatch):
    c, h, _, _ = lab
    assert save(c, h).status_code == 200
    def changed(*args):
        assert save(c, h, revision=1).status_code == 200
        return b'fake', False, 10
    monkeypatch.setattr(piper, 'synthesize', changed)
    assert speak(c, h).status_code == 409
