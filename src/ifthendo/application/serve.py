"""Use case: run scheduled scenarios while the service is open.

Rules: ADR-011 (catch-up, leftover runs), ADR-012 (each event once), ADR-013
(time zone, waits). Times are compared in UTC: datetimes with the same zone
object compare and subtract as wall clock times, which is wrong across a clock
change.
"""

import asyncio
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo

from ifthendo.application.execute import execute_run, new_run, resume_pending
from ifthendo.application.ports import ActionExecutor, Clock, RunStore
from ifthendo.domain.event import schedule_event
from ifthendo.domain.scenario import Scenario
from ifthendo.domain.schedule import (
    Every,
    Schedule,
    last_due,
    next_due,
    parse_schedule,
    schedule_key,
)

MAX_WAIT = timedelta(seconds=60)
LATE = timedelta(minutes=5)

log = logging.getLogger(__name__)


@dataclass
class _Timer:
    scenario: Scenario
    schedule: Schedule
    handled_until: datetime  # UTC; due times up to here were dealt with


@dataclass(frozen=True)
class _Service:
    store: RunStore
    executors: Mapping[str, ActionExecutor]
    clock: Clock
    start: datetime
    zone: tzinfo

    def last_due(self, timer: _Timer, at: datetime) -> datetime | None:
        return last_due(timer.schedule, at, start=self.start, zone=self.zone)

    def next_due(self, timer: _Timer, after: datetime) -> datetime:
        return next_due(timer.schedule, after, start=self.start, zone=self.zone)

    async def handle(self, timer: _Timer, due: datetime) -> None:
        """Handle one due time once: store it, and run if the conditions hold."""
        scenario = timer.scenario
        event = schedule_event(due)
        run = new_run(scenario, event, self.clock) if scenario.accepts(event) else None
        key = schedule_key(due)
        handled = self.store.handle_once(scenario.name, key, self.clock.now(), run)
        if not handled.first_time:
            log.info("%s: %s was handled before", scenario.name, key)
        elif handled.run is not None:
            run = await execute_run(
                handled.run, scenario, self.store, self.executors, self.clock
            )
            log.info("%s: run %d for %s %s", scenario.name, run.id, key, run.state)


async def serve(
    scenarios: Sequence[Scenario],
    store: RunStore,
    executors: Mapping[str, ActionExecutor],
    clock: Clock,
    stop: asyncio.Event,
) -> None:
    """Run the scheduled scenarios until ``stop`` is set.

    Call it holding the lock, after ``running`` runs became ``interrupted``.
    Order at start: leftover ``pending`` runs, then catch-up, then the loop.
    Other triggers are not handled yet.

    ``stop`` lets the current run finish and starts nothing new. To end a run
    as well, cancel the task: the run is then stored as ``interrupted``.
    """
    await resume_pending({s.name: s for s in scenarios}, store, executors, clock)
    start = clock.now()
    service = _Service(store, executors, clock, start, clock.zone())
    timers = [
        _Timer(scenario, parse_schedule(scenario.trigger.params), _utc(start))
        for scenario in scenarios
        if scenario.trigger.type == "schedule"
    ]
    for timer in timers:
        if stop.is_set():
            return
        await _catch_up(service, timer)
    while not stop.is_set():
        now = clock.now()
        for timer in timers:
            if stop.is_set():
                return
            await _on_time(service, timer, now)
        await _sleep_unless_stopped(clock, _wait(service, timers, clock.now()), stop)


async def _catch_up(service: _Service, timer: _Timer) -> None:
    """One run at start for time missed while the service was off (ADR-011)."""
    if not timer.schedule.catch_up:
        return
    if isinstance(timer.schedule, Every):
        await service.handle(timer, service.start)
        return
    last_key = service.store.last_event_key(timer.scenario.name)
    due = service.last_due(timer, service.start)
    # Keys are UTC text of one fixed form, so text order is time order.
    if last_key is not None and due is not None and schedule_key(due) > last_key:
        await service.handle(timer, due)


async def _on_time(service: _Service, timer: _Timer, now: datetime) -> None:
    """Handle the latest due time that passed, if it is new.

    Several due times can pass during a sleep; only the latest counts. One more
    than ``LATE`` behind was missed and runs only with ``catch_up``.
    """
    due = service.last_due(timer, now)
    if due is None or _utc(due) <= timer.handled_until:
        return
    timer.handled_until = _utc(due)
    if _utc(now) - _utc(due) > LATE and not timer.schedule.catch_up:
        log.info("%s: skipped %s, missed", timer.scenario.name, schedule_key(due))
        return
    await service.handle(timer, due)


async def _sleep_unless_stopped(
    clock: Clock, seconds: float, stop: asyncio.Event
) -> None:
    sleeping = asyncio.ensure_future(clock.sleep(seconds))
    stopped = asyncio.ensure_future(stop.wait())
    try:
        await asyncio.wait({sleeping, stopped}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        sleeping.cancel()
        stopped.cancel()


def _wait(service: _Service, timers: Sequence[_Timer], now: datetime) -> float:
    """Seconds until the next due time, but at most ``MAX_WAIT`` (ADR-013)."""
    untils = [_utc(service.next_due(timer, now)) - _utc(now) for timer in timers]
    return max(min([MAX_WAIT, *untils]).total_seconds(), 0.0)


def _utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC)
