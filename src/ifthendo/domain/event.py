"""Events, and the fields each type of event has."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

type FieldValue = str | int | float


class FieldType(StrEnum):
    TEXT = "text"
    NUMBER = "number"


def type_of(value: FieldValue) -> FieldType:
    return FieldType.TEXT if isinstance(value, str) else FieldType.NUMBER


@dataclass(frozen=True)
class Event:
    """Something that happened, described by named fields."""

    type: str
    fields: Mapping[str, FieldValue]


# Which fields conditions and templates may use, by trigger type.
EVENT_FIELDS: Mapping[str, Mapping[str, FieldType]] = {
    "file_created": {
        "file.name": FieldType.TEXT,
        "file.path": FieldType.TEXT,
        "file.size": FieldType.NUMBER,
    },
    "schedule": {
        "schedule.due": FieldType.TEXT,
    },
}


def file_event(name: str, path: str, size: int) -> Event:
    fields: dict[str, FieldValue] = {
        "file.name": name,
        "file.path": path,
        "file.size": size,
    }
    return Event("file_created", fields)


def schedule_event(due: datetime) -> Event:
    """``due`` is given in the time zone in which it should be shown."""
    return Event("schedule", {"schedule.due": due.strftime("%Y-%m-%d %H:%M")})
