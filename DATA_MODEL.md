# Data model

Authoritative for names, the scenario format, run states, and tables.
Implemented so far: the scenario format, run states, the database, schedule
times, and folder scans. Events
are given by hand; triggers follow in Phases 3 and 4.

## 1. Vocabulary

| Term | Meaning |
|---|---|
| **Scenario** | One YAML file: a trigger, optional conditions, and actions. |
| **Trigger** | The part of a scenario that says which events start it (`when`). |
| **Event** | Something that happened: a new file, a time reached. Has a type, fields, and an event key. |
| **Event key** | Text that identifies one event. The same event always has the same key. |
| **Condition** | A comparison of one event field with a value (`if`). All must hold. |
| **Action** | One thing to do (`do`): a type and its parameters. |
| **Run** | One execution of one scenario for one event, kept in the history. |

An *event* comes from outside. A *domain event* (something the core reports,
such as "run failed") is a different idea and is not used before Phase 5.

## 2. Scenario format

Reasons: [ADR-002](docs/adr/002-scenario-format.md) and
[ADR-007](docs/adr/007-strict-scenario-files.md).

``` yaml
name: new-gpx-file
when:
  file_created: { path: ~/hikes, pattern: "*.gpx" }
if:
  - { field: file.size, op: gt, value: 1000 }
do:
  - notify_telegram: { text: "New track: {file.name}" }
```

-   `when` has exactly one trigger. Its key is the trigger type.
-   `if` may be missing.
-   Actions run in order and stop at the first failure.
-   `{file.name}` inserts a known event field. Nothing else is evaluated.

-   `{{` and `}}` write a brace.
-   `name` uses lowercase letters, digits, and single hyphens (at most 64
    characters), and is unique in a folder.
-   Unknown keys are errors. A file is UTF-8 and at most 64 KiB.

A second example, with a schedule and an HTTP request:

``` yaml
name: morning-ping
when:
  schedule: { daily: "07:30" }
do:
  - http_request:
      url: http://localhost:8123/hook
      method: POST
      json: { due: "{schedule.due}", source: ifthendo }
```

### Triggers and their event fields

| Trigger | Parameters | Event fields |
|---|---|---|
| `file_created` | `path`: a full path or `~/...`; `pattern`: for the file name, default `*` | `file.name`, `file.path` (text); `file.size` (number, bytes) |
| `schedule` | exactly one of `every` (`15m`, `2h`) and `daily` (`07:30`); `catch_up`: `true` or `false` (default) | `schedule.due` (text, local time: `2026-12-22 07:30`) |

`every` counts from the moment the service starts. `daily` is in the
computer's time zone: a time skipped by a clock change runs shifted by the gap,
and a time that occurs twice runs once. Missed times are skipped unless
`catch_up` is `true`; then one run catches up. Rules:
[ADR-011](docs/adr/011-schedule-rules-for-serve.md).

### Conditions

| Operator | Works with |
|---|---|
| `eq`, `ne` | text or number |
| `gt`, `ge`, `lt`, `le` | number |
| `contains` | text |

The value must have the type of the field. Text is compared exactly, including
upper and lower case.

### Actions

| Action | Parameters | May contain `{field}` |
|---|---|---|
| `notify_telegram` | `text` | `text` |
| `http_request` | `url`; `method`: `GET` (default), `POST`, `PUT`, `PATCH`, `DELETE`; `json`: one level of names with text, numbers, or true/false, not with `GET`; `headers`: text or `{ secret: NAME }` | values in `json` only |

An action succeeds with HTTP status 200 to 299. Redirects are not followed.

### Secrets

``` yaml
name: with-a-token
when:
  schedule: { every: 2h }
do:
  - http_request:
      url: https://example.org/api
      headers: { Authorization: { secret: MY_API_TOKEN } }
```

`.env` then has the whole header value: `MY_API_TOKEN=Bearer abc`. Names use
capital letters, digits, and `_`. `Authorization`, `Proxy-Authorization`, and
`Cookie` accept only a secret. `notify_telegram` always needs
`IFTHENDO_TELEGRAM_BOT_TOKEN` and `IFTHENDO_TELEGRAM_CHAT_ID`.
Reasons: [ADR-008](docs/adr/008-settings-and-secrets.md).

### Windows paths

Write `C:/hikes` or `'C:\hikes'`. In double quotes, YAML treats `\` as the
start of an escape.

## 3. Run states

Reasons: [ADR-006](docs/adr/006-run-semantics.md) and
[ADR-010](docs/adr/010-one-running-process.md).

``` mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running
    running --> succeeded
    running --> failed
    running --> interrupted
```

| State | Meaning |
|---|---|
| `pending` | Stored, no action started. |
| `running` | Actions started, or one waits for its next try ([ADR-017](docs/adr/017-retry-not-sent.md)). |
| `succeeded` | Every action reported success. |
| `failed` | An action reported an error; later actions did not start. The error says if a request may have arrived anyway. |
| `interrupted` | The process stopped during the run. Whether the action took effect is **unknown**. |

A run is stored only if the scenario's conditions hold.

## 4. Database

SQLite with numbered migrations
([ADR-003](docs/adr/003-sqlite-persistence.md)), in `ifthendo.db` in the data
folder. The authoritative schema is
[migrations.py](src/ifthendo/adapters/sqlite/migrations.py).

The data folder also holds `ifthendo.lock`, held by the one process that runs
scenarios ([ADR-010](docs/adr/010-one-running-process.md)), and, for a moment,
`ifthendo.stop`, a stop request for `serve`
([ADR-014](docs/adr/014-file-key-and-stop-request.md)). Started by
`scripts/login_task.ps1`, `serve` logs to `ifthendo.log` there
([ADR-016](docs/adr/016-start-at-login.md)).

### `runs`

| Column | Meaning |
|---|---|
| `id` | Number, never reused |
| `scenario` | Name at the time of the run |
| `event_type`, `event_fields` | The event; fields as JSON |
| `actions` | Action types in order, as JSON |
| `state` | See §3 |
| `actions_done` | How many actions finished. In a failed or interrupted run also the index of the action that did not. |
| `created_at`, `started_at`, `finished_at` | UTC, ISO 8601 |
| `error` | Short reason, without secrets |

Parameters, answers, and addresses are not stored. Event fields are: file names
and paths appear in the history.

### `handled_events`

One row per scenario and event key that was handled, whether the conditions
held or not ([ADR-012](docs/adr/012-handled-events.md)).

| Column | Meaning |
|---|---|
| `id` | Number, never reused; a higher one was handled later |
| `scenario`, `event_key` | Unique together |
| `handled_at` | UTC, ISO 8601 |
| `run_id` | The run, if the conditions held |

Event keys:

| Trigger | Key |
|---|---|
| `schedule` | The due time in UTC, to the second: `2026-12-22T06:30:00Z` |
| `file_created` | The full path, as the system compares it (without case on Windows): `c:\users\me\hikes\a.gpx`. Each path once ([ADR-014](docs/adr/014-file-key-and-stop-request.md)) |

A run started by hand with `ifthendo run` has no key and no row here. A row
with the key `first-scan:<folder>|<pattern>` and no run records that a
scenario's folder was scanned for the first time; the files present then have
rows without runs ([ADR-015](docs/adr/015-first-scan-marker.md)).
