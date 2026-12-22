# ADR-010: One running process, guarded by a lock

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 2

## Context

[ADR-006](006-run-semantics.md) turns runs left in `running` into `interrupted`
at start. That is only right if their process is dead. A second `ifthendo run`
in another window would otherwise declare a living run interrupted.

Alternatives:

-   **A file with the process id:** simple, but survives a crash, and Windows
    reuses ids.
-   **`msvcrt` and `fcntl` file locks:** exact, but two code paths for two
    systems.

## Decision

-   Whoever runs scenarios holds an open exclusive transaction on a separate,
    empty SQLite file, `ifthendo.lock`. The operating system releases it when
    the process ends, in whatever way.
-   A second process is refused with a message.
-   `runs` only reads. It marks dead runs if the lock is free, and shows
    `running` if it is not.

## Evidence

A test starts a second process, kills it during an action, and finds the run
`interrupted` with the right action (Windows 11, and Linux in a container). The
same was done by hand with the real command and a request that hung.

## Consequences

-   While the service of Phase 3 runs, `ifthendo run` will be refused. Whether
    it should pass the request to the service is an open item.
-   SQLite locks are not reliable on network drives, so the data folder belongs
    on a local disk.
