from pathlib import Path

from core.contracts import MetadataProvider
from core.models import TrackInfo


class FilenameMetadataProvider(MetadataProvider):
    def read_track(self, path: Path) -> TrackInfo:
        stem = path.stem
        artist = "Unknown Artist"
        album = "Unknown Album"
        track_number = "00"
        title = stem

        # Expected pattern: Artist - Album - TrackNumber - Title
        parts = [item.strip() for item in stem.split(" - ") if item.strip()]
        if len(parts) >= 4:
            artist, album, track_number = parts[0], parts[1], parts[2]
            title = " - ".join(parts[3:])
        elif len(parts) >= 2:
            artist = parts[0]
            title = " - ".join(parts[1:])

        track_number = self._normalize_track_number(track_number)

        return TrackInfo(
            source_path=path,
            artist=artist,
            album=album,
            title=title,
            track_number=track_number,
            extension=path.suffix.lower(),
        )

    @staticmethod
    def _normalize_track_number(track_number: str) -> str:
        digits = "".join(ch for ch in track_number if ch.isdigit())
        if not digits:
            return "00"
        if len(digits) == 1:
            return f"0{digits}"
        return digits[:2]
