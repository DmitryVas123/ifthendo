# ADR-007: Strict reading of scenario files

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 1

## Context

[ADR-002](002-scenario-format.md) chose YAML with a safe loader. "Safe" only
means that no Python objects are built. The loader still changes values without
a message, which a person writing a schedule by hand would not expect.

Alternatives:

-   **PyYAML's `safe_load` as it is:** no own code, but see the evidence.
-   **ruamel.yaml:** follows YAML 1.2, which guesses less, but its main strength
    is rewriting files with their comments, which is not needed here. It was
    not tried.
-   **TOML:** no such guesses and in the standard library, but lists of nested
    actions are harder to read.

## Decision

-   PyYAML with a small subclass of its safe loader. Only `null`, `true`,
    `false`, and decimal numbers are recognised; everything else is text.
-   Repeated keys and aliases are errors. A file may have at most 64 KiB.
-   Pydantic checks the form in strict mode: no conversion, no unknown keys.
-   Problem messages do not repeat whole values from the file. They quote only
    names, and the faulty braces of a template.
-   The address of an HTTP request is fixed text. A file name from outside can
    therefore never choose the server.

## Evidence

PyYAML 6.0.5, `safe_load`, run on 2026-12-22:

| Text | Result |
|---|---|
| `daily: 10:30` | `630` |
| `daily: 07:30` | `"07:30"` |
| `value: no` | `False` |
| `value: 2026-12-22` | a `date` object |
| `a: 1` and again `a: 2` | `{"a": 2}`, no message |
| `!!python/object/apply:os.getcwd []` | refused |

With the strict loader the first four stay text and the repeated key is
refused. These cases, aliases, deep nesting, wrong encodings, and tags that
build objects are covered in `tests/integration/test_yaml_files.py`.

## Consequences

-   About 60 lines of our own that depend on PyYAML's class structure. The
    tests would show a change in a new version.
-   Slightly different from other YAML programs: `yes` is text here.
-   Mistakes in form hide mistakes in meaning (unknown fields) until the form
    is right, because the second check needs a complete scenario.
