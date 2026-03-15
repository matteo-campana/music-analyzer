from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from rich.columns import Columns
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
)
from rich.prompt import Confirm, Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from core.bootstrap import load_and_build
from core.models import OperationSummary
from core.reporting import read_report, write_report
from core.spotify_service import SpotifyService

console = Console()

_MENU_CHOICES = {
    "1": ("Scan", "scan"),
    "2": ("Organize (dry-run)", "organize-dryrun"),
    "3": ("Organize (move files)", "organize"),
    "4": ("Undo last operation", "undo"),
    "5": ("View last report", "report"),
    "6": ("Settings", "settings"),
    "7": ("Spotify Login", "spotify-login"),
    "8": ("Spotify Download", "spotify-download"),
    "0": ("Exit", "exit"),
}


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------


def _banner() -> None:
    console.print()
    console.print(
        Panel.fit(
            "[bold cyan]Music Organizer[/bold cyan]  [dim]for Lidarr[/dim]",
            border_style="cyan",
        )
    )
    console.print()


def _main_menu() -> None:
    console.print(Rule("[bold]Main Menu[/bold]"))
    items = [
        Panel(f"[bold]{key}[/bold]  {label}", expand=False)
        for key, (label, _) in _MENU_CHOICES.items()
    ]
    console.print(Columns(items))
    console.print()


def _table_from_summary(summary: OperationSummary, title: str) -> Table:
    table = Table(title=title, show_header=True, header_style="bold magenta")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Scanned", str(summary.scanned))
    table.add_row("Planned", str(summary.planned))
    table.add_row("[green]Moved[/green]", f"[green]{summary.moved}[/green]")
    table.add_row("[yellow]Skipped[/yellow]", f"[yellow]{summary.skipped}[/yellow]")
    table.add_row("Dry Run", "[cyan]Yes[/cyan]" if summary.dry_run else "[red]No[/red]")
    return table


def _print_tracks(tracks) -> None:
    if not tracks:
        console.print(Panel.fit("[yellow]No tracks found.[/yellow]"))
        return
    table = Table(title=f"Detected Tracks ({len(tracks)})", show_lines=True)
    table.add_column("Artist", style="cyan")
    table.add_column("Album", style="magenta")
    table.add_column("#", justify="right")
    table.add_column("Title")
    table.add_column("Source", style="dim", no_wrap=False)
    for track in tracks:
        table.add_row(
            track.artist,
            track.album,
            track.track_number,
            track.title,
            str(track.source_path),
        )
    console.print(table)


def _print_planned_moves(planned) -> None:
    if not planned:
        console.print(Panel.fit("[yellow]No moves planned.[/yellow]"))
        return
    table = Table(title=f"Planned Moves ({len(planned)})", show_lines=True)
    table.add_column("From", style="dim")
    table.add_column("To", style="green")
    for item in planned:
        table.add_row(str(item.source_path), str(item.destination_path))
    console.print(table)


def _print_settings(config: dict) -> None:
    table = Table(title="Current Settings", show_header=True, header_style="bold")
    table.add_column("Key", style="cyan")
    table.add_column("Value")
    for key, value in config.items():
        display = ", ".join(value) if isinstance(value, list) else str(value)
        table.add_row(key, display)
    console.print(table)


# ---------------------------------------------------------------------------
# Command implementations
# ---------------------------------------------------------------------------


def _do_scan(organizer, plugin_manager, source_root: Path, extensions: tuple) -> list:
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task("Scanning music files…", total=None)
        tracks = organizer.scan(source_root, extensions)
        tracks = plugin_manager.run_before_plan(tracks)
    _print_tracks(tracks)
    console.print(
        Panel.fit(
            f"[bold green]Scan complete.[/bold green] Found [bold]{len(tracks)}[/bold] file(s)."
        )
    )
    return tracks


def _do_organize(
    organizer,
    plugin_manager,
    source_root: Path,
    destination_root: Path,
    extensions: tuple,
    config: dict,
    report_path: Path,
    dry_run: bool,
) -> None:
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task("Scanning music files…", total=None)
        tracks = organizer.scan(source_root, extensions)
        tracks = plugin_manager.run_before_plan(tracks)

    _print_tracks(tracks)

    if not tracks:
        return

    planned = organizer.plan(tracks, destination_root, config)
    _print_planned_moves(planned)

    if dry_run:
        console.print(Panel.fit("[cyan]Dry-run complete. No files were moved.[/cyan]"))
        write_report(
            report_path,
            OperationSummary(
                scanned=len(planned),
                planned=len(planned),
                moved=len(planned),
                skipped=0,
                dry_run=True,
            ),
            tracks,
            planned,
        )
        return

    if not Confirm.ask(
        f"\n  Move [bold]{len(planned)}[/bold] file(s) to [cyan]{destination_root}[/cyan]?",
        default=False,
    ):
        console.print("[yellow]Aborted.[/yellow]")
        return

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Organizing files…", total=len(planned))
        # Delegate to organizer but simulate per-file progress by wrapping moves
        summary = _organize_with_progress(organizer, planned, progress, task)

    summary = plugin_manager.run_after_organize(summary)
    write_report(report_path, summary, tracks, planned)
    console.print(_table_from_summary(summary, "Organization Summary"))


