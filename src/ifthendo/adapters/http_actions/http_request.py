"""The ``http_request`` action."""

from collections.abc import Mapping

import httpx

from ifthendo.adapters.http_actions.client import send
from ifthendo.application.ports import ActionError
from ifthendo.domain.scenario import RenderedValue, SecretRef


class HttpRequestExecutor:
    secrets: frozenset[str] = frozenset()

    def __init__(
        self,
        secret_values: Mapping[str, str],
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._secret_values = secret_values
        self._transport = transport

    async def execute(self, params: Mapping[str, RenderedValue]) -> None:
        headers = params.get("headers", {})
        if not isinstance(headers, Mapping):
            raise TypeError("headers must be a mapping")
        response = await send(
            str(params["method"]),
            str(params["url"]),
            json=params.get("json"),
            headers={name: self._header(value) for name, value in headers.items()},
            transport=self._transport,
        )
        if 300 <= response.status < 400:
            raise ActionError(f"HTTP {response.status}: redirects are not followed")
        if not 200 <= response.status < 300:
            raise ActionError(f"HTTP {response.status}")

    def _header(self, value: object) -> str:
        if not isinstance(value, SecretRef):
            return str(value)
        secret = self._secret_values.get(value.name)
        if secret is None:
            raise ActionError(f"secret {value.name} is not set")
        # Checked here, because the library's own error would show the value.
        if not (secret.isascii() and secret.isprintable()):
            raise ActionError(f"secret {value.name} cannot be used in a header")
        return secret
