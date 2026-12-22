"""Texts with event fields: ``"New track: {file.name}"``.

Not ``str.format``: there, ``{x.__class__}`` reaches the attributes of objects.
Here a name in braces is only ever looked up in the event's fields.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from ifthendo.domain.event import FieldValue

# "{{", "}}", "{anything}", a stray brace, or plain text.
_TOKEN = re.compile(r"\{\{|\}\}|\{([^{}]*)\}|[{}]|[^{}]+")
_FIELD_NAME = re.compile(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*")


class TemplateError(ValueError):
    """The text is not a valid template."""


@dataclass(frozen=True)
class FieldRef:
    name: str


@dataclass(frozen=True)
class Template:
    parts: tuple[str | FieldRef, ...]

    @property
    def field_names(self) -> tuple[str, ...]:
        return tuple(part.name for part in self.parts if isinstance(part, FieldRef))

    def render(self, fields: Mapping[str, FieldValue]) -> str:
        """Insert the values. Braces inside a value are not evaluated again."""
        return "".join(
            str(fields[part.name]) if isinstance(part, FieldRef) else part
            for part in self.parts
        )


def parse_template(text: str) -> Template:
    parts: list[str | FieldRef] = []
    for match in _TOKEN.finditer(text):
        token = match.group()
        name = match.group(1)
        if token in ("{{", "}}"):
            parts.append(token[0])
        elif name is not None:
            if not _FIELD_NAME.fullmatch(name):
                raise TemplateError(f"'{token}' is not a field name in braces")
            parts.append(FieldRef(name))
        elif token in ("{", "}"):
            raise TemplateError(f"single '{token}'; write '{token * 2}' for a brace")
        else:
            parts.append(token)
    return Template(tuple(parts))
