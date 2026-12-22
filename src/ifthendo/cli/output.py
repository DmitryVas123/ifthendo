"""Plain text for people."""

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime

from ifthendo.application.ports import LoadedScenario
from ifthendo.domain.event import Event
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import Scenario, SecretRef

# What the state of a run says about the action it stopped at.
_STOPPED_AT = {
    RunState.PENDING: "not started",
    RunState.RUNNING: "running",
    RunState.FAILED: "failed",
    RunState.INTERRUPTED: "outcome unknown",
}


def problem_lines(results: Iterable[LoadedScenario]) -> Iterable[str]:
    for result in results:
        for problem in result.problems:
            yield f"{result.file}: {problem.where}: {problem.message}"


def dry_run_lines(scenario: Scenario, event: Event) -> Iterable[str]:
    yield "dry run: nothing is sent or stored"
    for index, action in enumerate(scenario.actions):
        yield f"do[{index}] {action.type}"
        for name, value in action.render(event).items():
            if isinstance(value, Mapping):
                yield from (f"  {name}.{k}: {_shown(v)}" for k, v in value.items())
            else:
                yield f"  {name}: {_shown(value)}"


def run_line(run: Run) -> str:
    text = (
        f"{run.id:>5}  {_time(run.created_at)}  {run.state:<11}  "
        f"{run.actions_done}/{len(run.actions)}  {run.scenario}"
    )
    return f"{text}: {run.error}" if run.error else text


def run_lines(runs: Sequence[Run]) -> Iterable[str]:
    yield f"{'id':>5}  {'created':<19}  {'state':<11}  done scenario"
    yield from (run_line(run) for run in runs)


def run_details(run: Run) -> Iterable[str]:
    yield f"run {run.id}: {run.scenario}"
    yield f"state: {run.state}"
    if run.error:
        yield f"error: {run.error}"
    yield f"created:  {_time(run.created_at)}"
    yield f"started:  {_time(run.started_at)}"
    yield f"finished: {_time(run.finished_at)}"
    yield f"event: {run.event.type}"
    yield from (f"  {name}: {value}" for name, value in run.event.fields.items())
    yield "actions:"
    for index, action in enumerate(run.actions):
        if index < run.actions_done:
            outcome = "done"
        elif index == run.actions_done:
            outcome = _STOPPED_AT[run.state]
        else:
            outcome = "not started"
        yield f"  do[{index}] {action}: {outcome}"


def _shown(value: object) -> object:
    return f"<secret {value.name}>" if isinstance(value, SecretRef) else value


def _time(time: datetime | None) -> str:
    return "-" if time is None else time.astimezone().strftime("%Y-%m-%d %H:%M:%S")
