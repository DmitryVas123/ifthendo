import pytest

from ifthendo.domain.condition import Condition, Operator
from ifthendo.domain.event import Event, FieldValue

EVENT = Event("file_created", {"file.name": "Alps.gpx", "file.size": 1000})


@pytest.mark.parametrize(
    ("field", "op", "value", "expected"),
    [
        ("file.size", "eq", 1000, True),
        ("file.size", "ne", 1000, False),
        ("file.size", "gt", 1000, False),
        ("file.size", "gt", 999.5, True),
        ("file.size", "ge", 1000, True),
        ("file.size", "lt", 1000, False),
        ("file.size", "le", 1000, True),
        ("file.name", "eq", "Alps.gpx", True),
        ("file.name", "eq", "alps.gpx", False),
        ("file.name", "ne", "x", True),
        ("file.name", "contains", "Alp", True),
        ("file.name", "contains", "sea", False),
    ],
)
def test_holds(field: str, op: str, value: FieldValue, expected: bool) -> None:
    assert Condition(field, Operator(op), value).holds(EVENT) is expected


@pytest.mark.parametrize(
    ("field", "op", "value"),
    [
        ("file.size", Operator.EQ, "1000"),
        ("file.name", Operator.GT, "A"),
        ("file.size", Operator.CONTAINS, 1),
    ],
)
def test_wrong_types_raise(field: str, op: Operator, value: FieldValue) -> None:
    with pytest.raises(TypeError):
        Condition(field, op, value).holds(EVENT)


def test_missing_field_raises() -> None:
    with pytest.raises(KeyError):
        Condition("file.age", Operator.EQ, 1).holds(EVENT)
