"""Fakes for the ports, shared by unit tests."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from ifthendo.application.ports import Handled
from ifthendo.domain.run import Run, RunState
from ifthendo.domain.scenario import RenderedValue

START = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


class FakeClock:
    """Each call is one second later."""

    def __init__(self) -> None:
        self._next = START

    def now(self) -> datetime:
        now = self._next
        self._next += timedelta(seconds=1)
        return now


class FakeStore:
    """Keeps every version of a run that was saved."""

    def __init__(self) -> None:
        self.saved: list[Run] = []
        self.handled: list[tuple[str, str]] = []

    def add(self, run: Run) -> Run:
        ids = {saved.id for saved in self.saved}
        stored = replace(run, id=len(ids) + 1)
        self.saved.append(stored)
        return stored

    def save(self, run: Run) -> None:
        self.saved.append(run)

    def _latest(self) -> dict[int, Run]:
        return {run.id: run for run in self.saved}

    def get(self, run_id: int) -> Run | None:
        return self._latest().get(run_id)

    def recent(self, limit: int) -> Sequence[Run]:
        return list(self._latest().values())[::-1][:limit]

    def in_state(self, state: RunState) -> Sequence[Run]:
        return [run for run in self._latest().values() if run.state is state]

    def handle_once(
        self, scenario: str, event_key: str, handled_at: datetime, run: Run | None
    ) -> Handled:
        if run is not None and run.scenario != scenario:
            raise ValueError(f"run of '{run.scenario}', not '{scenario}'")
        if (scenario, event_key) in self.handled:
            return Handled(first_time=False)
        self.handled.append((scenario, event_key))
        return Handled(True, None if run is None else self.add(run))

    def last_event_key(self, scenario: str) -> str | None:
        keys = [key for name, key in self.handled if name == scenario]
        return keys[-1] if keys else None


class FakeExecutor:
    """Remembers what it was asked to do, or raises the given error."""

    secrets: frozenset[str] = frozenset()

    def __init__(self, error: BaseException | None = None) -> None:
        self.calls: list[Mapping[str, RenderedValue]] = []
        self._error = error

    async def execute(self, params: Mapping[str, RenderedValue]) -> None:
        self.calls.append(params)
        if self._error is not None:
            raise self._error
