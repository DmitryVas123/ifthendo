"""Use case: run one scenario for one event, and record what happened."""

import asyncio
from collections.abc import Mapping, Sequence

from ifthendo.application.ports import ActionError, ActionExecutor, Clock, RunStore
from ifthendo.domain.event import Event
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import Scenario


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
    actions = tuple(action.type for action in scenario.actions)
    run = store.add(Run(scenario.name, event, actions, clock.now()))
    run = run.start(clock.now())
    store.save(run)
    try:
        for action in scenario.actions:
            await executors[action.type].execute(action.render(event))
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


def recover_interrupted(store: RunStore, clock: Clock) -> Sequence[Run]:
    """Mark runs that a dead process left behind. They are not repeated (ADR-006).

    Call it only while no other process can be running scenarios.
    """
    recovered = [run.interrupt(clock.now()) for run in store.in_state(RunState.RUNNING)]
    for run in recovered:
        store.save(run)
    return recovered
