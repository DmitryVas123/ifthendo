"""The service loop with a fake clock (ADR-011 to ADR-013).

Berlin in 2026: 02:00 becomes 03:00 on 29 March; 03:00 becomes 02:00 on 25 October.
"""

import asyncio
from collections.abc import Mapping
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fakes import FakeExecutor, FakeStore, FakeTime
from ifthendo.application.serve import serve
from ifthendo.domain.condition import Condition, Operator
from ifthendo.domain.event import schedule_event
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import Action, Scenario, Trigger
from ifthendo.domain.schedule import schedule_key

BERLIN = ZoneInfo("Europe/Berlin")


def berlin(month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=BERLIN)


def timer(
    params: Mapping[str, str | bool],
    name: str = "s",
    conditions: tuple[Condition, ...] = (),
) -> Scenario:
    return Scenario(name, Trigger("schedule", params), conditions, (Action("x", {}),))


def serve_until(
    scenarios: list[Scenario],
    start: datetime,
    end: datetime,
    store: FakeStore | None = None,
    suspend: Mapping[datetime, timedelta] | None = None,
) -> tuple[FakeStore, FakeTime, FakeExecutor]:
    store = FakeStore() if store is None else store
    executor = FakeExecutor()
    stop = asyncio.Event()
    clock = FakeTime(start, end, stop, suspend)
    asyncio.run(serve(scenarios, store, {"x": executor}, clock, stop))
    return store, clock, executor


def dues(store: FakeStore) -> list[str]:
    runs = sorted(store._latest().values(), key=lambda run: run.id)
    return [str(run.event.fields["schedule.due"]) for run in runs]


def test_every_runs_on_time_and_waits_at_most_a_minute() -> None:
    store, clock, executor = serve_until(
        [timer({"every": "15m"})], berlin(12, 22, 12), berlin(12, 22, 13, 0)
    )
    assert dues(store) == ["2026-12-22 12:15", "2026-12-22 12:30", "2026-12-22 12:45"]
    assert len(executor.calls) == 3
    assert all(run.state is RunState.SUCCEEDED for run in store._latest().values())
    assert max(clock.waits) == 60


def test_after_a_sleep_missed_times_are_skipped() -> None:
    store, _, _ = serve_until(
        [timer({"every": "15m"})],
        berlin(12, 22, 12),
        berlin(12, 22, 14, 40),
        suspend={berlin(12, 22, 12, 20): timedelta(hours=2, minutes=5)},
    )
    # Woke at 14:25: 12:30 to 14:15 were missed; 14:30 is on time again.
    assert dues(store) == ["2026-12-22 12:15", "2026-12-22 14:30"]


def test_after_a_sleep_catch_up_runs_once_for_the_latest_time() -> None:
    store, _, _ = serve_until(
        [timer({"every": "15m", "catch_up": True})],
        berlin(12, 22, 12),
        berlin(12, 22, 14, 40),
        suspend={berlin(12, 22, 12, 20): timedelta(hours=2, minutes=5)},
    )
    assert dues(store) == [
        "2026-12-22 12:00",  # catch-up at start
        "2026-12-22 12:15",
        "2026-12-22 14:15",  # once, for 12:30 to 14:15
        "2026-12-22 14:30",
    ]


def test_a_short_delay_is_not_missed() -> None:
    store, _, _ = serve_until(
        [timer({"every": "15m"})],
        berlin(12, 22, 12),
        berlin(12, 22, 12, 30),
        suspend={berlin(12, 22, 12, 14): timedelta(minutes=4)},
    )
    assert dues(store) == ["2026-12-22 12:15"]  # 3 minutes late, still on time


def test_daily_skipped_hour_in_spring_runs_once_shifted() -> None:
    store, _, _ = serve_until(
        [timer({"daily": "02:30"})], berlin(3, 28, 23), berlin(3, 29, 8)
    )
    assert dues(store) == ["2026-03-29 03:30"]


def test_daily_repeated_hour_in_autumn_runs_once() -> None:
    store, _, _ = serve_until(
        [timer({"daily": "02:30"})], berlin(10, 24, 23), berlin(10, 25, 8)
    )
    assert dues(store) == ["2026-10-25 02:30"]


def test_every_counts_real_hours_across_the_clock_change() -> None:
    store, _, _ = serve_until(
        [timer({"every": "1h"})], berlin(3, 29, 0, 30), berlin(3, 29, 4)
    )
    assert dues(store) == ["2026-03-29 01:30", "2026-03-29 03:30"]


