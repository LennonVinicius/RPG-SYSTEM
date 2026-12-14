"""Private NPC dialogue drafts and explicit manual publication."""
import json
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.characters.studio import get as get_character, ActorInput
from backend.cinema.library import get as get_scene
from backend.director.live import ROOT, HEADERS, local_only, master, reply, Target, Snapshot
from backend.intelligence.context import build_actor_request
from backend.intelligence import ollama

router = APIRouter()
BASE = "/api/v1/director/laboratory"


class NPCReply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    npc_id: str = Field(max_length=32)
    modo: Literal["fala", "silencio"]
    fala: str = Field(max_length=500)
    expressao: str = Field(max_length=100)
    emocao: str = Field(max_length=100)
    acao_proposta: None

    @model_validator(mode="after")
    def check_speech(self):
        if (self.modo == "fala" and not self.fala.strip()) or (self.modo == "silencio" and self.fala != ""):
            raise ValueError("Speech does not match mode")
        return self


class Generate(ActorInput):
    character_id: str = Field(max_length=32)
    model: Literal["qwen3:1.7b", "qwen3:4b", "qwen3:8b"]


class Approved(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    character_id: str = Field(max_length=32)
    profile_revision: int = Field(ge=1)
    scene_id: str = Field(max_length=32)
    scene_revision: int = Field(ge=1)
    target: Target
    line: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def check_reply(raw, profile):
    try:
        result = NPCReply.model_validate_json(raw)
        if result.npc_id != profile["id"] or result.expressao not in profile["expressions"]:
            raise ValueError("Unexpected identity or expression")
        return result
    except (ValidationError, ValueError):
        raise HTTPException(502, "model_invalid_draft") from None


@router.get("/laboratory", include_in_schema=False)
def page():
    return FileResponse(ROOT / "laboratory.html", headers=HEADERS)


@router.get("/live/assets/laboratory.js", include_in_schema=False)
def script():
    return FileResponse(ROOT / "laboratory.js", headers=HEADERS)


@router.get(BASE + "/models")
def models(request: Request):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
    try:
        return reply({"available": True, "installed": ollama.installed(), "supported": list(ollama.MODELS)})
    except ollama.ModelError:
        return reply({"available": False, "installed": [], "supported": list(ollama.MODELS)})


@router.post(BASE + "/generate")
def generate(request: Request, body: Generate):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        profile = get_character(conn, body.character_id)
    context = build_actor_request(profile, body.player_line)
    try:
        raw, metrics = ollama.generate(body.model, context["messages"], NPCReply.model_json_schema())
    except ollama.ModelError as exc:
        raise HTTPException(409 if exc.code == "model_busy" else 503, exc.code) from None
    result = check_reply(raw, profile)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        if get_character(conn, body.character_id)["revision"] != profile["revision"]:
            raise HTTPException(409, "Character revision changed")
    return reply({"draft": result.model_dump(), "profile_revision": profile["revision"],
                  "prompt_version": context["prompt_version"], "model": body.model, "metrics": metrics})


@router.post(BASE + "/publish")
def publish(request: Request, body: Approved):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            profile = get_character(conn, body.character_id)
            scene = get_scene(conn, body.scene_id)
            if profile["revision"] != body.profile_revision or scene["revision"] != body.scene_revision:
                raise HTTPException(409, "Revision changed")
            payload = Snapshot(scene=scene["art"], kind="dialogue", line=body.line).model_dump()
            payload["content"] = {"name": scene["name"], "npc": profile["name"], "items": []}
            conn.execute(text("UPDATE director_displays SET snapshot=:snapshot,revision=revision+1 WHERE session_id=:id AND target=:target"),
                         {"snapshot": json.dumps(payload, ensure_ascii=False), "id": sid, "target": body.target})
        return reply({"status": "published"})
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable") from None
