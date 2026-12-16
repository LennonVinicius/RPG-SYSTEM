"""Persistent synthetic display sessions. No real campaign data yet."""
import hashlib
import ipaddress
import secrets
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

router = APIRouter()
ROOT = Path(__file__).resolve().parents[2] / "frontend" / "demo"
Target = Literal["tv", "projector"]
HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene: Literal["tavern", "bakery", "forest", "camp", "ruins"] = "tavern"
    kind: Literal["scene", "shop", "map", "dialogue", "combat", "document", "blank"] = "blank"
    light: Literal["day", "night"] = "day"
    line: str = Field(default="", max_length=500)


class SceneContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(max_length=100)
    npc: str = Field(max_length=100)
    items: list[str] = Field(max_length=20)


from backend.maps.layout import AreaId, Area



class MapMarker(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(max_length=100)
    area: AreaId


class PublicMap(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    markers: list[MapMarker] = Field(max_length=32)
    floor_art: str | None = Field(default=None, pattern=r'^[0-9a-f]{32}$')
    areas: list[Area] | None = Field(default=None, max_length=16)
    edges: list[list[AreaId]] | None = Field(default=None, max_length=60)


class PublicArt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    background: str = Field(pattern=r"^[0-9a-f]{32}$")
    portrait: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class PublicObjective(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(max_length=500)
    done: bool


class PublicQuest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(max_length=100)
    description: str = Field(max_length=500)
    status: Literal["offered", "active", "completed", "failed", "declined"]
    objectives: list[PublicObjective] = Field(max_length=12)


class PublicDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(max_length=100)
    category: Literal["letter", "clue", "grimoire", "card", "document"]
    sections: list[str] = Field(min_length=1, max_length=8)


class PublicSnapshot(Snapshot):
    content: SceneContent | None = None
    map_view: PublicMap | None = None
    art_view: PublicArt | None = None
    quest_view: PublicQuest | None = None
    document_view: PublicDocument | None = None


class Publish(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    targets: list[Target] = Field(min_length=1, max_length=2)
    snapshot: Snapshot


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def token_hash(request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not 40 <= len(token) <= 128:
        raise HTTPException(401, "Invalid credentials")
    return digest(token)


def local_only(request):
    try:
        peer = ipaddress.ip_address(request.client.host)
        host = urlsplit("http://" + request.headers["host"]).hostname
        local_host = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except (AttributeError, KeyError, ValueError, TypeError):
        raise HTTPException(403, "Local controller only") from None
    origin = request.headers.get("origin")
    if not peer.is_loopback or not local_host or (origin and origin != str(request.base_url).rstrip("/")):
        raise HTTPException(403, "Local controller only")


def master(connection, request):
    sid = connection.execute(text("SELECT id FROM director_sessions WHERE master_hash=:hash"), {"hash": token_hash(request)}).scalar_one_or_none()
    if sid is None:
        raise HTTPException(401, "Invalid credentials")
    return sid


def public_row(row):
    return {"revision": row.revision, "snapshot": PublicSnapshot.model_validate_json(row.snapshot).model_dump(exclude_none=True)}


def reply(content, status=200):
    return JSONResponse(content, status_code=status, headers=HEADERS)


@router.get("/", include_in_schema=False)
def home():
    from backend.director.game_frontend import built
    return RedirectResponse("/game/" if built() else "/operator/desk")


@router.get("/master", include_in_schema=False)
def master_home():
    return RedirectResponse("/operator/desk")


@router.get("/studio/legacy-direction", include_in_schema=False)
@router.get("/display/{target}", include_in_schema=False)
def page(target: Target | None = None):
    return FileResponse(ROOT / "live.html", headers=HEADERS)


@router.get("/live/assets/live.js", include_in_schema=False)
def script():
    return FileResponse(ROOT / "live.js", headers=HEADERS)


@router.get("/live/assets/floor.js", include_in_schema=False)
def floor_script():
    return FileResponse(ROOT / "floor.js", headers=HEADERS)


@router.post("/api/v1/director/sessions", status_code=201)
def create_session(request: Request, body: Empty):
    local_only(request)
    sid = secrets.token_hex(16)
    master_token = secrets.token_urlsafe(32)
    viewers = {target: secrets.token_urlsafe(32) for target in ("tv", "projector")}
    try:
        with request.app.state.engine.begin() as conn:
            conn.execute(text("INSERT INTO director_sessions VALUES (:id,:hash)"), {"id": sid, "hash": digest(master_token)})
            for target, token in viewers.items():
                conn.execute(text("INSERT INTO director_displays VALUES (:id,:target,:hash,0,:snapshot)"), {"id": sid, "target": target, "hash": digest(token), "snapshot": Snapshot().model_dump_json()})
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
    return reply({"id": sid, "master_token": master_token, "viewers": viewers}, 201)


@router.get("/api/v1/director/displays")
def master_state(request: Request):
    try:
        with request.app.state.engine.connect() as conn:
            sid = master(conn, request)
            rows = conn.execute(text("SELECT target, revision, snapshot FROM director_displays WHERE session_id=:id"), {"id": sid})
            return reply({row.target: public_row(row) for row in rows})
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.put("/api/v1/director/displays")
def publish(request: Request, body: Publish):
    if len(set(body.targets)) != len(body.targets):
        raise HTTPException(422, "Duplicate targets")
    # A blank or non-dialogue view must not carry a hidden draft line.
    snapshot = body.snapshot if body.snapshot.kind in {"shop", "dialogue"} else body.snapshot.model_copy(update={"line": ""})
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            for target in body.targets:
                conn.execute(text("UPDATE director_displays SET snapshot=:snapshot, revision=revision+1 WHERE session_id=:id AND target=:target"), {"id": sid, "target": target, "snapshot": snapshot.model_dump_json()})
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
    return reply({"status": "published"})


@router.get("/api/v1/director/display/{target}")
def viewer_state(request: Request, target: Target):
    try:
        with request.app.state.engine.connect() as conn:
            row = conn.execute(text("SELECT session_id, revision, snapshot FROM director_displays WHERE viewer_hash=:hash AND target=:target"), {"hash": token_hash(request), "target": target}).one_or_none()
            if row is None:
                raise HTTPException(401, "Invalid credentials")
            data=public_row(row)
            from backend.director.party_display import party_view
            heroes=party_view(conn,row.session_id,target,data['snapshot'])
            if heroes:
                data['party_view']=heroes
            return reply(data)
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.delete("/api/v1/director/sessions/current")
def close_session(request: Request):
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            conn.execute(text("DELETE FROM director_sessions WHERE id=:id"), {"id": sid})
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
    return reply({"status": "closed"})

