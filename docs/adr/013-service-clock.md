# ADR-013: The service's time zone and waits

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 3

## Context

`daily` is in the computer's time zone, with its daylight saving rules
([ADR-011](011-schedule-rules-for-serve.md)). The clock of Phase 2 gave a fixed
offset, such as +01:00, which is wrong after the next clock change. Windows has
no zone database for Python's `zoneinfo`.

The service also waits between due times. `asyncio.sleep` uses a monotonic
clock, and whether that clock counts time in sleep or hibernation depends on
the system, so a run after waking could come hours late.

Alternatives:

-   **Our own zone over `time.localtime` and `time.mktime`:** no dependency,
    but how Windows treats the missing and the repeated hour is not ours to
    test.
-   **A zone name in `.env`:** explicit, but wrong after a move until edited.
-   **Wait exactly until the next due time:** simplest, but late after sleep.
-   **Windows power notifications:** exact, but Windows-only `ctypes` code that
    is hard to test.

## Decision

-   The zone comes from `tzlocal`, which reads the computer's setting and
    gives an IANA name such as `Europe/Berlin`. Its rules come from `tzdata`.
    Both become runtime dependencies. The zone is read once, when the service
    starts.
-   The service waits until the next due time, but at most 60 seconds, and
    then reads the real clock again.
-   A due time more than 5 minutes late counts as missed: without
    `catch_up` it is skipped. Normal waits and runs stay well below that.
-   A `pending` run whose scenario is gone, or now has other actions, is not
    executed with the new actions: it fails with a reason.

## Evidence

`tzlocal` 5.4.5 returned `Europe/Berlin` on the owner's Windows 11. Tests use
a fake clock: they jump over a sleep and cross both clock changes of 2026.

## Consequences

-   Two more packages: `tzdata` is data only, `tzlocal` is small.
-   A change of the computer's zone takes effect at the next start.
-   The service wakes once a minute, and runs at most about a minute late after
    the computer wakes.
-   A run that takes longer than 5 minutes can make the next due time of
    another scenario count as missed.
