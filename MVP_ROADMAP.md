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

## Next phase: Phase 3 --- Schedule

Goal: `ifthendo serve` runs scheduled scenarios while it is open. Steps are
planned after the owner's choices on the Phase 3 open items.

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

-   Phase 3: how a scenario asks for one catch-up run
    ([ADR-006](docs/adr/006-run-semantics.md)).
-   Phase 3: `ifthendo run` while the service is running: refuse, or hand the
    run over ([ADR-010](docs/adr/010-one-running-process.md)).
-   Phase 3: what happens to a run left in `pending` by a crash before its first
    action. Today it stays there; ADR-006 allows executing it.
-   Phase 3: what `daily` does when the clock changes for daylight saving.
-   Phase 4: which facts form the event key of a file, so that a changed file
    is or is not a new event.
