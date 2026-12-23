# Roadmap and status

Finished phases are recorded in [PHASE_HISTORY.md](PHASE_HISTORY.md), and
unscheduled ideas in [Project_Backlog.md](Project_Backlog.md).

## Rules

-   One phase at a time. A phase is done when its exit criteria are met, not
    when its task list is empty.
-   Each phase introduces only the patterns it needs.

## Current state

| Phase | Status | Result |
|---|---|---|
| 0 Foundation | Done | Package, tooling, import rules, documents |
| 1 Scenarios | Done | Format, conditions, `validate` |
| 2 Manual run | Done except a real Telegram message | `run`, HTTP and Telegram actions, history |
| 3 Schedule | Done except a real sleep | `serve`, clock, orderly stop |
| 4 Folders | **Next** | New files, start with Windows: **MVP** |
| 5 Reliability | Planned | Retries, outbox |

## Remaining checks by the owner

-   Phase 2: send one real Telegram message. It needs the bot token in `.env`.
-   Phase 3: run `ifthendo serve` on real scenarios and put the computer to
    sleep once while it runs.
-   Phase 4: register the login task with `scripts\login_task.ps1`, log off
    and on, and check that `data\ifthendo.log` shows the start.

## Next phase: Phase 4 --- Folders (MVP)

Goal: `ifthendo serve` also starts scenarios for new files in a folder
([ADR-005](docs/adr/005-folder-polling.md)), and starts at Windows login.
The file key and the stop request:
[ADR-014](docs/adr/014-file-key-and-stop-request.md).

Steps, each with its tests:

1.  **Finding files** (done). A port and an adapter list a folder's files with size
    and modification time; a pure function applies the two-scan rule of
    ADR-005; the key is the path (ADR-014). A half-written file starts nothing.
2.  **Folders in `serve`** (done). The loop scans every 5 seconds; files that
    arrived while the service was off are handled at start; files present at a
    scenario's first scan are recorded as known
    ([ADR-015](docs/adr/015-first-scan-marker.md)).
3.  **`ifthendo stop`** (done) as in ADR-014. A test stops a real process this way.
4.  **Start at login** (done). `pythonw` from Task Scheduler, the log in a
    rotated file, and a script that registers the task
    ([ADR-016](docs/adr/016-start-at-login.md)).
5.  **7 days of real use** by the owner, without lost or repeated runs.

Exit criteria:
-   a half-written file does not start a run;
-   files that arrived while the service was off do;
-   the service starts at Windows login through Task Scheduler;
-   7 days of real use without lost or repeated runs in the history.

## Later phases

Planned in detail when they become the next phase.

-   **Phase 5 --- Reliability.** Exit: a crash at every step is tested.
    Patterns: retry with backoff, domain events, transactional outbox. Decide
    first whether the outbox needs its own table: stored `pending` runs
    already do much of its work.

Plugins, a webhook trigger, a web UI, and Saga flows wait until after Phase 5
and a real need.

## Open items

None at the moment.
