# Architecture decision records

| ADR | Decision | Phase | Status |
|---|---|---|---|
| [001](001-modular-monolith.md) | Modular monolith in layers, with an allow-list for imports | 0 | Accepted |
| [002](002-scenario-format.md) | YAML with the type as key, structured conditions, field-only templates | 1 | Accepted |
| [003](003-sqlite-persistence.md) | `sqlite3` from the standard library, numbered SQL migrations | 2 | Accepted |
| [004](004-schedule-format.md) | Own `every` and `daily` schedules, no cron | 3 | Accepted |
| [005](005-folder-polling.md) | Poll folders; a file counts when two scans agree | 4 | Accepted |
| [006](006-run-semantics.md) | No automatic repeat of an interrupted run; missed schedules are skipped | 2--4 | Accepted |
| [007](007-strict-scenario-files.md) | PyYAML with a strict loader: fewer guesses, no aliases, no repeated keys | 1 | Accepted |
| [008](008-settings-and-secrets.md) | Own `.env` reader, `data/` folder, secrets by name only | 2 | Accepted |
| [009](009-http-with-httpx.md) | httpx, one attempt, no redirects, errors without addresses | 2 | Accepted |
| [010](010-one-running-process.md) | One process runs scenarios, guarded by a lock the system releases | 2 | Accepted |
| [011](011-schedule-rules-for-serve.md) | `every` from service start, catch-up flag, `run` refused during `serve`, leftover `pending` runs executed, daylight saving shifts | 3 | Accepted |
| [012](012-handled-events.md) | One table of handled events, unique per scenario and key, stored with the run in one transaction | 3 | Accepted |
| [013](013-service-clock.md) | Local zone from tzlocal and tzdata; waits of at most 60 s; 5 minutes late counts as missed | 3 | Accepted |
| [014](014-file-key-and-stop-request.md) | A file's event key is its path; `ifthendo stop` writes a stop request the service checks | 4 | Accepted |
| [015](015-first-scan-marker.md) | The first scan of a folder is a handled event, written with the files present then; scans every 5 s | 4 | Accepted |
| [016](016-start-at-login.md) | At login, `serve` runs hidden from Task Scheduler (`pythonw`) and logs to a rotated file | 4 | Accepted |
| [017](017-retry-not-sent.md) | An action is tried again, after 5, 15, and 30 s, only if nothing was sent | 4 | Accepted |

"Phase" is the phase that builds the decision. "Accepted" means decided, not
implemented.

## Writing a record

-   Next free number, file `NNN-short-title.md`, title `ADR-NNN: ...`, then
    **Status**, **Date**, **Phase**.
-   Sections: Context, Decision, Evidence, Consequences.
-   Name at least one real alternative and why it lost.
-   Evidence contains only what was tested or measured. If nothing was, say so.
-   A reversed decision gets a new record that supersedes the old one.
-   Add a row above. `tests/test_docs.py` checks the format and the index.
