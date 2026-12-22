# ADR-011: Schedule rules and leftover runs in `serve`

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 3

## Context

[ADR-004](004-schedule-format.md), [ADR-006](006-run-semantics.md), and
[ADR-010](010-one-running-process.md) left five questions for Phase 3:

-   how a scenario asks for one catch-up run;
-   what `ifthendo run` does while the service holds the lock;
-   what happens to a run left `pending` by a crash;
-   what `daily` does when the clock changes for daylight saving;
-   where `every` starts counting.

Alternatives:

-   **Catch-up with a time window** (`catch_up: 2h`): no outdated messages,
    but one more format to explain and test. A flag covers today's need.
-   **No catch-up yet:** nothing to build, but a computer that sleeps at the
    due time would never run a daily scenario.
-   **`run` hands the run to the service** through the database or a local
    socket: one command works always, but the service must poll or listen,
    and `run` returns before the result.
-   **Leave a `pending` run, or give it a final state `abandoned`:** the
    owner decides, but the run is lost or needs a new state and a migration,
    although no action had started.
-   **Skip a missing local time:** a simpler rule, but a daily scenario
    silently misses one day a year.
-   **`every` at fixed points** (multiples of the interval since 1970 UTC):
    the same due times after every restart, but `15m` would not start at
    the moment the service starts, and `2h` slots move against local time
    when the clock changes. The owner preferred times counted from start.
-   **`every` from the last handled due time:** stable keys, but the times
    depend on history and are hard to predict.

## Decision

-   **`every`** counts from the moment `serve` starts: due times are start
    plus one, two, three intervals, and so on. They are not kept across a
    restart.
-   **Catch-up.** A schedule may say `catch_up: true`. Without it, missed due
    times are skipped. With it:
    -   `daily`: when `serve` starts and at least one due time passed since
        the last one it handled, the scenario runs once, for the **latest**
        missed due time. On the first start there is no last handled time,
        so nothing counts as missed.
    -   `every`: the scenario runs once at start, because time passed while
        the service was off.
    -   Both: if several due times pass while the service runs, for example
        during sleep, the scenario runs once, for the latest of them.
-   **Event key** of a schedule: the scenario name and the due time.
-   **`run` while `serve` runs** is refused with a message, as today.
-   **A `pending` run** is executed by `serve` at start, oldest first, after
    `running` runs became `interrupted` and before any scheduled work.
    `ifthendo run` leaves it alone.
-   **Daylight saving for `daily`.** A local time that does not exist that day
    runs shifted by the gap (02:30 becomes 03:30). A local time that occurs
    twice runs only at its first occurrence. `every` counts elapsed time and
    does not depend on the clock change.

## Evidence

Nothing was tested or measured. Phase 3 tests each rule with a fake clock.

## Consequences

-   The service must remember the last handled due time of each `daily`
    scenario, also when the conditions did not hold and no run was stored.
-   Without `catch_up`, an `every` scenario on a computer restarted more often
    than its interval never runs. With it, each restart adds one run.
-   The key of an `every` run is unique within one service session; a
    restart starts new times, so the key does not stop a run after a restart.
-   After three days off, a `catch_up` scenario sends one late message. The
    event field `schedule.due` shows the original time.
-   A `pending` run can be old when the service starts. No action of it had
    started, so executing it is safe, but its message may be outdated.
-   To start a scenario by hand while the service runs, the service must be
    stopped first.
