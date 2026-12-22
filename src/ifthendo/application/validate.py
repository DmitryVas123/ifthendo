"""Use case: check scenarios without running them."""

from dataclasses import replace

from ifthendo.application.ports import LoadedScenario, ScenarioSource
from ifthendo.domain.scenario import Problem, find_problems


def validate_scenarios(source: ScenarioSource) -> tuple[LoadedScenario, ...]:
    """Load all scenarios and add the problems the source cannot see.

    The source checks the form of each file. This adds the meaning (do the used
    fields exist?) and the names, which must be unique across files.
    """
    checked: list[LoadedScenario] = []
    first_file: dict[str, str] = {}
    for loaded in source.load():
        if loaded.scenario is None:
            checked.append(loaded)
            continue
        problems = loaded.problems + find_problems(loaded.scenario)
        name = loaded.scenario.name
        if name in first_file:
            problems += (
                Problem("name", f"'{name}' is already used in {first_file[name]}"),
            )
        else:
            first_file[name] = loaded.file
        checked.append(replace(loaded, problems=problems))
    return tuple(checked)
