# Learning notes

One short entry per pattern, added when the code first uses it.

## Modular monolith with enforced boundaries (Phase 0)

-   **Problem here:** without boundaries, Telegram or SQLite details slowly
    spread through the code. Then the core cannot be tested without them.
-   **Idea:** one program, divided into packages with a fixed direction of
    imports. A test fails when an import goes the wrong way.
-   **Cost:** more packages than a small script needs, and an edit of the rule
    table for each new dependency.
-   **Simpler alternative:** one flat package and discipline. Enough for a
    script that is finished in a week.
-   **Watch out:** the test sees imports, not design. Code can follow every
    rule and still be in the wrong place.
-   **See:** [the rules](tests/test_architecture.py),
    [ADR-001](docs/adr/001-modular-monolith.md)

## Ports and adapters (Phase 1)

-   **Problem here:** the check "does this field exist?" has nothing to do with
    YAML, but could easily end up inside the YAML code and need files to test.
-   **Idea:** the core says what it needs (`ScenarioSource`: "give me the
    scenarios"). That is the port. The YAML adapter provides it. `bootstrap`
    connects the two.
-   **What it gave:** the use case is tested with a fake source of five lines,
    without files.
-   **Cost:** the scenario exists twice, as Pydantic models and as domain types,
    with a conversion between them. Following a call takes one more jump.
-   **Simpler alternative:** the use case calls the YAML functions directly.
    With one source and no network, that would still be fine today. It pays off
    with the ports of Phase 2: tests of a run need no Telegram, no database, and
    no waiting.
-   **See:** [the port](src/ifthendo/application/ports.py),
    [the adapter](src/ifthendo/adapters/yaml_files/source.py),
    [the test with the fake](tests/unit/test_validate.py),
    [ADR-001](docs/adr/001-modular-monolith.md)

## State machine for runs (Phase 2)

-   **Problem here:** a run can succeed, fail, or be cut off by a crash. With a
    few independent flags (`started`, `done`, `error`), impossible mixtures
    appear, such as "done" and "failed" together.
-   **Idea:** a run is in exactly one state, and one table lists the allowed
    steps. Every other step raises. The state is stored **before** and after each
    action, so a crash leaves a trace.
-   **What it gave:** `interrupted` is an honest answer: "we do not know". A
    program that writes only the result would show nothing at all.
-   **Cost:** several small database writes per run instead of one, and a method
    for each step.
-   **Simpler alternative:** write one line to a log file at the end. Enough if
    lost runs do not matter.
-   **Watch out:** the state describes what *we* know, not what happened at
    Telegram.
-   **See:** [the states](src/ifthendo/domain/run.py),
    [their use](src/ifthendo/application/execute.py),
    [the test that kills a process](tests/integration/test_sqlite.py),
    [ADR-006](docs/adr/006-run-semantics.md)

## Idempotency (Phase 3)

-   **Problem here:** after a restart, a sleep, or a catch-up, the service may
    see the same due time again. Without a guard, a message goes out twice.
-   **Idea:** every event has a key, and the database refuses a second row for
    the same scenario and key. Asking twice has the same effect as asking once.
    The row and the run are written in one transaction, so a crash cannot leave
    one without the other.
-   **Cost:** one row per event, forever for now, and every event path must
    produce a stable key.
-   **Simpler alternative:** keep the last due time in memory. It is forgotten
    at every restart, which is exactly when repeats happen.
-   **Watch out:** it prevents a second *run*, not a second *delivery*. A run
    that was `interrupted` may or may not have reached Telegram.
-   **See:** [the table](src/ifthendo/adapters/sqlite/migrations.py),
    [the store](src/ifthendo/adapters/sqlite/store.py),
    [the tests](tests/integration/test_sqlite.py),
    [ADR-012](docs/adr/012-handled-events.md)

## Retry with backoff (Phase 4)

-   **Problem here:** the network is often away for some seconds after waking,
    and a message that could not connect was lost.
-   **Idea:** try again after a wait, and wait longer each time (5, 15, 30
    seconds). A short outage costs little time, and a long one is not flooded
    with tries. Only failures that are safe to repeat are repeated: the error's
    type, `NotSentError`, says so.
-   **Cost:** a failure takes longer to show, and a waiting run delays the
    others.
-   **Simpler alternative:** fail at once and let the owner run it again.
    Enough while a person watches.
-   **Watch out:** "no answer" does not mean "not sent". Repeating it can send
    the message twice.
-   **See:** [the retry](src/ifthendo/application/execute.py),
    [the tests](tests/unit/test_execute.py),
    [ADR-017](docs/adr/017-retry-not-sent.md)
