"""Free narrative actions: optional classification, explicit adjudication and perception."""
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from backend.director.live import HEADERS, ROOT, local_only, master, reply
from backend.intelligence import ollama
from backend.rules.dice import Roll, evaluate
from backend.world.sandbox import BASE, Identifier, ResolvedAction, actor, world, checked_uuid, previous_event, append_event

router = APIRouter()
PATH = BASE + '/{wid}/actions'
PROMPT = Path(__file__).resolve().parents[1] / 'intelligence/prompts/intent_parser/v001.txt'
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Category = Literal['dialogue', 'movement', 'inspection', 'commerce', 'theft', 'attack', 'magic', 'social', 'environment', 'other']


class Attempt(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    actor_id: Identifier
    attempt: Line


class Parse(Attempt):
    model: Literal['qwen3:1.7b', 'qwen3:4b', 'qwen3:8b']


class Intent(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    category: Category
    summary: Line
    clarification: str = Field(max_length=240)


class Observation(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    actor_id: Identifier
    description: Line


class Resolution(ResolvedAction, Attempt):
    category: Category
    outcome: Literal['success', 'failure', 'partial', 'no_effect']
    private_result: Line
    observations: list[Observation] = Field(max_length=12)
    roll: Roll | None = None


class Preview(Attempt):
    roll: Roll


def player(conn, wid, aid):
    world(conn, wid)
    a = actor(conn, wid, aid)
    if a.kind != 'pc':
        raise HTTPException(422, 'Select a player character')
    return a


@router.get('/studio/actions', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'actions.html', headers=HEADERS)


@router.get('/live/assets/actions.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'actions.js', headers=HEADERS)


@router.post(PATH + '/parse')
def parse(request: Request, wid: str, body: Parse):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        player(conn, wid, body.actor_id)
    # Deliberately no inventory, other characters, perceptions or master notes.
    messages = [{'role': 'system', 'content': PROMPT.read_text(encoding='utf-8').strip()},
                {'role': 'user', 'content': json.dumps({'tentativa': body.attempt}, ensure_ascii=False)}]
    try:
        raw, metrics = ollama.generate(body.model, messages, Intent.model_json_schema())
    except ollama.ModelError as exc:
        raise HTTPException(409 if exc.code == 'model_busy' else 503, exc.code) from None
    try:
        suggestion = Intent.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(502, 'Invalid intent suggestion') from None
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        player(conn, wid, body.actor_id)
    return reply({'suggestion': suggestion.model_dump(), 'attempt': body.attempt, 'prompt_version': 'intent_parser/v001', 'metrics': metrics})


@router.post(PATH + '/roll-preview')
def preview_roll(request: Request, wid: str, body: Preview):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        player(conn, wid, body.actor_id)
    return reply(evaluate(body.roll))


@router.post(PATH + '/resolve')
def resolve(request: Request, wid: str, body: Resolution):
    local_only(request)
    checked_uuid(body.request_id)
    observers = {o.actor_id: o.description for o in body.observations}
    if len(observers) != len(body.observations):
        raise HTTPException(422, 'Duplicate observers')
    proposed = {**body.model_dump(), 'kind': 'free_action', 'observations': sorted((o.model_dump() for o in body.observations), key=lambda o: o['actor_id'])}
    # Preserve idempotency of requests recorded before the optional roll field.
    if body.roll is None:
        proposed.pop('roll', None)
    calculated = evaluate(body.roll) if body.roll is not None else None
    if calculated is not None and body.outcome != ('success' if calculated['success'] else 'failure'):
        raise HTTPException(422, 'Outcome contradicts physical roll')
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            player(conn, wid, body.actor_id)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            for aid in observers:
                actor(conn, wid, aid)
            # Only the explicit per-actor observations reach NPC context. No structured
            # inventory/health changes here; use the corresponding validated commands.
            result = {'recorded': True, 'outcome': body.outcome}
            if calculated is not None:
                result['roll'] = calculated
            return reply(append_event(conn, wid, body.request_id, {'kind': 'free_action', 'request': proposed, 'result': result}, observers))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None
