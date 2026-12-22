"""The state machine: allowed steps work, all others raise."""

import pytest

from fakes import START
from ifthendo.domain.event import Event
from ifthendo.domain.run import TRANSITIONS, InvalidTransitionError, Run, RunState


def run_in(state: RunState) -> Run:
    new = Run("a", Event("schedule", {}), ("x",), START)
    if state is RunState.PENDING:
        return new
    running = new.start(START)
    return {
        RunState.RUNNING: running,
        RunState.SUCCEEDED: running.action_done().succeed(START),
        RunState.FAILED: running.fail(START, "no"),
        RunState.INTERRUPTED: running.interrupt(START),
    }[state]


STEPS = {
    RunState.RUNNING: lambda run: run.start(START),
    RunState.FAILED: lambda run: run.fail(START, "no"),
    RunState.INTERRUPTED: lambda run: run.interrupt(START),
}


@pytest.mark.parametrize("before", RunState)
@pytest.mark.parametrize("after", STEPS)
def test_only_listed_transitions_are_possible(
    before: RunState, after: RunState
) -> None:
    run = run_in(before)
    if after in TRANSITIONS[before]:
        assert STEPS[after](run).state is after
    else:
        with pytest.raises(InvalidTransitionError):
            STEPS[after](run)


def test_success_needs_every_action() -> None:
    running = Run("a", Event("schedule", {}), ("x", "y"), START).start(START)
    with pytest.raises(InvalidTransitionError):
        running.action_done().succeed(START)
    done = running.action_done().action_done()
    assert done.succeed(START).state is RunState.SUCCEEDED
    with pytest.raises(InvalidTransitionError):
        done.action_done()


@pytest.mark.parametrize("state", set(RunState) - {RunState.RUNNING})
def test_actions_finish_only_while_running(state: RunState) -> None:
    with pytest.raises(InvalidTransitionError):
        run_in(state).action_done()
