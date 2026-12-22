"""The form of a scenario file (DATA_MODEL.md §2), and its conversion.

Pydantic stays here: the rest of the program sees domain types only.
"""

import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PlainValidator,
    StringConstraints,
    model_validator,
)

from ifthendo.domain.condition import Condition, Operator
from ifthendo.domain.scenario import (
    Action,
    ParamValue,
    Scenario,
    SecretRef,
    Trigger,
)
from ifthendo.domain.template import parse_template


def _name(text: str) -> str:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", text):
        raise ValueError("use lowercase letters, digits, and single hyphens")
    return text


def _folder(text: str) -> str:
    in_home = text == "~" or text.startswith(("~/", "~\\"))
    absolute = PureWindowsPath(text).is_absolute() or PurePosixPath(text).is_absolute()
    if not (in_home or absolute):
        raise ValueError("must be a full path or start with ~/")
    return text


def _file_pattern(text: str) -> str:
    if not text or "/" in text or "\\" in text:
        raise ValueError("must match a file name, without folders")
    return text


def _every(text: str) -> str:
    if not re.fullmatch(r"[1-9][0-9]{0,3}[mh]", text):
        raise ValueError("write minutes or hours, such as 15m or 2h")
    return text


def _time_of_day(text: str) -> str:
    if not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", text):
        raise ValueError("write a time from 00:00 to 23:59, such as 07:30")
    return text


def _template(text: str) -> str:
    parse_template(text)
    return text


# One validator for several types: Pydantic would report a mistake once per type.
def _value(value: object) -> str | int | float:
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        raise ValueError("must be text or a number")
    return value


def _json_value(value: object) -> str | int | float | bool:
    if not isinstance(value, str | int | float):
        raise ValueError("must be text, a number, true, or false")
    return _template(value) if isinstance(value, str) else value


# These headers exist to carry a secret, so a readable value is refused.
_SECRET_HEADERS = frozenset({"authorization", "proxy-authorization", "cookie"})


def _header_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9-]+", name):
        raise ValueError("a header name has only letters, digits, and hyphens")
    return name


def _header_value(value: object) -> str | SecretRef:
    if isinstance(value, dict) and list(value) == ["secret"]:
        name = value["secret"]
        if isinstance(name, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            return SecretRef(name)
        raise ValueError("a secret's name has capital letters, digits, and _")
    if not isinstance(value, str):
        raise ValueError("must be text or { secret: NAME }")
    if "{" in value or "}" in value:
        raise ValueError("event fields are not allowed in headers")
    if not (value.isascii() and value.isprintable()):
        raise ValueError("must be plain ASCII text on one line")
    return value


def _url(text: str) -> str:
    # The address is fixed, so that a file name can never choose the server.
    if "{" in text or "}" in text:
        raise ValueError("event fields are not allowed in the address")
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("must start with http:// or https:// and name a host")
    if parts.username is not None or parts.password is not None:
        raise ValueError("must not contain a user name or password")
    return text


class _Model(BaseModel):
    # strict: no silent conversion, "5" is not 5. forbid: a typo is an error.
    model_config = ConfigDict(strict=True, extra="forbid")


class FileCreated(_Model):
    path: Annotated[str, AfterValidator(_folder)]
    pattern: Annotated[str, AfterValidator(_file_pattern)] = "*"

    def params(self) -> dict[str, ParamValue]:
        return {"path": self.path, "pattern": self.pattern}


class Schedule(_Model):
    every: Annotated[str, AfterValidator(_every)] | None = None
    daily: Annotated[str, AfterValidator(_time_of_day)] | None = None
    catch_up: bool = False

    @model_validator(mode="after")
    def _one_form(self) -> Self:
        if (self.every is None) == (self.daily is None):
            raise ValueError("needs exactly one of: every, daily")
        return self

    def params(self) -> dict[str, ParamValue]:
        given: dict[str, ParamValue | None] = {
            "every": self.every,
            "daily": self.daily,
            "catch_up": self.catch_up or None,
        }
        return {name: value for name, value in given.items() if value is not None}


class NotifyTelegram(_Model):
    text: Annotated[str, StringConstraints(min_length=1), AfterValidator(_template)]

    def params(self) -> dict[str, ParamValue]:
        return {"text": parse_template(self.text)}


class HttpRequest(_Model):
    url: Annotated[str, AfterValidator(_url)]
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    json_body: (
        dict[str, Annotated[str | int | float | bool, PlainValidator(_json_value)]]
        | None
    ) = Field(default=None, alias="json")

    headers: (
        dict[
            Annotated[str, AfterValidator(_header_name)],
            Annotated[str | SecretRef, PlainValidator(_header_value)],
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def _secret_headers_use_secrets(self) -> Self:
        for name, value in (self.headers or {}).items():
            if name.lower() in _SECRET_HEADERS and not isinstance(value, SecretRef):
                raise ValueError(f"write header {name} as {{ secret: NAME }}")
        return self

    @model_validator(mode="after")
    def _get_has_no_body(self) -> Self:
        if self.method == "GET" and self.json_body is not None:
            raise ValueError("a GET request cannot have 'json'; set 'method'")
        return self

    def params(self) -> dict[str, ParamValue]:
        params: dict[str, ParamValue] = {"url": self.url, "method": self.method}
        if self.json_body is not None:
            params["json"] = {
                key: parse_template(value) if isinstance(value, str) else value
                for key, value in self.json_body.items()
            }
        if self.headers is not None:
            params["headers"] = self.headers
        return params


class When(_Model):
    file_created: FileCreated | None = None
    schedule: Schedule | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        return _require_one(self, self.file_created, self.schedule)

    def to_trigger(self) -> Trigger:
        if self.file_created is not None:
            return Trigger("file_created", self.file_created.params())
        if self.schedule is not None:
            return Trigger("schedule", self.schedule.params())
        raise AssertionError("checked by _exactly_one")


class Do(_Model):
    notify_telegram: NotifyTelegram | None = None
    http_request: HttpRequest | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        return _require_one(self, self.notify_telegram, self.http_request)

    def to_action(self) -> Action:
        if self.notify_telegram is not None:
            return Action("notify_telegram", self.notify_telegram.params())
        if self.http_request is not None:
            return Action("http_request", self.http_request.params())
        raise AssertionError("checked by _exactly_one")


def _require_one[M: _Model](model: M, *values: object) -> M:
    if sum(value is not None for value in values) != 1:
        names = ", ".join(type(model).model_fields)
        raise ValueError(f"needs exactly one of: {names}")
    return model


class If(_Model):
    field: str
    op: Literal["eq", "ne", "gt", "ge", "lt", "le", "contains"]
    value: Annotated[str | int | float, PlainValidator(_value)]


class ScenarioFile(_Model):
    name: Annotated[str, StringConstraints(max_length=64), AfterValidator(_name)]
    when: When
    conditions: list[If] = Field(default=[], alias="if")
    actions: list[Do] = Field(alias="do", min_length=1)

    def to_scenario(self) -> Scenario:
        return Scenario(
            name=self.name,
            trigger=self.when.to_trigger(),
            conditions=tuple(
                Condition(item.field, Operator(item.op), item.value)
                for item in self.conditions
            ),
            actions=tuple(item.to_action() for item in self.actions),
        )
