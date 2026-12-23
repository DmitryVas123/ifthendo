"""Fakes for the ports, shared by unit tests."""

import asyncio
import fnmatch
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta, tzinfo

from ifthendo.application.ports import FolderError, Handled
from ifthendo.domain.folder import FileSeen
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

    def zone(self) -> tzinfo:
        return UTC

    async def sleep(self, seconds: float) -> None:
        self._next += timedelta(seconds=seconds)


class FakeTime:
    """Time moves only when the service waits; it stops the service at the end.

    ``suspend`` maps a moment to a duration: once time reaches the moment, it
    jumps forward, like a computer that went to sleep. ``actions`` maps a
    moment to something that happens then, such as a new file.
    """

    def __init__(
        self,
        start: datetime,
        end: datetime,
        stop: asyncio.Event,
        suspend: Mapping[datetime, timedelta] | None = None,
        actions: Mapping[datetime, Callable[[], None]] | None = None,
    ) -> None:
        assert start.tzinfo is not None
        self._zone = start.tzinfo
        self.current = start
        self._end = end
        self._stop = stop
        self._suspend = dict(suspend or {})
        self._actions = dict(actions or {})
        self.waits: list[float] = []

    def now(self) -> datetime:
        return self.current

    def zone(self) -> tzinfo:
        return self._zone

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self._advance(timedelta(seconds=seconds))
        for moment, duration in list(self._suspend.items()):
            if self.current >= moment:
                del self._suspend[moment]
                self._advance(duration)
        for moment, action in list(self._actions.items()):
            if self.current >= moment:
                del self._actions[moment]
                action()
        if self.current >= self._end:
            self._stop.set()
        await asyncio.sleep(0)

    def _advance(self, by: timedelta) -> None:
        # In UTC: with a zone, + adds wall clock time and ignores clock changes.
        self.current = (self.current.astimezone(UTC) + by).astimezone(self._zone)


class FakeStore:
    """Keeps every version of a run that was saved."""

    def __init__(self) -> None:
        self.saved: list[Run] = []
        self.handled: list[tuple[str, str]] = []
        self.handle_calls = 0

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
        self.handle_calls += 1
        if run is not None and run.scenario != scenario:
            raise ValueError(f"run of '{run.scenario}', not '{scenario}'")
        if (scenario, event_key) in self.handled:
            return Handled(first_time=False)
        self.handled.append((scenario, event_key))
        return Handled(True, None if run is None else self.add(run))

    def last_event_key(self, scenario: str) -> str | None:
        keys = [key for name, key in self.handled if name == scenario]
        return keys[-1] if keys else None

    def handled_keys(self, scenario: str) -> set[str]:
        return {key for name, key in self.handled if name == scenario}

    def record_known(
        self, scenario: str, event_keys: Iterable[str], handled_at: datetime
    ) -> None:
        for key in list(event_keys):
            if (scenario, key) not in self.handled:
                self.handled.append((scenario, key))


class FakeExecutor:
    """Remembers what it was asked to do, or raises the given error.

    With ``times``, only the first calls fail.
    """

    secrets: frozenset[str] = frozenset()

    def __init__(
        self, error: BaseException | None = None, times: int | None = None
    ) -> None:
        self.calls: list[Mapping[str, RenderedValue]] = []
        self._error = error
        self._times = times

    async def execute(self, params: Mapping[str, RenderedValue]) -> None:
        self.calls.append(params)
        failing = self._times is None or len(self.calls) <= self._times
        if self._error is not None and failing:
            raise self._error


class FakeFolders:
    """Folders as a test sets them, between scans. Unknown folders raise."""

    def __init__(self) -> None:
        self.files: dict[str, list[FileSeen]] = {}

    def scan(self, folder: str, pattern: str) -> list[FileSeen]:
        if folder not in self.files:
            raise FolderError(f"cannot read {folder}: not found")
        return [
            seen for seen in self.files[folder] if fnmatch.fnmatch(seen.name, pattern)
        ]
