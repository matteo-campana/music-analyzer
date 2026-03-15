from __future__ import annotations

from collections.abc import Callable
import json
import subprocess
import sys
from threading import Event
from pathlib import Path

from core.bootstrap import load_and_build
from core.models import OperationSummary
from core.reporting import read_report, write_report


DRY_SAGE = "#c9cba3"
SOFT_PEACH = "#ffe1a8"
VIBRANT_CORAL = "#e26d5c"
WINE_PLUM = "#723d46"
MAUVE_SHADOW = "#472d30"


LIGHT_THEME = f"""
QWidget {{ background-color: {SOFT_PEACH}; color: {MAUVE_SHADOW}; }}
QPushButton {{ background-color: {VIBRANT_CORAL}; color: {SOFT_PEACH}; border: none; border-radius: 8px; padding: 7px 12px; font-weight: 600; }}
QPushButton:hover {{ background-color: {WINE_PLUM}; }}
QLineEdit, QTextEdit, QTableWidget {{ background-color: #fff7e5; border: 1px solid {DRY_SAGE}; border-radius: 8px; }}
QHeaderView::section {{ background-color: {DRY_SAGE}; color: {MAUVE_SHADOW}; border: 0; padding: 6px; font-weight: 600; }}
QProgressBar {{ border: 1px solid {DRY_SAGE}; border-radius: 8px; text-align: center; background-color: #fff7e5; color: {MAUVE_SHADOW}; }}
QProgressBar::chunk {{ background-color: {VIBRANT_CORAL}; border-radius: 8px; }}
"""


DARK_THEME = f"""
QWidget {{ background-color: {MAUVE_SHADOW}; color: {SOFT_PEACH}; }}
QPushButton {{ background-color: {VIBRANT_CORAL}; color: #fff5dc; border: none; border-radius: 8px; padding: 7px 12px; font-weight: 600; }}
QPushButton:hover {{ background-color: {DRY_SAGE}; color: {MAUVE_SHADOW}; }}
QLineEdit, QTextEdit, QTableWidget {{ background-color: {WINE_PLUM}; border: 1px solid {DRY_SAGE}; border-radius: 8px; color: {SOFT_PEACH}; }}
QHeaderView::section {{ background-color: {WINE_PLUM}; color: {DRY_SAGE}; border: 0; padding: 6px; font-weight: 600; }}
QProgressBar {{ border: 1px solid {DRY_SAGE}; border-radius: 8px; text-align: center; background-color: {WINE_PLUM}; color: {SOFT_PEACH}; }}
QProgressBar::chunk {{ background-color: {VIBRANT_CORAL}; border-radius: 8px; }}
"""


UI_SETTINGS_PATH = Path(".music_analyzer/ui_settings.json")


class DesktopFacade:
    def __init__(self, config_path: str | None = None):
        self.config, self.organizer, self.plugin_manager = load_and_build(config_path)

    def scan(self, source_root: Path | None = None):
        source_root = source_root or Path(self.config["source_root"])
        extensions = tuple(item.lower() for item in self.config["extensions"])
        tracks = self.organizer.scan(source_root, extensions)
        return self.plugin_manager.run_before_plan(tracks)

    def plan(
        self,
        source_root: Path | None = None,
        destination_root: Path | None = None,
    ):
        source_root = source_root or Path(self.config["source_root"])
        destination_root = destination_root or Path(self.config["destination_root"])
        tracks = self.scan(source_root=source_root)
        planned = self.organizer.plan(tracks, destination_root, self.config)
        return tracks, planned

    def preview_summary(
        self,
        source_root: Path | None = None,
        destination_root: Path | None = None,
    ) -> tuple[list, list, dict[str, int]]:
        tracks, planned = self.plan(
            source_root=source_root,
            destination_root=destination_root,
        )
        collisions = sum(
            1 for item in planned if "duplicate" in item.destination_path.stem.lower()
        )
        skipped_targets = sum(
            1
            for item in planned
            if self.organizer.fs_gateway.exists(item.destination_path)
        )
        summary = {
            "total_files": len(tracks),
            "planned_moves": len(planned),
            "collisions": collisions,
            "skipped_targets": skipped_targets,
        }
        return tracks, planned, summary

    def organize(
        self,
        dry_run: bool = False,
        source_root: Path | None = None,
        destination_root: Path | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
        should_cancel_callback: Callable[[], bool] | None = None,
    ):
        tracks, planned = self.plan(
            source_root=source_root,
            destination_root=destination_root,
        )
        summary = self.organizer.organize(
            planned,
            dry_run=dry_run,
            progress_callback=progress_callback,
            should_cancel_callback=should_cancel_callback,
        )
        summary = self.plugin_manager.run_after_organize(summary)
        report_path = Path(self.config["report_file"])
        write_report(report_path, summary, tracks, planned)
        return summary, tracks, planned

    def undo(self) -> int:
        return self.organizer.undo_last()

    def get_last_report(self) -> dict | None:
        return read_report(Path(self.config["report_file"]))


