# ADR-003: SQLite through the standard library

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 2

## Context

Runs and events must survive a restart. There is one process and one user, and
only a few tables. The history cannot be rebuilt from anything else, so
schema changes must keep it.

Alternatives:

-   **SQLAlchemy with Alembic:** mature, and known from ALPHA, but two large
    dependencies for a few tables, and it hides the SQL and transactions this
    project should teach.
-   **aiosqlite:** fits asyncio, but is a dependency that saves little when a
    commit takes well under a millisecond.

## Decision

-   Use `sqlite3`, only inside the SQLite adapter.
-   Schema changes are numbered SQL migrations, applied in order. The current
    number is stored in the database.
-   Calls are synchronous and short.

## Evidence

`scripts/measure_io.py` on the owner's Windows 11 computer, Python 3.12.10,
SQLite 3.49.1, WAL mode, `synchronous = FULL`: one insert with commit took
0.23 ms (median of 200, maximum 0.62 ms). Measured on an empty table on an
otherwise idle computer.

## Consequences

-   No dependency, but rows are converted to objects by hand.
-   A call blocks the event loop while it runs. If that becomes noticeable,
    move calls to a thread.
-   Migrations need their own tests.
