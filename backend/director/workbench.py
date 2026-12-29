"""Private loopback planning workbench; no automatic publication to player views."""
import hashlib
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, local_only, master, reply

router = APIRouter()
BASE = "/api/v1/director/workbench"
MAX_STATE = 64 * 1024 * 1024
MAX_AUDIO = 24 * 1024 * 1024
MAX_AUDIO_TOTAL = 256 * 1024 * 1024


async def bounded(request, limit):
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > limit:
            raise HTTPException(413, "Arquivo excede o limite")
        content.extend(chunk)
    return bytes(content)


def validate(data):
    """Reject malformed documents; preserve extensible catalog fields for export."""
    if not isinstance(data, dict) or set(data) != {"campaigns", "library", "sessions", "settings"}:
        raise HTTPException(422, "Dados de planejamento inválidos")
    if not all(isinstance(data[k], list) for k in ("campaigns", "library", "sessions")) or not isinstance(data["settings"], dict):
        raise HTTPException(422, "Dados de planejamento inválidos")

    def records(rows, fields, limit):
        if not isinstance(rows, list) or len(rows) > limit:
            raise HTTPException(422, "Lista inválida ou acima do limite")
        ids = set()
        for item in rows:
            if not isinstance(item, dict) or any(not isinstance(item.get(k), str) for k in fields):
                raise HTTPException(422, "Registro inválido")
            if not item["id"] or item["id"] in ids:
                raise HTTPException(422, "Identificador duplicado")
            ids.add(item["id"])
        return ids

    def stage_elements(items):
        if not isinstance(items, list) or len(items) > 60:
            raise HTTPException(422, "Composição inválida ou acima de 60 elementos")
        ids = set()
        for item in items:
            if (not isinstance(item, dict) or any(not isinstance(item.get(k), str) or not 0 < len(item[k]) <= 160 for k in ("id", "sourceId"))
                    or item["id"] in ids or type(item.get("visible")) is not bool):
                raise HTTPException(422, "Elemento de composição inválido")
            for field, low, high in (("x", 0, 100), ("y", 0, 100), ("size", .5, 70), ("rotation", 0, 360)):
                value = item.get(field)
                if type(value) not in (int, float) or not low <= value <= high:
                    raise HTTPException(422, "Transformação de elemento inválida")
            ids.add(item["id"])

    for session in data["sessions"]:
        if not isinstance(session, dict):
            raise HTTPException(422, "Sessão inválida")
        stages = session.get("elementsByStage", {})
        if not isinstance(stages, dict) or len(stages) > 5000:
            raise HTTPException(422, "Composições de sessão inválidas")
        for key, items in stages.items():
            if not key.startswith(("map:", "scene:")) or len(key) > 300:
                raise HTTPException(422, "Identificador de composição inválido")
            stage_elements(items)

    records(data["library"], ("id", "name", "category", "description"), 5000)
    campaigns = records(data["campaigns"], ("id", "name", "description", "system"), 100)
    records(data["sessions"], ("id", "campaignId", "title", "scene", "savedAt", "notes"), 3000)
    for camp in data["campaigns"]:
        records(camp.get("resources"), ("id", "name", "category", "description"), 5000)
        for resource in camp["resources"]:
            for field in ("mapElements", "sceneElements"):
                if field in resource:
                    stage_elements(resource[field])
        records(camp.get("heroes"), ("id", "name"), 100)
        for hero in camp["heroes"]:
            if not isinstance(hero.get("fields"), dict) or type(hero.get("current")) not in (int,float) or type(hero.get("max")) not in (int,float):
                raise HTTPException(422, "Ficha inválida")
    if any(s["campaignId"] not in campaigns or type(s.get("number")) is not int for s in data["sessions"]):
        raise HTTPException(422, "Sessão sem campanha")
    return data


@router.get(BASE)
def get_state(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        row = conn.execute(text("SELECT revision,definition FROM workbench_state WHERE id=1")).one_or_none()
        return reply({"revision": row.revision, "game": json.loads(row.definition)} if row else {"revision": 0, "game": None})


@router.put(BASE)
async def save_state(request: Request):
    local_only(request)
    # Authenticate before reading a potentially large upload.
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    raw = await bounded(request, MAX_STATE)
    try:
        body = json.loads(raw)
        if not isinstance(body, dict) or set(body) != {"revision", "game"} or type(body["revision"]) is not int or body["revision"] < 0:
            raise ValueError()
        data = validate(body["game"])
        encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, "Dados de planejamento inválidos") from None
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            rev = body["revision"]
            if rev == 0:
                changed = conn.execute(text("INSERT OR IGNORE INTO workbench_state VALUES (1,1,:d)"), {"d": encoded})
            else:
                changed = conn.execute(text("UPDATE workbench_state SET revision=revision+1,definition=:d WHERE id=1 AND revision=:r"), {"d": encoded, "r": rev})
            if changed.rowcount != 1:
                raise HTTPException(409, "O planejamento foi alterado em outra aba")
            return reply({"revision": rev + 1})
    except SQLAlchemyError:
        raise HTTPException(503, "Banco indisponível; alterações não confirmadas") from None


