"""Optional local Piper CLI adapter; no downloads or shell commands from clients."""
from collections import OrderedDict
from io import BytesIO
from pathlib import Path
from threading import Lock
import os
import subprocess
import tempfile
import time
import wave

VOICES = ('pt_BR-faber-medium', 'pt_BR-edresson-low')
MAX_WAV = 8 * 1024 * 1024
CACHE_LIMIT = 16 * 1024 * 1024
GATE = Lock()
CACHE = OrderedDict()


class VoiceError(Exception):
    pass


def configuration():
    python = os.environ.get('BEBOX_PIPER_PYTHON', '')
    models = os.environ.get('BEBOX_PIPER_MODELS', '')
    if not python or not models:
        return None
    interpreter, directory = Path(python), Path(models)
    if not interpreter.is_absolute() or not interpreter.is_file() or not directory.is_absolute() or not directory.is_dir():
        return None
    return interpreter, directory.resolve()


def files(directory, voice):
    model = directory / (voice + '.onnx')
    config = directory / (voice + '.onnx.json')
    if voice not in VOICES or not all(p.is_file() and p.resolve().parent == directory for p in (model, config)):
        raise VoiceError('voice_not_installed')
    return model, config


def installed():
    setup = configuration()
    if setup is None:
        return []
    found = []
    for voice in VOICES:
        try:
            files(setup[1], voice)
            found.append(voice)
        except VoiceError:
            pass
    return found


def synthesize(voice, pace, text):
    if not GATE.acquire(blocking=False):
        raise VoiceError('voice_busy')
    try:
        setup = configuration()
        if setup is None:
            raise VoiceError('voice_unconfigured')
        interpreter, directory = setup
        model, config = files(directory, voice)
        key = (str(interpreter), str(model), model.stat().st_mtime_ns, model.stat().st_size,
               config.stat().st_mtime_ns, config.stat().st_size, pace, text)
        if key in CACHE:
            CACHE.move_to_end(key)
            return CACHE[key], True, 0
        start = time.monotonic()
        with tempfile.TemporaryDirectory(prefix='bebox-voice-') as tmp:
            input_path, output_path = Path(tmp) / 'input.txt', Path(tmp) / 'output.wav'
            input_path.write_text(text, encoding='utf-8')
            try:
                subprocess.run([str(interpreter), '-m', 'piper', '-m', str(model), '-c', str(config),
                                '--length-scale', str(pace), '--input-file', str(input_path), '-f', str(output_path)],
                               cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=45, check=True)
            except (OSError, subprocess.SubprocessError) as exc:
                raise VoiceError('voice_failed') from exc
            if not output_path.is_file() or not 44 <= output_path.stat().st_size <= MAX_WAV:
                raise VoiceError('voice_invalid_audio')
            data = output_path.read_bytes()
        try:
            with wave.open(BytesIO(data), 'rb') as audio:
                frames = audio.getnframes()
                if not 0 < frames <= audio.getframerate() * 90 or audio.getnchannels() != 1 or audio.getsampwidth() != 2:
                    raise VoiceError('voice_invalid_audio')
                if len(audio.readframes(frames)) != frames * 2:
                    raise VoiceError('voice_invalid_audio')
        except (wave.Error, EOFError, ValueError) as exc:
            raise VoiceError('voice_invalid_audio') from exc
        CACHE[key] = data
        while len(CACHE) > 32 or sum(map(len, CACHE.values())) > CACHE_LIMIT:
            CACHE.popitem(last=False)
        return data, False, round((time.monotonic() - start) * 1000)
    except OSError as exc:
        raise VoiceError('voice_failed') from exc
    finally:
        GATE.release()
