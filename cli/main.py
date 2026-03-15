import argparse
import logging
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from core.bootstrap import load_and_build
from core.models import OperationSummary
from core.reporting import read_report, write_report

console = Console()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Music Organizer CLI")
    parser.add_argument("--config", help="Path to JSON/YAML config file", default=None)

    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Scan and preview detected tracks")
    scan_parser.add_argument("--source", default=None, help="Override source root")

    organize_parser = subparsers.add_parser(
        "organize", help="Organize files into target layout"
    )
    organize_parser.add_argument("--source", default=None, help="Override source root")
    organize_parser.add_argument(
        "--destination", default=None, help="Override destination root"
    )
    organize_parser.add_argument(
        "--dry-run", action="store_true", help="Preview without moving files"
    )

    subparsers.add_parser("undo", help="Undo the latest non-undone organize operation")
    subparsers.add_parser("report", help="Show the last saved report")

    return parser


def _table_from_summary(summary: OperationSummary, title: str) -> Table:
    table = Table(title=title)
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Scanned", str(summary.scanned))
    table.add_row("Planned", str(summary.planned))
    table.add_row("Moved", str(summary.moved))
    table.add_row("Skipped", str(summary.skipped))
    table.add_row("Dry Run", str(summary.dry_run))
    return table


def _print_tracks(tracks) -> None:
    table = Table(title="Detected Tracks")
    table.add_column("Artist")
    table.add_column("Album")
    table.add_column("Track")
    table.add_column("Title")
    table.add_column("Source")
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
    table = Table(title="Planned Moves")
    table.add_column("From")
    table.add_column("To")
    for item in planned:
        table.add_row(str(item.source_path), str(item.destination_path))
    console.print(table)


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    config, organizer, plugin_manager = load_and_build(args.config)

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
        tracks = organizer.scan(source_root, extensions)
        tracks = plugin_manager.run_before_plan(tracks)
        _print_tracks(tracks)
        console.print(Panel.fit(f"Scan completed. Found {len(tracks)} file(s)."))
        return 0

    if args.command == "organize":
        tracks = organizer.scan(source_root, extensions)
        tracks = plugin_manager.run_before_plan(tracks)
        planned = organizer.plan(tracks, destination_root, config)
        _print_planned_moves(planned)
        summary = organizer.organize(planned, dry_run=args.dry_run)
        summary = plugin_manager.run_after_organize(summary)
        write_report(report_path, summary, tracks, planned)
        console.print(_table_from_summary(summary, "Organization Summary"))
        return 0

    if args.command == "undo":
        restored = organizer.undo_last()
        console.print(Panel.fit(f"Restored {restored} file(s)."))
        return 0

    if args.command == "report":
        report = read_report(report_path)
        if not report:
            console.print(Panel.fit("No report found."))
            return 0

        summary_dict = report.get("summary", {})
        summary = OperationSummary(
            scanned=int(summary_dict.get("scanned", 0)),
            planned=int(summary_dict.get("planned", 0)),
            moved=int(summary_dict.get("moved", 0)),
            skipped=int(summary_dict.get("skipped", 0)),
            dry_run=bool(summary_dict.get("dry_run", False)),
        )
        console.print(_table_from_summary(summary, "Last Report Summary"))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
