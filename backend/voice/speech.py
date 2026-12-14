"""Private short audio capture, transcribed only after explicit submission."""
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from backend.director.live import ROOT, HEADERS, local_only, master, reply
from backend.voice import stt

router = APIRouter()
BASE = '/api/v1/director/speech'


def authorize(request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)


@router.get('/laboratory/speech', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'speech.html', headers=HEADERS)


@router.get('/live/assets/speech.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'speech.js', headers=HEADERS)


@router.get('/live/assets/capture.js', include_in_schema=False)
def capture():
    return FileResponse(ROOT / 'capture.js', headers=HEADERS)


@router.get(BASE + '/status')
def status(request: Request):
    authorize(request)
    return reply({'configured': stt.configuration() is not None, 'max_seconds': stt.MAX_SECONDS})


@router.post(BASE + '/transcribe')
async def transcribe(request: Request):
    await run_in_threadpool(authorize, request)
    if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'audio/wav':
        raise HTTPException(415, 'Expected PCM WAV')
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > stt.MAX_BYTES:
            raise HTTPException(413, 'Audio too large')
        data.extend(chunk)
    try:
        result = await run_in_threadpool(stt.transcribe, bytes(data))
    except stt.SpeechError as exc:
        code = str(exc)
        raise HTTPException(422 if code == 'invalid_audio' else 409 if code == 'stt_busy' else 503, code) from None
    await run_in_threadpool(authorize, request)
    return reply(result)
