"""A scenario, and the check that its parts fit together."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from ifthendo.domain.condition import OPERAND_TYPE, Condition
from ifthendo.domain.event import EVENT_FIELDS, FieldType, type_of
from ifthendo.domain.template import Template

# The domain does not know what a parameter means; the adapter that executes
# the trigger or action does.
type ParamValue = (
    str | int | float | bool | Template | Mapping[str, str | int | float | Template]
)


@dataclass(frozen=True)
class Trigger:
    type: str
    params: Mapping[str, ParamValue]


@dataclass(frozen=True)
class Action:
    type: str
    params: Mapping[str, ParamValue]


@dataclass(frozen=True)
class Scenario:
    name: str
    trigger: Trigger
    conditions: tuple[Condition, ...]
    actions: tuple[Action, ...]


@dataclass(frozen=True)
class Problem:
    """One mistake in a scenario, and where it is, such as ``if[0].field``."""

    where: str
    message: str


def find_problems(scenario: Scenario) -> tuple[Problem, ...]:
    """Check conditions and templates against the fields the trigger provides."""
    known = EVENT_FIELDS.get(scenario.trigger.type)
    if known is None:
        return (Problem("when", f"unknown trigger '{scenario.trigger.type}'"),)
    problems: list[Problem] = []
    for index, condition in enumerate(scenario.conditions):
        problems += _condition_problems(f"if[{index}]", condition, known)
    for index, action in enumerate(scenario.actions):
        for where, template in _templates(action):
            problems += [
                Problem(f"do[{index}].{action.type}.{where}", _unknown(name, known))
                for name in template.field_names
                if name not in known
            ]
    return tuple(problems)


def _unknown(name: str, known: Mapping[str, FieldType]) -> str:
    return f"unknown field '{name}'; this trigger has: {', '.join(sorted(known))}"


def _condition_problems(
    where: str, condition: Condition, known: Mapping[str, FieldType]
) -> Iterator[Problem]:
    field_type = known.get(condition.field)
    if field_type is None:
        yield Problem(f"{where}.field", _unknown(condition.field, known))
        return
    needed = OPERAND_TYPE.get(condition.op, field_type)
    if field_type is not needed:
        yield Problem(
            f"{where}.op",
            f"'{condition.op}' needs a {needed} field; "
            f"'{condition.field}' is a {field_type}",
        )
    elif type_of(condition.value) is not field_type:
        yield Problem(
            f"{where}.value", f"must be a {field_type}, like '{condition.field}'"
        )


def _templates(action: Action) -> Iterator[tuple[str, Template]]:
    for name, value in action.params.items():
        if isinstance(value, Template):
            yield name, value
        elif isinstance(value, Mapping):
            for key, inner in value.items():
                if isinstance(inner, Template):
                    yield f"{name}.{key}", inner
