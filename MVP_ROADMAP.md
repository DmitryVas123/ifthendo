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

## Next phase: Phase 4 --- Folders (MVP)

Goal: `ifthendo serve` also starts scenarios for new files in a folder
([ADR-005](docs/adr/005-folder-polling.md)), and starts at Windows login.
Steps are planned after the owner's choices on the Phase 4 open items.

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

-   Phase 4: how a service started at login is stopped in order: Task
    Scheduler's "End" kills it at once.
-   Phase 4: which facts form the event key of a file, so that a changed file
    is or is not a new event.
