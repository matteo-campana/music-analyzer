from __future__ import annotations

from collections.abc import Callable
import logging
import re
import uuid
from pathlib import Path

from core.contracts import (
    FileSystemGateway,
    MetadataProvider,
    OrganizationStrategy,
    HistoryStore,
)
from core.models import OperationSummary, PlannedMove, TrackInfo


class TemplateOrganizationStrategy(OrganizationStrategy):
    def build_destination(
        self, track: TrackInfo, destination_root: Path, template: str
    ) -> Path:
        safe_artist = _sanitize(track.artist)
        safe_album = _sanitize(track.album)
        safe_title = _sanitize(track.title)
        track_num = int(track.track_number) if track.track_number.isdigit() else 0

        relative_path = template.format(
            artist=safe_artist,
            album=safe_album,
            title=safe_title,
            track_number=track_num,
            extension=track.extension,
        )
        return destination_root / relative_path


def _sanitize(value: str) -> str:
    cleaned = re.sub(r"[\\/:*?\"<>|]", "_", value.strip())
    return cleaned or "Unknown"


class MusicOrganizer:
    def __init__(
        self,
        strategy: OrganizationStrategy,
        metadata_provider: MetadataProvider,
        fs_gateway: FileSystemGateway,
        history_store: HistoryStore,
        logger: logging.Logger | None = None,
    ):
        self.strategy = strategy
        self.metadata_provider = metadata_provider
        self.fs_gateway = fs_gateway
        self.history_store = history_store
        self.logger = logger or logging.getLogger("MusicOrganizer")

    def scan(self, source_root: Path, extensions: tuple[str, ...]) -> list[TrackInfo]:
        self.logger.info("Scanning source root: %s", source_root)
        files = self.fs_gateway.list_music_files(source_root, extensions)
        tracks = [self.metadata_provider.read_track(path) for path in files]
        self.logger.info("Scan complete. Found %d music file(s).", len(tracks))
        return tracks

    def plan(
        self, tracks: list[TrackInfo], destination_root: Path, config: dict
    ) -> list[PlannedMove]:
        template = config["template"]
        suffix = config.get("collision_suffix", " (duplicate {index})")

        planned: list[PlannedMove] = []
        seen_destinations: set[Path] = set()
        for track in tracks:
            base_destination = self.strategy.build_destination(
                track, destination_root, template
            )
            destination = self._resolve_collision(
                base_destination, seen_destinations, suffix
            )
            seen_destinations.add(destination)
            planned.append(
                PlannedMove(source_path=track.source_path, destination_path=destination)
            )
        return planned

    def organize(
        self,
        planned_moves: list[PlannedMove],
        dry_run: bool = False,
        progress_callback: Callable[[int, int], None] | None = None,
        should_cancel_callback: Callable[[], bool] | None = None,
    ) -> OperationSummary:
        moved = 0
        skipped = 0
        move_records: list[dict] = []
        total = len(planned_moves)

        for index, item in enumerate(planned_moves, start=1):
            if should_cancel_callback is not None and should_cancel_callback():
                self.logger.warning("Organize canceled by user.")
                break

            if self.fs_gateway.exists(item.destination_path):
                skipped += 1
                self.logger.warning(
                    "Skipped existing target: %s", item.destination_path
                )
            else:
                if not dry_run:
                    self.fs_gateway.ensure_directory(item.destination_path.parent)
                    self.fs_gateway.move_file(item.source_path, item.destination_path)
                moved += 1
                move_records.append(
                    {
                        "from": str(item.source_path),
                        "to": str(item.destination_path),
                    }
                )

            if progress_callback is not None:
                progress_callback(index, total)

        summary = OperationSummary(
            scanned=len(planned_moves),
            planned=len(planned_moves),
            moved=moved,
            skipped=skipped,
            dry_run=dry_run,
        )

        if not dry_run and move_records:
            operation_id = str(uuid.uuid4())
            self.history_store.write_operation(
                {
                    "operation_id": operation_id,
                    "undone": False,
                    "moves": move_records,
                }
            )

        return summary

    def undo_last(self) -> int:
        operation = self.history_store.read_last_operation()
        if not operation:
            self.logger.info("No operation to undo.")
            return 0

        moves = operation.get("moves", [])
        restored = 0
        for item in reversed(moves):
            source = Path(item["to"])
            destination = Path(item["from"])
            if not self.fs_gateway.exists(source):
                continue
            self.fs_gateway.ensure_directory(destination.parent)
            self.fs_gateway.move_file(source, destination)
            restored += 1

        self.history_store.mark_undone(operation["operation_id"])
        return restored

    @staticmethod
    def _resolve_collision(
        base_destination: Path, seen: set[Path], suffix_template: str
    ) -> Path:
        if base_destination not in seen:
            return base_destination

        index = 1
        while True:
            suffix = suffix_template.format(index=index)
            candidate = base_destination.with_name(
                f"{base_destination.stem}{suffix}{base_destination.suffix}"
            )
            if candidate not in seen:
                return candidate
            index += 1
