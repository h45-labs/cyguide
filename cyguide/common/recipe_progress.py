"""Local recipe marks, separate from navigation history and execution data."""

import json
from pathlib import Path

from cyguide.common.json_io import write_private_json


class RecipeProgress:
    def __init__(self, directory: str | Path | None):
        self.path = Path(directory) / "recipe-progress.json" if directory else None
        self._marks: dict[str, list[str]] = {}
        try:
            self._marks = self._read()
        except (OSError, ValueError):
            # A damaged file must neither block reading nor be overwritten on a toggle.
            pass

    def _read(self) -> dict[str, list[str]]:
        if self.path is None:
            return self._marks
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        if not isinstance(data, dict) or any(
            not isinstance(names, list) or not all(isinstance(name, str) for name in names)
            for names in data.values()
        ):
            raise ValueError("Invalid recipe progress")
        return data

    def completed(self, tool: str) -> frozenset[str]:
        return frozenset(self._marks.get(tool, ()))

    def toggle(self, tool: str, name: str) -> bool:
        marks = self._read().copy()
        names = set(marks.get(tool, ()))
        names ^= {name}
        if names:
            marks[tool] = sorted(names)
        else:
            marks.pop(tool, None)
        if self.path:
            write_private_json(self.path, marks)
        self._marks = marks
        return name in names
