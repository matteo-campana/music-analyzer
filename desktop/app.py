from pathlib import Path

from core.bootstrap import load_and_build


class DesktopFacade:
    def __init__(self, config_path: str | None = None):
        self.config, self.organizer, self.plugin_manager = load_and_build(config_path)

    def scan(self):
        source_root = Path(self.config["source_root"])
        extensions = tuple(item.lower() for item in self.config["extensions"])
        tracks = self.organizer.scan(source_root, extensions)
        return self.plugin_manager.run_before_plan(tracks)

    def organize(self, dry_run: bool = False):
        source_root = Path(self.config["source_root"])
        destination_root = Path(self.config["destination_root"])
        extensions = tuple(item.lower() for item in self.config["extensions"])
        tracks = self.organizer.scan(source_root, extensions)
        tracks = self.plugin_manager.run_before_plan(tracks)
        planned = self.organizer.plan(tracks, destination_root, self.config)
        summary = self.organizer.organize(planned, dry_run=dry_run)
        return self.plugin_manager.run_after_organize(summary)

    def undo(self) -> int:
        return self.organizer.undo_last()


class QtsenseApp:
    def __init__(self, config_path: str | None = None):
        self.facade = DesktopFacade(config_path)

    def run(self):
        # Runtime check keeps the app launchable even before the UI is implemented.
        try:
            __import__("qtsense")
            print("Qtsense detected. Connect DesktopFacade to your UI widgets.")
        except ImportError:
            print(
                "Qtsense is not installed yet. Install it and bind DesktopFacade methods to the UI."
            )


if __name__ == "__main__":
    app = QtsenseApp()
    app.run()
