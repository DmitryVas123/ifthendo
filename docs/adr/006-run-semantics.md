# ADR-006: What happens after a crash, sleep, or restart

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 2 to 4

## Context

A process can stop between sending a message and recording the result. After
that, nobody on this side knows whether the message arrived. The computer is
also often asleep or off when a schedule is due.

Alternatives:

-   **Repeat an interrupted run automatically:** nothing is lost, but messages
    can arrive twice, and an HTTP request may be harmful when repeated.
-   **Catch up every missed schedule:** complete, but a morning start would
    send a pile of outdated messages.

## Decision

-   A run is stored before its first action. At start, a run still `running`
    becomes `interrupted` and is **not** repeated automatically.
-   A run still `pending` has started no action, so it is safe to execute.
-   A missed schedule is skipped. A scenario can ask for one catch-up run.
-   Each event has a key, and a scenario gets at most one run per key.
-   Files that arrived while the service was off are handled
    ([ADR-005](005-folder-polling.md)).

## Evidence

Nothing was tested or measured. Phase 2 tests the crash, and Phase 3 the
repeated key and the missed schedule.

## Consequences

-   A message can be lost after a crash. The history shows it as
    `interrupted`, and the owner decides.
-   The key prevents a second *run*. It does not prove that an external
    service received something exactly once.
-   Automatic retries in Phase 5 need a new decision about which failures are
    safe to repeat.
