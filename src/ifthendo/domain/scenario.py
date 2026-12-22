"""A scenario, and the check that its parts fit together."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from ifthendo.domain.condition import OPERAND_TYPE, Condition
from ifthendo.domain.event import EVENT_FIELDS, Event, FieldType, type_of
from ifthendo.domain.template import Template


@dataclass(frozen=True)
class SecretRef:
    """The name of a secret. Its value is known only to the adapter using it."""

    name: str


# The domain does not know what a parameter means; the adapter that executes
# the trigger or action does.
type Scalar = str | int | float | bool
type ParamValue = Scalar | Template | Mapping[str, Scalar | Template | SecretRef]
# The same after the event's fields are inserted.
type RenderedValue = Scalar | Mapping[str, Scalar | SecretRef]


@dataclass(frozen=True)
class Trigger:
    type: str
    params: Mapping[str, ParamValue]


@dataclass(frozen=True)
class Action:
    type: str
    params: Mapping[str, ParamValue]

    def render(self, event: Event) -> dict[str, RenderedValue]:
        """Insert the event's fields. References to secrets stay references."""

        def fill[T](value: T | Template) -> T | str:
            if isinstance(value, Template):
                return value.render(event.fields)
            return value

        return {
            name: {key: fill(inner) for key, inner in value.items()}
            if isinstance(value, Mapping)
            else fill(value)
            for name, value in self.params.items()
        }

    def leaves(self) -> Iterator[tuple[str, Scalar | Template | SecretRef]]:
        """Every single value with its place, such as ``json.name``."""
        for name, value in self.params.items():
            if isinstance(value, Mapping):
                for key, inner in value.items():
                    yield f"{name}.{key}", inner
            else:
                yield name, value


@dataclass(frozen=True)
class Scenario:
    name: str
    trigger: Trigger
    conditions: tuple[Condition, ...]
    actions: tuple[Action, ...]

    def accepts(self, event: Event) -> bool:
        """Is this the scenario's type of event, and do all conditions hold?"""
        return event.type == self.trigger.type and all(
            condition.holds(event) for condition in self.conditions
        )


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
        for where, value in action.leaves():
            if isinstance(value, Template):
                problems += [
                    Problem(f"do[{index}].{action.type}.{where}", _unknown(name, known))
                    for name in value.field_names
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
