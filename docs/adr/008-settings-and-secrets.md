# ADR-008: Settings, secrets, and the data folder

-   **Status:** Accepted
-   **Date:** 2026-12-22
-   **Phase:** 2

## Context

Telegram and many HTTP services need a token. A scenario file is something one
copies and shares, so a token must never be in it, nor in the run history.

Alternatives:

-   **python-dotenv:** ready to use, but a dependency for reading
    `NAME=value` lines.
-   **`%LOCALAPPDATA%\ifthendo` for data:** does not depend on the project
    folder, but is harder to find, back up, and look into while learning.
-   **No headers yet:** simpler, but services with a token stay out of reach.

## Decision

-   `.env` in the current folder, read by about 40 lines of our own. The
    environment wins over it, but only names starting with `IFTHENDO_` are taken
    from there: a copied scenario cannot ask for another program's secrets.
-   Data lives in `data/` in the current folder, or in `IFTHENDO_DATA_DIR`.
-   A header refers to a secret as `{ secret: NAME }`. The core passes on only
    the name. The adapter that sends the request looks up the value.
-   `Authorization`, `Proxy-Authorization`, and `Cookie` accept only a secret.
-   `validate` and `run` report secrets that are not set.

## Evidence

Tests run the commands with invented secrets and search the output, the log,
and every file in the data folder for them (`tests/integration/test_cli.py`,
`test_http_actions.py`). The same search after real requests to a server on
this computer found nothing.

## Consequences

-   `.env` is plain text. It is protected by the Windows account, not by
    encryption.
-   Started in another folder, ifthendo finds neither `.env` nor its history.
    `runs` then names the folder it looked in.
-   A secret is the whole header value, for example `Bearer abc`.
-   Nobody can recognise a token written into another header, the `json`, or the
    address. That stays the author's responsibility.
