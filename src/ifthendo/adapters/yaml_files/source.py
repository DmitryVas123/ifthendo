"""Read scenario files from a file or a folder."""

from collections.abc import Iterator, Sequence
from pathlib import Path

from pydantic import ValidationError

from ifthendo.adapters.yaml_files.models import ScenarioFile
from ifthendo.adapters.yaml_files.strict_yaml import YamlError, read_yaml
from ifthendo.application.ports import LoadedScenario, ScenarioSourceError
from ifthendo.domain.scenario import Problem

MAX_BYTES = 64 * 1024
SUFFIXES = (".yaml", ".yml")


class YamlScenarioSource:
    """One file, or every YAML file directly inside a folder."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> Sequence[LoadedScenario]:
        try:
            return [_load_file(path) for path in self._files()]
        except OSError as error:
            raise ScenarioSourceError(
                f"cannot read {error.filename or self._path}: {error.strerror}"
            ) from error

    def _files(self) -> list[Path]:
        if not self._path.is_dir():
            return [self._path]
        files = sorted(
            path for path in self._path.iterdir() if path.suffix.lower() in SUFFIXES
        )
        if not files:
            raise ScenarioSourceError(f"no .yaml or .yml files in {self._path}")
        return files


def _load_file(path: Path) -> LoadedScenario:
    with path.open("rb") as file:
        data = file.read(MAX_BYTES + 1)

    def refused(*problems: Problem) -> LoadedScenario:
        return LoadedScenario(str(path), None, problems)

    if len(data) > MAX_BYTES:
        return refused(Problem("file", f"is larger than {MAX_BYTES // 1024} KiB"))
    try:
        content = read_yaml(data.decode("utf-8-sig"))
        scenario = ScenarioFile.model_validate(content).to_scenario()
    except UnicodeDecodeError:
        return refused(Problem("file", "is not UTF-8 text"))
    except YamlError as error:
        return refused(Problem("file", str(error)))
    except ValidationError as error:
        return refused(*_problems(error))
    return LoadedScenario(str(path), scenario)


def _problems(error: ValidationError) -> Iterator[Problem]:
    """Translate Pydantic's errors. Values are left out: they may be private."""
    for item in error.errors(include_url=False, include_input=False):
        kind = item["type"]
        if kind == "value_error":
            message = str(item["ctx"]["error"])
        elif kind == "missing":
            message = "is missing"
        elif kind == "extra_forbidden":
            message = "unknown key"
        elif kind == "model_type":
            message = "must be a mapping (key: value)"
        else:
            message = item["msg"]
        yield Problem(_where(item["loc"]), message)


def _where(loc: tuple[int | str, ...]) -> str:
    where = ""
    for part in loc:
        if isinstance(part, int):
            where += f"[{part}]"
        else:
            where += f".{part}" if where else part
    return where or "file"
