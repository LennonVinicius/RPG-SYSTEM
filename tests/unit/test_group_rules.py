import pytest
from backend.rules.dice import Roll
from backend.rules.group import GroupTest,evaluate_group,InitialReroll,validate_reroll


def r(faces,difficulty=0):
    return Roll(pool=len(faces),initial=faces,difficulty=difficulty)


def test_cooperation_and_competition():
    x=evaluate_group(GroupTest(mode='cooperate',difficulty=2,rolls=[r([4]),r([4,5,6])]))
    assert x['success'] and x['effective_difficulty']==3 and x['remaining_magnificent']==1
    x=evaluate_group(GroupTest(mode='compete',rolls=[r([4,4,4]),r([6]),r([6]),r([6],1)]))
    assert x['winners']==[1,2] and x['tie']
    assert evaluate_group(GroupTest(mode='compete',rolls=[r([1]),r([2])]))['winners']==[]


def test_reroll_only_selected_positions():
    validate_reroll(r([6,4,1]),InitialReroll(original=[1,4,1],indices=[0]))
    for indices in ([1],[0,0],[3]):
        with pytest.raises(ValueError):
            validate_reroll(r([6,4,1]),InitialReroll(original=[1,4,1],indices=indices))
