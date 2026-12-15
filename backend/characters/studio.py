"""Reusable synthetic NPC templates; local master access only."""
import secrets
from typing import Annotated
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.director.live import ROOT, HEADERS, local_only, master, reply
from backend.intelligence.context import build_actor_request

router = APIRouter()
BASE = "/api/v1/director/characters"
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Entry = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Short
    occupation: str = Field(default="", max_length=100)
    species: str = Field(default="", max_length=100)
    public_description: str = Field(default="", max_length=500)
    traits: list[Short] = Field(default_factory=list, max_length=8)
    speech_style: str = Field(default="", max_length=240)
    goals: list[Entry] = Field(default_factory=list, max_length=6)
    knowledge: list[Entry] = Field(default_factory=list, max_length=12)
    private_notes: str = Field(default="", max_length=2000)
    expressions: list[Short] = Field(default_factory=lambda: ["neutro"], min_length=1, max_length=8)
    voice_description: str = Field(default="", max_length=240)


class Edit(Profile):
    revision: int = Field(ge=1)


class ActorInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    player_line: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def decode(row):
    return {"id": row.id, "revision": row.revision, **Profile.model_validate_json(row.profile).model_dump()}


def get(conn, character_id):
    row = conn.execute(text("SELECT * FROM character_templates WHERE id=:id"), {"id": character_id}).one_or_none()
    if row is None:
        raise HTTPException(404, "Character not found")
    return decode(row)


def insert(conn, body):
    cid = secrets.token_hex(16)
    conn.execute(text("INSERT INTO character_templates VALUES (:id,:profile,1)"), {"id": cid, "profile": body.model_dump_json()})
    return get(conn, cid)


@router.get("/studio/characters", include_in_schema=False)
def page():
    return FileResponse(ROOT / "characters.html", headers=HEADERS)


@router.get("/live/assets/characters.js", include_in_schema=False)
def script():
    return FileResponse(ROOT / "characters.js", headers=HEADERS)


@router.get(BASE)
def listing(request: Request):
    local_only(request)
    try:
        with request.app.state.engine.connect() as conn:
            master(conn, request)
            return reply(sorted((decode(r) for r in conn.execute(text("SELECT * FROM character_templates"))), key=lambda r: (r["name"].casefold(), r["id"])))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.post(BASE, status_code=201)
def create(request: Request, body: Profile):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            return reply(insert(conn, body), 201)
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.put(BASE + "/{character_id}")
def edit(request: Request, character_id: str, body: Edit):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            get(conn, character_id)
            changed = conn.execute(text("UPDATE character_templates SET profile=:profile, revision=revision+1 WHERE id=:id AND revision=:revision"), {"id": character_id, "profile": body.model_dump_json(exclude={"revision"}), "revision": body.revision})
            if changed.rowcount != 1:
                raise HTTPException(409, "Character revision changed")
            return reply(get(conn, character_id))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.post(BASE + "/{character_id}/duplicate", status_code=201)
def duplicate(request: Request, character_id: str):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            original = get(conn, character_id)
            original["name"] = original["name"][:90] + " (cópia)"
            # Do not copy reserved notes or facts to a different character automatically.
            original.update(private_notes="", knowledge=[])
            return reply(insert(conn, Profile.model_validate({k: original[k] for k in Profile.model_fields})), 201)
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None


@router.post(BASE + "/{character_id}/actor-context")
def actor_context(request: Request, character_id: str, body: ActorInput):
    local_only(request)
    try:
        with request.app.state.engine.connect() as conn:
            master(conn, request)
            return reply(build_actor_request(get(conn, character_id), body.player_line))
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
