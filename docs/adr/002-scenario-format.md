# ADR-002: Scenario format

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 1

## Context

Scenarios are written by hand, so they must be easy to read, and mistakes must
be easy to explain. They must never execute code.

Alternatives:

-   **An explicit `type:` field** (`type: file_created`): a simpler schema,
    but more text in every scenario.
-   **Conditions as expressions** (`if: "file.size > 1000"`): short and
    flexible, but needs its own safe parser and good error messages.

## Decision

-   One YAML file holds one scenario with `name`, `when`, optional `if`, and
    `do`. The example is in [DATA_MODEL.md](../../DATA_MODEL.md) §2.
-   The trigger or action type is the key: `file_created: {...}`.
-   Conditions are a list of `field`, `op`, `value`. All must hold.
-   Templates replace `{field}` with a known event field and do nothing else.
    `str.format` is not used, because `{x.__class__}` reaches attributes.
-   YAML is read with a safe loader. Unknown keys are errors.

## Evidence

Nothing was tested or measured. The security claims get tests in Phase 1.

## Consequences

-   "Or" and nested conditions cannot be written. Two scenarios are the
    workaround.
-   In YAML, a double-quoted Windows path needs doubled backslashes. Use `/`
    or single quotes.
-   An expression syntax could be added later beside the list.
