# ADR-009: HTTP with httpx

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 2

## Context

Two actions send HTTP requests from an asyncio program. Timeouts must be
reliable, and errors must be safe to store: Telegram puts the bot token into the
address.

Alternative: **`urllib` in a thread**. It needs no dependency, but a thread
cannot be cancelled, its timeout does not limit the whole request, and it
follows redirects unless told otherwise.

## Decision

-   httpx, only in `adapters.http_actions`, which holds both actions because
    they share the sending code.
-   One attempt: 10 s for each step, 30 s in total. No redirects, because they
    could carry a secret header to another server.
-   httpx's own error texts are never stored, since they can contain the
    address. Ours say whether the request **may have arrived**.
-   Its loggers are limited to warnings: at INFO httpx logs every address.
-   The answer's body is not stored. Of Telegram's answer only the explanation
    is kept, with token and chat id removed.

## Evidence

httpx 0.29.0. Tests use its fake transport for statuses, redirects, timeouts,
and broken connections. By hand, against a server on this computer: a
successful request, a refused connection, and one broken by the server gave
the expected results. **No real Telegram message has been sent yet.**

## Consequences

-   httpx brings anyio, certifi, httpcore, h11, and idna.
-   "May have arrived" is a guess on the safe side: some of these requests
    never arrived.
-   A new client per request costs a new connection. Fine at this scale.
