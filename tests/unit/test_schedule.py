"""Schedule times, with a real zone that changes its clock (ADR-011).

Berlin in 2026: 02:00 becomes 03:00 on 29 March; 03:00 becomes 02:00 on 25 October.
Expected moments are compared in UTC, because datetimes with the same zone
compare as wall clock times.
"""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from ifthendo.domain.schedule import (
    Daily,
    Every,
    last_due,
    next_due,
    parse_schedule,
    schedule_key,
)

BERLIN = ZoneInfo("Europe/Berlin")
START = datetime(2026, 12, 22, 12, 0, tzinfo=BERLIN)


def berlin(month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=BERLIN)


def utc(month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=UTC)


def shown(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M %z")


def nxt(schedule: Every | Daily, after: datetime) -> datetime:
    return next_due(schedule, after, start=START, zone=BERLIN)


def last(schedule: Every | Daily, at: datetime) -> datetime | None:
    return last_due(schedule, at, start=START, zone=BERLIN)


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"every": "15m"}, Every(timedelta(minutes=15))),
        ({"every": "2h", "catch_up": True}, Every(timedelta(hours=2), catch_up=True)),
        ({"daily": "07:30"}, Daily(time(7, 30))),
        ({"daily": "23:59", "catch_up": False}, Daily(time(23, 59))),
    ],
)
def test_parse(params: dict[str, str | bool], expected: Every | Daily) -> None:
    assert parse_schedule(params) == expected


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"every": "15m", "daily": "07:30"},
        {"every": "0m"},
        {"every": "15s"},
        {"daily": "24:00"},
        {"daily": "7:30"},
        {"daily": "07:30", "catch_up": "yes"},
        {"daily": "07:30", "at": "x"},
    ],
)
def test_parse_refuses(params: dict[str, str | bool]) -> None:
    with pytest.raises(ValueError, match="not a schedule"):
        parse_schedule(params)


def test_every_counts_from_start_and_start_is_not_due() -> None:
    every = Every(timedelta(minutes=15))
    assert nxt(every, START) == START + timedelta(minutes=15)
    assert nxt(every, START - timedelta(days=1)) == START + timedelta(minutes=15)
    assert nxt(every, START + timedelta(minutes=15)) == START + timedelta(minutes=30)
    assert last(every, START) is None
    assert last(every, START + timedelta(minutes=14)) is None
    assert last(every, START + timedelta(minutes=15)) == START + timedelta(minutes=15)


def test_every_after_a_sleep_gives_only_the_latest_due_time() -> None:
    every = Every(timedelta(minutes=15))
    woke = START + timedelta(hours=3, minutes=7)
    assert last(every, woke) == START + timedelta(hours=3)
    assert nxt(every, woke) == START + timedelta(hours=3, minutes=15)


def test_every_counts_elapsed_time_across_a_clock_change() -> None:
    every = Every(timedelta(hours=1))
    start = berlin(3, 29, 0, 30)
    first = next_due(every, start, start=start, zone=BERLIN)
    second = next_due(every, first, start=start, zone=BERLIN)
    assert shown(first) == "2026-03-29 01:30 +0100"
    assert shown(second) == "2026-03-29 03:30 +0200"  # one real hour later
    assert second.astimezone(UTC) - first.astimezone(UTC) == timedelta(hours=1)


def test_daily_today_then_tomorrow() -> None:
    daily = Daily(time(7, 30))
    assert nxt(daily, berlin(12, 22, 7)) == berlin(12, 22, 7, 30)
    assert nxt(daily, berlin(12, 22, 7, 30)) == berlin(12, 23, 7, 30)
    assert last(daily, berlin(12, 22, 7, 29)) == berlin(12, 21, 7, 30)
    assert last(daily, berlin(12, 22, 7, 30)) == berlin(12, 22, 7, 30)


def test_daily_after_days_off_gives_only_the_latest_due_time() -> None:
    assert last(Daily(time(7, 30)), berlin(12, 25, 9)) == berlin(12, 25, 7, 30)


def test_daily_accepts_a_moment_in_another_zone() -> None:
    assert nxt(Daily(time(7, 30)), utc(12, 22, 5)) == berlin(12, 22, 7, 30)


def test_daily_missing_local_time_runs_shifted_by_the_gap() -> None:
    daily = Daily(time(2, 30))
    due = nxt(daily, berlin(3, 29, 0))
    assert due.astimezone(UTC) == utc(3, 29, 1, 30)
    assert shown(due) == "2026-03-29 03:30 +0200"
    assert shown(nxt(daily, due)) == "2026-03-30 02:30 +0200"
    assert last(daily, berlin(3, 29, 3, 29)) == berlin(3, 28, 2, 30)


def test_daily_repeated_local_time_runs_once_at_its_first_occurrence() -> None:
    daily = Daily(time(2, 30))
    first = nxt(daily, berlin(10, 25, 0))
    assert first.astimezone(UTC) == utc(10, 25, 0, 30)
    assert shown(first) == "2026-10-25 02:30 +0200"
    # Between the two occurrences, and at the second one, nothing more is due.
    for moment in (utc(10, 25, 1, 10), utc(10, 25, 1, 30)):
        assert nxt(daily, moment).astimezone(UTC) == utc(10, 26, 1, 30)
        assert last(daily, moment) == first


def test_due_times_are_shown_in_the_given_zone() -> None:
    due = next_due(Daily(time(7, 30)), utc(12, 22, 0), start=START, zone=UTC)
    assert due.tzinfo is UTC
    assert due.astimezone(UTC) == utc(12, 22, 7, 30)


@pytest.mark.parametrize("schedule", [Every(timedelta(minutes=5)), Daily(time(7))])
def test_refuses_a_datetime_without_a_zone(schedule: Every | Daily) -> None:
    naive = datetime(2026, 12, 22, 12)  # noqa: DTZ001 - the point of the test
    with pytest.raises(ValueError, match="time zone"):
        next_due(schedule, naive, start=START, zone=BERLIN)
    with pytest.raises(ValueError, match="time zone"):
        last_due(schedule, START, start=naive, zone=BERLIN)


def test_the_key_of_a_due_time_is_utc_to_the_second() -> None:
    due = berlin(12, 22, 7, 30).replace(second=5, microsecond=123)
    assert schedule_key(due) == "2026-12-22T06:30:05Z"
    # The two 02:30 of 25 October are two events.
    first = berlin(10, 25, 2, 30)
    assert schedule_key(first) != schedule_key(first.replace(fold=1))
