# ADR-004: Own schedule format

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 3

## Context

Scenarios need to start at regular intervals or at a time of day. How missed
times are handled must be visible and testable
([ADR-006](006-run-semantics.md)).

Alternatives:

-   **Cron expressions through a library:** more powerful, but harder to read
    and one more dependency.
-   **APScheduler:** ready to use, but its own storage and rules for missed
    times would hide what this project wants to learn.

## Decision

-   Two forms: `every: 15m` and `daily: "07:30"` in the computer's time zone.
-   Calculating the next time is a pure function in the domain. The current
    time comes through a port.

## Evidence

Nothing was tested or measured.

## Consequences

-   Tests use a fake clock and never wait.
-   Weekdays and "first day of the month" cannot be written yet.
-   Daylight saving is ours to handle: a local time can be missing or occur
    twice. The rule is chosen in Phase 3.
