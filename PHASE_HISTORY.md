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
| The workflow passes in GitHub Actions | Met: [run 51065758364](https://github.com/DmitryVas123/ifthendo/actions/runs/51065758364) |

## Phase 1 --- Scenarios (2026-12-22)

Delivered: domain types, conditions, and templates; the YAML adapter with a
strict loader (ADR-007); `ifthendo validate`. Added PyYAML and Pydantic.

| Exit criterion | Result |
|---|---|
| The example in DATA_MODEL.md is valid | Met: a test reads the examples from the document |
| Every error names the file and the field | Met for scenario mistakes; a YAML syntax error names the line instead |
| Object-building YAML tags and attribute templates are refused | Met: tested |
| `domain` has no third-party import | Met: architecture test |

Trying the command by hand found that a wrong value was reported once per
allowed type, with Pydantic's internal names. The tests had missed it; they
cover it now.
