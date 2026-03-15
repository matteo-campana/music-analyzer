import json
from pathlib import Path

DEFAULT_CONFIG = {
    "source_root": "data/incoming",
    "destination_root": "data/lidarr_library",
    "history_file": ".music_analyzer/processed/operation_history.jsonl",
    "report_file": ".music_analyzer/processed/last_report.json",
    "spotify_credentials_file": ".music_analyzer/processed/spotify_credentials.json",
    "spotify_download_root": "data/incoming",
    "spotdl_command": "spotdl",
    "extensions": [".mp3", ".flac", ".m4a", ".ogg"],
    "template": "{artist}/{album}/{track_number:02d} - {title}{extension}",
    "collision_suffix": " (duplicate {index})",
    "log_level": "INFO",
}


def load_config(config_path: str | None = None) -> dict:
    config = dict(DEFAULT_CONFIG)
    if not config_path:
        return config

    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    content = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".json"}:
        user_config = json.loads(content)
    elif path.suffix.lower() in {".yaml", ".yml"}:
        user_config = _load_yaml(content)
    else:
        raise ValueError("Config must be JSON or YAML")

    if not isinstance(user_config, dict):
        raise ValueError("Config root must be an object")

    config.update(user_config)
    return config


def _load_yaml(content: str) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "YAML config requires pyyaml. Install with: pip install pyyaml"
        ) from exc

    parsed = yaml.safe_load(content)
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise ValueError("YAML config root must be an object")
    return parsed