def _organize_with_progress(organizer, planned, progress, task) -> OperationSummary:
    import uuid
    from core.models import OperationSummary

    moved = 0
    skipped = 0
    move_records = []

    for item in planned:
        if organizer.fs_gateway.exists(item.destination_path):
            skipped += 1
        else:
            organizer.fs_gateway.ensure_directory(item.destination_path.parent)
            organizer.fs_gateway.move_file(item.source_path, item.destination_path)
            moved += 1
            move_records.append(
                {"from": str(item.source_path), "to": str(item.destination_path)}
            )
        progress.advance(task)

    if move_records:
        organizer.history_store.write_operation(
            {
                "operation_id": str(uuid.uuid4()),
                "undone": False,
                "moves": move_records,
            }
        )

    return OperationSummary(
        scanned=len(planned),
        planned=len(planned),
        moved=moved,
        skipped=skipped,
        dry_run=False,
    )


def _do_undo(organizer) -> None:
    if not Confirm.ask("  Undo the last organize operation?", default=False):
        console.print("[yellow]Aborted.[/yellow]")
        return
    with Progress(
        SpinnerColumn(),
        TextColumn("{task.description}"),
        transient=True,
        console=console,
    ) as p:
        p.add_task("Restoring files…", total=None)
        restored = organizer.undo_last()
    console.print(Panel.fit(f"[bold green]Restored {restored} file(s).[/bold green]"))


def _do_report(report_path: Path) -> None:
    report = read_report(report_path)
    if not report:
        console.print(Panel.fit("[yellow]No report found.[/yellow]"))
        return
    sd = report.get("summary", {})
    summary = OperationSummary(
        scanned=int(sd.get("scanned", 0)),
        planned=int(sd.get("planned", 0)),
        moved=int(sd.get("moved", 0)),
        skipped=int(sd.get("skipped", 0)),
        dry_run=bool(sd.get("dry_run", False)),
    )
    console.print(_table_from_summary(summary, "Last Report Summary"))

    moves = report.get("planned_moves", [])
    if moves and Confirm.ask(f"  Show {len(moves)} planned move(s)?", default=False):
        table = Table(title="Moves in Last Report", show_lines=True)
        table.add_column("From", style="dim")
        table.add_column("To", style="green")
        for m in moves:
            table.add_row(m.get("from", ""), m.get("to", ""))
        console.print(table)


def _do_spotify_login(
    spotify_service: SpotifyService,
    client_id: str | None = None,
    client_secret: str | None = None,
) -> int:
    input_client_id = (client_id or Prompt.ask("  Spotify Client ID")).strip()
    input_client_secret = (
        client_secret or Prompt.ask("  Spotify Client Secret", password=True)
    ).strip()

    if not input_client_id or not input_client_secret:
        console.print(Panel.fit("[red]Client ID and Client Secret are required.[/red]"))
        return 1

    is_valid, message = spotify_service.validate_credentials(
        input_client_id,
        input_client_secret,
    )
    if not is_valid:
        console.print(Panel.fit(f"[red]{message}[/red]"))
        return 1

    spotify_service.save_credentials(input_client_id, input_client_secret)
    console.print(Panel.fit(f"[bold green]{message} Saved locally.[/bold green]"))
    return 0


