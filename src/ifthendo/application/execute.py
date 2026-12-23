"""Use case: run one scenario for one event, and record what happened."""

import asyncio
import logging
from collections.abc import Mapping, Sequence

from ifthendo.application.ports import (
    ActionError,
    ActionExecutor,
    Clock,
    NotSentError,
    RunStore,
)
from ifthendo.domain.event import Event
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import RenderedValue, Scenario

# Seconds to wait before each new try of an action that was not sent (ADR-017).
RETRY_DELAYS = (5.0, 15.0, 30.0)

log = logging.getLogger(__name__)


async def run_scenario(
    scenario: Scenario,
    event: Event,
    store: RunStore,
    executors: Mapping[str, ActionExecutor],
    clock: Clock,
) -> Run | None:
    """Execute the actions in order. Returns None if the scenario does not apply.

    The state is stored before and after every action. If the process dies during
    an action, the stored run says which one, and that its outcome is unknown.
    """
    if not scenario.accepts(event):
        return None
    run = store.add(new_run(scenario, event, clock))
    return await execute_run(run, scenario, store, executors, clock)


def new_run(scenario: Scenario, event: Event, clock: Clock) -> Run:
    """A run of the scenario for the event, not stored yet."""
    return Run(scenario.name, event, _types(scenario), clock.now())


async def execute_run(
    run: Run,
    scenario: Scenario,
    store: RunStore,
    executors: Mapping[str, ActionExecutor],
    clock: Clock,
) -> Run:
    """Execute a stored ``pending`` run with the scenario's actions."""
    run = run.start(clock.now())
    store.save(run)
    try:
        for action in scenario.actions:
            await _execute_action(
                executors[action.type], action.render(run.event), run, clock
            )
            run = run.action_done()
            store.save(run)
    except ActionError as error:
        run = run.fail(clock.now(), str(error))
    except asyncio.CancelledError:
        store.save(run.interrupt(clock.now()))
        raise
    except Exception as error:
        # A bug in an adapter. Only the type is stored: the text of an unknown
        # error could contain an address or a header with a secret.
        run = run.fail(clock.now(), f"unexpected {type(error).__name__}")
    else:
        run = run.succeed(clock.now())
    store.save(run)
    return run


async def _execute_action(
    executor: ActionExecutor,
    params: Mapping[str, RenderedValue],
    run: Run,
    clock: Clock,
) -> None:
    """Try again only after ``NotSentError``: any other error may have had an effect."""
    for delay in RETRY_DELAYS:
        try:
            await executor.execute(params)
        except NotSentError as error:
            log.warning(
                "%s: run %d: %s; next try in %.0f s",
                run.scenario,
                run.id,
                error,
                delay,
            )
            await clock.sleep(delay)
        else:
            return
    await executor.execute(params)


async def resume_pending(
    scenarios: Mapping[str, Scenario],
    store: RunStore,
    executors: Mapping[str, ActionExecutor],
    clock: Clock,
) -> Sequence[Run]:
    """Execute runs left ``pending`` by a crash, oldest first (ADR-011).

    No action of them had started, so this is safe. A run whose scenario is
    gone, or now has other actions, fails with a reason instead (ADR-013).
    Call it only while no other process can be running scenarios.
    """
    finished: list[Run] = []
    for run in store.in_state(RunState.PENDING):
        scenario = scenarios.get(run.scenario)
        if scenario is None or _types(scenario) != run.actions:
            failed = run.start(clock.now()).fail(clock.now(), _CHANGED)
            store.save(failed)
            finished.append(failed)
        else:
            finished.append(await execute_run(run, scenario, store, executors, clock))
    return finished


_CHANGED = "not executed: the scenario is gone or has other actions now"


def _types(scenario: Scenario) -> tuple[str, ...]:
    return tuple(action.type for action in scenario.actions)


def recover_interrupted(store: RunStore, clock: Clock) -> Sequence[Run]:
    """Mark runs that a dead process left behind. They are not repeated (ADR-006).

    Call it only while no other process can be running scenarios.
    """
    recovered = [run.interrupt(clock.now()) for run in store.in_state(RunState.RUNNING)]
    for run in recovered:
        store.save(run)
    return recovered
