from __future__ import annotations

import subprocess


def _run_pyinstaller(entry_script: str, output_name: str) -> None:
    command = [
        "pyinstaller",
        "--onefile",
        "--name",
        output_name,
        entry_script,
    ]
    subprocess.run(command, check=True)


def build_cli():
    _run_pyinstaller("run_cli.py", "music-organizer-cli")


def build_desktop():
    _run_pyinstaller("run_desktop.py", "music-organizer-desktop")


if __name__ == "__main__":
    build_cli()
    build_desktop()
