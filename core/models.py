from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TrackInfo:
    source_path: Path
    artist: str
    album: str
    title: str
    track_number: str
    extension: str


@dataclass(frozen=True)
class PlannedMove:
    source_path: Path
    destination_path: Path


@dataclass(frozen=True)
class OperationSummary:
    scanned: int
    planned: int
    moved: int
    skipped: int
    dry_run: bool
