# ifthendo

Small, local-first automation for one person: when something happens, check
a condition, do something. For example, send a Telegram message when a new GPX
file appears in a folder.

It is a personal alternative to n8n or Zapier that runs on your own computer,
and a project for learning software architecture. Why and for whom:
[PROJECT_VISION.md](PROJECT_VISION.md).

**Status:** scenario files can be checked, but not run yet. What comes next: [MVP_ROADMAP.md](MVP_ROADMAP.md).

## Setup

Python 3.12 or newer. On Windows:

``` powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\ifthendo --version
```

On Linux or macOS use `python3.12 -m venv .venv` and `.venv/bin/`.

## Usage

``` powershell
.venv\Scripts\ifthendo validate data\scenarios
```

`validate` takes one file or a folder and names the file and field of each
mistake. Exit code: 0 all valid, 1 problems found, 2 path not readable. How to
write a scenario: [DATA_MODEL.md](DATA_MODEL.md) §2.

## Development

Run with the Python of the virtual environment:

``` powershell
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy
.venv\Scripts\python -m pytest
```

## Documents

| Document | Contents |
|---|---|
| [PROJECT_VISION.md](PROJECT_VISION.md) | Goals, principles, non-goals |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Packages, allowed imports, path of an event |
| [DATA_MODEL.md](DATA_MODEL.md) | Vocabulary, scenario format, run states, database |
| [MVP_ROADMAP.md](MVP_ROADMAP.md) | Current state, next phase, open items |
| [PHASE_HISTORY.md](PHASE_HISTORY.md) | Finished phases |
| [docs/adr/README.md](docs/adr/README.md) | Decisions and their reasons |
| [LEARNING.md](LEARNING.md) | Patterns, explained on this code |
| [CHANGELOG.md](CHANGELOG.md) | What changed |
| [Project_Backlog.md](Project_Backlog.md) | Unscheduled ideas |
| [CLAUDE.md](CLAUDE.md) | Rules for AI assistants |

## Licence

[MIT](LICENSE)
