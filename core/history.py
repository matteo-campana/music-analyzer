import json
from pathlib import Path

from core.contracts import HistoryStore


class JsonLinesHistoryStore(HistoryStore):
    def __init__(self, history_path: Path):
        self.history_path = history_path
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self.history_path.touch(exist_ok=True)

    def write_operation(self, operation: dict) -> None:
        with self.history_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(operation, ensure_ascii=True) + "\n")

    def read_last_operation(self) -> dict | None:
        if not self.history_path.exists():
            return None

        with self.history_path.open("r", encoding="utf-8") as handle:
            lines = [line.strip() for line in handle if line.strip()]

        for line in reversed(lines):
            item = json.loads(line)
            if not item.get("undone", False):
                return item
        return None

    def mark_undone(self, operation_id: str) -> None:
        if not self.history_path.exists():
            return

        with self.history_path.open("r", encoding="utf-8") as handle:
            items = [json.loads(line) for line in handle if line.strip()]

        updated = False
        for item in items:
            if item.get("operation_id") == operation_id:
                item["undone"] = True
                updated = True
                break

        if not updated:
            return

        with self.history_path.open("w", encoding="utf-8") as handle:
            for item in items:
                handle.write(json.dumps(item, ensure_ascii=True) + "\n")
