# Project vision

## Goals

1.  **Use it daily.** Automate small personal chores on the owner's own
    computer, without an account or a cloud service.
2.  **Learn architecture.** Introduce each pattern when a real problem needs
    it, and record what it solved and what it cost
    ([LEARNING.md](LEARNING.md)).

## Principles

-   **Local first.** Scenarios, history, and secrets stay on this computer.
    The network is used only by the actions a scenario asks for.
-   **Honest guarantees.** Say what is covered and what is not. An unknown
    outcome is recorded as unknown, never as success.
-   **Scenarios are data.** A scenario file can never execute code.
-   **Simple first.** One process, few dependencies, no infrastructure without
    a measured need.
-   **Everything leaves a trace.** Each run can be inspected afterwards.

## Non-goals

-   Several users, accounts, or a hosted service.
-   A visual editor or a large catalogue of integrations.
-   High throughput or real-time guarantees.
-   Exactly-once delivery to external services: they would have to support it.
-   Running shell commands (this would need its own ADR).
