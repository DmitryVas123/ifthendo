# Phase history

## Phase 0 --- Foundation (2026-12-22)

Delivered: package skeleton with `ifthendo --version`, Ruff, mypy (strict),
pytest, a GitHub Actions workflow, the import rules, the documents, and
ADR-001 to ADR-006.

| Exit criterion | Result |
|---|---|
| A clean clone passes the four checks on Windows | Met: Windows 11, Python 3.12.10, 46 tests |
| The same on Linux | Met: `python:3.12-slim` container, Python 3.12.16, 46 tests |
| A forbidden import fails the tests | Met: the checker is tested on invented violations |
| The workflow passes in GitHub Actions | **Open:** nothing has been pushed |
