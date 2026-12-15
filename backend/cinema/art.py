"""Local immutable artwork, explicit disclosure to paired displays."""
import hashlib
import io
import secrets
from collections import OrderedDict
from threading import Lock
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.characters.studio import get as get_character
from backend.cinema.library import get as get_scene
from backend.director.live import HEADERS, ROOT, PublicSnapshot, Target, local_only, master, reply, token_hash

router = APIRouter()
BASE = '/api/v1/director/art'
MAX_BYTES = 6 * 1024 * 1024
MAX_TOTAL = 96 * 1024 * 1024
MAX_PIXELS = 4_194_304
MAX_ASSETS = 100
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Id = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{32}$')]
COLS = 'id,title,scene_id,character_id,expression,rights_note,sha256,width,height,length(image) AS size_bytes'


class Asset(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    title: Short
    scene_id: Short | None = None
    character_id: Short | None = None
    expression: str = Field(default='', max_length=100)
    rights_note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Publication(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    scene_id: Short
    background: Id
    portrait: Id | None = None
    line: str = Field(default='', max_length=500)
    target: Target
    confirmed: Literal[True]


def get(conn, aid):
    row = conn.execute(text(f'SELECT {COLS} FROM art_assets WHERE id=:id'), {'id':aid}).one_or_none()
    if row is None:
        raise HTTPException(404, 'Artwork not found')
    return dict(row._mapping)


def authorize(request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)


def normalize(data):
    try:
        with Image.open(io.BytesIO(data), formats=['PNG', 'JPEG']) as source:
            w, h = source.size
            if not (1 <= w <= 4096 and 1 <= h <= 4096 and w*h <= MAX_PIXELS) or getattr(source, 'n_frames', 1) != 1:
                raise ValueError('Image dimensions')
            source.load()
            # Copy pixels to a fresh image: do not propagate EXIF, text or ICC metadata.
            mode = 'RGBA' if source.mode in ('RGBA', 'LA') or 'transparency' in source.info else 'RGB'
            clean = Image.new(mode, source.size)
            clean.paste(source.convert(mode))
            out = io.BytesIO()
            clean.save(out, format='PNG')
            if out.tell() > MAX_BYTES:
                raise ValueError('Normalized image too large')
            return out.getvalue(), w, h
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError, OverflowError):
        raise HTTPException(422, 'Invalid or oversized image') from None


def image_response(conn, aid):
    asset = get(conn, aid)
    if asset['sha256'] is None:
        raise HTTPException(404, 'Image not attached')
    data = conn.execute(text('SELECT image FROM art_assets WHERE id=:id'), {'id':aid}).scalar_one()
    if hashlib.sha256(data).hexdigest() != asset['sha256']:
        raise HTTPException(409, 'Image integrity check failed')
    return Response(data, media_type='image/png', headers={**HEADERS, 'X-Content-Type-Options':'nosniff'})


@router.get('/studio/art', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'art.html', headers=HEADERS)


@router.get('/live/assets/art.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'art.js', headers=HEADERS)


@router.get(BASE)
def listing(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        return reply([dict(r._mapping) for r in conn.execute(text(f'SELECT {COLS} FROM art_assets ORDER BY title,id'))])


@router.post(BASE, status_code=201)
def create(request: Request, body: Asset):
    local_only(request)
    if (body.scene_id is None) == (body.character_id is None):
        raise HTTPException(422, 'Select exactly one owner')
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            if conn.execute(text('SELECT count(*) FROM art_assets')).scalar_one() >= MAX_ASSETS:
                raise HTTPException(409, 'Artwork limit reached')
            if body.scene_id:
                get_scene(conn, body.scene_id)
                if body.expression:
                    raise HTTPException(422, 'Scene does not have expression')
            else:
                profile = get_character(conn, body.character_id)
                if body.expression not in profile['expressions']:
                    raise HTTPException(422, 'Unknown expression')
            aid = secrets.token_hex(16)
            conn.execute(text('INSERT INTO art_assets (id,title,scene_id,character_id,expression,rights_note) VALUES (:id,:title,:scene_id,:character_id,:expression,:rights_note)'), {'id':aid, **body.model_dump()})
            return reply(get(conn, aid), 201)
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


def store(request, aid, normalized):
    data, w, h = normalized
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            asset = get(conn, aid)
            if asset['sha256'] is not None:
                raise HTTPException(409, 'Image already attached')
            total = conn.execute(text('SELECT coalesce(sum(length(image)),0) FROM art_assets')).scalar_one()
            if total + len(data) > MAX_TOTAL:
                raise HTTPException(409, 'Artwork library full')
            changed = conn.execute(text('UPDATE art_assets SET image=:data,sha256=:hash,width=:w,height=:h WHERE id=:id AND image IS NULL'), {'data':data,'hash':hashlib.sha256(data).hexdigest(),'w':w,'h':h,'id':aid})
            if changed.rowcount != 1:
                raise HTTPException(409, 'Image already attached')
            return reply(get(conn, aid))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


@router.put(BASE + '/{aid}/image')
async def upload(request: Request, aid: Id):
    await run_in_threadpool(authorize, request)
    if request.headers.get('content-type', '').split(';')[0].lower() not in ('image/png','image/jpeg'):
        raise HTTPException(415, 'Expected PNG or JPEG')
    data = bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk) > MAX_BYTES:
            raise HTTPException(413, 'Image too large')
        data.extend(chunk)
    normalized = await run_in_threadpool(normalize, bytes(data))
    return await run_in_threadpool(store, request, aid, normalized)


@router.get(BASE + '/{aid}/image')
def preview(request: Request, aid: Id):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        return image_response(conn, aid)


@router.post(BASE + '/publish')
def publish(request: Request, body: Publication):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            scene = get_scene(conn, body.scene_id)
            bg = get(conn, body.background)
            if bg['scene_id'] != body.scene_id or not bg['sha256']:
                raise HTTPException(422, 'Background not ready or wrong scene')
            name = 'Narrador'
            if body.portrait:
                portrait = get(conn, body.portrait)
                if not portrait['character_id'] or not portrait['sha256']:
                    raise HTTPException(422, 'Portrait not ready')
                name = get_character(conn, portrait['character_id'])['name']
            snapshot = PublicSnapshot(scene=scene['art'], kind='dialogue' if body.line or body.portrait else 'scene', line=body.line,
                                      content={'name':scene['name'],'npc':name,'items':[]}, art_view={'background':body.background,'portrait':body.portrait})
            conn.execute(text('UPDATE director_displays SET snapshot=:s,revision=revision+1 WHERE session_id=:sid AND target=:t'), {'s':snapshot.model_dump_json(exclude_none=True),'sid':sid,'t':body.target})
            return reply({'status':'published'})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


@router.get('/api/v1/director/display/{target}/art/{aid}')
def public_image(request: Request, target: Target, aid: Id, revision: int):
    with request.app.state.engine.connect() as conn:
        row = conn.execute(text('SELECT revision,snapshot FROM director_displays WHERE target=:t AND viewer_hash=:hash'), {'t':target,'hash':token_hash(request)}).one_or_none()
        if row is None:
            raise HTTPException(401, 'Invalid credentials')
        snapshot = PublicSnapshot.model_validate_json(row.snapshot)
        visible_art = (snapshot.art_view and aid in (snapshot.art_view.background, snapshot.art_view.portrait)) or (target == 'projector' and snapshot.kind in ('map','combat') and snapshot.map_view and snapshot.map_view.floor_art == aid)
        if row.revision != revision or not visible_art:
            raise HTTPException(404, 'Artwork not currently published')
        return image_response(conn, aid)


_THUMBS=OrderedDict()
_THUMB_LOCK=Lock()
_THUMB_LIMIT=32

def thumbnail_response(conn,aid):
    """Bounded compressed cache keyed by immutable content hash, after authorization."""
    asset=get(conn,aid)
    digest=asset['sha256']
    if not digest:
        raise HTTPException(404,'Image not attached')
    with _THUMB_LOCK:
        data=_THUMBS.get(digest)
        if data is not None:
            _THUMBS.move_to_end(digest)
    if data is None:
        source=image_response(conn,aid)
        with Image.open(io.BytesIO(source.body)) as im:
            im.thumbnail((256,256),Image.Resampling.LANCZOS)
            out=io.BytesIO()
            im.save(out,format='WEBP',quality=82,method=3)
            data=out.getvalue()
        with _THUMB_LOCK:
            _THUMBS[digest]=data
            _THUMBS.move_to_end(digest)
            while len(_THUMBS)>_THUMB_LIMIT:
                _THUMBS.popitem(last=False)
    return Response(data,media_type='image/webp',headers={**HEADERS,'X-Content-Type-Options':'nosniff'})

@router.get('/api/v1/director/display/{target}/portrait/{aid}')
def public_portrait(request:Request,target:Target,aid:Id,revision:int):
    from backend.director.party_display import party_view
    with request.app.state.engine.connect() as conn:
        row=conn.execute(text('SELECT session_id,revision,snapshot FROM director_displays WHERE target=:t AND viewer_hash=:hash'),{'t':target,'hash':token_hash(request)}).one_or_none()
        if row is None:
            raise HTTPException(401,'Invalid credentials')
        if row.revision!=revision:
            raise HTTPException(404,'Display changed')
        snapshot=PublicSnapshot.model_validate_json(row.snapshot).model_dump(exclude_none=True)
        heroes=party_view(conn,row.session_id,target,snapshot)
        if aid not in {h.get('portrait') for h in heroes}:
            raise HTTPException(404,'Portrait not currently public')
        return thumbnail_response(conn,aid)
