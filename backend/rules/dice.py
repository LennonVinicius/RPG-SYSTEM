"""Fixed-difficulty d6 tests: RetroPunk 2017, chapter 3, pp. 62–65.

Physical dice only. Pool and effective difficulty/threshold are adjudicated
before entry. No random generation, opposed-test or state automation here.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Die = Annotated[int, Field(ge=1, le=6)]
RULE_VERSION = 'retropunk-2017/fixed-d6-v1'


class Roll(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    pool: int = Field(ge=1, le=100)
    difficulty: int = Field(ge=0, le=200)
    threshold: Literal[3, 4, 5] = 4
    initial: list[Die] = Field(min_length=1, max_length=100)
    extra: list[Die] = Field(default_factory=list, max_length=100)

    @model_validator(mode='after')
    def validate_chain(self):
        if len(self.initial) != self.pool:
            raise ValueError('Initial dice must match pool')
        available = self.initial.count(6)
        for die in self.extra:
            if available < 1:
                raise ValueError('Extra die requires an unspent magnificent success')
            available -= 1
            if die == 6:
                available += 1
        return self


def evaluate(roll: Roll):
    dice = roll.initial + roll.extra
    # Each extra die consumes one six, converting it into a normal success.
    magnificent = dice.count(6) - len(roll.extra)
    successes = sum(d >= roll.threshold for d in dice)
    normal = successes - magnificent
    cancelled_normal = min(normal, roll.difficulty)
    cancelled_magnificent = min(magnificent, roll.difficulty - cancelled_normal)
    remaining = successes - cancelled_normal - cancelled_magnificent
    return {'rule_version': RULE_VERSION, 'success': remaining > 0,
            'total_successes': successes, 'normal': normal, 'magnificent': magnificent,
            'cancelled_normal': cancelled_normal, 'cancelled_magnificent': cancelled_magnificent,
            'remaining_normal': normal - cancelled_normal,
            'remaining_magnificent': magnificent - cancelled_magnificent}
