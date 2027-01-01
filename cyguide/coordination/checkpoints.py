# codeguard: disable-file[UNTRACKED_SCHEMA_MUTATION]
"""Lab checkpoint archive (.cyglab) persistence, schema migration, and listing.

Deep module owning all `.cyglab` SQLite archive operations:
- Forward-only schema migrations (`migrate_checkpoint_schema`)
- Single shared `learning_state` row decoder (`decode_learning_state_row`)
- Atomic `0o600` archive writes (`save_checkpoint`)
- Safe loading, listing, renaming, and deletion with uniform symlink and
  directory-containment enforcement.
"""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Dict, Iterable, List, Mapping, Optional
from uuid import UUID

import aiosqlite

from cyguide.coordination.ether.persistence import export_checkpoint

CHECKPOINT_EXTENSION = ".cyglab"


async def migrate_checkpoint_schema(db: aiosqlite.Connection) -> None:
    """Ensure learning checkpoint SQLite database schema is up-to-date with forward-only migrations."""
    cursor = await db.execute("PRAGMA user_version")
    row = await cursor.fetchone()
    current_version = row[0] if row else 0

    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS learning_state (
            session_id TEXT PRIMARY KEY,
            primary_target TEXT,
            active_tool TEXT,
            tools_used TEXT,
            tool_configs TEXT,
            stdout_log TEXT,
            explanation_buffer TEXT,
            notes TEXT,
            model_name TEXT,
            saved_at TEXT,
            nodes_count INTEGER
        )
        """
    )

    # Forward migration: Version 1 -> Version 2 (multi-tool metadata attributes)
    if current_version < 2:
        cursor = await db.execute("PRAGMA table_info(learning_state)")
        existing_cols = {r[1] for r in await cursor.fetchall()}
        alter_statements = {
            "primary_target": "ALTER TABLE learning_state ADD COLUMN primary_target TEXT",
            "active_tool": "ALTER TABLE learning_state ADD COLUMN active_tool TEXT",
            "tools_used": "ALTER TABLE learning_state ADD COLUMN tools_used TEXT",
            "tool_configs": "ALTER TABLE learning_state ADD COLUMN tool_configs TEXT",
        }
        for col_name, stmt in alter_statements.items():
            if col_name not in existing_cols:
                await db.execute(stmt)
        await db.execute("PRAGMA user_version = 2")

    # Ether exports have their own database version. Inspect our table independently.
    cursor = await db.execute("PRAGMA table_info(learning_state)")
    if "nodes_count" not in {r[1] for r in await cursor.fetchall()}:
        await db.execute("ALTER TABLE learning_state ADD COLUMN nodes_count INTEGER")


def _parse_json_or_default(raw: Any, expected_type: type, default: Any) -> Any:
    if not raw:
        return default
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, expected_type) else default
    except Exception:
        return default


def decode_learning_state_row(
    row_dict: Mapping[str, Any], *, default_active_tool: str = ""
) -> Dict[str, Any]:
    """Decode a ``learning_state`` row into normalized checkpoint metadata.

    Preserves legacy column fallbacks (``target`` -> ``primary_target``,
    ``tool_name`` -> ``active_tool``) and tolerates malformed JSON fields.
    """
    session_id = str(row_dict.get("session_id") or "")
    primary_target = str(row_dict.get("primary_target") or row_dict.get("target") or "")
    active_tool = str(
        row_dict.get("active_tool") or row_dict.get("tool_name") or default_active_tool
    )

    tools_list = _parse_json_or_default(row_dict.get("tools_used"), list, [])
    if not tools_list and active_tool and active_tool != "lab":
        tools_list = [active_tool]
    elif active_tool and active_tool != "lab" and active_tool not in tools_list:
        tools_list = sorted({*tools_list, active_tool})

    tool_configs = _parse_json_or_default(row_dict.get("tool_configs"), dict, {})
    log_buffer = _parse_json_or_default(row_dict.get("stdout_log"), list, [])
    explanation_buffer = str(row_dict.get("explanation_buffer") or "")
    notes = str(row_dict.get("notes") or "")
    model_name = str(row_dict.get("model_name") or "")
    saved_at = str(row_dict.get("saved_at") or "")

    # Older exports omit nodes_count. Only explicit NULL marks a metadata-only save.
    has_graph = row_dict.get("nodes_count", 0) is not None
    nodes_count = int(row_dict.get("nodes_count") or 0)

    current_cfg = tool_configs.get(active_tool, {}) if active_tool else {}
    if not isinstance(current_cfg, dict):
        current_cfg = {}

    recipe_idx = current_cfg.get("recipe_idx")
    flags = str(current_cfg.get("flags") or "")
    stripped_notes = notes.strip()
    notes_preview = (stripped_notes[:75] + "...") if len(stripped_notes) > 75 else stripped_notes

    return {
        "session_id": session_id,
        "primary_target": primary_target,
        "target": primary_target,
        "active_tool": active_tool,
        "tool_name": active_tool,
        "tools_used": sorted(set(str(t) for t in tools_list)),
        "tool_configs": tool_configs,
        "recipe_idx": recipe_idx,
        "flags": flags,
        "log_buffer": log_buffer,
        "log_count": len(log_buffer),
        "explanation_buffer": explanation_buffer,
        "notes": notes,
        "notes_preview": notes_preview,
        "model_name": model_name,
        "saved_at": saved_at,
        "nodes_count": nodes_count,
        "has_graph": has_graph,
    }


def resolve_checkpoint_in_dir(
    checkpoints_dir: str, raw_name: str, *, add_extension: bool = False
) -> Path:
    """Resolve a checkpoint filename strictly inside ``checkpoints_dir``."""
    name = raw_name.strip()
    if not name:
        raise ValueError("Checkpoint name cannot be empty.")
    if "\x00" in name:
        raise ValueError("Checkpoint name contains invalid null byte.")
    if os.path.isabs(name) or Path(name).is_absolute():
        raise ValueError("Checkpoint name must not be an absolute path.")
    if "/" in name or "\\" in name or os.sep in name or (os.altsep and os.altsep in name):
        raise ValueError("Checkpoint name must not contain path separators.")
    if name in {".", ".."} or ".." in Path(name).parts:
        raise ValueError("Checkpoint name must not contain traversal components.")

    base_stem = name[: -len(CHECKPOINT_EXTENSION)] if name.endswith(CHECKPOINT_EXTENSION) else name
    if not base_stem or base_stem in {".", ".."}:
        raise ValueError("Checkpoint name cannot be empty.")

    filename = (
        name
        if (not add_extension or name.endswith(CHECKPOINT_EXTENSION))
        else f"{name}{CHECKPOINT_EXTENSION}"
    )
    base_dir = Path(checkpoints_dir).resolve()
    candidate = base_dir / filename
    if candidate.is_symlink():
        raise ValueError("Checkpoint path cannot be a symlink.")
    resolved = candidate.resolve()
    if resolved.parent != base_dir:
        raise ValueError("Checkpoint path escapes checkpoints directory.")
    return resolved


def _resolve_existing_checkpoint_file(checkpoints_dir: str, checkpoint_path: str) -> Path:
    base_dir = Path(checkpoints_dir).resolve()
    src = Path(checkpoint_path)
    if (
        src.parent.resolve() != base_dir
        or src.is_symlink()
        or not src.is_file()
        or src.suffix != CHECKPOINT_EXTENSION
    ):
        raise ValueError("Selected checkpoint could not be found.")
    return src


def _reject_symlink(checkpoint_path: str, checkpoints_dir: Optional[str] = None) -> Path:
    path = Path(checkpoint_path)
    if path.is_symlink():
        raise ValueError(f"Checkpoint path cannot be a symlink: {checkpoint_path}")
    if checkpoints_dir is not None:
        base_dir = Path(checkpoints_dir).resolve()
        if path.parent.resolve() != base_dir or path.suffix != CHECKPOINT_EXTENSION:
            raise ValueError("Checkpoint path escapes checkpoints directory.")
    return path


async def save_checkpoint(
    checkpoint_path: str,
    *,
    session_id: str,
    primary_target: str = "",
    active_tool: str = "",
    tools_used: Optional[Iterable[str]] = None,
    tool_configs: Optional[Dict[str, Any]] = None,
    active_recipe_idx: Optional[int] = None,
    log_buffer: Optional[List[str]] = None,
    explanation_buffer: str = "",
    notes: str = "",
    model_name: str = "",
    flags: str = "",
    store: Optional[Any] = None,
    checkpoints_dir: Optional[str] = None,
) -> str:
    """Serialize learning state and optional graph findings into a ``0o600`` ``.cyglab`` archive."""
    _reject_symlink(checkpoint_path, checkpoints_dir)

    dest_dir = os.path.dirname(os.path.abspath(checkpoint_path))
    await asyncio.to_thread(os.makedirs, dest_dir, mode=0o700, exist_ok=True)

    with TemporaryDirectory(dir=dest_dir) as staging:
        archive = os.path.join(staging, "checkpoint.db")
        count = None
        if store is not None:
            sess_uuid = UUID(session_id) if isinstance(session_id, str) else session_id
            count = await export_checkpoint(store, sess_uuid, archive)
        else:
            os.close(os.open(archive, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        os.chmod(archive, 0o600)

        saved_at = datetime.now(timezone.utc).isoformat()
        stdout_json = json.dumps(list(log_buffer or []))

        active_tools = set(tools_used or ())
        if active_tool:
            active_tools.add(active_tool)
        tools_list = sorted(active_tools)

        configs = dict(tool_configs or {})
        if active_tool and (primary_target or flags):
            configs[active_tool] = {
                "target": primary_target,
                "flags": flags,
                "recipe_idx": active_recipe_idx,
            }

        async with aiosqlite.connect(archive) as db:
            await db.execute("PRAGMA trusted_schema = OFF")
            await db.execute("PRAGMA foreign_keys = ON")
            await migrate_checkpoint_schema(db)

            await db.execute(
                """
                INSERT OR REPLACE INTO learning_state (
                    session_id, primary_target, active_tool, tools_used, tool_configs,
                    stdout_log, explanation_buffer, notes, model_name, saved_at, nodes_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(session_id),
                    primary_target or "",
                    active_tool or "",
                    json.dumps(tools_list),
                    json.dumps(configs),
                    stdout_json,
                    explanation_buffer or "",
                    notes or "",
                    model_name or "",
                    saved_at,
                    count,
                ),
            )
            await db.commit()

        os.replace(archive, checkpoint_path)
    return checkpoint_path


