"""Scenario files as a person would write them, including mistakes."""

import re
from pathlib import Path

import pytest

from ifthendo.adapters.yaml_files import YamlScenarioSource
from ifthendo.application.ports import LoadedScenario, ScenarioSourceError
from ifthendo.domain.condition import Condition, Operator
from ifthendo.domain.scenario import (
    Action,
    ParamValue,
    Scenario,
    SecretRef,
    Trigger,
    find_problems,
)
from ifthendo.domain.template import parse_template

DATA_MODEL = Path(__file__).resolve().parents[2] / "DATA_MODEL.md"
WHEN = "when: { file_created: { path: ~/hikes } }\n"
DO = "do: [ { notify_telegram: { text: hi } } ]\n"


def load(tmp_path: Path, content: str | bytes) -> LoadedScenario:
    path = tmp_path / "scenario.yaml"
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    (loaded,) = YamlScenarioSource(path).load()
    return loaded


def problems(tmp_path: Path, content: str | bytes) -> list[str]:
    loaded = load(tmp_path, content)
    assert loaded.scenario is None
    return [f"{problem.where}: {problem.message}" for problem in loaded.problems]


def test_examples_in_the_documentation_are_valid(tmp_path: Path) -> None:
    text = DATA_MODEL.read_text(encoding="utf-8")
    examples = re.findall(r"^``` yaml\n(.*?)^```", text, flags=re.M | re.S)
    assert examples
    for index, example in enumerate(examples):
        (tmp_path / f"{index}.yaml").write_text(example, encoding="utf-8")
    for loaded in YamlScenarioSource(tmp_path).load():
        assert loaded.problems == ()
        assert loaded.scenario is not None
        assert find_problems(loaded.scenario) == ()


def test_conversion_to_domain_types(tmp_path: Path) -> None:
    loaded = load(
        tmp_path,
        """
name: new-gpx-file
when:
  file_created: { path: ~/hikes, pattern: "*.gpx" }
if:
  - { field: file.size, op: gt, value: 1000 }
do:
  - http_request:
      url: http://localhost:8123/hook
      method: POST
      json: { file: "{file.name}", count: 1, new: true }
""",
    )
    body: ParamValue = {"file": parse_template("{file.name}"), "count": 1, "new": True}
    assert loaded.scenario == Scenario(
        "new-gpx-file",
        Trigger("file_created", {"path": "~/hikes", "pattern": "*.gpx"}),
        (Condition("file.size", Operator.GT, 1000),),
        (
            Action(
                "http_request",
                {"url": "http://localhost:8123/hook", "method": "POST", "json": body},
            ),
        ),
    )


@pytest.mark.parametrize(
    ("schedule", "params"),
    [
        ("every: 15m", {"every": "15m"}),
        ('daily: "07:30"', {"daily": "07:30"}),
        ("daily: 10:30", {"daily": "10:30"}),  # plain PyYAML reads 630
        ("every: 2h, catch_up: true", {"every": "2h", "catch_up": True}),
        ('daily: "07:30", catch_up: false', {"daily": "07:30"}),
    ],
)
def test_schedules(
    tmp_path: Path, schedule: str, params: dict[str, str | bool]
) -> None:
    loaded = load(tmp_path, f"name: a\nwhen: {{ schedule: {{ {schedule} }} }}\n{DO}")
    assert loaded.scenario is not None
    assert loaded.scenario.trigger == Trigger("schedule", params)


@pytest.mark.parametrize("value", ["no", "2026-12-22", "0123", "1:30"])
def test_values_that_yaml_would_reinterpret_stay_text(
    tmp_path: Path, value: str
) -> None:
    condition = f"if: [ {{ field: file.name, op: eq, value: {value} }} ]\n"
    loaded = load(tmp_path, f"name: a\n{WHEN}{condition}{DO}")
    assert loaded.scenario is not None
    assert loaded.scenario.conditions[0].value == value


