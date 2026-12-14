"""Bounded, optional offline Faster Whisper adapter."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Lock
import time
import wave

MAX_BYTES = 2_000_000
MAX_SECONDS = 20
GATE = Lock()
WORKER = Path(__file__).with_name('stt_worker.py').resolve()


class SpeechError(Exception):
    pass


def configuration():
    python = Path(os.environ.get('BEBOX_WHISPER_PYTHON', ''))
    model = Path(os.environ.get('BEBOX_WHISPER_MODEL', ''))
    if not python.is_absolute() or not python.is_file() or not model.is_absolute() or not model.is_dir():
        return None
    if not all((model / name).is_file() for name in ('model.bin', 'config.json', 'tokenizer.json')):
        return None
    return python, model


def validate_wav(data):
    if not 44 <= len(data) <= MAX_BYTES:
        raise SpeechError('invalid_audio')
    try:
        with wave.open(io.BytesIO(data), 'rb') as audio:
            rate, frames = audio.getframerate(), audio.getnframes()
            if audio.getnchannels() != 1 or audio.getsampwidth() != 2 or not 8000 <= rate <= 48000 or not 0 < frames <= rate * MAX_SECONDS:
                raise SpeechError('invalid_audio')
            if len(audio.readframes(frames)) != frames * 2:
                raise SpeechError('invalid_audio')
            return round(frames / rate, 3)
    except (wave.Error, EOFError, ValueError) as exc:
        raise SpeechError('invalid_audio') from exc


def transcribe(data):
    duration = validate_wav(data)
    setup = configuration()
    if setup is None:
        raise SpeechError('stt_unconfigured')
    if not GATE.acquire(blocking=False):
        raise SpeechError('stt_busy')
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix='bebox-stt-') as tmp:
            source, output = Path(tmp) / 'input.wav', Path(tmp) / 'result.json'
            source.write_bytes(data)
            try:
                subprocess.run([str(setup[0]), str(WORKER), str(setup[1]), str(source), str(output)],
                               cwd=tmp, env={**os.environ, 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)
                if not output.is_file() or output.stat().st_size > 8192:
                    raise SpeechError('stt_invalid_result')
                result = json.loads(output.read_text(encoding='utf-8'))
                if not isinstance(result, dict) or not isinstance(result.get('text'), str) or len(result['text']) > 500:
                    raise SpeechError('stt_invalid_result')
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                raise SpeechError('stt_failed') from exc
            return {'text': result['text'].strip(), 'duration_seconds': duration,
                    'elapsed_ms': round((time.monotonic() - start) * 1000)}
    finally:
        GATE.release()
