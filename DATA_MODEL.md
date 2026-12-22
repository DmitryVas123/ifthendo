# Data model

Authoritative for names, the scenario format, run states, and tables.
**Nothing here is implemented yet.** It records what was decided, and each
section names the phase that builds it.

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

## 2. Scenario format (Phase 1)

Reasons: [ADR-002](docs/adr/002-scenario-format.md).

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

The full list of fields, operators, and parameters is fixed in Phase 1.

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
