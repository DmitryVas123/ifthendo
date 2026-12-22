# Phase history

## Phase 0 --- Foundation (2026-12-22)

Delivered: package skeleton with `ifthendo --version`, Ruff, mypy (strict),
pytest, a GitHub Actions workflow, the import rules, the documents, and
ADR-001 to ADR-006.

| Exit criterion | Result |
|---|---|
| A clean clone passes the four checks on Windows | @WIN@ |
| The same on Linux | @LIN@ |
| A forbidden import fails the tests | Met: the checker is tested on invented violations |
| The workflow passes in GitHub Actions | **Open:** nothing has been pushed |
