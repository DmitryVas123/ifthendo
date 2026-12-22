"""Schema changes, applied in order (ADR-003).

``PRAGMA user_version`` holds the number of migrations already applied. Never
edit a migration that has been released: add a new one.
"""

import sqlite3

from ifthendo.application.ports import RunStoreError

MIGRATIONS: tuple[tuple[str, ...], ...] = (
    (
        """
        CREATE TABLE runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scenario TEXT NOT NULL,
            event_type TEXT NOT NULL,
            event_fields TEXT NOT NULL,
            actions TEXT NOT NULL,
            state TEXT NOT NULL CHECK (state IN (
                'pending', 'running', 'succeeded', 'failed', 'interrupted'
            )),
            actions_done INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            error TEXT
        ) STRICT
        """,
        "CREATE INDEX runs_by_state ON runs (state)",
    ),
    (
        """
        CREATE TABLE handled_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scenario TEXT NOT NULL,
            event_key TEXT NOT NULL,
            handled_at TEXT NOT NULL,
            run_id INTEGER REFERENCES runs (id),
            UNIQUE (scenario, event_key)
        ) STRICT
        """,
    ),
)


def migrate(connection: sqlite3.Connection) -> None:
    """Bring the schema up to date in one transaction: all of it, or nothing."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        (version,) = connection.execute("PRAGMA user_version").fetchone()
        if version > len(MIGRATIONS):
            raise RunStoreError("the database was written by a newer ifthendo")
        for statements in MIGRATIONS[version:]:
            for statement in statements:
                connection.execute(statement)
        # PRAGMA takes no parameters; the value is our own number.
        connection.execute(f"PRAGMA user_version = {len(MIGRATIONS)}")
        connection.execute("COMMIT")
    except BaseException:
        connection.execute("ROLLBACK")
        raise
