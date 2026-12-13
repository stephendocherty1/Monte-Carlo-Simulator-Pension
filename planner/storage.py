"""Save and load named scenarios as a single JSON file in data/ (kept out of git)."""

from __future__ import annotations

import json
import re
from pathlib import Path


class ScenarioStore:
    def __init__(self, folder: Path):
        self.path = Path(folder) / "scenarios.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text())
        except json.JSONDecodeError:
            return {}

    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(self.path)

    @staticmethod
    def clean_name(name: str) -> str:
        name = re.sub(r"[/\\\x00-\x1f]", "", (name or "").strip())[:60]
        if not name:
            raise ValueError("Give the scenario a name.")
        return name

    def all(self) -> dict:
        return self._load()

    def save(self, name: str, scenario: dict) -> str:
        name = self.clean_name(name)
        data = self._load()
        data[name] = {**scenario, "name": name}
        self._write(data)
        return name

    def get(self, name: str) -> dict | None:
        return self._load().get(name)

    def delete(self, name: str) -> bool:
        data = self._load()
        if name in data:
            del data[name]
            self._write(data)
            return True
        return False
