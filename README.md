# Music Organizer Application

## Features

- Organizes music files for Lidarr
- CLI with Rich output (`scan`, `organize`, `undo`, `report`)
- Spotify login + download support via `spotDL` in CLI and desktop
- Desktop app using PyQt6 (`QtApp` + `DesktopFacade`)
- SOLID architecture with separable domain, infrastructure, and UI layers
- Plugin hooks (`before_plan`, `after_organize`)
- Logging, dry-run mode, undo, custom templates, and summary reports

## Project Structure

- `core/` - domain models, contracts, organizer service, config, history, reporting
- `cli/` - Rich CLI entry point
- `desktop/` - desktop facade and PyQt6 app bootstrap
- `config/` - configuration files
- `tests/` - unit tests

## Install

```bash
pip install -e .
```

## Running the CLI

Default config:

```bash
python run_cli.py scan
python run_cli.py organize --dry-run
python run_cli.py organize
python run_cli.py undo
python run_cli.py report
python run_cli.py spotify-login --client-id <spotify-client-id> --client-secret <spotify-client-secret>
python run_cli.py spotify-download "https://open.spotify.com/track/..."
```

With explicit config file:

```bash
python run_cli.py --config config/default.yaml organize --dry-run
```

## Running the Desktop Bootstrap

```bash
python run_desktop.py
```

This launches the PyQt6 desktop window with working actions:

- `Scan`
- `Organize Dry-Run`
- `Organize` (with confirmation)
- `Undo` (with confirmation)
- `Load Report`
- `Theme Toggle` (Dark/Light)
- `Spotify Login` (client ID + client secret validation and save)
- `Download from Spotify` (spotDL)

The window provides:

- Source and destination folder pickers (`Browse`)
- Source and destination quick-open buttons (`Open`)
- A progress bar during organize operations
- Colored status logs (info/success/warning/error)
- Detected tracks and planned moves tables
- Search filters for both tracks and planned-moves tables
- A preview summary panel (total files, planned moves, collisions, skipped targets)
- Cancellation support for long organize operations (threaded worker + cancel button)
- Persisted desktop settings (last source, destination, and selected theme)

Install desktop dependencies first:

```bash
pip install -e .[desktop]
```

## Build Executables

Install build dependencies:

```bash
pip install -e .[build]
```

Build both executables:

```bash
python build_exe.py
```

Outputs are created by PyInstaller (typically under `dist/`).

## Configuration

Use [config/default.yaml](config/default.yaml) as the baseline:

- `source_root`: folder to scan for incoming music
- `destination_root`: Lidarr library folder layout target
- `history_file`: operation history for undo
- `report_file`: last operation report JSON
- `extensions`: music file extensions included in scan
- `template`: destination naming template
- `collision_suffix`: suffix for file name collisions
- `log_level`: logging verbosity
- `spotify_credentials_file`: local credentials file used by spotDL integration
- `spotify_download_root`: default output folder for Spotify downloads
- `spotdl_command`: spotDL executable name/path

Template placeholders available:

- `{artist}`
- `{album}`
- `{track_number:02d}`
- `{title}`
- `{extension}`

## Spotify Setup

1. Create a Spotify app and obtain a Client ID and Client Secret.
2. Run `python run_cli.py spotify-login --client-id <id> --client-secret <secret>`
	or use the desktop `Spotify Login` button.
3. Download music with `python run_cli.py spotify-download "<spotify-url>"`
	or the desktop `Download from Spotify` controls.

Note: this feature uses `spotDL`, which must be available in your environment.

## Tests

```bash
pip install -e .[dev]
pytest
```

## SOLID Notes

- Single Responsibility: scanning/planning/history/reporting are separate modules
- Open/Closed: strategy and plugin hooks are extensible
- Liskov Substitution: all gateways/providers are interface-based
- Interface Segregation: metadata/fs/history abstractions are split
- Dependency Inversion: organizer depends on contracts, not concrete classes

## PyQt6 Desktop Development

1. Add PyQt6 views and controllers in [desktop/app.py](desktop/app.py).
2. Inject and call `DesktopFacade.scan()`, `DesktopFacade.organize()`, and `DesktopFacade.undo()`.
3. Keep business logic in `core/` so CLI and desktop remain consistent.

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening pull requests.

## Security

Please read [SECURITY.md](SECURITY.md) to report vulnerabilities responsibly.

## Code of Conduct

Community participation is governed by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Author

Matteo Campana

## License

This project is licensed under the GNU Affero General Public License v3.0 or later.

- Full text: [LICENSE](LICENSE)
- Copyright notice: [COPYRIGHT](COPYRIGHT)
