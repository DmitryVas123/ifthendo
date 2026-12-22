"""The command line starts and reports its version."""

import subprocess
import sys

import pytest

from ifthendo import __version__
from ifthendo.cli import main


def test_without_arguments_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert "usage: ifthendo" in capsys.readouterr().out


def test_module_entry_point_prints_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "ifthendo", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"ifthendo {__version__}"
