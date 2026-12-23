"""Connect adapters to the core. The only module that knows both sides."""

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from ifthendo.adapters.env_file import EnvFileError, read_env_file
from ifthendo.adapters.http_actions import HttpRequestExecutor, TelegramExecutor
from ifthendo.adapters.local_files import LocalFolders, event_for_file
from ifthendo.adapters.sqlite import SqliteRunStore, exclusive_lock
from ifthendo.adapters.system_clock import SystemClock
from ifthendo.adapters.yaml_files import YamlScenarioSource
from ifthendo.application.execute import recover_interrupted
from ifthendo.application.ports import (
    ActionExecutor,
    Clock,
    Folders,
    RunStore,
    RunStoreError,
    ScenarioSource,
)
from ifthendo.domain.event import Event

ENV_PREFIX = "IFTHENDO_"
DATA_DIR = "IFTHENDO_DATA_DIR"
DATABASE = "ifthendo.db"
LOCK = "ifthendo.lock"
STOP_REQUEST = "ifthendo.stop"  # ADR-014


class SettingsError(Exception):
    """The settings cannot be read."""


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    secrets: Mapping[str, str] = field(repr=False)

    @property
    def database(self) -> Path:
        return self.data_dir / DATABASE

    @property
    def stop_request(self) -> Path:
        return self.data_dir / STOP_REQUEST


def load_settings(folder: Path) -> Settings:
    """Read ``.env`` in the folder; the environment wins over it.

    From the environment only names with our prefix are used, so a scenario
    copied from elsewhere cannot ask for another program's secrets.
    """
    try:
        values = read_env_file(folder / ".env")
    except EnvFileError as error:
        raise SettingsError(str(error)) from error
    values |= {
        name: value
        for name, value in os.environ.items()
        if name.startswith(ENV_PREFIX) and value
    }
    data_dir = folder / Path(values.pop(DATA_DIR, "data")).expanduser()
    return Settings(data_dir, values)


def scenario_source(path: Path) -> ScenarioSource:
    return YamlScenarioSource(path)


def executors(settings: Settings) -> Mapping[str, ActionExecutor]:
    return {
        "http_request": HttpRequestExecutor(settings.secrets),
        "notify_telegram": TelegramExecutor(settings.secrets),
    }


def clock() -> Clock:
    return SystemClock()


def folders() -> Folders:
    return LocalFolders()


def file_event(path: Path) -> Event:
    return event_for_file(path)


@contextmanager
def open_store(settings: Settings) -> Iterator[RunStore]:
    """Open the history for running scenarios. Only one process can do this."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(settings.data_dir / LOCK) as acquired:
        if not acquired:
            raise RunStoreError(
                "another ifthendo is running scenarios right now, "
                "perhaps ifthendo serve"
            )
        store = SqliteRunStore(settings.database)
        try:
            recover_interrupted(store, clock())
            yield store
        finally:
            store.close()


def service_running(settings: Settings) -> bool:
    """True while another process holds the lock: ``serve``, or a ``run``."""
    if not settings.data_dir.exists():
        return False
    with exclusive_lock(settings.data_dir / LOCK) as acquired:
        return not acquired


def request_stop(settings: Settings) -> bool:
    """Ask a running service to stop (ADR-014); False if nothing is running."""
    if not service_running(settings):
        return False
    settings.stop_request.touch()
    return True


def take_stop_request(settings: Settings) -> bool:
    """True once for each stop request; the request is deleted."""
    try:
        settings.stop_request.unlink()
    except FileNotFoundError:
        return False
    return True


@contextmanager
def open_history(settings: Settings) -> Iterator[RunStore | None]:
    """Open the history for reading; None if nothing was ever stored.

    Runs left behind by a dead process are marked first. If another process is
    running a scenario, its run is alive and stays as it is.
    """
    if not settings.database.exists():
        yield None
        return
    store = SqliteRunStore(settings.database)
    try:
        with exclusive_lock(settings.data_dir / LOCK) as acquired:
            if acquired:
                recover_interrupted(store, clock())
        yield store
    finally:
        store.close()
