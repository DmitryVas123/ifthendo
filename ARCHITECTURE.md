# Architecture

## 1. Style

A **modular monolith**: one Python package, one process, asyncio
([ADR-001](docs/adr/001-modular-monolith.md)). The core knows nothing about
Telegram, HTTP, SQLite, the file system, or the clock. It describes what it
needs as [ports](src/ifthendo/application/ports.py), and adapters provide it.

## 2. Packages and allowed imports

| Package | Role | May import from the project | Exists |
|---|---|---|---|
| `domain` | Scenario, event, conditions, run states; pure | nothing | yes |
| `application` | Use cases, and the ports they need (`Protocol`) | `domain` | yes |
| `adapters.<name>` | One external thing each: scenario files, SQLite, HTTP, `.env`, clock, files | `domain`, `application`; never another adapter | yes |
| `bootstrap` | The only place where adapters are connected to the core | `domain`, `application`, all adapters | yes |
| `cli` | Arguments and output | `domain`, `application`, `bootstrap` | yes |

`tests/test_architecture.py` enforces this. Its `RULES` table is the full
allow-list, including standard library modules and third-party packages:

-   everything not listed is forbidden, and a package without a row fails;
-   `domain` and `application` may not call the real clock (`datetime.now()`, `date.today()`),
    `open()`, `input()`, or `print()`;
-   no package may call `eval()`, `exec()`, `compile()`, or `__import__()`;
-   relative imports are not used.

**Limit:** the test reads source code. It finds imports and direct calls, not
a clock or file handle passed around under another name.

``` mermaid
flowchart TD
    CLI["cli"] --> Boot["bootstrap"]
    CLI --> App["application (use cases, ports)"]
    Boot --> App
    Boot --> Adapters["adapters.*"]
    Adapters --> App
    Adapters --> Domain["domain"]
    App --> Domain
```

Arrows are imports. At run time the core calls the adapters, but only through
ports it defines itself.

## 3. Path of one event

Today `ifthendo run` creates the event by hand. Triggers and the event key follow
in Phases 3 and 4.

``` mermaid
flowchart TD
    T["ifthendo run (later: a trigger adapter)"] --> E["Event"]
    E --> M["Match scenarios, check conditions"]
    M --> P["Store run: pending"]
    M -->|"do not hold"| X["Nothing stored"]
    P --> R["Store run: running"]
    R --> A["Execute action through a port"]
    A --> S["Store run: succeeded or failed"]
```

Secrets take another path: the core sees only their names, and the HTTP adapter
gets the values from `bootstrap`.

Run states and what they guarantee:
[DATA_MODEL.md](DATA_MODEL.md) and
[ADR-006](docs/adr/006-run-semantics.md).

## 4. Source tree

``` text
ifthendo/
├── src/ifthendo/
│   ├── __init__.py            # version (its only place)
│   ├── __main__.py            # python -m ifthendo
│   ├── bootstrap.py           # settings; connects adapters to the core
│   ├── domain/
│   │   ├── event.py           # Event, fields of each trigger type
│   │   ├── condition.py       # operators, Condition.holds
│   │   ├── template.py        # texts with event fields
│   │   ├── scenario.py        # Scenario, Action.render, find_problems
│   │   ├── run.py             # Run and its state machine
│   │   ├── folder.py          # files seen in a scan, the two-scan rule
│   │   └── schedule.py        # due times of every and daily, event keys
│   ├── application/
│   │   ├── ports.py           # ScenarioSource, ActionExecutor, RunStore, Folders, Clock
│   │   ├── validate.py        # use case: check scenarios
│   │   ├── execute.py         # use cases: run a scenario, resume or mark leftover runs
│   │   └── serve.py           # use case: schedules, catch-up, folder scans, the loop
│   ├── adapters/
│   │   ├── yaml_files/        # strict_yaml (ADR-007), models (Pydantic), source
│   │   ├── http_actions/      # client (safe errors, ADR-009), http_request, telegram
│   │   ├── sqlite/            # migrations, store, exclusive_lock (ADR-010)
│   │   ├── env_file.py        # NAME=value lines (ADR-008)
│   │   ├── local_files.py     # the event for a file; folder scans (ADR-005)
│   │   └── system_clock.py    # local zone through tzlocal (ADR-013)
│   └── cli/                   # commands and exit codes; output.py: text for people;
│                              # stopping.py: Ctrl+C, Ctrl+Break, ifthendo stop
├── tests/
│   ├── conftest.py            # no network, real secrets, or real data in tests
│   ├── fakes.py               # fake clock, store, and executor
│   ├── test_architecture.py   # import rules (§2), and tests of the checker
│   ├── unit/                  # domain and use cases, with fakes
│   ├── integration/           # adapters, a killed process, the commands
│   └── test_docs.py           # links work, decision records are complete
├── scripts/
│   ├── login_task.ps1         # Task Scheduler task for serve (ADR-016)
│   └── measure_io.py          # evidence for ADR-003 and ADR-005
└── docs/adr/                  # decision records
```

## 5. Decisions

All records: [docs/adr/README.md](docs/adr/README.md).
