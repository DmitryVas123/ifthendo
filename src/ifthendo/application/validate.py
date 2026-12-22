"""Use case: check scenarios without running them."""

from collections.abc import Collection, Iterator, Mapping
from dataclasses import replace

from ifthendo.application.ports import ActionExecutor, LoadedScenario, ScenarioSource
from ifthendo.domain.scenario import Problem, Scenario, SecretRef, find_problems


def validate_scenarios(
    source: ScenarioSource,
    executors: Mapping[str, ActionExecutor],
    secret_names: Collection[str],
) -> tuple[LoadedScenario, ...]:
    """Load all scenarios and add the problems the source cannot see.

    The source checks the form of each file. This adds the meaning (do the used
    fields exist? are the secrets set?) and the names, which must be unique across
    files.
    """
    checked: list[LoadedScenario] = []
    first_file: dict[str, str] = {}
    for loaded in source.load():
        if loaded.scenario is None:
            checked.append(loaded)
            continue
        problems = loaded.problems + find_problems(loaded.scenario)
        problems += tuple(_action_problems(loaded.scenario, executors, secret_names))
        name = loaded.scenario.name
        if name in first_file:
            problems += (
                Problem("name", f"'{name}' is already used in {first_file[name]}"),
            )
        else:
            first_file[name] = loaded.file
        checked.append(replace(loaded, problems=problems))
    return tuple(checked)


def _action_problems(
    scenario: Scenario,
    executors: Mapping[str, ActionExecutor],
    secret_names: Collection[str],
) -> Iterator[Problem]:
    for index, action in enumerate(scenario.actions):
        where = f"do[{index}].{action.type}"
        executor = executors.get(action.type)
        if executor is None:
            yield Problem(where, "nothing can execute this action")
            continue
        for name in sorted(executor.secrets):
            if name not in secret_names:
                yield Problem(where, _not_set(name))
        for place, value in action.leaves():
            if isinstance(value, SecretRef) and value.name not in secret_names:
                yield Problem(f"{where}.{place}", _not_set(value.name))


def _not_set(name: str) -> str:
    return f"secret {name} is not set in .env or the environment"