def audio_type(data):
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE": return "audio/wav"
    if data[:4] == b"OggS": return "audio/ogg"
    if data[:4] == b"fLaC": return "audio/flac"
    if data[:3] == b"ID3" or len(data) > 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0: return "audio/mpeg"
    if data[4:8] == b"ftyp": return "audio/mp4"
    raise HTTPException(422, "Formato de áudio não reconhecido")


@router.post(BASE + "/audio", status_code=201)
async def upload_audio(request: Request, label: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    label = label.strip()
    if not label or len(label) > 180:
        raise HTTPException(422, "Nome de áudio inválido")
    data = await bounded(request, MAX_AUDIO)
    mime = audio_type(data)
    aid = hashlib.sha256(data).hexdigest()
    with request.app.state.engine.begin() as conn:
        master(conn, request)
        row = conn.execute(text("SELECT id,label,mime,size FROM workbench_audio WHERE id=:id"), {"id": aid}).mappings().one_or_none()
        if row:
            return reply(dict(row), 201)
        total = conn.execute(text("SELECT coalesce(sum(size),0) FROM workbench_audio")).scalar_one()
        if total + len(data) > MAX_AUDIO_TOTAL:
            raise HTTPException(413, "Biblioteca de áudio cheia")
        conn.execute(text("INSERT INTO workbench_audio VALUES (:id,:label,:mime,:size,:content)"),
                     {"id": aid, "label": label, "mime": mime, "size": len(data), "content": data})
        return reply({"id": aid, "label": label, "mime": mime, "size": len(data)}, 201)


@router.get(BASE + "/audio")
def audio_list(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        return reply([dict(row) for row in conn.execute(text("SELECT id,label,mime,size FROM workbench_audio ORDER BY label,id")).mappings()])


@router.get(BASE + "/audio/{aid}")
def get_audio(request: Request, aid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        row = conn.execute(text("SELECT mime,content FROM workbench_audio WHERE id=:id"), {"id": aid}).one_or_none()
        if not row:
            raise HTTPException(404, "Áudio não cadastrado")
        return Response(row.content, media_type=row.mime, headers={**HEADERS, "X-Content-Type-Options": "nosniff"})


@router.post(BASE + "/lighting")
async def lighting(request: Request):
    """Optional WLED on an explicitly configured private IPv4 LAN address."""
    import ipaddress
    import os
    import re
    import http.client
    from starlette.concurrency import run_in_threadpool
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    try:
        body = json.loads(await bounded(request, 1024))
        color, brightness = body["color"], body["brightness"]
        if set(body) != {"color", "brightness"} or not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color) or type(brightness) is not int or not 0 <= brightness <= 100:
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        raise HTTPException(422, "Perfil de iluminação inválido") from None
    address = os.environ.get("BEBOX_WLED_IP", "").strip()
    if not address:
        return reply({"status": "unconfigured"})
    try:
        ip = ipaddress.IPv4Address(address)
        if not any(ip in ipaddress.IPv4Network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            raise ValueError()
    except ValueError:
        raise HTTPException(503, "Configure um IPv4 privado para WLED") from None

    def apply():
        connection = http.client.HTTPConnection(str(ip), 80, timeout=3)
        try:
            payload = {"on": brightness > 0, "bri": round(brightness * 255 / 100), "seg": [{"id": 0, "fx": 0, "col": [[int(color[i:i+2],16) for i in (1,3,5)]]}]}
            connection.request("POST", "/json/state", json.dumps(payload), {"Content-Type": "application/json"})
            response = connection.getresponse()
            data = json.loads(response.read(8192))
            if response.status != 200 or data.get("success") is not True:
                raise ValueError()
        except (OSError, ValueError, http.client.HTTPException, AttributeError):
            raise HTTPException(503, "WLED não confirmou a alteração") from None
        finally:
            connection.close()
    await run_in_threadpool(apply)
    return reply({"status": "applied"})

# Imported visual media is stored outside the JSON workbench and served only
# on loopback via an unguessable capability. Browser Range support is required
# for looping and seeking without loading the whole video into memory.
MAX_VIDEO = 64 * 1024 * 1024
MAX_VIDEO_TOTAL = 512 * 1024 * 1024


def video_directory(request):
    db = request.app.state.settings.database
    return db.parent / (db.name + ".videos")


@router.post(BASE + "/video", status_code=201)
async def upload_video(request: Request):
    from uuid import uuid4
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    directory = video_directory(request)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    vid = uuid4().hex
    temp = directory / (vid + ".partial")
    size = 0
    header = bytearray()
    try:
        with temp.open("xb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_VIDEO:
                    raise HTTPException(413, "Vídeo deve ter até 64 MB")
                if len(header) < 16:
                    header.extend(chunk[:16-len(header)])
                f.write(chunk)
        if header[:4] == b"\x1a\x45\xdf\xa3":
            ext = "webm"
        elif header[4:8] == b"ftyp":
            ext = "mp4"
        else:
            raise HTTPException(422, "Use um vídeo MP4 ou WebM")
        total = sum(p.stat().st_size for p in directory.iterdir() if p.suffix in (".mp4", ".webm"))
        if total + size > MAX_VIDEO_TOTAL:
            raise HTTPException(413, "Biblioteca de vídeos cheia (512 MB)")
        name = vid + "." + ext
        temp.replace(directory / name)
        return reply({"url": BASE + "/video/" + name, "size": size}, 201)
    finally:
        temp.unlink(missing_ok=True)


@router.get(BASE + "/video/{name}")
def get_video(request: Request, name: str):
    import re
    from fastapi.responses import FileResponse
    local_only(request)
    if not re.fullmatch(r"[a-f0-9]{32}\.(webm|mp4)", name):
        raise HTTPException(404, "Vídeo não encontrado")
    path = video_directory(request) / name
    if not path.is_file():
        raise HTTPException(404, "Vídeo não encontrado")
    return FileResponse(path, media_type="video/" + name.rsplit(".", 1)[-1],
                        headers={**HEADERS, "X-Content-Type-Options": "nosniff"})

# Large map originals are stored as immutable local files, never in the JSON
# planning document or browser storage. The random URL is a loopback capability.
MAX_MAP_IMAGE = 64 * 1024 * 1024
MAX_MAP_IMAGE_TOTAL = 4 * 1024 * 1024 * 1024
MAX_MAP_PIXELS = 100_000_000

def map_image_directory(request):
    db = request.app.state.settings.database
    return db.parent / (db.name + ".maps")

@router.post(BASE + "/map-image", status_code=201)
async def upload_map_image(request: Request):
    from uuid import uuid4
    from PIL import Image, UnidentifiedImageError
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    directory = map_image_directory(request)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    asset = uuid4().hex
    temporary = directory / (asset + ".partial")
    size = 0
    try:
        with temporary.open("xb") as handle:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_MAP_IMAGE:
                    raise HTTPException(413, "Imagem deve ter até 64 MB")
                handle.write(chunk)
        try:
            with Image.open(temporary) as image:
                ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}.get(image.format)
                width, height = image.size
                if (not ext or width < 1 or height < 1 or width > 16384 or height > 16384
                        or width * height > MAX_MAP_PIXELS or getattr(image, "is_animated", False)):
                    raise ValueError()
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise HTTPException(422, "Use PNG, JPG ou WebP estático válido (até 100 megapixels e 16384 px por lado)") from None
        total = sum(p.stat().st_size for p in directory.iterdir() if p.suffix in (".png", ".jpg", ".webp"))
        if total + size > MAX_MAP_IMAGE_TOTAL:
            raise HTTPException(413, "Biblioteca de imagens cheia (4 GB)")
        name = asset + "." + ext
        temporary.replace(directory / name)
        return reply({"url": BASE + "/map-image/" + name, "width": width, "height": height, "size": size}, 201)
    finally:
        temporary.unlink(missing_ok=True)


@router.get(BASE + "/map-image/{name}")
def get_map_image(request: Request, name: str):
    import re
    from fastapi.responses import FileResponse
    local_only(request)
    if not re.fullmatch(r"[a-f0-9]{32}\.(png|jpg|webp)", name):
        raise HTTPException(404, "Imagem não encontrada")
    path = map_image_directory(request) / name
    if not path.is_file():
        raise HTTPException(404, "Imagem não encontrada")
    mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}[name.rsplit(".", 1)[1]]
    return FileResponse(path, media_type=mime, headers={**HEADERS, "X-Content-Type-Options": "nosniff"})


@router.post(BASE + "/uvtt", status_code=201)
async def import_uvtt(request: Request):
    from uuid import uuid4
    from starlette.concurrency import run_in_threadpool
    from backend.director.uvtt import MAX_INPUT, parse_uvtt

    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    raw = await bounded(request, MAX_INPUT)
    try:
        image, ext, width, height, geometry = await run_in_threadpool(parse_uvtt, raw)
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:160]) from None
    directory = map_image_directory(request)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    total = sum(p.stat().st_size for p in directory.iterdir() if p.suffix in (".png", ".jpg", ".webp"))
    if total + len(image) > MAX_MAP_IMAGE_TOTAL:
        raise HTTPException(413, "Biblioteca de imagens cheia (4 GB)")
    asset = uuid4().hex
    name = asset + "." + ext
    temp = directory / (asset + ".partial")
    try:
        with temp.open("xb") as handle:
            handle.write(image)
        temp.replace(directory / name)
    finally:
        temp.unlink(missing_ok=True)
    return reply({"url": BASE + "/map-image/" + name, "width": width, "height": height, "size": len(image),
                  "uvtt": {**geometry, "id": asset}}, 201)
