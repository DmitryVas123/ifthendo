# Changelog

## Unreleased

### Added

-   Folder scans with size and modification time from `os.stat`, and the
    two-scan rule for complete files (ADR-005). Nothing uses them yet.
-   `ifthendo serve PATH` runs scheduled scenarios until Ctrl+C or Ctrl+Break;
    the first lets the current run finish, the second stops at once.
-   The service loop for schedules: leftover `pending` runs execute first,
    then catch-up, then due times with waits of at most a minute (ADR-011,
    ADR-013). No command starts it yet. The clock uses the computer's zone by
    name; added `tzlocal`, and `tzdata` became a runtime dependency.
-   The database records handled events (migration 2), so a scenario handles
    each event key once (ADR-012). Nothing uses it yet.
-   Schedules accept `catch_up`; due times for `every` and `daily` are
    calculated with the daylight saving rules of ADR-011. Nothing runs them
    yet. Added `tzdata` for tests.
-   `ifthendo run PATH [--file FILE] [--dry-run]` runs one scenario by hand.
-   `ifthendo runs [ID]` shows the run history, kept in SQLite.
-   Secrets from `.env` or the environment; headers use `{ secret: NAME }`.
-   `ifthendo validate PATH` checks a scenario file or a folder of them.
-   The scenario format: triggers `file_created` and `schedule`, conditions,
    templates, and the actions `notify_telegram` and `http_request`. The
    triggers can be checked, but do not start anything yet.
-   Package skeleton, `ifthendo --version`, and `python -m ifthendo`.
-   Checks: Ruff, mypy (strict), pytest, and a GitHub Actions workflow for
    Windows and Ubuntu.
-   Import rules enforced by a test.
-   MIT licence.
-   Project documents and ADR-001 to ADR-013.
