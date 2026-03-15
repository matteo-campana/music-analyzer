from __future__ import annotations

import sys
from pathlib import Path

from core.bootstrap import load_and_build
from core.models import OperationSummary
from core.reporting import read_report, write_report


class DesktopFacade:
    def __init__(self, config_path: str | None = None):
        self.config, self.organizer, self.plugin_manager = load_and_build(config_path)

    def scan(self):
        source_root = Path(self.config["source_root"])
        extensions = tuple(item.lower() for item in self.config["extensions"])
        tracks = self.organizer.scan(source_root, extensions)
        return self.plugin_manager.run_before_plan(tracks)

    def plan(self):
        destination_root = Path(self.config["destination_root"])
        tracks = self.scan()
        planned = self.organizer.plan(tracks, destination_root, self.config)
        return tracks, planned

    def organize(self, dry_run: bool = False):
        tracks, planned = self.plan()
        summary = self.organizer.organize(planned, dry_run=dry_run)
        summary = self.plugin_manager.run_after_organize(summary)
        report_path = Path(self.config["report_file"])
        write_report(report_path, summary, tracks, planned)
        return summary, tracks, planned

    def undo(self) -> int:
        return self.organizer.undo_last()

    def get_last_report(self) -> dict | None:
        return read_report(Path(self.config["report_file"]))


