"""Connect adapters to the core. The only module that knows both sides."""

from pathlib import Path

from ifthendo.adapters.yaml_files import YamlScenarioSource
from ifthendo.application.ports import ScenarioSource


def scenario_source(path: Path) -> ScenarioSource:
    return YamlScenarioSource(path)
