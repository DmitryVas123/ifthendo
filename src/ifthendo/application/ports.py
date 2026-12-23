"""Ports: what the use cases need, without saying who provides it."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, tzinfo
from typing import Protocol

from ifthendo.domain.folder import FileSeen
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import Problem, RenderedValue, Scenario


@dataclass(frozen=True)
class LoadedScenario:
    """One source file: a scenario, or the problems that prevented reading it."""

    file: str
    scenario: Scenario | None
    problems: tuple[Problem, ...] = ()


class ScenarioSourceError(Exception):
    """The scenarios cannot be read at all, for example a missing folder."""


class ScenarioSource(Protocol):
    def load(self) -> Sequence[LoadedScenario]:
        """Read every scenario. Raises ScenarioSourceError."""
        ...


class ActionError(Exception):
    """The action failed. The message is stored, so it never contains a secret."""


class NotSentError(ActionError):
    """Nothing left the computer, so doing the action again is safe (ADR-017)."""


class ActionExecutor(Protocol):
    """Executes one type of action."""

    @property
    def secrets(self) -> frozenset[str]:
        """Names of the secrets that every action of this type needs."""
        ...

    async def execute(self, params: Mapping[str, RenderedValue]) -> None:
        """Do it once. Raises ActionError; NotSentError only if that is certain."""
        ...


@dataclass(frozen=True)
class Handled:
    """What ``RunStore.handle_once`` did."""

    # False: the scenario had already handled this key, and nothing was stored.
    first_time: bool
    # The stored run with its id; None for a repeat or an event without a run.
    run: Run | None = None


class RunStore(Protocol):
    """The run history. Every change is durable when the method returns."""

    def add(self, run: Run) -> Run:
        """Store a new run and return it with its id."""
        ...

    def save(self, run: Run) -> None: ...

    def get(self, run_id: int) -> Run | None: ...

    def recent(self, limit: int) -> Sequence[Run]:
        """The newest runs, newest first."""
        ...

    def in_state(self, state: RunState) -> Sequence[Run]: ...

    def handle_once(
        self, scenario: str, event_key: str, handled_at: datetime, run: Run | None
    ) -> Handled:
        """Record that the scenario handled the event, with its run if any.

        The record and the run are stored together or not at all. A key the
        scenario already handled stores nothing (ADR-012).
        """
        ...

    def last_event_key(self, scenario: str) -> str | None:
        """The key the scenario handled most recently, if any."""
        ...

    def handled_keys(self, scenario: str) -> set[str]:
        """Every key the scenario handled."""
        ...

    def record_known(
        self, scenario: str, event_keys: Iterable[str], handled_at: datetime
    ) -> None:
        """Mark the keys as handled without runs, all in one transaction.

        Keys handled before stay as they are (ADR-015).
        """
        ...


class RunStoreError(Exception):
    """The run history cannot be opened."""


class FolderError(Exception):
    """A folder cannot be read. The message names the folder and the reason."""


class Folders(Protocol):
    def scan(self, folder: str, pattern: str) -> Sequence[FileSeen]:
        """The files directly in the folder whose names match the pattern.

        Raises FolderError. A file that disappears during the scan is left out.
        """
        ...


class Clock(Protocol):
    def now(self) -> datetime:
        """The current time in the computer's time zone, with that zone."""
        ...

    def zone(self) -> tzinfo:
        """The computer's time zone, with its daylight saving rules."""
        ...

    async def sleep(self, seconds: float) -> None:
        """Wait. Time spent with the computer asleep may or may not count."""
        ...
