"""Physical dice: group tests (pp. 66–67), initial reroll (p. 80)."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from backend.rules.dice import Die, Roll, evaluate


class InitialReroll(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    original: list[Die] = Field(min_length=1, max_length=100)
    indices: list[Annotated[int, Field(ge=0, le=99)]] = Field(min_length=1, max_length=100)


def validate_reroll(final: Roll, reroll: InitialReroll):
    if len(reroll.original) != final.pool:
        raise ValueError('Original pool must match final pool')
    chosen = set(reroll.indices)
    if len(chosen) != len(reroll.indices) or max(chosen) >= final.pool:
        raise ValueError('Invalid or repeated die positions')
    if any(a != b for i, (a,b) in enumerate(zip(reroll.original, final.initial)) if i not in chosen):
        raise ValueError('Unselected dice must remain unchanged')


class GroupTest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    mode: Literal['cooperate', 'compete']
    difficulty: int = Field(default=0, ge=0, le=200)
    rolls: list[Roll] = Field(min_length=2, max_length=12)

    @model_validator(mode='after')
    def shape(self):
        if self.mode == 'cooperate' and any(r.difficulty != 0 for r in self.rolls):
            raise ValueError('Cooperation requires raw individual rolls')
        if self.mode == 'compete' and self.difficulty != 0:
            raise ValueError('Competition uses individual difficulties')
        return self


def evaluate_group(test: GroupTest):
    results = [evaluate(r) for r in test.rolls]
    if test.mode == 'compete':
        eligible = [(i, (r['remaining_magnificent'], r['remaining_normal'])) for i,r in enumerate(results) if r['success']]
        best = max((score for _,score in eligible), default=None)
        winners = [i for i,score in eligible if score == best]
        return {'mode':test.mode,'individual':results,'winners':winners,'tie':len(winners)>1}
    difficulty = test.difficulty + len(results) - 1
    normal = sum(r['normal'] for r in results)
    mag = sum(r['magnificent'] for r in results)
    cn = min(normal,difficulty)
    cm = min(mag,difficulty-cn)
    return {'mode':test.mode,'individual':results,'effective_difficulty':difficulty,
            'success':normal+mag>difficulty,'remaining_normal':normal-cn,'remaining_magnificent':mag-cm}
