import re
from uuid import uuid4
from typing import Annotated

from pydantic import BaseModel, Field, ValidationError

Id = Annotated[str, Field(pattern=r'^[a-zA-Z0-9_-]+$')]
Shot = Annotated[str, Field(pattern=r'^([a-zA-Z0-9_-]+\.jpg)?$')]


class Variable(BaseModel):
    name: str = Field(pattern=r'^[a-z0-9_]+$')
    label: str
    example: str = ''
    secret: bool = False


class Step(BaseModel):
    id: Id = Field(default_factory=lambda: uuid4().hex)
    action: dict
    description: str = ''
    before: Shot = ''
    after: Shot = ''
    expectBefore: int | None = None


class Recipe(BaseModel):
    id: Id = Field(default_factory=lambda: uuid4().hex)
    name: str
    appHint: str = ''
    variables: list[Variable] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)


class Settings(BaseModel):
    provider: str = 'ollama'
    baseUrl: str = 'http://localhost:11434/v1'
    model: str = 'qwen2.5vl'
    apiKey: str = ''
    tolerance: int = Field(default=12, ge=0, le=24)


FIELDS = {'click': ('x', 'y'), 'doubleClick': ('x', 'y'), 'rightClick': ('x', 'y'),
          'type': ('text',), 'press': ('key',), 'scroll': ('clicks',), 'wait': ('ms',)}


def validate_recipe(data) -> Recipe:
    if not isinstance(data, dict):
        raise ValueError('Provide a recipe object.')
    for field in Recipe.model_fields:
        if field not in data:
            raise ValueError(f'The recipe needs a {field} field.')
    try:
        recipe = Recipe.model_validate(data)
    except ValidationError as exc:
        field = exc.errors()[0]['loc'][-1]
        raise ValueError(f'Check the {field} field in the recipe.') from None
    recipe.name = recipe.name.strip()
    if not recipe.name:
        raise ValueError('Enter a recipe name.')
    names = set()
    for variable in recipe.variables:
        if variable.name in names:
            raise ValueError('Give each variable a different name.')
        names.add(variable.name)
        if variable.secret:
            variable.example = ''
    ids = set()
    for i, step in enumerate(recipe.steps, 1):
        if 'id' not in data['steps'][i-1] or step.id in ids:
            raise ValueError(f'Step {i} needs a unique ID.')
        ids.add(step.id)
        action = step.action
        kind = action.get('type')
        if not isinstance(kind, str) or kind not in FIELDS:
            raise ValueError(f'Step {i} has an unknown action.')
        for key in FIELDS[kind]:
            expected = str if key in ('key', 'text') else int
            if type(action.get(key)) is not expected:
                raise ValueError(f'Step {i} needs a valid {key} field.')
        if kind == 'wait' and action['ms'] < 0:
            raise ValueError('Wait time cannot be negative.')
        if kind == 'type':
            for name in re.findall(r'\{\{(.*?)\}\}', action['text']):
                if name not in names:
                    raise ValueError(f'Add a variable for {name} in step {i}.')
    return recipe
