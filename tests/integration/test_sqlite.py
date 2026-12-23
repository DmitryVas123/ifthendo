import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from fakes import START, FakeClock, FakeStore
from ifthendo.adapters.sqlite import SqliteRunStore, exclusive_lock
from ifthendo.adapters.sqlite.migrations import MIGRATIONS
from ifthendo.application.execute import recover_interrupted
from ifthendo.application.ports import Handled, RunStore, RunStoreError
from ifthendo.domain.event import file_event
from ifthendo.domain.run import Run, RunState

NEW = Run("s", file_event("ä.gpx", "/x/ä.gpx", 5), ("one", "two"), START)


def test_runs_survive_reopening(tmp_path: Path) -> None:
    path = tmp_path / "runs.db"
    store = SqliteRunStore(path)
    added = store.add(NEW)
    assert added == replace(NEW, id=1)
    failed = added.start(START).action_done().fail(START, "HTTP 500")
    store.save(failed)
    second = store.add(NEW)
    store.close()

    reopened = SqliteRunStore(path)
    assert reopened.get(1) == failed
    assert reopened.get(99) is None
    assert reopened.recent(10) == [second, failed]
    assert reopened.recent(1) == [second]
    assert reopened.in_state(RunState.PENDING) == [second]
    reopened.close()


def test_saving_an_unknown_run_raises(tmp_path: Path) -> None:
    store = SqliteRunStore(tmp_path / "runs.db")
    with pytest.raises(LookupError):
        store.save(replace(NEW, id=7))
    store.close()


def test_schema_version_is_recorded_and_newer_ones_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "runs.db"
    SqliteRunStore(path).close()
    connection = sqlite3.connect(path, autocommit=True)
    assert connection.execute("PRAGMA user_version").fetchone() == (len(MIGRATIONS),)
    connection.execute("PRAGMA user_version = 999")
    connection.close()
    with pytest.raises(RunStoreError, match="newer ifthendo"):
        SqliteRunStore(path)


def test_a_failing_migration_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "runs.db"
    store = SqliteRunStore(path)
    store.add(NEW)
    store.close()
    broken = (*MIGRATIONS, ("CREATE TABLE extra (id INTEGER)", "NOT SQL"))
    monkeypatch.setattr("ifthendo.adapters.sqlite.migrations.MIGRATIONS", broken)
    with pytest.raises(RunStoreError):
        SqliteRunStore(path)
    monkeypatch.undo()
    connection = sqlite3.connect(path)
    tables = {name for (name,) in connection.execute("SELECT name FROM sqlite_master")}
    assert "extra" not in tables
    assert connection.execute("SELECT count(*) FROM runs").fetchone() == (1,)
    connection.close()


def test_a_file_that_is_no_database_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "runs.db"
    path.write_text("this is not a database " * 50, encoding="utf-8")
    with pytest.raises(RunStoreError, match="cannot open"):
        SqliteRunStore(path)


# A separate process: it takes the lock, starts a run, and never finishes it.
HANGING_PROCESS = """
import asyncio, sys, time
from datetime import UTC, datetime
from pathlib import Path
from ifthendo.adapters.sqlite import SqliteRunStore, exclusive_lock
from ifthendo.adapters.system_clock import SystemClock
from ifthendo.application.execute import run_scenario
from ifthendo.domain.event import Event
from ifthendo.domain.scenario import Action, Scenario, Trigger

class Quick:
    secrets = frozenset()
    async def execute(self, params): pass

class Hanging(Quick):
    async def execute(self, params):
        print("in action", flush=True)
        time.sleep(60)

folder = Path(sys.argv[1])
scenario = Scenario("s", Trigger("schedule", {}), (),
                    tuple(Action(n, {}) for n in ("quick", "hanging", "never")))
with exclusive_lock(folder / "lock") as acquired:
    assert acquired
    asyncio.run(run_scenario(scenario, Event("schedule", {}),
                SqliteRunStore(folder / "runs.db"),
                {"quick": Quick(), "hanging": Hanging(), "never": Quick()},
                SystemClock()))
"""


