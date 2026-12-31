"""Atomic private file writing."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def write_private_text(path: str | Path, content: str) -> None:
    """Atomically write text content to a 0o600 file inside a 0o700 parent directory."""
    target = Path(path)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    out = tempfile.NamedTemporaryFile(dir=target.parent, mode="w", encoding="utf-8", delete=False)
    try:
        with out:
            out.write(content)
            out.flush()
            try:
                os.fchmod(out.fileno(), 0o600)
            except OSError:
                pass
            os.fsync(out.fileno())
        os.replace(out.name, target)
    finally:
        Path(out.name).unlink(missing_ok=True)


def write_private_json(path: str | Path, data: Any) -> None:
    """Atomically write JSON data to a 0o600 file inside a 0o700 parent directory."""
    write_private_text(path, json.dumps(data, ensure_ascii=False, indent=2))
