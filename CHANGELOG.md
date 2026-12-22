# Changelog

## Unreleased

### Added

-   `ifthendo validate PATH` checks a scenario file or a folder of them.
-   The scenario format: triggers `file_created` and `schedule`, conditions,
    templates, and the actions `notify_telegram` and `http_request`. They can
    be checked, not run.
-   Package skeleton, `ifthendo --version`, and `python -m ifthendo`.
-   Checks: Ruff, mypy (strict), pytest, and a GitHub Actions workflow for
    Windows and Ubuntu.
-   Import rules enforced by a test.
-   MIT licence.
-   Project documents and ADR-001 to ADR-007.
