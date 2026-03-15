from pathlib import Path

from core.configuration import DEFAULT_CONFIG
from core.filesystem import LocalFileSystemGateway
from core.history import JsonLinesHistoryStore
from core.metadata import FilenameMetadataProvider
from core.music_organizer import MusicOrganizer, TemplateOrganizationStrategy


def _build_organizer(history_file: Path) -> MusicOrganizer:
    return MusicOrganizer(
        strategy=TemplateOrganizationStrategy(),
        metadata_provider=FilenameMetadataProvider(),
        fs_gateway=LocalFileSystemGateway(),
        history_store=JsonLinesHistoryStore(history_file),
    )


def test_organize_and_undo(tmp_path: Path):
    incoming = tmp_path / "incoming"
    library = tmp_path / "library"
    processed = tmp_path / "processed"
    history_file = processed / "history.jsonl"

    incoming.mkdir(parents=True, exist_ok=True)
    track = incoming / "Artist - Album - 1 - Song.mp3"
    track.write_text("dummy", encoding="utf-8")

    organizer = _build_organizer(history_file)
    config = dict(DEFAULT_CONFIG)

    tracks = organizer.scan(incoming, tuple(config["extensions"]))
    planned = organizer.plan(tracks, library, config)
    summary = organizer.organize(planned, dry_run=False)

    assert summary.moved == 1
    assert not track.exists()
    assert planned[0].destination_path.exists()

    restored = organizer.undo_last()
    assert restored == 1
    assert track.exists()


def test_dry_run_does_not_move(tmp_path: Path):
    incoming = tmp_path / "incoming"
    library = tmp_path / "library"
    history_file = tmp_path / "processed" / "history.jsonl"
    incoming.mkdir(parents=True, exist_ok=True)

    track = incoming / "Artist - Track.mp3"
    track.write_text("dummy", encoding="utf-8")

    organizer = _build_organizer(history_file)
    config = dict(DEFAULT_CONFIG)
    tracks = organizer.scan(incoming, tuple(config["extensions"]))
    planned = organizer.plan(tracks, library, config)
    summary = organizer.organize(planned, dry_run=True)

    assert summary.dry_run is True
    assert track.exists()
