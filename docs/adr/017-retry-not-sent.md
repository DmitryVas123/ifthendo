# ADR-017: An action is tried again only if nothing was sent

-   **Status:** Accepted
-   **Date:** 2026-12-23
-   **Phase:** 4

## Context

In the owner's test with a real sleep, two of eight runs failed with "could
not connect; nothing was sent": one just after waking, one 2 minutes later.
Both messages were lost, because a failed run is final. Phase 4 ends with 7
days without lost runs. [ADR-006](006-run-semantics.md) asks for a decision
about which failures are safe to repeat.

Alternatives:

-   **Wait for the network after waking:** small, but it covers only the first
    of the two failures.
-   **Leave it until Phase 5:** no work now, but the 7 days would probably
    lose messages.
-   **Retry every failure:** also covers timeouts, but a request without an
    answer may have arrived, and the message could come twice.

## Decision

-   An adapter raises `NotSentError` when it is certain that nothing was sent.
    For HTTP that is a failed or timed-out connection, and nothing else.
-   Such an action is tried again after 5, 15, and 30 seconds, so 4 times in
    all. Then the run is `failed`. Actions already done are not repeated.
-   Every other failure is final, as before.
-   The run stays `running` while it waits, and each new try is logged. The
    same rule holds for `ifthendo run`.

## Evidence

-   The two failed runs above. The connection of the second timed out after
    10 seconds.
-   Tests with a fake clock check the waits, the last failure, and that other
    errors are not repeated.
-   `ifthendo run` against a closed local port made 4 tries and failed after
    60 seconds. A real network outage was not tested.

## Consequences

-   A network that is away longer than the tries, 50 seconds of waiting plus up
    to 10 seconds per try, still loses the message. Phase 5 decides about more.
-   Runs go one after another, so a run that waits delays the others, up to
    about 90 seconds for each action. If several wait, due times of other
    scenarios can pass and are treated as missed
    ([ADR-013](013-service-clock.md)).
-   `ifthendo stop` and the first Ctrl+C let the current run finish, with its
    tries. `stop` can then report after 60 seconds that the service still runs.
-   A process that ends during a wait leaves the run `interrupted`, with an
    "unknown" outcome, although nothing was sent. It is not repeated.
-   A wrong host name in a scenario also takes all tries before it fails.
