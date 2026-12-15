"""Bounded retrieval of subjective memories; never read objective event payloads."""
import re
import unicodedata
from sqlalchemy import text

RECENT_LIMIT = 6
ARCHIVE_SCAN = 120
RECALL_LIMIT = 3
RECALL_CHARS = 1500
STOP = frozenset("para pelo pela pelos pelas uma umas uns como qual quais quem quando onde porque sobre isso esse essa este esta aquele aquela voce voces nosso nossa seus suas meu minha quero pode poderia disse dizer fazer agora muito mais menos tambem entao".split())


def terms(value):
    normalized = unicodedata.normalize('NFKD', value.casefold())
    normalized = ''.join(c for c in normalized if not unicodedata.combining(c))
    return {word for word in re.findall(r'[^\W\d_]+', normalized) if len(word) >= 4 and word not in STOP}


def retrieve(conn, wid, aid, player_line):
    rows = conn.execute(text(
        'SELECT e.sequence,p.description FROM world_perceptions p '
        'JOIN world_events e ON e.world_id=p.world_id AND e.request_id=p.request_id '
        'WHERE p.world_id=:w AND p.actor_id=:a ORDER BY e.sequence DESC LIMIT :limit'
    ), {'w': wid, 'a': aid, 'limit': ARCHIVE_SCAN}).all()
    recent = [row.description[:1100] for row in reversed(rows[:RECENT_LIMIT])]
    query = terms(player_line)
    scored = []
    for row in rows[RECENT_LIMIT:]:
        excerpt = row.description[:1100]
        score = len(query & terms(excerpt))
        if score:
            scored.append((score, row.sequence, excerpt))
    recalled, seen, remaining = [], set(recent), RECALL_CHARS
    for _, sequence, excerpt in sorted(scored, reverse=True):
        if excerpt in seen or len(recalled) >= RECALL_LIMIT or remaining <= 0:
            continue
        if len(excerpt) > remaining:
            continue
        recalled.append({'sequencia': sequence, 'relato': excerpt})
        seen.add(excerpt)
        remaining -= len(excerpt)
    return recent, [{'relato':x['relato']} for x in sorted(recalled, key=lambda x: x['sequencia'])]
