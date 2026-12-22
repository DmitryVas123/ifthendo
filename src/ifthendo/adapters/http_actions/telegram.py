"""The ``notify_telegram`` action: a message from your bot to your chat."""

import json
import re
from collections.abc import Mapping

import httpx

from ifthendo.adapters.http_actions.client import Response, send
from ifthendo.application.ports import ActionError
from ifthendo.domain.scenario import RenderedValue

TOKEN = "IFTHENDO_TELEGRAM_BOT_TOKEN"  # noqa: S105 - the name, not the value
CHAT_ID = "IFTHENDO_TELEGRAM_CHAT_ID"
_TOKEN_FORM = re.compile(r"[0-9]+:[A-Za-z0-9_-]+")


class TelegramExecutor:
    secrets: frozenset[str] = frozenset({TOKEN, CHAT_ID})

    def __init__(
        self,
        secret_values: Mapping[str, str],
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._token = secret_values.get(TOKEN)
        self._chat_id = secret_values.get(CHAT_ID)
        self._transport = transport

    async def execute(self, params: Mapping[str, RenderedValue]) -> None:
        if self._token is None or self._chat_id is None:
            raise ActionError(f"secrets {TOKEN} and {CHAT_ID} must be set")
        # The token becomes part of the address, so its form matters.
        if not _TOKEN_FORM.fullmatch(self._token):
            raise ActionError(f"secret {TOKEN} does not look like a bot token")
        response = await send(
            "POST",
            f"https://api.telegram.org/bot{self._token}/sendMessage",
            json={"chat_id": self._chat_id, "text": params["text"]},
            transport=self._transport,
        )
        if response.status != 200:
            raise ActionError(f"Telegram: {self._reason(response)}")

    def _reason(self, response: Response) -> str:
        """Telegram's explanation, such as "chat not found", without secrets."""
        try:
            text = str(json.loads(response.body)["description"])
        except (ValueError, KeyError, TypeError):
            return f"HTTP {response.status}"
        for secret in (self._token, self._chat_id):
            if secret:
                text = text.replace(secret, "***")
        return text[:200]
