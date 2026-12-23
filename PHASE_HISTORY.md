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

## Phase 2 --- Manual run (2026-12-22)

Delivered: `run`, `--dry-run`, and `runs`; the HTTP and Telegram actions; the
history in SQLite; secrets by name (ADR-008 to ADR-010). Added httpx.

| Exit criterion | Result |
|---|---|
| A run is visible after a restart | Met: tested, and tried with the command |
| A process killed during an action leaves `interrupted` | Met: tested with a real second process, and tried by hand |
| No secret in the database or logs | Met for secrets in `.env`: tests search the output, log, and data folder |

Checked later, on 2026-12-23: a real Telegram message arrived.

The architecture test had forbidden every method called `now()`, including the
clock port. It now forbids only `datetime` and `date`.

## Phase 3 --- Schedule (2026-12-23)

Delivered: due times for `every` and `daily` with the daylight saving rules,
`catch_up`, the table of handled events, the service loop, and
`ifthendo serve` with an orderly stop (ADR-011 to ADR-013). Added tzlocal and
tzdata.

| Exit criterion | Result |
|---|---|
| Fake-clock tests cover sleep, a daylight saving change, and a repeated event | Met: both 2026 clock changes in Europe/Berlin, a jump over a sleep, restarts, and a clock set back |
| The service is started by hand and stops without losing a run's result | Met: a test stops a real process during a run (Windows and Linux), and the command was tried with Ctrl+Break |

Checked later, on 2026-12-23: the computer slept for 15 minutes while `serve`
ran a schedule of every 2 minutes. After waking there was one run for the
latest missed time, and nothing was repeated. That run could not connect, and
its message was lost; so was one 2 minutes later.

The real-process test found that `serve` announced itself before its Ctrl+C
handler was installed. CI found two problems that Windows hid: mypy checked
Windows-only names on Linux, and on Linux a second Ctrl+C could be lost
(about 1 run in 15). It now uses `loop.add_signal_handler` there.
