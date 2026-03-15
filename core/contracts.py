from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterable

from core.models import PlannedMove, TrackInfo


class MetadataProvider(ABC):
    @abstractmethod
    def read_track(self, path: Path) -> TrackInfo:
        raise NotImplementedError


class FileSystemGateway(ABC):
    @abstractmethod
    def list_music_files(self, root: Path, extensions: tuple[str, ...]) -> list[Path]:
        raise NotImplementedError

    @abstractmethod
    def ensure_directory(self, path: Path) -> None:
        raise NotImplementedError

    @abstractmethod
    def exists(self, path: Path) -> bool:
        raise NotImplementedError

    @abstractmethod
    def move_file(self, source: Path, destination: Path) -> None:
        raise NotImplementedError


class OrganizationStrategy(ABC):
    @abstractmethod
    def build_destination(
        self, track: TrackInfo, destination_root: Path, template: str
    ) -> Path:
        raise NotImplementedError


class HistoryStore(ABC):
    @abstractmethod
    def write_operation(self, operation: dict) -> None:
        raise NotImplementedError

    @abstractmethod
    def read_last_operation(self) -> dict | None:
        raise NotImplementedError

    @abstractmethod
    def mark_undone(self, operation_id: str) -> None:
        raise NotImplementedError