class QtApp:
    def __init__(self, config_path: str | None = None):
        self.facade = DesktopFacade(config_path)

    def run(self) -> int:
        try:
            from PyQt6.QtCore import Qt
            from PyQt6.QtWidgets import (
                QApplication,
                QHBoxLayout,
                QLabel,
                QMainWindow,
                QMessageBox,
                QPushButton,
                QSplitter,
                QTableWidget,
                QTableWidgetItem,
                QTextEdit,
                QVBoxLayout,
                QWidget,
            )
        except ImportError:
            print(
                "PyQt6 is not installed. Run: pip install -e .[desktop]",
                file=sys.stderr,
            )
            return 1

        app = QApplication(sys.argv)

        window = QMainWindow()
        window.setWindowTitle("Music Organizer")
        window.setMinimumSize(1100, 700)

        container = QWidget(window)
        root_layout = QVBoxLayout(container)

        title = QLabel("Music Organizer")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: 600;")
        root_layout.addWidget(title)

        info = QLabel(
            f"Source: {self.facade.config['source_root']} | "
            f"Destination: {self.facade.config['destination_root']}"
        )
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        info.setStyleSheet("color: #666;")
        root_layout.addWidget(info)

        button_row = QHBoxLayout()
        scan_btn = QPushButton("Scan")
        dry_btn = QPushButton("Organize Dry-Run")
        org_btn = QPushButton("Organize")
        undo_btn = QPushButton("Undo")
        report_btn = QPushButton("Load Report")
        for button in [scan_btn, dry_btn, org_btn, undo_btn, report_btn]:
            button_row.addWidget(button)
        root_layout.addLayout(button_row)

        splitter = QSplitter(Qt.Orientation.Vertical)

        tracks_table = QTableWidget()
        tracks_table.setColumnCount(5)
        tracks_table.setHorizontalHeaderLabels(
            ["Artist", "Album", "Track", "Title", "Source"]
        )
        tracks_table.horizontalHeader().setStretchLastSection(True)

        planned_table = QTableWidget()
        planned_table.setColumnCount(2)
        planned_table.setHorizontalHeaderLabels(["From", "To"])
        planned_table.horizontalHeader().setStretchLastSection(True)

        log_box = QTextEdit()
        log_box.setReadOnly(True)
        log_box.setPlaceholderText("Operation logs and summaries will appear here.")

        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.addWidget(QLabel("Tracks"))
        top_layout.addWidget(tracks_table)

        middle_widget = QWidget()
        middle_layout = QVBoxLayout(middle_widget)
        middle_layout.addWidget(QLabel("Planned Moves"))
        middle_layout.addWidget(planned_table)

        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.addWidget(QLabel("Status"))
        bottom_layout.addWidget(log_box)

        splitter.addWidget(top_widget)
        splitter.addWidget(middle_widget)
        splitter.addWidget(bottom_widget)
        splitter.setSizes([260, 240, 180])

        root_layout.addWidget(splitter)
        window.setCentralWidget(container)

        def append_log(message: str) -> None:
            log_box.append(message)

        def set_tracks(tracks) -> None:
            tracks_table.setRowCount(len(tracks))
            for row, track in enumerate(tracks):
                tracks_table.setItem(row, 0, QTableWidgetItem(track.artist))
                tracks_table.setItem(row, 1, QTableWidgetItem(track.album))
                tracks_table.setItem(row, 2, QTableWidgetItem(track.track_number))
                tracks_table.setItem(row, 3, QTableWidgetItem(track.title))
                tracks_table.setItem(row, 4, QTableWidgetItem(str(track.source_path)))

        def set_planned(planned) -> None:
            planned_table.setRowCount(len(planned))
            for row, item in enumerate(planned):
                planned_table.setItem(row, 0, QTableWidgetItem(str(item.source_path)))
                planned_table.setItem(
                    row, 1, QTableWidgetItem(str(item.destination_path))
                )

        def format_summary(summary: OperationSummary) -> str:
            return (
                f"scanned={summary.scanned}, planned={summary.planned}, "
                f"moved={summary.moved}, skipped={summary.skipped}, dry_run={summary.dry_run}"
            )

        def run_scan() -> None:
            tracks, planned = self.facade.plan()
            set_tracks(tracks)
            set_planned(planned)
            append_log(f"Scan complete. Found {len(tracks)} track(s).")

        def run_organize(dry_run: bool) -> None:
            if not dry_run:
                confirm = QMessageBox.question(
                    window,
                    "Confirm Organize",
                    "Move files now? This changes your library structure.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if confirm != QMessageBox.StandardButton.Yes:
                    append_log("Organize cancelled by user.")
                    return

            summary, tracks, planned = self.facade.organize(dry_run=dry_run)
            set_tracks(tracks)
            set_planned(planned)
            append_log(f"Organize finished: {format_summary(summary)}")

        def run_undo() -> None:
            confirm = QMessageBox.question(
                window,
                "Confirm Undo",
                "Undo the last organize operation?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                append_log("Undo cancelled by user.")
                return

            restored = self.facade.undo()
            append_log(f"Undo finished. Restored {restored} file(s).")

        def load_report() -> None:
            report = self.facade.get_last_report()
            if not report:
                QMessageBox.information(window, "Report", "No report found.")
                append_log("No report found.")
                return

            moves = report.get("planned_moves", [])
            planned_table.setRowCount(len(moves))
            for row, move in enumerate(moves):
                planned_table.setItem(row, 0, QTableWidgetItem(move.get("from", "")))
                planned_table.setItem(row, 1, QTableWidgetItem(move.get("to", "")))

            tracks = report.get("tracks", [])
            tracks_table.setRowCount(len(tracks))
            for row, track in enumerate(tracks):
                tracks_table.setItem(row, 0, QTableWidgetItem(track.get("artist", "")))
                tracks_table.setItem(row, 1, QTableWidgetItem(track.get("album", "")))
                tracks_table.setItem(
                    row, 2, QTableWidgetItem(track.get("track_number", ""))
                )
                tracks_table.setItem(row, 3, QTableWidgetItem(track.get("title", "")))
                tracks_table.setItem(
                    row, 4, QTableWidgetItem(track.get("source_path", ""))
                )

            summary = report.get("summary", {})
            append_log(
                "Report loaded: "
                f"scanned={summary.get('scanned', 0)}, "
                f"planned={summary.get('planned', 0)}, "
                f"moved={summary.get('moved', 0)}, "
                f"skipped={summary.get('skipped', 0)}, "
                f"dry_run={summary.get('dry_run', False)}"
            )

        scan_btn.clicked.connect(run_scan)
        dry_btn.clicked.connect(lambda: run_organize(True))
        org_btn.clicked.connect(lambda: run_organize(False))
        undo_btn.clicked.connect(run_undo)
        report_btn.clicked.connect(load_report)

        append_log("Desktop UI ready.")
        window.show()

        return app.exec()


if __name__ == "__main__":
    app = QtApp()
    raise SystemExit(app.run())
