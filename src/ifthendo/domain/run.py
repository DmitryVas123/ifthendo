"""One execution of a scenario, as a state machine.

A run is immutable: every step returns a new ``Run``. A step that the current
state does not allow raises, so a finished run can never change again.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from ifthendo.domain.event import Event


class RunState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


TRANSITIONS: dict[RunState, frozenset[RunState]] = {
    RunState.PENDING: frozenset({RunState.RUNNING}),
    RunState.RUNNING: frozenset(
        {RunState.SUCCEEDED, RunState.FAILED, RunState.INTERRUPTED}
    ),
    RunState.SUCCEEDED: frozenset(),
    RunState.FAILED: frozenset(),
    RunState.INTERRUPTED: frozenset(),
}


class InvalidTransitionError(Exception):
    """The run's state does not allow this step: a programming error."""


@dataclass(frozen=True)
class Run:
    scenario: str
    event: Event
    actions: tuple[str, ...]  # action types, in order
    created_at: datetime
    id: int = 0  # 0 until it is stored
    state: RunState = RunState.PENDING
    # Actions run in order, so one number says which are done. In a failed or
    # interrupted run it is also the index of the action that did not finish.
    actions_done: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error: str | None = None

    def start(self, at: datetime) -> "Run":
        return replace(self._to(RunState.RUNNING), started_at=at)

    def action_done(self) -> "Run":
        if self.state is not RunState.RUNNING or self.actions_done == len(self.actions):
            raise InvalidTransitionError(f"no action is running in run {self.id}")
        return replace(self, actions_done=self.actions_done + 1)

    def succeed(self, at: datetime) -> "Run":
        if self.actions_done != len(self.actions):
            raise InvalidTransitionError(f"run {self.id} has unfinished actions")
        return replace(self._to(RunState.SUCCEEDED), finished_at=at)

    def fail(self, at: datetime, error: str) -> "Run":
        return replace(self._to(RunState.FAILED), finished_at=at, error=error)

    def interrupt(self, at: datetime) -> "Run":
        return replace(
            self._to(RunState.INTERRUPTED),
            finished_at=at,
            error="stopped during the run; the outcome of this action is unknown",
        )

    def _to(self, state: RunState) -> "Run":
        if state not in TRANSITIONS[self.state]:
            raise InvalidTransitionError(
                f"run {self.id} cannot go from {self.state} to {state}"
            )
        return replace(self, state=state)
