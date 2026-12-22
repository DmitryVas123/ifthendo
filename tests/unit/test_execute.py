import asyncio

import pytest

from fakes import FakeClock, FakeExecutor, FakeStore
from ifthendo.application.execute import recover_interrupted, run_scenario
from ifthendo.application.ports import ActionError
from ifthendo.domain.condition import Condition, Operator
from ifthendo.domain.event import Event, file_event
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import Action, Scenario, SecretRef, Trigger
from ifthendo.domain.template import parse_template

EVENT = file_event("a.gpx", "/hikes/a.gpx", 5)
P, R = RunState.PENDING, RunState.RUNNING


def scenario(*actions: str, min_size: int = 0) -> Scenario:
    text = parse_template("{file.name}")
    return Scenario(
        "s",
        Trigger("file_created", {}),
        (Condition("file.size", Operator.GE, min_size),),
        tuple(Action(name, {"text": text}) for name in actions),
    )


def execute(
    store: FakeStore, item: Scenario, event: Event = EVENT, **executors: FakeExecutor
) -> Run | None:
    return asyncio.run(run_scenario(item, event, store, executors, FakeClock()))


def history(store: FakeStore) -> list[tuple[RunState, int]]:
    return [(run.state, run.actions_done) for run in store.saved]


def test_state_is_stored_around_every_action() -> None:
    store, one, two = FakeStore(), FakeExecutor(), FakeExecutor()
    run = execute(store, scenario("one", "two"), one=one, two=two)
    assert history(store) == [(P, 0), (R, 0), (R, 1), (R, 2), (RunState.SUCCEEDED, 2)]
    assert one.calls == two.calls == [{"text": "a.gpx"}]
    assert run == store.saved[-1]


def test_a_failure_stops_the_remaining_actions() -> None:
    store, last = FakeStore(), FakeExecutor()
    run = execute(
        store,
        scenario("one", "bad", "last"),
        one=FakeExecutor(),
        bad=FakeExecutor(ActionError("HTTP 500")),
        last=last,
    )
    assert run is not None
    assert (run.state, run.actions_done, run.error) == (RunState.FAILED, 1, "HTTP 500")
    assert last.calls == []


def test_an_unknown_error_is_stored_without_its_text() -> None:
    store = FakeStore()
    run = execute(store, scenario("x"), x=FakeExecutor(ValueError("token 123")))
    assert run is not None
    assert (run.state, run.error) == (RunState.FAILED, "unexpected ValueError")


def test_cancelling_leaves_an_interrupted_run() -> None:
    store = FakeStore()
    with pytest.raises(asyncio.CancelledError):
        execute(store, scenario("x"), x=FakeExecutor(asyncio.CancelledError()))
    assert history(store)[-1] == (RunState.INTERRUPTED, 0)


@pytest.mark.parametrize("event", [EVENT, Event("schedule", {})])
def test_nothing_is_stored_if_the_scenario_does_not_apply(event: Event) -> None:
    store, x = FakeStore(), FakeExecutor()
    assert execute(store, scenario("x", min_size=6), event, x=x) is None
    assert store.saved == []
    assert x.calls == []


def test_recovery_marks_only_running_runs() -> None:
    store = FakeStore()
    new = Run("s", EVENT, ("x",), FakeClock().now())
    pending = store.add(new)
    left_behind = store.add(new).start(new.created_at)
    store.save(left_behind)
    done = store.add(new).start(new.created_at).action_done().succeed(new.created_at)
    store.save(done)
    (recovered,) = recover_interrupted(store, FakeClock())
    assert (recovered.id, recovered.state) == (left_behind.id, RunState.INTERRUPTED)
    assert store.get(left_behind.id) == recovered
    assert store.get(pending.id) == pending
    assert store.get(done.id) == done


def test_rendering_keeps_references_to_secrets() -> None:
    action = Action(
        "x",
        {
            "json": {"n": parse_template("{file.name}"), "k": True},
            "headers": {"A": SecretRef("KEY")},
        },
    )
    assert action.render(EVENT) == {
        "json": {"n": "a.gpx", "k": True},
        "headers": {"A": SecretRef("KEY")},
    }
