"""Read a ``.env`` file: ``NAME=value`` lines, and nothing more clever."""

import re
from pathlib import Path

_LINE = re.compile(r"([A-Z][A-Z0-9_]*)\s*=\s*(.*)")


class EnvFileError(Exception):
    """A line cannot be read. The message has its number, never its text."""


def read_env_file(path: Path) -> dict[str, str]:
    """Return the values; a missing file has none.

    Empty lines and lines starting with ``#`` are skipped. Matching quotes around
    a value are removed. Empty values count as not set.
    """
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError) as error:
        raise EnvFileError(f"cannot read {path} as UTF-8 text") from error
    values: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _LINE.fullmatch(line)
        if match is None:
            raise EnvFileError(f"{path}, line {number}: write NAME=value")
        name, value = match.groups()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if value:
            values[name] = value
    return values
