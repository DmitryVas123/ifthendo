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
| 0 Foundation | Done except the GitHub Actions run | Package, tooling, import rules, documents |
| 1 Scenarios | **Next** | Format, conditions, `validate` |
| 2 Manual run | Planned | `run`, HTTP and Telegram actions, history |
| 3 Schedule | Planned | `serve`, clock, orderly stop |
| 4 Folders | Planned | New files, start with Windows: **MVP** |
| 5 Reliability | Planned | Retries, outbox |

## Phase 0: remaining exit criterion

-   The four checks pass in GitHub Actions on Windows and Ubuntu. This needs a
    push, which needs the owner's approval. Local results:
    [PHASE_HISTORY.md](PHASE_HISTORY.md).

## Next phase: Phase 1 --- Scenarios

Goal: read a scenario file, check it, and explain mistakes. Nothing runs yet.

-   **1.1** Domain types for scenario, event, and conditions; evaluating
    conditions against an event.
-   **1.2** Text templates that insert known event fields only.
-   **1.3** YAML adapter: safe parsing, Pydantic models, conversion to domain
    types. Adds PyYAML and Pydantic.
-   **1.4** `ifthendo validate PATH`.

Exit criteria:
-   the example in [DATA_MODEL.md](DATA_MODEL.md) is valid;
-   every error names the file and the field;
-   tests show that YAML tags that build Python objects, and templates that
    reach for attributes, are refused;
-   `domain` has no third-party import.

Pattern: ports and adapters.

## Later phases

Planned in detail when they become the next phase.

-   **Phase 2 --- Manual run.** Exit: a run is visible after a restart; a
    process killed during an action leaves `interrupted`; no secret appears in
    the database or logs. Pattern: state machine.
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
-   Phase 3: what `daily` does when the clock changes for daylight saving.
-   Phase 4: which facts form the event key of a file, so that a changed file
    is or is not a new event.
-   No licence is chosen. Needed before the repository becomes public.
