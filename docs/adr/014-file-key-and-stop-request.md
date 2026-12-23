# ADR-014: A file's key is its path; `ifthendo stop` asks the service to stop

-   **Status:** Accepted
-   **Date:** 2026-12-23
-   **Phase:** 4

## Context

[ADR-005](005-folder-polling.md) decides when a file is complete. It does not
decide whether a file that changes, or is re-created, at a known path is a new
event. [ADR-012](012-handled-events.md) needs a key for it.

The service will start at Windows login through Task Scheduler. There it has
no console for Ctrl+C, and Task Scheduler's "End" kills the process at once.

Alternatives for the key:

-   **Path, size, and modification time:** nothing is missed, but an edit or a
    tool that only touches a file starts another run.
-   **Path and creation time:** a re-created file is new and an edit is not,
    but Linux has no creation time, and Windows keeps the old one when a name
    is re-created within about 15 seconds ("file tunnelling").

Alternatives for stopping:

-   **A visible console with Ctrl+C:** no code, but a window is always open,
    and closing it kills the process.
-   **No orderly stop:** no code; a run cut off by "End" is `interrupted`
    ([ADR-006](006-run-semantics.md)), with an unknown outcome.
-   **A local network or named-pipe channel:** immediate, but a listener to
    secure, more than Phase 4 needs.

## Decision

-   The key of a `file_created` event is the file's full path, in the form
    the system compares: without case on Windows. A scenario handles each
    path once, ever.
-   `ifthendo stop` writes a stop request, `ifthendo.stop`, into the data
    folder. The service checks for it at every wake-up and then stops as after
    the first Ctrl+C: the current run finishes, nothing new starts.
-   `stop` then waits until the service has released the lock, at most 60
    seconds, and says whether it stopped. If no service holds the lock, `stop`
    writes nothing and says so.
-   The service deletes a request that is left over when it starts.

## Evidence

Nothing was tested or measured.

## Consequences

-   A file that is overwritten or re-created under the same name starts
    nothing. To start a scenario again, the file needs a new name.
-   A stop is seen within one wake-up, a few seconds once folders are scanned.
    *Changed in step 3:* the command line checks for the request every
    second, apart from the loop's wake-ups, so that a service without folders,
    which wakes once a minute, is not near the 60 seconds `stop` waits. The
    service itself is unchanged.
-   A `stop` given while the service is still starting can be deleted as left
    over and is then ignored; `stop` reports that the service is still running.
-   "End", logging off, and a shutdown still kill the process.
-   `stop` cannot tell `serve` from a `run` holding the lock; it then waits for
    that run, and deletes the request nobody read.
