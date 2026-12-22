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

Network drives and cloud folders were not tested.

Added in Phase 4: on Windows the folder listing (`DirEntry.stat()`) kept size 0
and the first modification time while another process wrote 600 KB without
flushing; only `os.stat` saw the file grow. The two-scan rule therefore needs
one `os.stat` per matching file. Its cost, same computer, 10 scans each:

| Files | Median with `os.stat` | Maximum |
|---|---|---|
| 100 | 0.44 ms | 0.53 ms |
| 1,000 | 5.12 ms | 7.41 ms |
| 10,000 | 52.89 ms | 69.70 ms |

A test now has another process write a file in pieces and checks that no two
scans agree while it writes (Windows 11 and Linux).

## Consequences

-   A reaction takes up to a few seconds.
-   A file created and deleted between two scans is never seen.
-   A writer that pauses for longer than one interval can look finished. The
    two-scan rule lowers this risk but does not remove it.
