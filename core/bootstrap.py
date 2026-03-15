import logging
from pathlib import Path

from core.configuration import load_config
from core.filesystem import LocalFileSystemGateway
from core.history import JsonLinesHistoryStore
from core.metadata import FilenameMetadataProvider
from core.music_organizer import MusicOrganizer, TemplateOrganizationStrategy
from core.plugin_manager import PluginManager


def _normalize_state_path(path_value: str, fallback_name: str) -> Path:
    path = Path(path_value)
    conflict_parent = None
    for parent in [path.parent, *path.parents]:
        if parent == Path("."):
            continue
        if parent.exists() and parent.is_file():
            conflict_parent = parent
            break

    if conflict_parent is None:
        return path

    fallback = Path(".music_analyzer") / "processed" / fallback_name
    logging.getLogger("MusicOrganizer").warning(
        "State path conflict detected at %s. Falling back to %s",
        conflict_parent,
        fallback,
    )
    return fallback


def build_organizer(config: dict) -> tuple[MusicOrganizer, PluginManager]:
    logging.getLogger().setLevel(
        getattr(logging, config.get("log_level", "INFO").upper(), logging.INFO)
    )
    history_path = _normalize_state_path(
        config["history_file"], "operation_history.jsonl"
    )
    config["history_file"] = str(history_path)
    report_path = _normalize_state_path(config["report_file"], "last_report.json")
    config["report_file"] = str(report_path)

    history_store = JsonLinesHistoryStore(history_path)
    organizer = MusicOrganizer(
        strategy=TemplateOrganizationStrategy(),
        metadata_provider=FilenameMetadataProvider(),
        fs_gateway=LocalFileSystemGateway(),
        history_store=history_store,
    )
    plugin_manager = PluginManager()
    return organizer, plugin_manager


def load_and_build(
    config_path: str | None = None,
) -> tuple[dict, MusicOrganizer, PluginManager]:
    config = load_config(config_path)
    organizer, plugin_manager = build_organizer(config)
    return config, organizer, plugin_manager
