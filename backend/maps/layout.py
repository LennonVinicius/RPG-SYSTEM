"""Bounded map layouts, shared by private editor and public projections."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

AreaId = Annotated[str, StringConstraints(pattern=r'^[a-z][a-z0-9_-]{0,31}$')]


class Area(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    id: AreaId
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    x: int = Field(ge=80, le=720)
    y: int = Field(ge=40, le=410)


class Layout(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    areas: list[Area] = Field(min_length=1, max_length=16)
    edges: list[Annotated[list[AreaId], Field(min_length=2, max_length=2)]] = Field(max_length=60)

    @model_validator(mode='after')
    def validate_graph(self):
        ids = {a.id for a in self.areas}
        if len(ids) != len(self.areas):
            raise ValueError('Duplicate areas')
        for i, a in enumerate(self.areas):
            for b in self.areas[:i]:
                if abs(a.x-b.x) < 160 and abs(a.y-b.y) < 80:
                    raise ValueError('Overlapping areas')
        seen = set()
        for a, b in self.edges:
            edge = frozenset((a, b))
            if a == b or not edge <= ids or edge in seen:
                raise ValueError('Invalid or duplicate connection')
            seen.add(edge)
        return self


DEFAULT = Layout.model_validate({'areas': [
    {'id':'entrance','name':'Entrada','x':125,'y':225},
    {'id':'hall','name':'Salão','x':400,'y':225},
    {'id':'counter','name':'Balcão','x':400,'y':75},
    {'id':'exit','name':'Saída','x':675,'y':225}],
    'edges': [['entrance','hall'],['hall','counter'],['hall','exit']]})
