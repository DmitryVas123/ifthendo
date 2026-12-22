"""Ports: what the use cases need, without saying who provides it."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from ifthendo.domain.scenario import Problem, Scenario


@dataclass(frozen=True)
class LoadedScenario:
    """One source file: a scenario, or the problems that prevented reading it."""

    file: str
    scenario: Scenario | None
    problems: tuple[Problem, ...] = ()


class ScenarioSourceError(Exception):
    """The scenarios cannot be read at all, for example a missing folder."""


class ScenarioSource(Protocol):
    def load(self) -> Sequence[LoadedScenario]:
        """Read every scenario. Raises ScenarioSourceError."""
        ...
