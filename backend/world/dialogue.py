"""World-bound NPC dialogue. Only perceived events enter the model context."""
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.characters.studio import get as get_character, ActorInput
from backend.cinema.library import get as get_scene
from backend.director.live import ROOT, HEADERS, Target, Snapshot, local_only, master, reply
from backend.intelligence import ollama
from backend.memory.retrieval import retrieve
from backend.memory import needs, rumors, goals
from backend.memory.social import SocialChange, relationship, mood_state, validate_pair, apply_change
from backend.laboratory.actor import NPCReply, check_reply
from backend.world.sandbox import BASE, Identifier, ResolvedAction, actor, world, checked_uuid, previous_event, append_event

router = APIRouter()
PROMPT = Path(__file__).resolve().parents[1] / 'intelligence/prompts/npc_actor/v007.txt'
PATH = BASE + '/{wid}/actors/{aid}'


class Bind(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    template_id: Identifier


class Turn(ActorInput):
    speaker_id: Identifier


class Generate(Turn):
    model: Literal['qwen3:1.7b', 'qwen3:4b', 'qwen3:8b']


class Confirm(ResolvedAction, Turn):
    context_token: Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{64}$')]
    line: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    target: Target | None = None
    scene_id: Identifier | None = None
    scene_revision: int | None = Field(default=None, ge=1)

    @model_validator(mode='after')
    def publication_fields(self):
        fields = (self.target, self.scene_id, self.scene_revision)
        if any(x is not None for x in fields) and not all(x is not None for x in fields):
            raise ValueError('Provide all publication fields or none')
        return self


def npc(conn, wid, aid):
    world(conn, wid)
    a = actor(conn, wid, aid)
    if a.kind != 'npc':
        raise HTTPException(422, 'Only NPCs can be interpreted')
    return a


def binding(conn, wid, aid):
    return conn.execute(text('SELECT template_id FROM world_actor_bindings WHERE world_id=:w AND actor_id=:a'), {'w': wid, 'a': aid}).scalar_one_or_none()


def context(conn, wid, aid, body):
    a = npc(conn, wid, aid)
    speaker = actor(conn, wid, body.speaker_id)
    if speaker.kind != 'pc':
        raise HTTPException(422, 'Select a player character')
    template = binding(conn, wid, aid)
    if template is None:
        raise HTTPException(409, 'NPC is not bound to a template')
    profile = get_character(conn, template)
    observed, recalled = retrieve(conn, wid, aid, body.player_line)
    data = {'npc_id': aid, 'perfil': {k: profile[k] for k in ('occupation', 'species', 'public_description', 'traits', 'speech_style', 'goals')},
            'crencas_iniciais': json.loads(a.initial_knowledge), 'conhecimentos_autorizados': profile['knowledge'],
            'observacoes_recentes': observed, 'lembrancas_relevantes': recalled, 'expressoes': profile['expressions'],
            'interlocutor': speaker.name, 'fala_jogador': body.player_line}
    data['perfil']['name'] = a.name
    social = relationship(conn,wid,aid,speaker.id)
    emotion = mood_state(conn,wid,aid)
    data['relacao_com_interlocutor'] = {k:v for k,v in social.items() if k != 'revision'}
    data['estado_emocional'] = {k:v for k,v in emotion.items() if k != 'revision'}
    need_state = needs.state(conn,wid,aid)
    if need_state['enabled']:
        data['necessidades'] = need_state['needs']
    personal_goals=goals.actor_context(conn,wid,aid)
    if personal_goals:
        data['objetivos_pessoais']=personal_goals
    messages = [{'role': 'system', 'content': PROMPT.read_text(encoding='utf-8').strip()},
                {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}]
    token = hashlib.sha256(json.dumps([wid, aid, speaker.id, template, profile['revision'], social['revision'], emotion['revision'], need_state['revision'], messages], ensure_ascii=False).encode()).hexdigest()
    return {'prompt_version': 'npc_actor/v007', 'context_token': token, 'messages': messages}, {**profile, 'id': aid}


@router.get('/studio/world-dialogue', include_in_schema=False)
def page():
    return FileResponse(ROOT / 'world-dialogue.html', headers=HEADERS)


@router.get('/live/assets/world-dialogue.js', include_in_schema=False)
def script():
    return FileResponse(ROOT / 'world-dialogue.js', headers=HEADERS)


@router.get(PATH + '/binding')
def get_binding(request: Request, wid: str, aid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        npc(conn, wid, aid)
        return reply({'template_id': binding(conn, wid, aid)})


@router.put(PATH + '/binding')
def bind(request: Request, wid: str, aid: str, body: Bind):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn, request)
            npc(conn, wid, aid)
            get_character(conn, body.template_id)
            old = binding(conn, wid, aid)
            if old is not None and old != body.template_id:
                raise HTTPException(409, 'NPC already bound')
            if old is None:
                conn.execute(text('INSERT INTO world_actor_bindings VALUES (:w,:a,:t)'), {'w': wid, 'a': aid, 't': body.template_id})
            return reply({'template_id': body.template_id})
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable') from None


@router.post(PATH + '/dialogue-context')
def preview(request: Request, wid: str, aid: str, body: Turn):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        data, _ = context(conn, wid, aid, body)
        return reply(data)


@router.post(PATH + '/dialogue-generate')
def generate(request: Request, wid: str, aid: str, body: Generate):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        data, profile = context(conn, wid, aid, body)
    try:
        raw, metrics = ollama.generate(body.model, data['messages'], NPCReply.model_json_schema())
    except ollama.ModelError as exc:
        raise HTTPException(409 if exc.code == 'model_busy' else 503, exc.code) from None
    result = check_reply(raw, profile)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        latest, _ = context(conn, wid, aid, body)
        if latest['context_token'] != data['context_token']:
            raise HTTPException(409, 'NPC context changed')
    return reply({'draft': result.model_dump(), 'context_token': data['context_token'], 'prompt_version': data['prompt_version'], 'metrics': metrics})


@router.post(PATH + '/dialogue')
def confirm(request: Request, wid: str, aid: str, body: Confirm):
    local_only(request)
    checked_uuid(body.request_id)
    proposed = {**body.model_dump(), 'kind': 'dialogue', 'npc_id': aid}
    try:
        with request.app.state.engine.begin() as conn:
            sid = master(conn, request)
            world(conn, wid)
            replay = previous_event(conn, wid, body.request_id, proposed)
            if replay is not None:
                return reply(replay)
            data, _ = context(conn, wid, aid, body)
            if data['context_token'] != body.context_token:
                raise HTTPException(409, 'NPC context changed; review again')
            a, speaker = npc(conn, wid, aid), actor(conn, wid, body.speaker_id)
            if body.target:
                scene = get_scene(conn, body.scene_id)
                if scene['revision'] != body.scene_revision:
                    raise HTTPException(409, 'Scene revision changed')
                snapshot = Snapshot(scene=scene['art'], kind='dialogue', line=body.line).model_dump()
                snapshot['content'] = {'name': scene['name'], 'npc': a.name, 'items': []}
                conn.execute(text('UPDATE director_displays SET snapshot=:snapshot,revision=revision+1 WHERE session_id=:sid AND target=:target'), {'snapshot': json.dumps(snapshot, ensure_ascii=False), 'sid': sid, 'target': body.target})
            description = f'Diálogo ouvido: {speaker.name} disse «{body.player_line}»; {a.name} respondeu «{body.line}».'
            result = {'recorded': True, 'published': body.target is not None}
            return reply(append_event(conn, wid, body.request_id, {'kind': 'dialogue', 'request': proposed, 'result': result}, {aid: description, speaker.id: description}))
    except SQLAlchemyError:
        raise HTTPException(503, 'Database unavailable; retry with same request id') from None


@router.get(PATH + '/social/{subject}')
def social_state(request: Request, wid: str, aid: str, subject: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn, request)
        npc(conn,wid,aid)
        validate_pair(conn,wid,aid,subject)
        return reply({'relationship':relationship(conn,wid,aid,subject),'mood':mood_state(conn,wid,aid)})


@router.post(PATH + '/social')
def social_change(request: Request, wid: str, aid: str, body: SocialChange):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            npc(conn,wid,aid)
            return reply(apply_change(conn,wid,aid,body))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.get(PATH + '/social-evidence')
def social_evidence(request: Request, wid: str, aid: str):
    """Only recent unadjudicated perceptions of the selected NPC."""
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        npc(conn,wid,aid)
        rows = conn.execute(text(
            "SELECT p.request_id,e.sequence,p.description FROM world_perceptions p "
            "JOIN world_events e ON e.world_id=p.world_id AND e.request_id=p.request_id "
            "WHERE p.world_id=:w AND p.actor_id=:a AND NOT EXISTS ("
            "SELECT 1 FROM world_events used WHERE used.world_id=p.world_id "
            "AND json_extract(used.payload,'$.kind')='npc_social_change' "
            "AND json_extract(used.payload,'$.request.npc_id')=p.actor_id "
            "AND json_extract(used.payload,'$.request.evidence_id')=p.request_id) "
            "ORDER BY e.sequence DESC LIMIT 50"
        ),{'w':wid,'a':aid}).mappings()
        return reply([{'id':r['request_id'],'sequence':r['sequence'],'description':r['description'][:1100]} for r in rows])


@router.get(PATH + '/needs')
def npc_needs(request: Request,wid: str,aid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        npc(conn,wid,aid)
        return reply(needs.state(conn,wid,aid))


@router.post(PATH + '/needs')
def change_needs(request: Request,wid: str,aid: str,body: needs.NeedChange):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            npc(conn,wid,aid)
            return reply(needs.change(conn,wid,aid,body))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.get(PATH + '/rumor-sources')
def rumor_sources(request: Request,wid: str,aid: str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        npc(conn,wid,aid)
        return reply(rumors.sources(conn,wid,aid))


@router.post(PATH + '/rumors')
def relay_rumor(request: Request,wid: str,aid: str,body: rumors.Relay):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            npc(conn,wid,aid)
            return reply(rumors.relay(conn,wid,aid,body))
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None


@router.get(PATH+'/goals')
def npc_goals(request:Request,wid:str,aid:str):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
        npc(conn,wid,aid)
        return reply(goals.listing(conn,wid,aid))


@router.post(PATH+'/goals',status_code=201)
def create_goal(request:Request,wid:str,aid:str,body:goals.Create):
    local_only(request)
    try:
        with request.app.state.engine.begin() as conn:
            master(conn,request)
            npc(conn,wid,aid)
            return reply(goals.create(conn,wid,aid,body),201)
    except SQLAlchemyError:
        raise HTTPException(503,'Database unavailable; retry with same request id') from None
