# ADR-001: Modular monolith in layers with enforced imports

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 0

## Context

One developer builds a service for one computer and wants to learn
architecture on it. The core must be testable without a network, a database,
or a real clock.

Alternatives:

-   **Packages by feature** (`telegram/`, `schedule/`): everything about one
    feature is together, but the direction of dependencies is harder to check.
-   **One flat package:** the fastest start, but boundaries depend on
    discipline alone.

## Decision

-   One package, one process. Layers: `domain`, `application`, `adapters`,
    `bootstrap`, `cli`. Roles and allowed imports are in
    [ARCHITECTURE.md](../../ARCHITECTURE.md) §2.
-   Ports are `Protocol` classes in `application`. Adapters never import each
    other.
-   A test enforces the imports with one **allow-list**. The reference project
    ALPHA uses separate prohibitions, where a new package without a rule
    passes unnoticed. Here it fails.
-   A package is created by the phase that needs it.

## Evidence

The checker is tested on small invented source trees: forbidden imports and
calls are reported, allowed ones pass (`tests/test_architecture.py`). Whether
the layers suit the product is not tested yet; only `cli` exists.

## Consequences

-   One feature touches several packages.
-   Every new dependency needs an edit of the rule table, on purpose.
-   The checker reads source code only, so it cannot see a dependency passed in
    under another name.
