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
| 2 Manual run | **Next** | `run`, HTTP and Telegram actions, history |
| 3 Schedule | Planned | `serve`, clock, orderly stop |
| 4 Folders | Planned | New files, start with Windows: **MVP** |
| 5 Reliability | Planned | Retries, outbox |

## Next phase: Phase 2 --- Manual run

Goal: run one scenario by hand for real, and see afterwards what happened.
`run`, `--dry-run`, the HTTP and Telegram actions, and the run history in
SQLite. Steps are planned after the owner's choices on the Phase 2 open items.

Exit criteria:
-   a run is visible after a restart;
-   a process killed during an action leaves `interrupted`;
-   no secret appears in the database or logs.

Pattern: state machine.

## Later phases

Planned in detail when they become the next phase.

-   **Phase 3 --- Schedule.** Exit: tests with a fake clock cover sleep, a
    daylight saving change, and a repeated event; the service is started by
    hand and stops without losing a run's result. Pattern: idempotency.
-   **Phase 4 --- Folders (MVP).** Exit: a half-written file does not start a
    run; files that arrived while the service was off do; the service starts
    at Windows login through Task Scheduler; 7 days of real use without lost
    or repeated runs in the history.
-   **Phase 5 --- Reliability.** Exit: a crash at every step is tested.
    Patterns: retry with backoff, domain events, transactional outbox. Decide
    first whether the outbox needs its own table: stored `pending` runs
    already do much of its work.

Plugins, a webhook trigger, a web UI, and Saga flows wait until after Phase 5
and a real need.

## Open items

-   Phase 2: HTTP client (standard library or httpx), how `.env` is read, and
    where the data directory lives.
-   Phase 2: how a request header refers to a secret without containing it.
-   Phase 3: how a scenario asks for one catch-up run
    ([ADR-006](docs/adr/006-run-semantics.md)), and the format of
    `schedule.due`.
-   Phase 3: what `daily` does when the clock changes for daylight saving.
-   Phase 4: which facts form the event key of a file, so that a changed file
    is or is not a new event.
