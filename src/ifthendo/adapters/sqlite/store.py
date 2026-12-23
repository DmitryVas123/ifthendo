"""Store runs, and make sure only one process executes them."""

import json
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from ifthendo.adapters.sqlite.migrations import migrate
from ifthendo.application.ports import Handled, RunStoreError
from ifthendo.domain.event import Event
from ifthendo.domain.run import Run, RunState

_COLUMNS = (
    "id, scenario, event_type, event_fields, actions, state, actions_done, "
    "created_at, started_at, finished_at, error"
)


@contextmanager
def exclusive_lock(path: Path) -> Iterator[bool]:
    """Yield True if this process now holds the lock, False if another does.

    The lock is an open transaction on an otherwise empty database. The operating
    system releases it when the process ends, however it ends, so a crash cannot
    leave it behind.
    """
    connection = sqlite3.connect(path, timeout=0, autocommit=True)
    try:
        try:
            connection.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise RunStoreError(f"cannot lock {path}") from error
            yield False
        else:
            yield True
    finally:
        connection.close()


class SqliteRunStore:
    def __init__(self, path: Path) -> None:
        try:
            # Every statement commits by itself: one change, one transaction.
            self._connection = sqlite3.connect(path, autocommit=True)
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA synchronous = FULL")
            self._connection.execute("PRAGMA foreign_keys = ON")
            migrate(self._connection)
        except sqlite3.Error as error:
            raise RunStoreError(f"cannot open {path}: {error}") from error

    def close(self) -> None:
        self._connection.close()

    def add(self, run: Run) -> Run:
        return self._existing(self._insert(run))

    def handle_once(
        self, scenario: str, event_key: str, handled_at: datetime, run: Run | None
    ) -> Handled:
        if run is not None and run.scenario != scenario:
            raise ValueError(f"run of '{run.scenario}', not '{scenario}'")
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            run_id = None if run is None else self._insert(run)
            inserted = self._connection.execute(
                "INSERT INTO handled_events (scenario, event_key, handled_at, run_id) "
                "VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING RETURNING id",
                (scenario, event_key, _to_text(handled_at), run_id),
            ).fetchall()
            # A repeat: the rollback also removes the run inserted above.
            self._connection.execute("COMMIT" if inserted else "ROLLBACK")
        except BaseException:
            self._connection.execute("ROLLBACK")
            raise
        if not inserted:
            return Handled(first_time=False)
        return Handled(True, None if run_id is None else self._existing(run_id))

    def last_event_key(self, scenario: str) -> str | None:
        row = self._connection.execute(
            "SELECT event_key FROM handled_events WHERE scenario = ? "
            "ORDER BY id DESC LIMIT 1",
            (scenario,),
        ).fetchone()
        return None if row is None else str(row[0])

    def handled_keys(self, scenario: str) -> set[str]:
        rows = self._connection.execute(
            "SELECT event_key FROM handled_events WHERE scenario = ?", (scenario,)
        )
        return {str(key) for (key,) in rows}

    def record_known(
        self, scenario: str, event_keys: Iterable[str], handled_at: datetime
    ) -> None:
        when = _to_text(handled_at)
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            self._connection.executemany(
                "INSERT INTO handled_events (scenario, event_key, handled_at) "
                "VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                ((scenario, key, when) for key in event_keys),
            )
            self._connection.execute("COMMIT")
        except BaseException:
            self._connection.execute("ROLLBACK")
            raise

    def _insert(self, run: Run) -> int:
        (run_id,) = self._connection.execute(
            "INSERT INTO runs (scenario, event_type, event_fields, actions, state, "
            "actions_done, created_at) VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (
                run.scenario,
                run.event.type,
                json.dumps(dict(run.event.fields)),
                json.dumps(run.actions),
                run.state,
                run.actions_done,
                _to_text(run.created_at),
            ),
        ).fetchall()[0]
        assert isinstance(run_id, int)  # noqa: S101 - INTEGER PRIMARY KEY
        return run_id

    def save(self, run: Run) -> None:
        cursor = self._connection.execute(
            "UPDATE runs SET state = ?, actions_done = ?, started_at = ?, "
            "finished_at = ?, error = ? WHERE id = ?",
            (
                run.state,
                run.actions_done,
                _to_text(run.started_at),
                _to_text(run.finished_at),
                run.error,
                run.id,
            ),
        )
        if cursor.rowcount != 1:
            raise LookupError(f"run {run.id} is not stored")

    def get(self, run_id: int) -> Run | None:
        runs = self._select("WHERE id = ?", run_id)
        return runs[0] if runs else None

    def recent(self, limit: int) -> Sequence[Run]:
        return self._select("ORDER BY id DESC LIMIT ?", limit)

    def in_state(self, state: RunState) -> Sequence[Run]:
        return self._select("WHERE state = ? ORDER BY id", state)

    def _existing(self, run_id: int) -> Run:
        run = self.get(run_id)
        if run is None:
            raise LookupError(f"run {run_id} is not stored")
        return run

    def _select(self, clause: str, value: int | str) -> list[Run]:
        # Both parts of the statement are constants from this file.
        rows = self._connection.execute(
            f"SELECT {_COLUMNS} FROM runs {clause}",  # noqa: S608
            (value,),
        )
        return [_to_run(row) for row in rows]


def _to_run(row: tuple[object, ...]) -> Run:
    (id_, scenario, event_type, fields, actions, state, done, *times, error) = row
    created_at, started_at, finished_at = (_to_time(time) for time in times)
    assert isinstance(id_, int) and isinstance(done, int)  # noqa: S101 - STRICT table
    assert created_at is not None  # noqa: S101 - NOT NULL
    return Run(
        id=id_,
        scenario=str(scenario),
        event=Event(str(event_type), json.loads(str(fields))),
        actions=tuple(json.loads(str(actions))),
        state=RunState(str(state)),
        actions_done=done,
        created_at=created_at,
        started_at=started_at,
        finished_at=finished_at,
        error=None if error is None else str(error),
    )


def _to_text(time: datetime | None) -> str | None:
    return None if time is None else time.astimezone(UTC).isoformat()


def _to_time(text: object) -> datetime | None:
    return None if text is None else datetime.fromisoformat(str(text))
