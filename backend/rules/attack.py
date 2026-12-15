"""Basic attacks, single optional reaction; RetroPunk 2017 pp. 64, 66, 74–75, 97."""
from backend.rules.dice import Roll, evaluate

RULE_VERSION = 'retropunk-2017/basic-attack-v1'


def evaluate_attack(attack: Roll, reaction: Roll | None = None):
    a = evaluate(attack)
    d = evaluate(reaction) if reaction is not None else None
    if reaction is not None and reaction.difficulty != 0:
        raise ValueError('Reaction must report raw successes with difficulty zero')
    # The reaction replaces the fixed difficulty only when strictly greater.
    use_reaction = d is not None and d['total_successes'] > attack.difficulty
    normal, mag = a['normal'], a['magnificent']
    dn = d['normal'] if use_reaction else attack.difficulty
    dm = d['magnificent'] if use_reaction else 0
    # Cancel matching types first, then use any excess against the other type.
    nn, mm = min(normal, dn), min(mag, dm)
    normal -= nn
    mag -= mm
    normal -= min(normal, dm - mm)
    mag -= min(mag, dn - nn)
    return {'rule_version': RULE_VERSION, 'success': normal + mag > 0,
            'attack_successes': a['total_successes'],
            'reaction_successes': d['total_successes'] if d is not None else 0,
            'effective_difficulty': max(attack.difficulty, d['total_successes'] if d else 0),
            'reaction_used': use_reaction, 'remaining_normal': normal,
            'remaining_magnificent': mag, 'max_damage': 1 + mag if normal + mag else 0}