def test_a_killed_process_leaves_an_interrupted_run(tmp_path: Path) -> None:
    process = subprocess.Popen(
        [sys.executable, "-c", HANGING_PROCESS, str(tmp_path)],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        assert process.stdout.readline().strip() == "in action"
        store = SqliteRunStore(tmp_path / "runs.db")
        (alive,) = store.in_state(RunState.RUNNING)
        with exclusive_lock(tmp_path / "lock") as acquired:
            assert not acquired  # the other process is alive
    finally:
        process.kill()
        process.communicate()

    with exclusive_lock(tmp_path / "lock") as acquired:
        assert acquired  # released by the operating system
        recover_interrupted(store, FakeClock())
    run = store.get(alive.id)
    assert run is not None
    assert (run.state, run.actions_done) == (RunState.INTERRUPTED, 1)
    store.close()


# Handled events (ADR-012). The fake must keep the same promises as SQLite.
@pytest.fixture(params=["sqlite", "fake"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[RunStore]:
    if request.param == "fake":
        yield FakeStore()
        return
    sqlite_store = SqliteRunStore(tmp_path / "runs.db")
    yield sqlite_store
    sqlite_store.close()


def test_an_event_is_handled_once_per_scenario(store: RunStore) -> None:
    first = store.handle_once("s", "k1", START, NEW)
    assert first == Handled(True, replace(NEW, id=1))
    assert store.handle_once("s", "k1", START, NEW) == Handled(first_time=False)
    assert store.recent(10) == [replace(NEW, id=1)]
    other = replace(NEW, scenario="t")
    assert store.handle_once("t", "k1", START, other).first_time


def test_an_event_without_a_run_still_counts(store: RunStore) -> None:
    assert store.handle_once("s", "k1", START, None) == Handled(True)
    assert store.handle_once("s", "k1", START, NEW) == Handled(first_time=False)
    assert store.recent(10) == []


def test_the_last_event_key_is_the_latest_handled(store: RunStore) -> None:
    assert store.last_event_key("s") is None
    store.handle_once("s", "2026-12-22T06:30:00Z", START, None)
    store.handle_once("s", "2026-12-23T06:30:00Z", START, NEW)
    store.handle_once("t", "2026-12-24T06:30:00Z", START, None)
    assert store.last_event_key("s") == "2026-12-23T06:30:00Z"


def test_a_run_of_another_scenario_is_refused(store: RunStore) -> None:
    with pytest.raises(ValueError, match="run of 's', not 't'"):
        store.handle_once("t", "k1", START, NEW)
    assert store.last_event_key("t") is None


def test_handled_events_survive_reopening(tmp_path: Path) -> None:
    path = tmp_path / "runs.db"
    first = SqliteRunStore(path)
    first.handle_once("s", "k1", START, NEW)
    first.close()
    reopened = SqliteRunStore(path)
    assert reopened.handle_once("s", "k1", START, NEW) == Handled(first_time=False)
    assert reopened.last_event_key("s") == "k1"
    reopened.close()


def test_a_failure_in_the_transaction_stores_neither(tmp_path: Path) -> None:
    path = tmp_path / "runs.db"
    store = SqliteRunStore(path)
    connection = sqlite3.connect(path, autocommit=True)
    connection.execute(
        "CREATE TRIGGER fail BEFORE INSERT ON handled_events "
        "BEGIN SELECT RAISE(ABORT, 'forced'); END"
    )
    connection.close()
    with pytest.raises(sqlite3.IntegrityError, match="forced"):
        store.handle_once("s", "k1", START, NEW)
    assert store.recent(10) == []
    assert store.last_event_key("s") is None
    store.add(NEW)  # the connection is usable again
    store.close()


def test_a_database_from_phase_2_is_upgraded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "runs.db"
    monkeypatch.setattr(
        "ifthendo.adapters.sqlite.migrations.MIGRATIONS", MIGRATIONS[:1]
    )
    old = SqliteRunStore(path)
    old.add(NEW)
    old.close()
    monkeypatch.undo()
    store = SqliteRunStore(path)
    assert store.get(1) == replace(NEW, id=1)
    assert store.handle_once("s", "k1", START, NEW) == Handled(True, replace(NEW, id=2))
    store.close()


def test_known_keys_are_recorded_together_and_kept(store: RunStore) -> None:
    store.handle_once("s", "/a", START, NEW)
    store.record_known("s", ["/a", "/b", "first-scan:~/x|*"], START)
    assert store.handled_keys("s") == {"/a", "/b", "first-scan:~/x|*"}
    assert store.handled_keys("t") == set()
    assert store.handle_once("s", "/b", START, NEW) == Handled(first_time=False)
    assert len(store.recent(10)) == 1


def test_a_failure_while_recording_known_keys_records_none(tmp_path: Path) -> None:
    path = tmp_path / "runs.db"
    store = SqliteRunStore(path)
    connection = sqlite3.connect(path, autocommit=True)
    connection.execute(
        "CREATE TRIGGER fail BEFORE INSERT ON handled_events "
        "WHEN NEW.event_key = '/c' BEGIN SELECT RAISE(ABORT, 'forced'); END"
    )
    connection.close()
    with pytest.raises(sqlite3.IntegrityError, match="forced"):
        store.record_known("s", ["/a", "/b", "/c"], START)
    assert store.handled_keys("s") == set()
    store.close()
