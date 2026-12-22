# Data model

Authoritative for names, the scenario format, run states, and tables.
The scenario format is implemented (Phase 1). Run states and the database are
decided but not built; each section names its phase.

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
| `schedule` | exactly one of `every` (`15m`, `2h`) and `daily` (`07:30`) | `schedule.due` (text) |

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
| `http_request` | `url`; `method`: `GET` (default), `POST`, `PUT`, `PATCH`, `DELETE`; `json`: one level of names with text, numbers, or true/false; not with `GET` | values in `json`, never `url` |

Request headers are not supported yet, because they usually hold secrets
(open item in [MVP_ROADMAP.md](MVP_ROADMAP.md)).

### Windows paths

Write `C:/hikes` or `'C:\hikes'`. In double quotes, YAML treats `\` as the
start of an escape.

## 3. Run states (Phase 2)

Reasons: [ADR-006](docs/adr/006-run-semantics.md).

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
| `running` | Actions started. |
| `succeeded` | Every action reported success. |
| `failed` | An action reported an error; later actions did not start. |
| `interrupted` | The process stopped during the run. Whether the action took effect is **unknown**. |

## 4. Database (Phase 2)

SQLite with numbered migrations
([ADR-003](docs/adr/003-sqlite-persistence.md)). Tables are designed in
Phase 2.
