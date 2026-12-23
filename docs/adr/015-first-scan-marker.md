# ADR-015: The first scan of a folder is a handled event

-   **Status:** Accepted
-   **Date:** 2026-12-23
-   **Phase:** 4

## Context

[ADR-005](005-folder-polling.md) records the files present at a scenario's
first scan as known, and handles files that arrived while the service was off.
For that the service must remember that the first scan happened, also for an
empty folder, where it leaves no row of a file behind. Otherwise every start
would look like the first one, and files that arrived meanwhile would be
recorded as known without a run.

Alternatives:

-   **A table `watched_folders`** with the time of the first scan: explicit,
    but a migration and a second place that must agree with the handled
    events, which is why the alternative in [ADR-012](012-handled-events.md)
    lost.
-   **No memory:** every start records the present files as known. No code,
    but files that arrived while the service was off never start a run.

## Decision

-   The first scan writes one row into `handled_events` with the key
    `first-scan:<folder>|<pattern>`, as written in the scenario, and no run.
    The rows of the files present then are written in the same transaction.
-   A scenario without this row has its first scan at the next successful
    scan. A folder that cannot be read leaves no row.
-   While the service runs, it scans folders every 5 seconds.

## Evidence

Nothing was measured. Tests cover an empty first folder, a restart with files
that arrived meanwhile, and a folder that appears later.

## Consequences

-   A path never starts with `first-scan:`, so the marker cannot be mistaken
    for a file.
-   A change of the folder or the pattern in a scenario, even only in spelling
    such as `~/hikes` to `C:/Users/me/hikes`, gives a new first scan: the files
    present then start nothing.
-   A new file starts a run 5 to 10 seconds after it is complete.
