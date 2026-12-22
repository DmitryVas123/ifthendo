"""Conditions: one event field compared with one value."""

from dataclasses import dataclass
from enum import StrEnum

from ifthendo.domain.event import Event, FieldType, FieldValue, type_of


class Operator(StrEnum):
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    GE = "ge"
    LT = "lt"
    LE = "le"
    CONTAINS = "contains"


# The type both sides must have. EQ and NE work for either type.
OPERAND_TYPE = {
    Operator.GT: FieldType.NUMBER,
    Operator.GE: FieldType.NUMBER,
    Operator.LT: FieldType.NUMBER,
    Operator.LE: FieldType.NUMBER,
    Operator.CONTAINS: FieldType.TEXT,
}


@dataclass(frozen=True)
class Condition:
    field: str
    op: Operator
    value: FieldValue

    def holds(self, event: Event) -> bool:
        """Compare the field with the value.

        A missing field or a type mismatch raises instead of counting as "no":
        ``find_problems`` reports both before a scenario runs, so here they are
        programming errors.
        """
        actual = event.fields[self.field]
        if type_of(actual) is not type_of(self.value):
            raise TypeError(f"cannot compare {self.field} with {self.value!r}")
        if self.op is Operator.EQ:
            return actual == self.value
        if self.op is Operator.NE:
            return actual != self.value
        if isinstance(actual, str) and isinstance(self.value, str):
            if self.op is Operator.CONTAINS:
                return self.value in actual
        elif not isinstance(actual, str) and not isinstance(self.value, str):
            if self.op is Operator.GT:
                return actual > self.value
            if self.op is Operator.GE:
                return actual >= self.value
            if self.op is Operator.LT:
                return actual < self.value
            if self.op is Operator.LE:
                return actual <= self.value
        raise TypeError(f"{self.op} does not work with {self.field}")
