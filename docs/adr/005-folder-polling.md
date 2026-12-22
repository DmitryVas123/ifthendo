# ADR-005: Watch folders by polling

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 4

## Context

A new file in a folder starts a scenario. Files can also arrive while the
service is off, and a file can be seen before it is completely written.

Alternative: **file system notifications** (`watchdog`, `watchfiles`). They
react almost at once, but add a dependency, and they cannot report what
happened while the service was off. A scan at start would still be needed.

## Decision

-   Scan each watched folder every few seconds and compare with the files
    already known in the database.
-   A file counts as new when its size and modification time are equal in two
    scans in a row.
-   Files that arrived while the service was off are handled at the next start.
-   Files present when a scenario first runs are recorded as known and start
    nothing.

## Evidence

`scripts/measure_io.py` on the owner's Windows 11 computer, local disk, one
folder without subfolders, 20 scans each:

| Files | Median | Maximum |
|---|---|---|
| 100 | 0.12 ms | 0.24 ms |
| 1,000 | 0.98 ms | 1.37 ms |
| 10,000 | 10.57 ms | 18.98 ms |

Network drives, cloud folders, and the two-scan rule were not tested.

## Consequences

-   A reaction takes up to a few seconds.
-   A file created and deleted between two scans is never seen.
-   A writer that pauses for longer than one interval can look finished. The
    two-scan rule lowers this risk but does not remove it.
