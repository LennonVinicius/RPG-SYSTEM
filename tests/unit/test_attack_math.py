from backend.rules.dice import Roll
from backend.rules.attack import evaluate_attack


def roll(faces, difficulty=0):
    return Roll(pool=len(faces), initial=faces, difficulty=difficulty)


def test_reaction_replaces_lower_difficulty_and_preserves_types():
    a = roll([4,5,6,6],1)
    r = evaluate_attack(a,roll([6,4]))
    assert r['success'] and r['reaction_used']
    assert r['remaining_normal']==1 and r['remaining_magnificent']==1
    assert r['max_damage']==2
    r=evaluate_attack(a,roll([6,6]))
    assert r['remaining_normal']==2 and r['remaining_magnificent']==0


def test_fixed_difficulty_and_ties():
    assert not evaluate_attack(roll([4,6]),roll([4,6]))['success']
    r=evaluate_attack(roll([4,6,6],2),roll([6]))
    assert not r['reaction_used'] and r['remaining_magnificent']==1
    assert evaluate_attack(roll([4],0))['max_damage']==1
