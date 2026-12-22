import sqlite3
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from fakes import START, FakeClock
from ifthendo.adapters.sqlite import SqliteRunStore, exclusive_lock
from ifthendo.adapters.sqlite.migrations import MIGRATIONS
from ifthendo.application.execute import recover_interrupted
from ifthendo.application.ports import RunStoreError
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
