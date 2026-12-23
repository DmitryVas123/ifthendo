"""Sending one request, with errors that are safe to store.

An address or a header can contain a secret (Telegram puts the bot token into
the address), and httpx repeats addresses in its errors and its log. So its
messages are never passed on, and its loggers are quiet below WARNING.
"""

import asyncio
import logging
from collections.abc import Mapping
from dataclasses import dataclass

import httpx

from ifthendo.application.ports import ActionError, NotSentError

TIMEOUT_S = 10.0  # for each step: connect, write, read
TOTAL_TIMEOUT_S = 30.0
MAX_BODY_BYTES = 64 * 1024

for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes  # at most about MAX_BODY_BYTES


async def send(
    method: str,
    url: str,
    *,
    json: object = None,
    headers: Mapping[str, str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Response:
    """Send once, without following redirects. Raises ActionError."""
    try:
        async with (
            asyncio.timeout(TOTAL_TIMEOUT_S),
            # Redirects would carry headers with secrets to another server.
            httpx.AsyncClient(
                transport=transport, timeout=TIMEOUT_S, follow_redirects=False
            ) as client,
            client.stream(method, url, json=json, headers=headers) as response,
        ):
            body = b""
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) >= MAX_BODY_BYTES:
                    break
            return Response(response.status_code, body)
    except (httpx.ConnectError, httpx.ConnectTimeout):
        raise NotSentError("could not connect; nothing was sent") from None
    except (httpx.TimeoutException, TimeoutError):
        raise ActionError("no answer in time; it may have arrived") from None
    except httpx.TransportError:
        raise ActionError("the connection broke; it may have arrived") from None
    except httpx.InvalidURL:
        raise ActionError("the address is not valid") from None