@pytest.mark.parametrize("path", ["C:/hikes", r"C:\hikes", "/home/me", "~", r"~\x"])
def test_full_paths_are_accepted_on_every_system(tmp_path: Path, path: str) -> None:
    content = f"name: a\nwhen: {{ file_created: {{ path: '{path}' }} }}\n{DO}"
    assert load(tmp_path, content).scenario is not None


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("", ["file: must be a mapping (key: value)"]),
        ("- a", ["file: must be a mapping (key: value)"]),
        ("name: a", ["when: is missing", "do: is missing"]),
        (
            f"name: My Scenario\n{WHEN}{DO}",
            ["name: use lowercase letters, digits, and single hyphens"],
        ),
        (f"name: a\nwehn: 1\n{WHEN}{DO}", ["wehn: unknown key"]),
        (
            f"name: a\nwhen: {{}}\n{DO}",
            ["when: needs exactly one of: file_created, schedule"],
        ),
        (
            f"name: a\n{WHEN}do: [ {{}} ]",
            ["do[0]: needs exactly one of: notify_telegram, http_request"],
        ),
        (
            f"name: a\nwhen: {{ schedule: {{ every: 5m, daily: 07:30 }} }}\n{DO}",
            ["when.schedule: needs exactly one of: every, daily"],
        ),
        (
            f"name: a\nwhen: {{ schedule: {{ every: 5 }} }}\n{DO}",
            ["when.schedule.every: Input should be a valid string"],
        ),
        (
            f"name: a\nwhen: {{ schedule: {{ daily: 24:00 }} }}\n{DO}",
            ["when.schedule.daily: write a time from 00:00 to 23:59, such as 07:30"],
        ),
        (
            f"name: a\nwhen: {{ schedule: {{ daily: 07:30, catch_up: yes }} }}\n{DO}",
            ["when.schedule.catch_up: Input should be a valid boolean"],
        ),
        (
            f"name: a\nwhen: {{ file_created: {{ path: hikes }} }}\n{DO}",
            ["when.file_created.path: must be a full path or start with ~/"],
        ),
        (
            "name: a\nwhen: { file_created: { path: ~/x, pattern: '../*' } }\n" + DO,
            ["when.file_created.pattern: must match a file name, without folders"],
        ),
        (
            f"name: a\n{WHEN}do: [ {{ notify_telegram: {{ txt: hi }} }} ]",
            [
                "do[0].notify_telegram.text: is missing",
                "do[0].notify_telegram.txt: unknown key",
            ],
        ),
    ],
)
def test_mistakes_name_the_field(
    tmp_path: Path, content: str, expected: list[str]
) -> None:
    assert problems(tmp_path, content) == expected


@pytest.mark.parametrize("value", ["[1]", "true", "~", "{ a: 1 }"])
def test_a_wrong_condition_value_is_one_problem(tmp_path: Path, value: str) -> None:
    condition = f"if: [ {{ field: file.name, op: eq, value: {value} }} ]\n"
    assert problems(tmp_path, f"name: a\n{WHEN}{condition}{DO}") == [
        "if[0].value: must be text or a number"
    ]


def test_wrong_json_values_are_one_problem_each(tmp_path: Path) -> None:
    body = "{ url: http://x, method: POST, json: { a: [1], b: '{', c: ~ } }"
    assert problems(tmp_path, f"name: a\n{WHEN}do: [ {{ http_request: {body} }} ]") == [
        "do[0].http_request.json.a: must be text, a number, true, or false",
        "do[0].http_request.json.b: single '{'; write '{{' for a brace",
        "do[0].http_request.json.c: must be text, a number, true, or false",
    ]


def test_at_least_one_action_is_needed(tmp_path: Path) -> None:
    (problem,) = problems(tmp_path, f"name: a\n{WHEN}do: []")
    assert problem.startswith("do: ")


@pytest.mark.parametrize(
    ("request_body", "expected"),
    [
        ("url: ftp://x", "url: must start with http:// or https:// and name a host"),
        ("url: 'http://'", "url: must start with http:// or https:// and name a host"),
        (
            "url: 'https://me:pw@example.org'",
            "url: must not contain a user name or password",
        ),
        (
            "url: 'https://{file.name}/x'",
            "url: event fields are not allowed in the address",
        ),
    ],
)
def test_unsafe_addresses(tmp_path: Path, request_body: str, expected: str) -> None:
    content = f"name: a\n{WHEN}do: [ {{ http_request: {{ {request_body} }} }} ]"
    assert problems(tmp_path, content) == [f"do[0].http_request.{expected}"]


def test_get_with_a_body_is_refused(tmp_path: Path) -> None:
    body = "{ http_request: { url: http://x, json: { a: 1 } } }"
    assert problems(tmp_path, f"name: a\n{WHEN}do: [ {body} ]") == [
        "do[0].http_request: a GET request cannot have 'json'; set 'method'"
    ]


