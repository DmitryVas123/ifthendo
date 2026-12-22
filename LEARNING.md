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