async def load_checkpoint(
    checkpoint_path: str, *, checkpoints_dir: Optional[str] = None
) -> Dict[str, Any]:
    """Read and decode a ``.cyglab`` SQLite archive with symlink and schema checks."""
    _reject_symlink(checkpoint_path, checkpoints_dir)
    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Checkpoint archive not found: {checkpoint_path}")

    async with aiosqlite.connect(checkpoint_path) as db:
        await db.execute("PRAGMA trusted_schema = OFF")
        await db.execute("PRAGMA foreign_keys = ON")
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM learning_state LIMIT 1")
        row = await cursor.fetchone()
        if not row:
            raise ValueError("Corrupt checkpoint archive: missing learning_state table.")
        col_names = [col[0] for col in cursor.description] if cursor.description else []
        row_dict = dict(zip(col_names, row, strict=False))

    decoded = decode_learning_state_row(row_dict)
    decoded["checkpoint_path"] = checkpoint_path
    return decoded


def rename_checkpoint(checkpoints_dir: str, current_path: str, new_name: str) -> str:
    """Safely rename a ``.cyglab`` checkpoint inside ``checkpoints_dir`` without overwriting."""
    src = _resolve_existing_checkpoint_file(checkpoints_dir, current_path)

    raw = new_name.strip()
    if not raw:
        raise ValueError("Enter a checkpoint name.")
    if any(ch in raw for ch in ("/", "\\", "\x00")) or ".." in raw or raw.startswith("."):
        if raw.lower() == CHECKPOINT_EXTENSION:
            raise ValueError("Enter a checkpoint name.")
        raise ValueError("Invalid checkpoint name.")

    stem = raw[:-7] if raw.lower().endswith(CHECKPOINT_EXTENSION) else raw
    if not stem:
        raise ValueError("Enter a checkpoint name.")

    dst = src.with_name(f"{stem}{CHECKPOINT_EXTENSION}")
    if dst == src:
        return str(src)

    # A check followed by os.rename can overwrite a concurrent save on POSIX.
    try:
        os.link(src, dst, follow_symlinks=False)
    except FileExistsError as err:
        raise ValueError("Checkpoint already exists.") from err
    try:
        src.unlink()
    except OSError:
        dst.unlink()
        raise
    return str(dst)


