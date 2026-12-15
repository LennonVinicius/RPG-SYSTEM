import pytest
from pydantic import ValidationError
from backend.rules.dice import Roll, evaluate


def result(initial, difficulty=0, extra=None, threshold=4):
    return evaluate(Roll(pool=len(initial),initial=initial,extra=extra or [],difficulty=difficulty,threshold=threshold))


def test_manual_example_and_strict_difficulty():
    r=result([3,6],2,[6,4])
    assert r['success'] and r['total_successes']==3
    assert r['remaining_normal']==1 and r['remaining_magnificent']==0
    assert not result([4,5],2)['success']
    assert not result([1,2,3])['success']
    assert result([4])['success']


def test_cancel_normal_before_magnificent_and_threshold():
    r=result([4,6,6],2)
    assert r['cancelled_normal']==1 and r['cancelled_magnificent']==1
    assert r['remaining_magnificent']==1
    assert result([3],threshold=3)['success']
    assert not result([4],threshold=5)['success']
    assert result([6],threshold=5)['magnificent']==1


def test_extra_consumes_six_and_validates_faces():
    assert result([6],0,[1])['total_successes']==1
    assert result([6],0,[1])['magnificent']==0
    for kw in (dict(pool=2,initial=[6]),dict(pool=1,initial=[6],extra=[1,6]),
               dict(pool=1,initial=[5],extra=[6]),dict(pool=1,initial=[7]),
               dict(pool=1,initial=[True]),dict(pool=1,initial=[4],threshold=2)):
        with pytest.raises(ValidationError):
            Roll(difficulty=0,**kw)
