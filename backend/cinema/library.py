"""Local synthetic scene catalog. All fields are intended to be publishable."""
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import ROOT, HEADERS, Snapshot, Target, local_only, master, reply

router = APIRouter()
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class SceneInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Short
    region: Short
    kind: Literal["scene", "shop", "map", "dialogue", "combat", "document"] = "scene"
    art: Literal["tavern", "bakery", "forest", "camp", "ruins"] = "forest"
    npc: str = Field(default="", max_length=100)
    line: str = Field(default="", max_length=500)
    items: list[Short] = Field(default_factory=list, max_length=20)


class Edit(SceneInput):
    revision: int = Field(ge=1)


class Publication(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=1)
    targets: list[Target] = Field(min_length=1, max_length=2)
    kind: Literal["scene", "shop", "map", "dialogue", "combat", "document"]
    light: Literal["day", "night"] = "day"


def record(row):
    d = dict(row._mapping)
    d["items"] = json.loads(d["items"])
    return d


def get(conn, scene_id):
    row = conn.execute(text("SELECT * FROM scene_templates WHERE id=:id"), {"id": scene_id}).one_or_none()
    if row is None:
        raise HTTPException(404, "Scene not found")
    return record(row)


def params(body):
    d = body.model_dump(exclude={"revision"})
    d["items"] = json.dumps(d["items"], ensure_ascii=False)
    return d


def insert(conn, body):
    sid = secrets.token_hex(16)
    conn.execute(text("INSERT INTO scene_templates (id,name,region,kind,art,npc,line,items,revision) VALUES (:id,:name,:region,:kind,:art,:npc,:line,:items,1)"), {**params(body), "id": sid})
    return get(conn, sid)


@router.get("/studio/scenes", include_in_schema=False)
def page():
    return FileResponse(ROOT / "scenes.html", headers=HEADERS)


@router.get("/live/assets/scenes.js", include_in_schema=False)
def script():
    return FileResponse(ROOT / "scenes.js", headers=HEADERS)


@router.get("/api/v1/director/scenes")
def listing(request: Request):
    local_only(request)
    try:
        with request.app.state.engine.connect() as conn:
            master(conn, request)
            return reply([record(r) for r in conn.execute(text("SELECT * FROM scene_templates ORDER BY name, id"))])
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.post("/api/v1/director/scenes", status_code=201)
def create(request: Request, body: SceneInput):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            return reply(insert(conn, body), 201)
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.put("/api/v1/director/scenes/{scene_id}")
def edit(request: Request, scene_id: str, body: Edit):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            get(conn, scene_id)
            result = conn.execute(text("UPDATE scene_templates SET name=:name,region=:region,kind=:kind,art=:art,npc=:npc,line=:line,items=:items,revision=revision+1 WHERE id=:id AND revision=:expected"), {**params(body), "id": scene_id, "expected": body.revision})
            if result.rowcount != 1:
                raise HTTPException(409, "Scene revision changed")
            return reply(get(conn, scene_id))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.post("/api/v1/director/scenes/{scene_id}/duplicate", status_code=201)
def duplicate(request: Request, scene_id: str):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            original = get(conn, scene_id)
            original["name"] = original["name"][:90] + " (cópia)"
            body = SceneInput.model_validate({k: original[k] for k in SceneInput.model_fields})
            return reply(insert(conn, body), 201)
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.post("/api/v1/director/scenes/{scene_id}/publish")
def publish_scene(request: Request, scene_id: str, body: Publication):
    local_only(request)
    if len(set(body.targets)) != len(body.targets):
        raise HTTPException(422, "Duplicate targets")
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            scene = get(conn, scene_id)
            if scene["revision"] != body.revision:
                raise HTTPException(409, "Scene revision changed")
            talk = body.kind in {"shop", "dialogue"}
            snapshot = Snapshot(scene=scene["art"], kind=body.kind, light=body.light, line=scene["line"] if talk else "")
            payload = snapshot.model_dump()
            payload["content"] = {"name": scene["name"], "npc": scene["npc"] if talk else "", "items": scene["items"] if body.kind == "shop" else []}
            for target in body.targets:
                conn.execute(text("UPDATE director_displays SET snapshot=:snapshot,revision=revision+1 WHERE session_id=:id AND target=:target"), {"snapshot": json.dumps(payload, ensure_ascii=False), "id": sid, "target": target})
            return reply({"status": "published"})
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
