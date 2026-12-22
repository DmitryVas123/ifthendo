"""When a ``schedule`` trigger is due (ADR-004, ADR-011).

Pure: the caller gives the time, the moment the service started, and the time
zone. Every function needs datetimes that carry a time zone.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo

from ifthendo.domain.scenario import ParamValue


@dataclass(frozen=True)
class Every:
    """Due at start plus one, two, three intervals... of elapsed time."""

    interval: timedelta
    catch_up: bool = False


@dataclass(frozen=True)
class Daily:
    """Due once a day at a local time of day."""

    at: time
    catch_up: bool = False


type Schedule = Every | Daily

_UNITS = {"m": timedelta(minutes=1), "h": timedelta(hours=1)}


def parse_schedule(params: Mapping[str, ParamValue]) -> Schedule:
    """Read the parameters of a ``schedule`` trigger. Raises ValueError."""
    every, daily = params.get("every"), params.get("daily")
    catch_up = params.get("catch_up", False)
    if not isinstance(catch_up, bool) or set(params) - {"every", "daily", "catch_up"}:
        raise ValueError(f"not a schedule: {dict(params)}")
    if isinstance(every, str) and daily is None:
        match = re.fullmatch(r"([1-9][0-9]*)([mh])", every)
        if match:
            return Every(int(match[1]) * _UNITS[match[2]], catch_up)
    if isinstance(daily, str) and every is None:
        match = re.fullmatch(r"([01][0-9]|2[0-3]):([0-5][0-9])", daily)
        if match:
            return Daily(time(int(match[1]), int(match[2])), catch_up)
    raise ValueError(f"not a schedule: {dict(params)}")


def next_due(
    schedule: Schedule, after: datetime, *, start: datetime, zone: tzinfo
) -> datetime:
    """The first due time later than ``after``, shown in ``zone``."""
    _require_zone(after, start)
    if isinstance(schedule, Every):
        count = max(_intervals_since(start, after, schedule.interval) + 1, 1)
        return _every_at(start, schedule.interval, count, zone)
    moment = after.astimezone(UTC)
    due = min(due for due in _daily_around(schedule.at, moment, zone) if due > moment)
    return due.astimezone(zone)


def last_due(
    schedule: Schedule, at: datetime, *, start: datetime, zone: tzinfo
) -> datetime | None:
    """The latest due time not later than ``at``, shown in ``zone``.

    ``None`` if an ``Every`` had no due time yet. ``start`` itself is not one.
    """
    _require_zone(at, start)
    if isinstance(schedule, Every):
        count = _intervals_since(start, at, schedule.interval)
        return _every_at(start, schedule.interval, count, zone) if count >= 1 else None
    moment = at.astimezone(UTC)
    due = max(due for due in _daily_around(schedule.at, moment, zone) if due <= moment)
    return due.astimezone(zone)


def schedule_key(due: datetime) -> str:
    """The event key of a due time: UTC, to the second (ADR-012)."""
    _require_zone(due)
    return due.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _require_zone(*moments: datetime) -> None:
    if any(moment.utcoffset() is None for moment in moments):
        raise ValueError("a datetime without a time zone")


def _intervals_since(start: datetime, moment: datetime, interval: timedelta) -> int:
    # In UTC: two datetimes with the same tzinfo object subtract as wall clock
    # times, which is an hour off across a clock change.
    return (moment.astimezone(UTC) - start.astimezone(UTC)) // interval


def _every_at(
    start: datetime, interval: timedelta, count: int, zone: tzinfo
) -> datetime:
    return (start.astimezone(UTC) + count * interval).astimezone(zone)


# Due times are compared in UTC: two datetimes with the same tzinfo object
# compare as wall clock times, and in the repeated hour that is wrong.
def _daily_around(at: time, moment: datetime, zone: tzinfo) -> list[datetime]:
    """The due times, in UTC, from two days before to two days after ``moment``.

    A wide window, because a shifted local time can move to another date.
    """
    today = moment.astimezone(zone).date()
    return [
        _daily_on(today + timedelta(days=shift), at, zone) for shift in range(-2, 3)
    ]


def _daily_on(day: date, at: time, zone: tzinfo) -> datetime:
    # fold=0 (PEP 495): a local time that does not exist uses the offset from
    # before the change, so it moves forward by the gap (02:30 becomes 03:30);
    # a local time that occurs twice means its first occurrence.
    return datetime.combine(day, at, tzinfo=zone).astimezone(UTC)
