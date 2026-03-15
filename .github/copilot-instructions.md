# Music Analyzer — Copilot Instructions

## Architecture & SOLID Principles

- **Single Responsibility**: Each module owns exactly one concern. Scanning, planning,
  organizing, history, config, reporting, and UI are all separate modules.
- **Open/Closed**: Extend behavior via `OrganizationStrategy`, `MetadataProvider`,
  `FileSystemGateway`, and `HistoryStore` abstractions in `core/contracts.py`.
  Never modify a concrete class to add a new variant — add a new class.
- **Liskov Substitution**: Every concrete class must be a drop-in replacement for its
  abstract contract. Do not widen preconditions or narrow postconditions.
- **Interface Segregation**: Keep contracts small and focused. Do not merge unrelated
  methods into a single ABC. See `core/contracts.py` for the approved split.
- **Dependency Inversion**: `MusicOrganizer` and all high-level services depend on
  abstractions, not on `LocalFileSystemGateway`, `FilenameMetadataProvider`, etc.
  Wire concrete implementations in `core/bootstrap.py` only.

## Module Layout

```
core/         domain logic — models, contracts, organizer, metadata, fs, history,
              config, reporting, bootstrap, plugin_manager
cli/          Rich interactive + non-interactive CLI only
desktop/      DesktopFacade + QtsenseApp bootstrap only
config/       YAML/JSON configuration files
tests/        pytest unit and integration tests
run_cli.py    thin launcher for CLI
run_desktop.py  thin launcher for desktop
build_exe.py  PyInstaller build script
```

Never put business logic in `cli/` or `desktop/`. Those layers call `DesktopFacade`
or functions in `core/bootstrap.py` only.

## Python Style

- **Minimum Python version**: 3.11 — use modern built-in generics (`list[str]`,
  `dict[str, int]`, `tuple[str, ...]`, `str | None`) everywhere.
- Add `from __future__ import annotations` at the top of every new module.
- Use `pathlib.Path` for all file system paths. Never use raw strings for paths.
- Use dataclasses (`@dataclass(frozen=True)`) for value objects in `core/models.py`.
- No `os.system()` or `os.popen()`. Use `subprocess.run(..., check=True)` instead.

## CLI (Rich)

- The CLI **must have an interactive menu loop** as its default mode (no subcommand).
- Subcommands (`scan`, `organize`, `undo`, `report`) are preserved for scripting.
- Use `rich.prompt.Prompt` and `rich.prompt.Confirm` for all user input.
- Use `rich.progress.Progress` with `SpinnerColumn` for any file I/O operation.
- Use `rich.table.Table` with styled columns for all list output.
- Use `rich.panel.Panel.fit()` for single-line status messages.
- **Always ask for confirmation** (`Confirm.ask(..., default=False)`) before any
  destructive or irreversible action (moving files, undo).

## Desktop (Qtsense)

- The desktop app must share the exact same backend as the CLI via `DesktopFacade`.
- `DesktopFacade` in `desktop/app.py` is the only entry point to `core/` from the UI.
- Never duplicate organizer logic in `desktop/app.py`.
- Gracefully handle missing `qtsense` with an `ImportError` check and a clear message.

## Configuration

- Default config lives in `config/default.yaml` and mirrored in `core/configuration.DEFAULT_CONFIG`.
  Keep them in sync.
- Config is loaded via `core/configuration.load_config()`. Never read config files
  directly in CLI or desktop code.
- Supported formats: JSON and YAML (via `pyyaml`).
- State files (history, reports) go under `.music_analyzer/processed/`, never inside `data/`.

## File Operations & Safety

- **Always implement dry-run mode** for any command that moves or modifies files.
- **Always implement undo** for any commit operation — write to `.music_analyzer/processed/operation_history.jsonl` using `JsonLinesHistoryStore`.
- Detect and resolve filename collisions with `collision_suffix` before moving.
- Sanitize all user-supplied path segments with `_sanitize()` (strip `\ / : * ? " < > |`).

## Lidarr Folder Layout

The default template produces Lidarr-compatible paths:

```
{artist}/{album}/{track_number:02d} - {title}{extension}
```

This is the canonical structure. Do not change the default template without updating
both `config/default.yaml` and `core/configuration.DEFAULT_CONFIG`.

## Plugins

- Plugins implement `core/plugin_manager.Plugin` with `before_plan(tracks)` and
  `after_organize(summary)` lifecycle hooks.
- Register plugins via `PluginManager.register()` in `core/bootstrap.py`.
- Plugins must return the (possibly mutated) argument they receive.

## Testing

- Use `pytest` with `tmp_path` fixtures for all file-system tests.
- Mock nothing that can be tested with a real `tmp_path`. Only mock external I/O
  (network, OS-specific APIs).
- Test file: `tests/test_music_organizer.py` for organizer tests.
- All new core features need at least one happy-path test and one edge-case test.
- Run tests with:
  ```
  C:/Users/matte/AppData/Local/Programs/Python/Python313/python.exe -m pytest -q
  ```

## Build & Packaging

- Use `pyproject.toml` — never `setup.py`.
- Executables are built with PyInstaller via `build_exe.py` using `subprocess.run`.
  Never use `os.system()` in build scripts.
- Optional dependency groups: `desktop`, `build`, `dev` — defined in `pyproject.toml`.

## What NOT to Do

- Do not add docstrings or comments to code that was not changed in the current task.
- Do not create summary or changelog markdown files after completing tasks.
- Do not add error handling for scenarios internal code guarantees cannot occur.
- Do not introduce new abstractions unless they are immediately needed.
- Do not put state files or operation artifacts inside `data/`.