def _do_spotify_download(
    spotify_service: SpotifyService,
    default_output: Path,
    spotify_url: str | None = None,
    output_root: Path | None = None,
    audio_format: str = "mp3",
) -> int:
    target_url = (
        spotify_url or Prompt.ask("  Spotify URL (track/album/playlist)")
    ).strip()
    target_output = output_root or Path(
        Prompt.ask("  Download folder", default=str(default_output))
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task("Downloading with spotDL...", total=None)
        output = spotify_service.download(
            target_url,
            target_output,
            audio_format=audio_format,
        )

    preview = "\n".join(output.splitlines()[-3:]).strip()
    console.print(
        Panel.fit(
            "[bold green]Spotify download completed.[/bold green]\n"
            f"Saved under: [cyan]{target_output}[/cyan]\n"
            f"{preview}"
        )
    )
    return 0


# ---------------------------------------------------------------------------
# Interactive prompt helpers
# ---------------------------------------------------------------------------


def _ask_source(config: dict) -> Path:
    default = config["source_root"]
    value = Prompt.ask(f"  Source root", default=default)
    return Path(value)


def _ask_destination(config: dict) -> Path:
    default = config["destination_root"]
    value = Prompt.ask(f"  Destination root", default=default)
    return Path(value)


# ---------------------------------------------------------------------------
# Interactive loop
# ---------------------------------------------------------------------------


def _interactive_loop(
    config: dict,
    organizer,
    plugin_manager,
    spotify_service: SpotifyService,
) -> int:
    extensions = tuple(item.lower() for item in config["extensions"])
    report_path = Path(config["report_file"])

    _banner()

    while True:
        _main_menu()
        choice = Prompt.ask(
            "  [bold]Choose an option[/bold]",
            choices=list(_MENU_CHOICES.keys()),
            default="0",
        )
        _, action = _MENU_CHOICES[choice]
        console.print()

        if action == "exit":
            console.print(Panel.fit("[bold]Goodbye![/bold]", border_style="dim"))
            return 0

        if action == "scan":
            source_root = _ask_source(config)
            console.print()
            _do_scan(organizer, plugin_manager, source_root, extensions)

        elif action == "organize-dryrun":
            source_root = _ask_source(config)
            destination_root = _ask_destination(config)
            console.print()
            _do_organize(
                organizer,
                plugin_manager,
                source_root,
                destination_root,
                extensions,
                config,
                report_path,
                dry_run=True,
            )

        elif action == "organize":
            source_root = _ask_source(config)
            destination_root = _ask_destination(config)
            console.print()
            _do_organize(
                organizer,
                plugin_manager,
                source_root,
                destination_root,
                extensions,
                config,
                report_path,
                dry_run=False,
            )

        elif action == "undo":
            console.print()
            _do_undo(organizer)

        elif action == "report":
            console.print()
            _do_report(report_path)

        elif action == "settings":
            console.print()
            _print_settings(config)

        elif action == "spotify-login":
            console.print()
            _do_spotify_login(spotify_service)

        elif action == "spotify-download":
            console.print()
            try:
                _do_spotify_download(
                    spotify_service,
                    default_output=Path(config["spotify_download_root"]),
                )
            except Exception as exc:
                console.print(Panel.fit(f"[red]{exc}[/red]"))

        console.print()


# ---------------------------------------------------------------------------
# Non-interactive (scriptable) entry point
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Music Organizer — run without subcommands for interactive mode.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Omit the subcommand to launch the interactive menu.",
    )
    parser.add_argument("--config", help="Path to JSON/YAML config file", default=None)

    subparsers = parser.add_subparsers(dest="command")

    scan_p = subparsers.add_parser("scan", help="Scan and preview detected tracks")
    scan_p.add_argument("--source", default=None)

    org_p = subparsers.add_parser("organize", help="Organize files into target layout")
    org_p.add_argument("--source", default=None)
    org_p.add_argument("--destination", default=None)
    org_p.add_argument("--dry-run", action="store_true")

    login_p = subparsers.add_parser(
        "spotify-login",
        help="Store and validate Spotify client credentials for spotDL",
    )
    login_p.add_argument("--client-id", default=None)
    login_p.add_argument("--client-secret", default=None)

    dl_p = subparsers.add_parser(
        "spotify-download",
        help="Download from Spotify URL using spotDL",
    )
    dl_p.add_argument("url", help="Spotify track/album/playlist URL")
    dl_p.add_argument("--output", default=None)
    dl_p.add_argument("--format", dest="audio_format", default="mp3")

    subparsers.add_parser("undo", help="Undo the latest non-undone organize operation")
    subparsers.add_parser("report", help="Show the last saved report")

    return parser


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
        handlers=[RichHandler(console=console)],
    )
    config, organizer, plugin_manager = load_and_build(args.config)
    spotify_service = SpotifyService(
        credentials_file=Path(config["spotify_credentials_file"]),
        spotdl_command=config.get("spotdl_command", "spotdl"),
    )

    # No subcommand → interactive mode
    if not args.command:
        return _interactive_loop(config, organizer, plugin_manager, spotify_service)

    # Subcommand → non-interactive scriptable mode
    source_root = (
        Path(args.source)
        if getattr(args, "source", None)
        else Path(config["source_root"])
    )
    destination_root = (
        Path(args.destination)
        if getattr(args, "destination", None)
        else Path(config["destination_root"])
    )
    extensions = tuple(item.lower() for item in config["extensions"])
    report_path = Path(config["report_file"])

    if args.command == "scan":
        _do_scan(organizer, plugin_manager, source_root, extensions)
        return 0

    if args.command == "organize":
        _do_organize(
            organizer,
            plugin_manager,
            source_root,
            destination_root,
            extensions,
            config,
            report_path,
            dry_run=args.dry_run,
        )
        return 0

    if args.command == "undo":
        _do_undo(organizer)
        return 0

    if args.command == "report":
        _do_report(report_path)
        return 0

    if args.command == "spotify-login":
        return _do_spotify_login(
            spotify_service,
            client_id=args.client_id,
            client_secret=args.client_secret,
        )

    if args.command == "spotify-download":
        output_root = (
            Path(args.output) if args.output else Path(config["spotify_download_root"])
        )
        try:
            return _do_spotify_download(
                spotify_service,
                default_output=Path(config["spotify_download_root"]),
                spotify_url=args.url,
                output_root=output_root,
                audio_format=args.audio_format,
            )
        except Exception as exc:
            console.print(Panel.fit(f"[red]{exc}[/red]"))
            return 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
