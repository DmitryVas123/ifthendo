"""HTTP actions against a fake transport: httpx runs, the network does not."""

import asyncio
import json
import logging
from collections.abc import Callable

import httpx
import pytest

from ifthendo.adapters.http_actions import HttpRequestExecutor, TelegramExecutor
from ifthendo.adapters.http_actions.telegram import CHAT_ID, TOKEN
from ifthendo.application.ports import ActionError, NotSentError
from ifthendo.domain.scenario import SecretRef

SECRET = "Bearer s3cret-value"
BOT = "123456:AAbot-token_x"
SECRETS = {"MY_KEY": SECRET, TOKEN: BOT, CHAT_ID: "987654"}

type Handler = Callable[[httpx.Request], httpx.Response]


def http_request(handler: Handler, **params: object) -> None:
    executor = HttpRequestExecutor(SECRETS, httpx.MockTransport(handler))
    given = {"url": "https://example.org/hook", "method": "POST", **params}
    asyncio.run(executor.execute(given))  # type: ignore[arg-type]


def telegram(handler: Handler, secrets: dict[str, str] = SECRETS) -> None:
    executor = TelegramExecutor(secrets, httpx.MockTransport(handler))
    asyncio.run(executor.execute({"text": "Neu: Grüße.gpx"}))


def answer(status: int, **kwargs: object) -> Handler:
    return lambda _: httpx.Response(status, **kwargs)  # type: ignore[arg-type]


def test_request_has_json_and_resolved_headers() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(204)

    http_request(
        handler,
        json={"file": "a.gpx", "n": 1},
        headers={"X-A": "plain", "Authorization": SecretRef("MY_KEY")},
    )
    (request,) = seen
    assert (request.method, str(request.url)) == ("POST", "https://example.org/hook")
    assert json.loads(request.content) == {"file": "a.gpx", "n": 1}
    assert request.headers["X-A"] == "plain"
    assert request.headers["Authorization"] == SECRET


@pytest.mark.parametrize("status", [400, 404, 500, 503])
def test_an_error_status_fails(status: int) -> None:
    with pytest.raises(ActionError, match=f"^HTTP {status}$"):
        http_request(answer(status, text="a long private answer"))


def test_redirects_are_not_followed() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://evil.example"})

    with pytest.raises(ActionError, match="redirects are not followed"):
        http_request(handler)
    assert seen == ["https://example.org/hook"]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (httpx.ConnectError, "nothing was sent"),
        (httpx.ConnectTimeout, "nothing was sent"),
        (httpx.ReadTimeout, "it may have arrived"),
        (httpx.WriteTimeout, "it may have arrived"),
        (httpx.RemoteProtocolError, "it may have arrived"),
        (TimeoutError, "it may have arrived"),
    ],
)
def test_errors_say_whether_the_request_may_have_arrived(
    error: type[Exception], message: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error(f"failed for {request.url}")

    for call in (http_request, telegram):
        with pytest.raises(ActionError, match=message) as caught:
            call(handler)
        assert BOT not in str(caught.value)
        assert "example.org" not in str(caught.value)
        # Only this type is tried again (ADR-017).
        not_sent = message == "nothing was sent"
        assert isinstance(caught.value, NotSentError) is not_sent


def test_a_secret_that_is_no_header_value_is_not_shown() -> None:
    executor = HttpRequestExecutor({"K": "schlüssel"}, httpx.MockTransport(answer(200)))
    params = {"url": "https://x", "method": "GET", "headers": {"A": SecretRef("K")}}
    with pytest.raises(ActionError, match=r"^secret K cannot be used in a header$"):
        asyncio.run(executor.execute(params))  # type: ignore[arg-type]


def test_telegram_message() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    telegram(handler)
    (request,) = seen
    assert str(request.url) == f"https://api.telegram.org/bot{BOT}/sendMessage"
    assert json.loads(request.content) == {
        "chat_id": "987654",
        "text": "Neu: Grüße.gpx",
    }


def test_telegram_explains_errors_without_secrets() -> None:
    body = {"ok": False, "description": f"Bad Request: chat 987654 of {BOT} not found"}
    with pytest.raises(ActionError) as caught:
        telegram(answer(400, json=body))
    assert str(caught.value) == "Telegram: Bad Request: chat *** of *** not found"


@pytest.mark.parametrize("body", ["", "<html>", "[]", "{}"])
def test_telegram_errors_without_explanation(body: str) -> None:
    with pytest.raises(ActionError, match=r"^Telegram: HTTP 502$"):
        telegram(answer(502, text=body))


def test_a_malformed_token_never_reaches_the_address() -> None:
    with pytest.raises(ActionError, match="does not look like a bot token") as caught:
        telegram(answer(200), {**SECRETS, TOKEN: "x/../evil"})
    assert "evil" not in str(caught.value)


def test_nothing_secret_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    telegram(answer(200, json={"ok": True}))
    http_request(answer(200), headers={"Authorization": SecretRef("MY_KEY")})
    assert BOT not in caplog.text
    assert SECRET not in caplog.text
    assert "example.org" not in caplog.text
