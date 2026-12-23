# ADR-016: At login, `serve` runs hidden from Task Scheduler and logs to a file

-   **Status:** Accepted
-   **Date:** 2026-12-23
-   **Phase:** 4

## Context

Phase 4 needs `serve` to start when the owner logs in to Windows, without a
person opening a console. Without a console the messages of `serve` need
another place, and the setup must be repeatable.

Alternatives for running it:

-   **A minimized console window:** no code, and Ctrl+C works there. But a
    window sits in the taskbar all day, its messages are lost when it closes,
    and closing it kills the service.

Alternatives for the setup:

-   **Steps in the README, clicked in Task Scheduler:** no code, but easy to
    get one setting wrong (the default ends a task after 72 hours), and not
    repeatable.
-   **A shortcut in the Startup folder:** simplest, but no restart after a
    failure and no result code to look at.

## Decision

-   Task Scheduler starts `.venv\Scripts\pythonw.exe -m ifthendo serve
    <scenarios> --log-file data\ifthendo.log` at the owner's logon, in the
    project folder. `pythonw` opens no window.
-   `serve --log-file PATH` writes every message of `serve` to the file,
    including scenario problems and errors that end it; nothing goes to the
    console. The standard library's `RotatingFileHandler` renames the file
    at 1 MB, keeping 3 old ones.
-   Without `--log-file`, the messages of `serve` go to the console's error
    stream with a time, as before; the start and stop lines moved there too.
-   `scripts/login_task.ps1` registers the task for the current user, without
    administrator rights: no time limit, also on battery, up to 3 restarts a
    minute apart after a failure, never a second copy. `-Remove` deletes it,
    `-WhatIf` only shows what it would do.
-   The service is stopped with `ifthendo stop` ([ADR-014](014-file-key-and-stop-request.md)).

## Evidence

-   Under `pythonw` without redirection, `sys.stdout` and `sys.stderr` are
    `None` (checked on Windows 11 with Python 3.12).
-   A test starts the real command under `pythonw` with `--log-file`, waits
    for a run in the log, and stops it with `ifthendo stop`: exit code 0, the
    start, stop request, and `stopped` lines in the file.
-   The script was parsed and run with `-WhatIf` only. No task was registered,
    so its settings, the restart after a failure, and the start at logon were
    not tested.

## Consequences

-   An error before the log file is open, such as a wrong argument, is seen
    only as the task's result code in Task Scheduler.
-   Rotation fails while another program holds the log file open; the file
    then grows until the next start.
-   The task's "End", logging off, and a shutdown still kill the process; a
    cut-off run is `interrupted` ([ADR-006](006-run-semantics.md)).
-   The task runs only while the owner is logged in.