def load_ui_settings() -> dict:
    if not UI_SETTINGS_PATH.exists():
        return {}
    try:
        return json.loads(UI_SETTINGS_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_ui_settings(settings: dict) -> None:
    UI_SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    UI_SETTINGS_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def open_folder(path: Path) -> None:
    if sys.platform.startswith("win"):
        subprocess.run(["explorer", str(path)], check=False)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


class QtApp:
    def __init__(self, config_path: str | None = None):
        self.facade = DesktopFacade(config_path)

    def run(self) -> int:
        try:
            from PyQt6.QtCore import QObject, Qt, QThread, pyqtSignal, pyqtSlot
            from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor
            from PyQt6.QtWidgets import (
                QApplication,
                QFileDialog,
                QGridLayout,
                QHBoxLayout,
                QLabel,
                QLineEdit,
                QMainWindow,
                QMessageBox,
                QProgressBar,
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

        class OrganizeWorker(QObject):
            progress = pyqtSignal(int, int)
            completed = pyqtSignal(object, object, object, bool)
            failed = pyqtSignal(str)

            def __init__(
                self,
                facade: DesktopFacade,
                dry_run: bool,
                source_root: Path,
                destination_root: Path,
            ):
                super().__init__()
                self.facade = facade
                self.dry_run = dry_run
                self.source_root = source_root
                self.destination_root = destination_root
                self.cancel_event = Event()

            @pyqtSlot()
            def run(self) -> None:
                try:
                    summary, tracks, planned = self.facade.organize(
                        dry_run=self.dry_run,
                        source_root=self.source_root,
                        destination_root=self.destination_root,
                        progress_callback=lambda done, total: self.progress.emit(
                            done, total
                        ),
                        should_cancel_callback=lambda: self.cancel_event.is_set(),
                    )
                    self.completed.emit(
                        summary, tracks, planned, self.cancel_event.is_set()
                    )
                except Exception as exc:
                    self.failed.emit(str(exc))

            def cancel(self) -> None:
                self.cancel_event.set()

        app = QApplication(sys.argv)
        settings = load_ui_settings()
        is_dark_mode = settings.get("theme", "dark") == "dark"
        app.setStyleSheet(DARK_THEME if is_dark_mode else LIGHT_THEME)

        window = QMainWindow()
        window.setWindowTitle("Music Organizer")
        window.setMinimumSize(1100, 700)

        container = QWidget(window)
        root_layout = QVBoxLayout(container)

        title = QLabel("Music Organizer")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: 600;")
        root_layout.addWidget(title)

        path_widget = QWidget()
        path_layout = QGridLayout(path_widget)
        source_label = QLabel("Source Folder")
        source_input = QLineEdit(
            settings.get("source_root", str(self.facade.config["source_root"]))
        )
        source_browse_btn = QPushButton("Browse")
        source_open_btn = QPushButton("Open")
        destination_label = QLabel("Destination Folder")
        destination_input = QLineEdit(
            settings.get(
                "destination_root", str(self.facade.config["destination_root"])
            )
        )
        destination_browse_btn = QPushButton("Browse")
        destination_open_btn = QPushButton("Open")

        path_layout.addWidget(source_label, 0, 0)
        path_layout.addWidget(source_input, 0, 1)
        path_layout.addWidget(source_browse_btn, 0, 2)
        path_layout.addWidget(source_open_btn, 0, 3)
        path_layout.addWidget(destination_label, 1, 0)
        path_layout.addWidget(destination_input, 1, 1)
        path_layout.addWidget(destination_browse_btn, 1, 2)
        path_layout.addWidget(destination_open_btn, 1, 3)
        root_layout.addWidget(path_widget)

        button_row = QHBoxLayout()
        scan_btn = QPushButton("Scan")
        dry_btn = QPushButton("Organize Dry-Run")
        org_btn = QPushButton("Organize")
        undo_btn = QPushButton("Undo")
        report_btn = QPushButton("Load Report")
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setEnabled(False)
        theme_btn = QPushButton("Switch Theme")
        for button in [
            scan_btn,
            dry_btn,
            org_btn,
            undo_btn,
            report_btn,
            cancel_btn,
            theme_btn,
        ]:
            button_row.addWidget(button)
        root_layout.addLayout(button_row)

        progress_bar = QProgressBar()
        progress_bar.setMinimum(0)
        progress_bar.setValue(0)
        progress_bar.setFormat("Ready")
        root_layout.addWidget(progress_bar)

        preview_panel = QLabel(
            "Preview: total=0, planned=0, collisions=0, skipped_targets=0"
        )
        preview_panel.setAlignment(Qt.AlignmentFlag.AlignLeft)
        root_layout.addWidget(preview_panel)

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
        tracks_filter = QLineEdit()
        tracks_filter.setPlaceholderText("Filter tracks table...")
        top_layout.addWidget(QLabel("Tracks"))
        top_layout.addWidget(tracks_filter)
        top_layout.addWidget(tracks_table)

        middle_widget = QWidget()
        middle_layout = QVBoxLayout(middle_widget)
        planned_filter = QLineEdit()
        planned_filter.setPlaceholderText("Filter planned moves table...")
        middle_layout.addWidget(QLabel("Planned Moves"))
        middle_layout.addWidget(planned_filter)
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

        worker_thread: QThread | None = None
        worker: OrganizeWorker | None = None

        def append_log(message: str, level: str = "info") -> None:
            color_map = {
                "info": DRY_SAGE if is_dark_mode else WINE_PLUM,
                "warn": VIBRANT_CORAL,
                "error": "#ff6b6b",
                "debug": SOFT_PEACH if is_dark_mode else MAUVE_SHADOW,
            }
            cursor = log_box.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color_map.get(level, color_map["info"])))
            cursor.insertText(message + "\n", fmt)
            log_box.setTextCursor(cursor)
            log_box.ensureCursorVisible()

        def persist_ui_settings() -> None:
            save_ui_settings(
                {
                    "source_root": source_input.text().strip(),
                    "destination_root": destination_input.text().strip(),
                    "theme": "dark" if is_dark_mode else "light",
                }
            )

        def current_paths() -> tuple[Path, Path]:
            return Path(source_input.text().strip()), Path(
                destination_input.text().strip()
            )

        def set_busy(is_busy: bool) -> None:
            for control in [
                scan_btn,
                dry_btn,
                org_btn,
                undo_btn,
                report_btn,
                theme_btn,
                source_browse_btn,
                destination_browse_btn,
                source_open_btn,
                destination_open_btn,
            ]:
                control.setEnabled(not is_busy)
            cancel_btn.setEnabled(is_busy)

        def pick_source() -> None:
            selected = QFileDialog.getExistingDirectory(
                window,
                "Select Source Folder",
                source_input.text().strip() or ".",
            )
            if selected:
                source_input.setText(selected)
                append_log(f"Source set to: {selected}", "debug")
                persist_ui_settings()

        def pick_destination() -> None:
            selected = QFileDialog.getExistingDirectory(
                window,
                "Select Destination Folder",
                destination_input.text().strip() or ".",
            )
            if selected:
                destination_input.setText(selected)
                append_log(f"Destination set to: {selected}", "debug")
                persist_ui_settings()

        def toggle_theme() -> None:
            nonlocal is_dark_mode
            is_dark_mode = not is_dark_mode
            app.setStyleSheet(DARK_THEME if is_dark_mode else LIGHT_THEME)
            append_log(
                f"Theme changed to {'Dark' if is_dark_mode else 'Light'} mode.",
                "debug",
            )
            persist_ui_settings()

        def apply_filter(table: QTableWidget, query: str) -> None:
            needle = query.strip().lower()
            for row in range(table.rowCount()):
                haystack_parts = []
                for col in range(table.columnCount()):
                    item = table.item(row, col)
                    haystack_parts.append(item.text().lower() if item else "")
                haystack = " | ".join(haystack_parts)
                table.setRowHidden(row, bool(needle) and needle not in haystack)

        def set_tracks(tracks) -> None:
            tracks_table.setRowCount(len(tracks))
            for row, track in enumerate(tracks):
                tracks_table.setItem(row, 0, QTableWidgetItem(track.artist))
                tracks_table.setItem(row, 1, QTableWidgetItem(track.album))
                tracks_table.setItem(row, 2, QTableWidgetItem(track.track_number))
                tracks_table.setItem(row, 3, QTableWidgetItem(track.title))
                tracks_table.setItem(row, 4, QTableWidgetItem(str(track.source_path)))
            apply_filter(tracks_table, tracks_filter.text())

        def set_planned(planned) -> None:
            planned_table.setRowCount(len(planned))
            for row, item in enumerate(planned):
                planned_table.setItem(row, 0, QTableWidgetItem(str(item.source_path)))
                planned_table.setItem(
                    row, 1, QTableWidgetItem(str(item.destination_path))
                )
            apply_filter(planned_table, planned_filter.text())

        def set_preview(summary_dict: dict[str, int]) -> None:
            preview_panel.setText(
                "Preview: "
                f"total={summary_dict['total_files']}, "
                f"planned={summary_dict['planned_moves']}, "
                f"collisions={summary_dict['collisions']}, "
                f"skipped_targets={summary_dict['skipped_targets']}"
            )

        def format_summary(summary: OperationSummary) -> str:
            return (
                f"scanned={summary.scanned}, planned={summary.planned}, "
                f"moved={summary.moved}, skipped={summary.skipped}, dry_run={summary.dry_run}"
            )

        def run_scan() -> None:
            source_root, destination_root = current_paths()
            tracks, planned, preview = self.facade.preview_summary(
                source_root=source_root,
                destination_root=destination_root,
            )
            set_tracks(tracks)
            set_planned(planned)
            set_preview(preview)
            append_log(f"Scan complete. Found {len(tracks)} track(s).", "info")

        def start_organize_worker(
            dry_run: bool, source_root: Path, destination_root: Path
        ) -> None:
            nonlocal worker_thread, worker
            worker_thread = QThread(window)
            worker = OrganizeWorker(
                self.facade,
                dry_run=dry_run,
                source_root=source_root,
                destination_root=destination_root,
            )
            worker.moveToThread(worker_thread)

            def on_progress(done: int, total: int) -> None:
                progress_bar.setMaximum(max(total, 1))
                progress_bar.setValue(done)
                progress_bar.setFormat(f"Processing {done}/{total}")

            def on_done(summary, tracks, planned, canceled: bool) -> None:
                nonlocal worker_thread, worker
                set_tracks(tracks)
                set_planned(planned)
                set_preview(
                    {
                        "total_files": len(tracks),
                        "planned_moves": len(planned),
                        "collisions": sum(
                            1
                            for p in planned
                            if "duplicate" in p.destination_path.stem.lower()
                        ),
                        "skipped_targets": summary.skipped,
                    }
                )
                progress_bar.setFormat("Canceled" if canceled else "Completed")
                append_log(
                    (
                        "Organize canceled. Partial result: "
                        if canceled
                        else "Organize finished: "
                    )
                    + format_summary(summary),
                    "warn" if canceled else "info",
                )
                set_busy(False)
                worker_thread.quit()
                worker_thread.wait()
                worker_thread = None
                worker = None

            def on_fail(message: str) -> None:
                nonlocal worker_thread, worker
                append_log(f"Organize failed: {message}", "error")
                progress_bar.setFormat("Failed")
                set_busy(False)
                worker_thread.quit()
                worker_thread.wait()
                worker_thread = None
                worker = None

            worker.progress.connect(on_progress)
            worker.completed.connect(on_done)
            worker.failed.connect(on_fail)
            worker_thread.started.connect(worker.run)

            set_busy(True)
            progress_bar.setValue(0)
            progress_bar.setFormat("Starting...")
            worker_thread.start()

        def run_organize(dry_run: bool) -> None:
            source_root, destination_root = current_paths()
            tracks, planned, preview = self.facade.preview_summary(
                source_root=source_root,
                destination_root=destination_root,
            )
            set_tracks(tracks)
            set_planned(planned)
            set_preview(preview)

            if not planned:
                append_log("No files to organize.", "warn")
                return

            if not dry_run:
                confirm = QMessageBox.question(
                    window,
                    "Confirm Organize",
                    (
                        f"Move {preview['planned_moves']} file(s)?\n"
                        f"Collisions: {preview['collisions']}\n"
                        f"Existing targets that may skip: {preview['skipped_targets']}"
                    ),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if confirm != QMessageBox.StandardButton.Yes:
                    append_log("Organize cancelled by user.", "warn")
                    return

            start_organize_worker(dry_run, source_root, destination_root)

        def run_undo() -> None:
            confirm = QMessageBox.question(
                window,
                "Confirm Undo",
                "Undo the last organize operation?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                append_log("Undo cancelled by user.", "warn")
                return

            restored = self.facade.undo()
            append_log(f"Undo finished. Restored {restored} file(s).", "info")

        def open_source() -> None:
            source_root, _ = current_paths()
            if not source_root.exists():
                append_log(f"Source folder does not exist: {source_root}", "error")
                return
            open_folder(source_root)
            append_log(f"Opened source folder: {source_root}", "debug")

        def open_destination() -> None:
            _, destination_root = current_paths()
            if not destination_root.exists():
                append_log(
                    f"Destination folder does not exist: {destination_root}", "error"
                )
                return
            open_folder(destination_root)
            append_log(f"Opened destination folder: {destination_root}", "debug")

        def cancel_current_operation() -> None:
            nonlocal worker
            if worker is None:
                append_log("No running operation to cancel.", "warn")
                return
            worker.cancel()
            append_log("Cancellation requested...", "warn")

        def load_report() -> None:
            report = self.facade.get_last_report()
            if not report:
                QMessageBox.information(window, "Report", "No report found.")
                append_log("No report found.", "warn")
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
                f"dry_run={summary.get('dry_run', False)}",
                "debug",
            )

        scan_btn.clicked.connect(run_scan)
        dry_btn.clicked.connect(lambda: run_organize(True))
        org_btn.clicked.connect(lambda: run_organize(False))
        undo_btn.clicked.connect(run_undo)
        report_btn.clicked.connect(load_report)
        cancel_btn.clicked.connect(cancel_current_operation)
        source_browse_btn.clicked.connect(pick_source)
        destination_browse_btn.clicked.connect(pick_destination)
        source_open_btn.clicked.connect(open_source)
        destination_open_btn.clicked.connect(open_destination)
        theme_btn.clicked.connect(toggle_theme)
        tracks_filter.textChanged.connect(lambda text: apply_filter(tracks_table, text))
        planned_filter.textChanged.connect(
            lambda text: apply_filter(planned_table, text)
        )
        source_input.editingFinished.connect(persist_ui_settings)
        destination_input.editingFinished.connect(persist_ui_settings)

        append_log("Desktop UI ready.", "debug")
        run_scan()
        window.show()

        return app.exec()


if __name__ == "__main__":
    app = QtApp()
    raise SystemExit(app.run())