def delete_checkpoint(checkpoints_dir: str, checkpoint_path: str) -> None:
    """Safely delete a ``.cyglab`` checkpoint inside ``checkpoints_dir``."""
    src = _resolve_existing_checkpoint_file(checkpoints_dir, checkpoint_path)
    try:
        src.unlink()
    except FileNotFoundError as err:
        raise ValueError("Selected checkpoint could not be found.") from err


def list_checkpoints(checkpoints_dir: str) -> List[dict]:
    """Scan ``checkpoints_dir`` for ``.cyglab`` checkpoints and return metadata newest first."""
    if not os.path.isdir(checkpoints_dir):
        return []

    entries: List[dict] = []
    for fname in os.listdir(checkpoints_dir):
        if not fname.endswith(CHECKPOINT_EXTENSION):
            continue
        fpath = os.path.join(checkpoints_dir, fname)
        fpath_obj = Path(fpath)
        if fpath_obj.is_symlink() or not fpath_obj.is_file():
            continue

        try:
            st = os.stat(fpath)
        except OSError:
            continue

        primary_target = ""
        active_tool = "lab"
        tools_used: List[str] = []
        recipe_idx = None
        flags = ""
        notes_preview = ""
        saved_at = ""
        nodes_count = 0
        log_count = 0
        corrupt = False

        conn: Optional[sqlite3.Connection] = None
        try:
            conn = sqlite3.connect(fpath, timeout=1.0)
            conn.execute("PRAGMA trusted_schema = OFF")
            conn.execute("PRAGMA foreign_keys = ON")
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM learning_state LIMIT 1")
            row = cursor.fetchone()
            if row:
                col_names = [c[0] for c in cursor.description] if cursor.description else []
                row_dict = dict(zip(col_names, row, strict=False))
                decoded = decode_learning_state_row(row_dict, default_active_tool="lab")
                primary_target = decoded["primary_target"]
                active_tool = decoded["active_tool"] or "lab"
                tools_used = decoded["tools_used"]
                recipe_idx = decoded["recipe_idx"]
                flags = decoded["flags"]
                notes_preview = decoded["notes_preview"]
                saved_at = decoded["saved_at"]
                nodes_count = decoded["nodes_count"]
                log_count = decoded["log_count"]
            else:
                corrupt = True
        except Exception:
            corrupt = True
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

        entries.append(
            {
                "filename": fname,
                "path": fpath,
                "primary_target": primary_target,
                "target": primary_target,
                "active_tool": active_tool,
                "tool_name": active_tool,
                "tools_used": tools_used,
                "recipe_idx": recipe_idx,
                "flags": flags,
                "nodes_count": nodes_count,
                "log_count": log_count,
                "notes_preview": notes_preview,
                "saved_at": saved_at,
                "size_bytes": st.st_size,
                "mtime": st.st_mtime,
                "corrupt": corrupt,
            }
        )

    entries.sort(key=lambda x: x["mtime"], reverse=True)
    return entries
