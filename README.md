# ifthendo

Small, local-first automation for one person: when something happens, check
a condition, do something. For example, send a Telegram message when a new GPX
file appears in a folder.

It is a personal alternative to n8n or Zapier that runs on your own computer,
and a project for learning software architecture. Why and for whom:
[PROJECT_VISION.md](PROJECT_VISION.md).

**Status:** scenarios can be checked and run by hand. Triggers do not work yet. What comes next: [MVP_ROADMAP.md](MVP_ROADMAP.md).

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
.venv\Scripts\ifthendo run data\scenarios\new-gpx.yaml --file C:\hikes\a.gpx --dry-run
.venv\Scripts\ifthendo run data\scenarios\new-gpx.yaml --file C:\hikes\a.gpx
.venv\Scripts\ifthendo serve data\scenarios
.venv\Scripts\ifthendo stop
.venv\Scripts\ifthendo runs
.venv\Scripts\ifthendo runs 1
```

Run the commands in the project folder: `.env` and `data` are looked up in the
current folder. For Telegram, copy `.env.example` to `.env` and follow it.

`validate` takes one file or a folder and names the file and field of each
mistake. `run --file` tells a `file_created` scenario which file to see; a
`schedule` scenario runs as if it were due now. `--dry-run` shows the actions and
sends nothing. `runs` shows the history. An action that cannot connect is tried
again for up to about 90 seconds ([ADR-017](docs/adr/017-retry-not-sent.md)).

`serve` runs the `schedule` and `file_created` scenarios of a folder until it
is stopped; it starts nothing while a file has problems. Watched folders are
scanned every 5 seconds. Files already there at a scenario's first scan start
nothing; files that arrive later, also while `serve` is off, start one run
each, once they stop changing. A file re-created under the same name starts
nothing ([ADR-014](docs/adr/014-file-key-and-stop-request.md)). Ctrl+C (or Ctrl+Break) lets the
current run finish and then stops; a second one stops at once, and the cut-off
run is marked `interrupted`. `ifthendo stop`, from another window in the same
folder, stops in order like the first Ctrl+C and waits up to 60 seconds for
the service to end. While `serve` runs, `run` is refused. Rules for
missed times and daylight saving: [ADR-011](docs/adr/011-schedule-rules-for-serve.md).

### Start at login

`serve` can start hidden at every logon and write its messages to
`data\ifthendo.log` ([ADR-016](docs/adr/016-start-at-login.md)):

``` powershell
.\scripts\login_task.ps1 -Scenarios data\scenarios   # register, or replace
Start-ScheduledTask -TaskName 'ifthendo serve'        # start now
Get-Content data\ifthendo.log -Tail 20               # what it did
.venv\Scripts\ifthendo stop                          # stop in order
.\scripts\login_task.ps1 -Remove                    # delete the task
```

If it does not start, Task Scheduler shows the task's last result: 1 means a
scenario has problems (they are in the log), 2 wrong use.

Exit codes: 0 done (also `serve` after Ctrl+C, and `stop` when nothing runs),
1 problems in a scenario, a failed run, or a service still running after
`stop` waited, 2 wrong use, 130 stopped with Ctrl+C (`serve`: with the second). How to write a scenario: [DATA_MODEL.md](DATA_MODEL.md) §2.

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
