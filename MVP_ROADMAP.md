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
| 3 Schedule | **Next** | `serve`, clock, orderly stop |
| 4 Folders | Planned | New files, start with Windows: **MVP** |
| 5 Reliability | Planned | Retries, outbox |

## Phase 2: remaining check

-   Send one real Telegram message. It needs the owner's bot token in `.env`.
    Postponed by the owner; Phase 3 starts meanwhile.

## Next phase: Phase 3 --- Schedule

Goal: `ifthendo serve` runs scheduled scenarios while it is open. Rules for
schedules, catch-up, and leftover runs:
[ADR-011](docs/adr/011-schedule-rules-for-serve.md).

Steps, each with its tests:

1.  **Schedule times** (done). A pure domain function gives the next due time for
    `every` and `daily`, with the daylight saving rules. `catch_up` joins the
    format and `validate`.
2.  **Storage** (done). A table of handled events, unique per scenario and
    key, also gives the last handled `daily` due time
    ([ADR-012](docs/adr/012-handled-events.md)). Pattern: idempotency.
3.  **Start and loop** (done). At start: `running` becomes `interrupted`,
    `pending` runs execute, catch-up runs; then the schedule loop. Fake-clock
    tests for sleep, a daylight saving change, and a repeated event. Time zone
    and waits: [ADR-013](docs/adr/013-service-clock.md).
4.  **`ifthendo serve`** (done). Takes the lock; Ctrl+C or Ctrl+Break
    finishes the current run and starts no new one, a second one stops at
    once. A test stops a real process during a run. How a service started at
    login is stopped is decided in Phase 4.

Remaining check by the owner: run `ifthendo serve` on real scenarios and put
the computer to sleep once while it runs.

Exit criteria:
-   tests with a fake clock cover sleep, a daylight saving change, and a
    repeated event;
-   the service is started by hand and stops without losing a run's result.

Pattern: idempotency.

## Later phases

Planned in detail when they become the next phase.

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

-   Phase 4: how a service started at login is stopped in order: Task
    Scheduler's "End" kills it at once.
-   Phase 4: which facts form the event key of a file, so that a changed file
    is or is not a new event.
