"""Enforce the import rules from ARCHITECTURE.md §2 (ADR-001).

The rules are one allow-list. Everything not listed is forbidden, and a package
without a row fails, so a new package or dependency is always a deliberate edit
of ``RULES``.
"""

import ast
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = "ifthendo"
SRC = Path(__file__).resolve().parents[1] / "src" / ROOT


@dataclass(frozen=True)
class Rule:
    """What one package may import, besides itself."""

    internal: frozenset[str] = frozenset()
    external: frozenset[str] = frozenset()
    # Pure packages may not read the clock, open files, or print either.
    pure: bool = False


PURE_STDLIB = frozenset(
    {"collections", "dataclasses", "datetime", "enum", "math", "re", "typing"}
)

# "" is the package root (__init__.py, __main__.py). "adapters.*" is any adapter.
# An adapter gets its own row, for example "adapters.sqlite", when it is created.
RULES: dict[str, Rule] = {
    "": Rule(internal=frozenset({"cli"}), external=frozenset({"sys"})),
    "domain": Rule(external=PURE_STDLIB, pure=True),
    "application": Rule(
        internal=frozenset({"domain"}),
        external=PURE_STDLIB | {"asyncio", "contextlib", "logging"},
        pure=True,
    ),
    "adapters": Rule(),
    "adapters.yaml_files": Rule(
        internal=frozenset({"domain", "application"}),
        external=PURE_STDLIB | {"pathlib", "pydantic", "urllib", "yaml"},
    ),
    "adapters.env_file": Rule(external=PURE_STDLIB | {"pathlib"}),
    "adapters.http_actions": Rule(
        internal=frozenset({"domain", "application"}),
        external=PURE_STDLIB | {"asyncio", "httpx", "json", "logging"},
    ),
    "adapters.local_files": Rule(
        internal=frozenset({"domain", "application"}),
        external=PURE_STDLIB | {"fnmatch", "os", "pathlib", "stat"},
    ),
    "adapters.sqlite": Rule(
        internal=frozenset({"domain", "application"}),
        external=PURE_STDLIB | {"contextlib", "json", "pathlib", "sqlite3"},
    ),
    "adapters.system_clock": Rule(external=PURE_STDLIB | {"asyncio", "tzlocal"}),
    "bootstrap": Rule(
        internal=frozenset({"domain", "application", "adapters.*"}),
        external=PURE_STDLIB | {"contextlib", "os", "pathlib"},
    ),
    "cli": Rule(
        internal=frozenset({"", "domain", "application", "bootstrap"}),
        external=PURE_STDLIB
        | {"argparse", "asyncio", "contextlib", "io", "logging", "pathlib", "signal"}
        | {"sys", "time", "types"},
    ),
}

# datetime.now() reads the real clock; clock.now() asks the port and is fine.
CLOCK_CALLS = frozenset({"now", "utcnow", "today"})
CLOCK_CLASSES = frozenset({"date", "datetime"})
IMPURE_BUILTINS = frozenset({"open", "input", "print"})
# Code from data must never run, whatever the package.
DYNAMIC_CODE = frozenset({"eval", "exec", "compile", "__import__"})


def _unit(parts: list[str]) -> str:
    """Map a path below the root package to the name of its rule."""
    if not parts or parts[0].startswith("__"):
        return ""
    if parts[0] == "adapters" and len(parts) > 1 and not parts[1].startswith("__"):
        return f"adapters.{parts[1]}"
    return parts[0]


def _imported_modules(tree: ast.AST) -> Iterator[str]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level > 0:
                yield "." * node.level + module
            elif module in (ROOT, f"{ROOT}.adapters"):
                # "from ifthendo import cli" imports the package ifthendo.cli.
                yield from (f"{module}.{alias.name}" for alias in node.names)
            else:
                yield module


def _is_allowed(module: str, unit: str, rule: Rule) -> bool:
    top, *rest = module.split(".")
    if top != ROOT:
        return top in rule.external
    target = _unit(rest)
    if target == unit or target in rule.internal:
        return True
    return target.startswith("adapters.") and "adapters.*" in rule.internal


