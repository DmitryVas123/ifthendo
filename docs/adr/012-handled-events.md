# ADR-012: A table of handled events

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 3

## Context

[ADR-006](006-run-semantics.md) promises at most one run per scenario and
event key. [ADR-011](011-schedule-rules-for-serve.md) needs the last handled
`daily` due time, also when the conditions did not hold and no run was stored.
Phase 4 has the same need: a file whose conditions fail must not be checked
again at every scan.

Alternative:

-   **An `event_key` column in `runs` with a unique index, and a separate
    `schedule_marks` table** with the last due time per scenario: small, but two
    mechanisms that must agree, and Phase 4 would need a third for files
    without a run.

## Decision

-   A table `handled_events` has one row per scenario and event key, with or
    without a run. The pair is unique in the database.
-   The row and its run are stored in one transaction: both, or neither.
-   A key the scenario already handled stores nothing, and the caller learns
    that it is a repeat.
-   The key of a schedule event is its due time in UTC, to the second. A run
    started by hand with `ifthendo run` has no key and is never refused.

## Evidence

Nothing was measured. Tests check the unique pair, the shared transaction
with a failure forced inside it, and the upgrade of a database with runs.

## Consequences

-   The table grows by one row per event: `every: 15m` gives about 35,000 rows
    a year. Removing old rows waits until it matters.
-   The key belongs to the scenario's name. A renamed scenario starts with no
    handled events.
-   The guarantee covers runs, not deliveries: a stored run can still be
    `interrupted` ([ADR-006](006-run-semantics.md)).
