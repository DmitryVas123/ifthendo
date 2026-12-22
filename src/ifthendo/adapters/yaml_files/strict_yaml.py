"""A small, predictable part of YAML (ADR-007).

PyYAML's safe loader never builds Python objects, but it guesses: an unquoted
``10:30`` becomes 630, ``no`` becomes False, and a repeated key silently wins.
This loader guesses less and refuses what a scenario does not need.
"""

import re
from typing import Any

import yaml


class YamlError(ValueError):
    """The text is not acceptable YAML; the message includes the line."""


class _StrictLoader(yaml.SafeLoader):
    # Start without PyYAML's guesses; the ones we want are added below.
    yaml_implicit_resolvers = {}  # noqa: RUF012 - replaces PyYAML's attribute

    def compose_node(self, parent: Any, index: Any) -> Any:
        # Aliases can make a tiny file expand to gigabytes.
        if self.check_event(yaml.AliasEvent):
            mark = self.peek_event().start_mark  # type: ignore[no-untyped-call]
            raise yaml.MarkedYAMLError(problem="aliases (*) are off", problem_mark=mark)
        return super().compose_node(parent, index)

    def construct_mapping(self, node: Any, deep: bool = False) -> Any:
        mapping = super().construct_mapping(node, deep=deep)
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise yaml.MarkedYAMLError(
                    problem=f"key '{key}' is repeated", problem_mark=key_node.start_mark
                )
            seen.add(key)
        return mapping


for _tag, _pattern, _first in (
    ("null", r"~|null|", ["~", "n", ""]),
    ("bool", r"true|false", list("tf")),
    ("int", r"-?(0|[1-9][0-9]*)", list("-0123456789")),
    ("float", r"-?(0|[1-9][0-9]*)\.[0-9]+", list("-0123456789")),
):
    _StrictLoader.add_implicit_resolver(
        f"tag:yaml.org,2002:{_tag}", re.compile(rf"^(?:{_pattern})$"), _first
    )


def read_yaml(text: str) -> object:
    try:
        return yaml.load(text, Loader=_StrictLoader)  # noqa: S506 - a SafeLoader
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark or error.context_mark
        line = f"line {mark.line + 1}: " if mark else ""
        raise YamlError(f"{line}{error.problem}") from error
    except yaml.YAMLError as error:
        raise YamlError("contains characters that YAML does not allow") from error
    except RecursionError as error:
        raise YamlError("is nested too deeply") from error
    except ValueError as error:  # for example "!!int abc"
        raise YamlError("contains a value that does not match its tag") from error