def _last_name(node: ast.expr) -> str | None:
    """``datetime`` for both ``datetime`` and ``datetime.datetime``."""
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else None


def _forbidden_calls(tree: ast.AST, rule: Rule) -> Iterator[str]:
    names = DYNAMIC_CODE | (IMPURE_BUILTINS if rule.pure else frozenset())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id in names:
            yield node.func.id
        elif (
            rule.pure
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in CLOCK_CALLS
            and _last_name(node.func.value) in CLOCK_CLASSES
        ):
            yield node.func.attr


def find_violations(src: Path) -> list[str]:
    """Return every broken rule below ``src`` as a readable line."""
    violations = []
    for path in sorted(src.rglob("*.py")):
        relative = path.relative_to(src)
        name = relative.as_posix()
        unit = _unit(list(relative.with_suffix("").parts))
        rule = RULES.get(unit)
        if rule is None:
            violations.append(f"{name}: package '{unit}' has no row in RULES")
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for module in _imported_modules(tree):
            if module.startswith("."):
                violations.append(f"{name}: relative import '{module}'")
            elif not _is_allowed(module, unit, rule):
                violations.append(f"{name}: must not import {module}")
        for call in _forbidden_calls(tree, rule):
            violations.append(f"{name}: must not call {call}()")
    return violations


def test_source_follows_the_rules() -> None:
    assert (SRC / "__init__.py").is_file()
    assert find_violations(SRC) == []


def test_rules_name_only_the_standard_library_for_pure_packages() -> None:
    for unit, rule in RULES.items():
        if rule.pure:
            assert rule.external <= sys.stdlib_module_names, unit


# The checker itself is tested on small invented trees: a rule that has never
# been seen to fail proves nothing.
@pytest.mark.parametrize(
    ("file", "code", "expected"),
    [
        ("domain/a.py", "import sqlite3", "must not import sqlite3"),
        ("domain/a.py", "import os.path", "must not import os.path"),
        ("domain/a.py", "import pydantic", "must not import pydantic"),
        (
            "domain/a.py",
            "from ifthendo.application import x",
            "must not import ifthendo.application",
        ),
        ("domain/a.py", "from ifthendo import cli", "must not import ifthendo.cli"),
        ("domain/a.py", "from ifthendo import *", "must not import ifthendo.*"),
        ("domain/a.py", "from ..cli import main", "relative import '..cli'"),
        ("domain/a.py", "datetime.now(UTC)", "must not call now()"),
        ("domain/a.py", "datetime.datetime.now()", "must not call now()"),
        ("application/a.py", "date.today()", "must not call today()"),
        ("domain/a.py", "open('x')", "must not call open()"),
        ("cli/a.py", "eval('1')", "must not call eval()"),
        (
            "application/a.py",
            "from ifthendo.adapters import sqlite",
            "must not import ifthendo.adapters.sqlite",
        ),
        (
            "cli/a.py",
            "from ifthendo.adapters.sqlite import Store",
            "must not import ifthendo.adapters.sqlite",
        ),
        (
            "bootstrap.py",
            "from ifthendo.cli import main",
            "must not import ifthendo.cli",
        ),
        (
            "adapters/new/a.py",
            "",
            "package 'adapters.new' has no row in RULES",
        ),
        ("helpers.py", "", "package 'helpers' has no row in RULES"),
    ],
)
def test_checker_reports(tmp_path: Path, file: str, code: str, expected: str) -> None:
    path = tmp_path / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")
    assert find_violations(tmp_path) == [f"{file}: {expected}"]


@pytest.mark.parametrize(
    ("file", "code"),
    [
        ("domain/a.py", "from ifthendo.domain.b import x\nimport re"),
        ("application/a.py", "from ifthendo.domain import x\nimport asyncio"),
        ("application/a.py", "clock.now()"),
        ("bootstrap.py", "from ifthendo.adapters.sqlite import Store"),
        ("cli/a.py", "from ifthendo import __version__, bootstrap\nprint('x')"),
    ],
)
def test_checker_accepts(tmp_path: Path, file: str, code: str) -> None:
    path = tmp_path / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")
    assert find_violations(tmp_path) == []