@pytest.mark.parametrize(
    "value",
    [
        "!!python/object/apply:os.system ['echo x']",
        "!!python/name:os.system",
        "!!python/object/new:subprocess.Popen [[x]]",
        "!custom x",
    ],
)
def test_yaml_tags_that_build_objects_are_refused(tmp_path: Path, value: str) -> None:
    (problem,) = problems(tmp_path, f"name: {value}\n{WHEN}{DO}")
    assert problem.startswith("file: line 1: could not determine a constructor")


@pytest.mark.parametrize("text", ["{file.__class__}", "{file.name!r}", "{file"])
def test_templates_that_are_more_than_a_field_are_refused(
    tmp_path: Path, text: str
) -> None:
    content = f"name: a\n{WHEN}do: [ {{ notify_telegram: {{ text: '{text}' }} }} ]"
    (problem,) = problems(tmp_path, content)
    assert problem.startswith("do[0].notify_telegram.text: ")


def test_yaml_problems_name_the_line(tmp_path: Path) -> None:
    repeated = f"name: a\nname: b\n{WHEN}{DO}"
    assert problems(tmp_path, repeated) == ["file: line 2: key 'name' is repeated"]
    aliases = "name: &n a\nother: *n\n"
    assert problems(tmp_path, aliases) == ["file: line 2: aliases (*) are off"]
    assert problems(tmp_path, "name: [a")[0].startswith("file: line 1: ")


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"\xff\xfe\x00", id="encoding"),
        pytest.param(b"name: \x00", id="control-character"),
        pytest.param(b"[" * 60_000, id="deep"),
        pytest.param(b"a" * 70_000, id="large"),
        pytest.param(b"name: !!int abc", id="wrong-tag"),
        pytest.param(b"? [a]\n: b", id="list-as-key"),
        pytest.param(b"a: 1\n---\nb: 2", id="two-documents"),
        pytest.param(b"1: 2", id="number-as-key"),
        pytest.param(b"9" * 5_000, id="huge-number"),
    ],
)
def test_strange_files_are_reported_and_never_crash(
    tmp_path: Path, content: bytes
) -> None:
    assert problems(tmp_path, content)


def test_problems_do_not_repeat_values(tmp_path: Path) -> None:
    content = f"name: a\n{WHEN}do: [ {{ http_request: {{ url: 'secret-token' }} }} ]"
    assert "secret-token" not in "".join(problems(tmp_path, content))


def test_utf8_with_byte_order_mark(tmp_path: Path) -> None:
    content = f"name: a\n{WHEN}{DO}".encode("utf-8-sig")
    assert load(tmp_path, content).scenario is not None


def test_folder_reads_only_yaml_files_in_order(tmp_path: Path) -> None:
    for name in ("b.yml", "a.yaml", "notes.txt"):
        (tmp_path / name).write_text("", encoding="utf-8")
    files = [Path(item.file).name for item in YamlScenarioSource(tmp_path).load()]
    assert files == ["a.yaml", "b.yml"]


def test_missing_path_and_empty_folder(tmp_path: Path) -> None:
    with pytest.raises(ScenarioSourceError, match="cannot read"):
        YamlScenarioSource(tmp_path / "nothing.yaml").load()
    with pytest.raises(ScenarioSourceError, match=r"no \.yaml or \.yml"):
        YamlScenarioSource(tmp_path).load()


def request_with(headers: str) -> str:
    action = f"{{ http_request: {{ url: http://x, headers: {headers} }} }}"
    return f"name: a\n{WHEN}do: [ {action} ]"


def test_headers_with_text_and_secrets(tmp_path: Path) -> None:
    content = request_with("{ Accept: text/plain, Authorization: { secret: MY_KEY } }")
    loaded = load(tmp_path, content)
    assert loaded.scenario is not None
    assert loaded.scenario.actions[0].params["headers"] == {
        "Accept": "text/plain",
        "Authorization": SecretRef("MY_KEY"),
    }


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ("{ authorization: Bearer abc }", ": write header authorization as "),
        ("{ X-A: '{file.name}' }", ".headers.X-A: event fields are not allowed"),
        ('{ X-A: "a\\r\\nX-B: b" }', ".headers.X-A: must be plain ASCII"),
        ("{ X-A: { secret: lower } }", ".headers.X-A: a secret's name has"),
        ("{ X-A: { secret: A, more: B } }", ".headers.X-A: must be text or"),
        ("{ X-A: 5 }", ".headers.X-A: must be text or"),
    ],
)
def test_wrong_headers(tmp_path: Path, headers: str, expected: str) -> None:
    (problem,) = problems(tmp_path, request_with(headers))
    assert problem.startswith(f"do[0].http_request{expected}")
    assert "abc" not in problem
