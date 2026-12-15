"""Explicit allowlist for a test NPC; no world or other NPC data."""
import json
from pathlib import Path

PROMPT = Path(__file__).parent / "prompts" / "npc_actor" / "v001.txt"


def build_actor_request(profile, player_line):
    context = {
        "npc_id": profile["id"],
        "perfil": {key: profile[key] for key in ("name", "occupation", "species", "public_description", "traits", "speech_style", "goals")},
        "conhecimentos": profile["knowledge"],
        "expressoes": profile["expressions"],
        "fala_jogador": player_line,
    }
    return {"prompt_version": "npc_actor/v001", "profile_revision": profile["revision"], "messages": [
        {"role": "system", "content": PROMPT.read_text(encoding="utf-8").strip()},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]}
