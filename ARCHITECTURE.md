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
| `adapters.<name>` | One external thing each: YAML, SQLite, HTTP, Telegram, clock, folders | `domain`, `application`; never another adapter | `yaml_files` |
| `bootstrap` | The only place where adapters are connected to the core | `domain`, `application`, all adapters | yes |
| `cli` | Arguments and output | `domain`, `application`, `bootstrap` | yes |

`tests/test_architecture.py` enforces this. Its `RULES` table is the full
allow-list, including standard library modules and third-party packages:

-   everything not listed is forbidden, and a package without a row fails;
-   `domain` and `application` may not call the clock (`now()`, `today()`),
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

## 3. Path of one event (planned)

Built in Phases 2 to 4. Today only `validate` exists: `cli` asks `bootstrap` for
a scenario source, the YAML adapter checks the form of each file, and the use
case adds the domain's check of fields and types.

``` mermaid
flowchart TD
    T["Trigger adapter: new file, time reached"] --> E["Event with a unique key"]
    E --> M["Match scenarios, check conditions"]
    M --> P["Store run: pending"]
    P -->|"key already stored"| X["Skip"]
    P --> R["Store run: running"]
    R --> A["Execute action through a port"]
    A --> S["Store run: succeeded or failed"]
```

Run states and what the key does and does not guarantee:
[DATA_MODEL.md](DATA_MODEL.md) and
[ADR-006](docs/adr/006-run-semantics.md).

## 4. Source tree

``` text
ifthendo/
├── src/ifthendo/
│   ├── __init__.py            # version (its only place)
│   ├── __main__.py            # python -m ifthendo
│   ├── bootstrap.py           # connects adapters to the core
│   ├── domain/
│   │   ├── event.py           # Event, fields of each trigger type
│   │   ├── condition.py       # operators, Condition.holds
│   │   ├── template.py        # texts with event fields
│   │   └── scenario.py        # Scenario, find_problems
│   ├── application/
│   │   ├── ports.py           # ScenarioSource
│   │   └── validate.py        # use case: check scenarios
│   ├── adapters/yaml_files/
│   │   ├── strict_yaml.py     # text -> plain data (ADR-007)
│   │   ├── models.py          # Pydantic models -> domain types
│   │   └── source.py          # files and folders, readable problems
│   └── cli/                   # argument parsing, output, exit codes
├── tests/
│   ├── test_architecture.py   # import rules (§2), and tests of the checker
│   ├── unit/                  # domain and use cases, with fakes
│   ├── integration/           # YAML files, command line
│   └── test_docs.py           # links work, decision records are complete
├── scripts/
│   └── measure_io.py          # evidence for ADR-003 and ADR-005
└── docs/adr/                  # decision records
```

## 5. Decisions

All records: [docs/adr/README.md](docs/adr/README.md).
