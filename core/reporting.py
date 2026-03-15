import json
from dataclasses import asdict
from pathlib import Path

from core.models import OperationSummary, PlannedMove, TrackInfo


def write_report(
    report_path: Path,
    summary: OperationSummary,
    tracks: list[TrackInfo],
    planned: list[PlannedMove],
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "summary": asdict(summary),
        "tracks": [
            {
                "source_path": str(track.source_path),
                "artist": track.artist,
                "album": track.album,
                "title": track.title,
                "track_number": track.track_number,
                "extension": track.extension,
            }
            for track in tracks
        ],
        "planned_moves": [
            {
                "from": str(item.source_path),
                "to": str(item.destination_path),
            }
            for item in planned
        ],
    }
    report_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def read_report(report_path: Path) -> dict | None:
    if not report_path.exists():
        return None
    return json.loads(report_path.read_text(encoding="utf-8"))
