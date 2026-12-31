"""Atomic private JSON file writing."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def write_private_json(path: str | Path, data: Any) -> None:
    """Atomically write JSON data to a 0o600 file inside a 0o700 parent directory."""
    target = Path(path)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    out = tempfile.NamedTemporaryFile(dir=target.parent, mode="w", encoding="utf-8", delete=False)
    try:
        with out:
            json.dump(data, out, ensure_ascii=False, indent=2)
        os.replace(out.name, target)
    finally:
        Path(out.name).unlink(missing_ok=True)