def test_daily_catch_up_after_a_restart_runs_once() -> None:
    scenario = timer({"daily": "07:30", "catch_up": True})
    store, _, _ = serve_until([scenario], berlin(12, 22, 7), berlin(12, 22, 8))
    # Off from 08:00 on the 22nd to 09:00 on the 25th: three due times missed.
    serve_until([scenario], berlin(12, 25, 9), berlin(12, 25, 9, 5), store)
    # Restarted again the same morning: nothing new is missed.
    serve_until([scenario], berlin(12, 25, 10), berlin(12, 25, 10, 5), store)
    assert dues(store) == ["2026-12-22 07:30", "2026-12-25 07:30"]


def test_daily_catch_up_needs_an_earlier_handled_time() -> None:
    scenario = timer({"daily": "07:30", "catch_up": True})
    store, _, _ = serve_until([scenario], berlin(12, 22, 9), berlin(12, 22, 9, 5))
    assert dues(store) == []


def test_without_catch_up_a_restart_skips_missed_times() -> None:
    scenario = timer({"daily": "07:30"})
    store, _, _ = serve_until([scenario], berlin(12, 22, 7), berlin(12, 22, 8))
    serve_until([scenario], berlin(12, 25, 9), berlin(12, 25, 9, 5), store)
    assert dues(store) == ["2026-12-22 07:30"]


def test_a_due_time_handled_before_does_not_run_again() -> None:
    # The computer's clock was set back: 07:30 had already been handled.
    store = FakeStore()
    store.handle_once("s", schedule_key(berlin(12, 22, 7, 30)), berlin(12, 22, 7), None)
    serve_until(
        [timer({"daily": "07:30"})], berlin(12, 22, 7), berlin(12, 22, 8), store
    )
    assert dues(store) == []


def test_a_due_time_counts_as_handled_when_the_conditions_fail() -> None:
    never = Condition("schedule.due", Operator.CONTAINS, "never")
    scenario = timer({"daily": "07:30"}, conditions=(never,))
    store, _, executor = serve_until([scenario], berlin(12, 22, 7), berlin(12, 22, 8))
    assert executor.calls == []
    assert store.last_event_key("s") == "2026-12-22T06:30:00Z"


def test_pending_runs_execute_first_and_changed_scenarios_fail() -> None:
    store = FakeStore()
    event = schedule_event(berlin(12, 21, 7, 30))
    kept = store.add(Run("s", event, ("x",), berlin(12, 21, 7, 30)))
    gone = store.add(Run("old", event, ("x",), berlin(12, 21, 7, 30)))
    changed = store.add(Run("t", event, ("y",), berlin(12, 21, 7, 30)))
    scenarios = [timer({"daily": "07:30"}), timer({"daily": "07:30"}, name="t")]
    store, _, executor = serve_until(
        scenarios, berlin(12, 22, 9), berlin(12, 22, 9, 1), store
    )
    resumed = store.get(kept.id)
    assert resumed is not None and resumed.state is RunState.SUCCEEDED
    assert len(executor.calls) == 1
    for run_id in (gone.id, changed.id):
        failed = store.get(run_id)
        assert failed is not None and failed.state is RunState.FAILED
        assert failed.error is not None and "scenario is gone" in failed.error


def test_other_triggers_are_left_alone() -> None:
    files = Scenario("f", Trigger("file_created", {}), (), (Action("x", {}),))
    store, clock, _ = serve_until([files], berlin(12, 22, 12), berlin(12, 22, 12, 3))
    assert store.saved == []
    assert clock.waits == [60, 60, 60]


class _SlowWaits(FakeTime):
    """A wait never ends by itself; only ``stop`` can end the service."""

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        await asyncio.Event().wait()


def test_stop_ends_a_wait_at_once() -> None:
    async def main() -> list[float]:
        stop = asyncio.Event()
        clock = _SlowWaits(berlin(12, 22, 12), berlin(12, 23, 12), stop)
        service = asyncio.create_task(
            serve([timer({"every": "15m"})], FakeStore(), {}, clock, stop)
        )
        await asyncio.sleep(0.01)
        stop.set()
        await asyncio.wait_for(service, timeout=1)
        return clock.waits

    assert asyncio.run(main()) == [60]


def test_stop_during_a_run_lets_it_finish_and_starts_nothing_new() -> None:
    async def main() -> FakeStore:
        stop = asyncio.Event()
        store = FakeStore()

        class StopsTheService(FakeExecutor):
            async def execute(self, params: Mapping[str, object]) -> None:
                stop.set()  # like Ctrl+C while the action runs
                await asyncio.sleep(0)

        scenarios = [timer({"every": "15m", "catch_up": True}, name=n) for n in "ab"]
        clock = FakeTime(berlin(12, 22, 12), berlin(12, 23, 12), stop)
        await serve(scenarios, store, {"x": StopsTheService()}, clock, stop)
        return store

    store = asyncio.run(main())
    runs = list(store._latest().values())
    assert [(run.scenario, run.state) for run in runs] == [("a", RunState.SUCCEEDED)]
