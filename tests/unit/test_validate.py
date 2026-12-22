"""The use case with a fake source: no files, no YAML."""

from collections.abc import Mapping, Sequence

from ifthendo.application.ports import LoadedScenario
from ifthendo.application.validate import validate_scenarios
from ifthendo.domain.condition import Condition, Operator
from ifthendo.domain.scenario import (
    Action,
    Problem,
    RenderedValue,
    Scenario,
    SecretRef,
    Trigger,
)
from ifthendo.domain.template import parse_template


class FakeSource:
    def __init__(self, *loaded: LoadedScenario) -> None:
        self._loaded = loaded

    def load(self) -> Sequence[LoadedScenario]:
        return self._loaded


class FakeExecutor:
    def __init__(self, *secrets: str) -> None:
        self.secrets = frozenset(secrets)

    async def execute(self, params: Mapping[str, RenderedValue]) -> None:
        raise AssertionError("validation must not execute anything")


EXECUTORS = {"notify_telegram": FakeExecutor("BOT"), "http_request": FakeExecutor()}


def scenario(
    name: str = "a",
    *conditions: Condition,
    trigger: str = "file_created",
    text: str = "hi",
) -> Scenario:
    action = Action("notify_telegram", {"text": parse_template(text)})
    return Scenario(name, Trigger(trigger, {}), conditions, (action,))


def problems_of(item: Scenario) -> list[tuple[str, str]]:
    (result,) = validate_scenarios(
        FakeSource(LoadedScenario("a.yaml", item)), EXECUTORS, {"BOT"}
    )
    return [(problem.where, problem.message) for problem in result.problems]


def test_a_correct_scenario_has_no_problems() -> None:
    condition = Condition("file.size", Operator.GT, 1000)
    assert problems_of(scenario("a", condition, text="{file.name}")) == []


def test_fields_must_belong_to_the_trigger() -> None:
    condition = Condition("file.size", Operator.GT, 1000)
    item = scenario("a", condition, trigger="schedule", text="{file.name}")
    assert problems_of(item) == [
        ("if[0].field", "unknown field 'file.size'; this trigger has: schedule.due"),
        (
            "do[0].notify_telegram.text",
            "unknown field 'file.name'; this trigger has: schedule.due",
        ),
    ]


def test_templates_inside_a_mapping_are_checked() -> None:
    action = Action("http_request", {"json": {"n": parse_template("{x}"), "k": 1}})
    item = Scenario("a", Trigger("file_created", {}), (), (action,))
    assert [where for where, _ in problems_of(item)] == ["do[0].http_request.json.n"]


def test_operator_and_value_must_fit_the_field() -> None:
    conditions = (
        Condition("file.name", Operator.GT, 5),
        Condition("file.size", Operator.CONTAINS, "5"),
        Condition("file.size", Operator.EQ, "5"),
    )
    assert problems_of(scenario("a", *conditions)) == [
        ("if[0].op", "'gt' needs a number field; 'file.name' is a text"),
        ("if[1].op", "'contains' needs a text field; 'file.size' is a number"),
        ("if[2].value", "must be a number, like 'file.size'"),
    ]


def test_unknown_trigger_is_reported() -> None:
    assert problems_of(scenario(trigger="moon")) == [("when", "unknown trigger 'moon'")]


def test_names_are_unique_across_files() -> None:
    first, second = validate_scenarios(
        FakeSource(
            LoadedScenario("one.yaml", scenario("same")),
            LoadedScenario("two.yaml", scenario("same")),
        ),
        EXECUTORS,
        {"BOT"},
    )
    assert first.problems == ()
    assert second.problems == (Problem("name", "'same' is already used in one.yaml"),)


def test_unreadable_files_keep_their_problems() -> None:
    broken = LoadedScenario("b.yaml", None, (Problem("file", "broken"),))
    assert validate_scenarios(FakeSource(broken), EXECUTORS, ()) == (broken,)


def test_secrets_must_be_set() -> None:
    request = Action("http_request", {"headers": {"X-Key": SecretRef("MY_KEY")}})
    message = Action("notify_telegram", {})
    item = Scenario("a", Trigger("file_created", {}), (), (request, message))
    (result,) = validate_scenarios(
        FakeSource(LoadedScenario("a.yaml", item)), EXECUTORS, ()
    )
    assert result.problems == (
        Problem(
            "do[0].http_request.headers.X-Key",
            "secret MY_KEY is not set in .env or the environment",
        ),
        Problem(
            "do[1].notify_telegram",
            "secret BOT is not set in .env or the environment",
        ),
    )
