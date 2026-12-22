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
    in Phase 2, when the ports are Telegram and the clock.
-   **See:** [the port](src/ifthendo/application/ports.py),
    [the adapter](src/ifthendo/adapters/yaml_files/source.py),
    [the test with the fake](tests/unit/test_validate.py),
    [ADR-001](docs/adr/001-modular-monolith.md)
