# codeguard: disable-file[UNTRACKED_SCHEMA_MUTATION]
"""Unit tests for the deep checkpoint archive module (cyguide.coordination.checkpoints)."""

import os
import sqlite3
import stat

import aiosqlite
import pytest
from ether import GraphStore

from cyguide.coordination.checkpoints import (
    decode_learning_state_row,
    delete_checkpoint,
    list_checkpoints,
    load_checkpoint,
    rename_checkpoint,
    resolve_checkpoint_in_dir,
    save_checkpoint,
)


def _write_minimal_checkpoint(
    path, *, target="10.0.0.1", tool="nmap", saved_at="2026-12-31T12:00:00"
):
    conn = sqlite3.connect(str(path))
    try:
        conn.execute(
            "CREATE TABLE learning_state (primary_target TEXT, active_tool TEXT, saved_at TEXT)"
        )
        conn.execute(
            "INSERT INTO learning_state VALUES (?, ?, ?)",
            (target, tool, saved_at),
        )
        conn.commit()
    finally:
        conn.close()


def test_list_checkpoints_isolates_corrupt_and_empty_schema_files(tmp_path):
    """Corrupt, non-SQLite, and empty-schema .cyglab files never crash listing valid checkpoints."""
    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()

    valid = cp_dir / "valid.cyglab"
    _write_minimal_checkpoint(valid, target="10.0.0.5", tool="nmap")

    not_sqlite = cp_dir / "corrupt_text.cyglab"
    not_sqlite.write_text("this is not a sqlite database", encoding="utf-8")

    no_table = cp_dir / "empty_db.cyglab"
    sqlite3.connect(str(no_table)).close()

    empty_table = cp_dir / "empty_table.cyglab"
    conn = sqlite3.connect(str(empty_table))
    try:
        conn.execute("CREATE TABLE learning_state (primary_target TEXT, active_tool TEXT)")
        conn.commit()
    finally:
        conn.close()

    entries = list_checkpoints(str(cp_dir))
    by_name = {entry["filename"]: entry for entry in entries}

    assert set(by_name) == {
        "valid.cyglab",
        "corrupt_text.cyglab",
        "empty_db.cyglab",
        "empty_table.cyglab",
    }

    assert by_name["valid.cyglab"]["corrupt"] is False
    assert by_name["valid.cyglab"]["primary_target"] == "10.0.0.5"
    assert by_name["valid.cyglab"]["active_tool"] == "nmap"
    assert by_name["valid.cyglab"]["flags"] == ""

    for bad_name in ("corrupt_text.cyglab", "empty_db.cyglab", "empty_table.cyglab"):
        bad = by_name[bad_name]
        assert bad["corrupt"] is True
        assert bad["flags"] == ""
        assert bad["active_tool"] == "lab"
        assert bad["primary_target"] == ""
        assert bad["nodes_count"] == 0
        assert bad["log_count"] == 0


@pytest.mark.asyncio
async def test_checkpoint_symlink_rejection_across_operations(tmp_path):
    """Symlinks are rejected across list, load, save, rename, and delete."""
    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    outside = tmp_path / "outside.cyglab"
    _write_minimal_checkpoint(outside, target="10.0.0.99", tool="gobuster")

    real_cp = cp_dir / "real.cyglab"
    _write_minimal_checkpoint(real_cp, target="10.0.0.1", tool="nmap")

    link_cp = cp_dir / "symlinked.cyglab"
    link_cp.symlink_to(outside)

    # list_checkpoints skips symlinks
    entries = list_checkpoints(str(cp_dir))
    assert [e["filename"] for e in entries] == ["real.cyglab"]

    # load_checkpoint rejects symlinks
    with pytest.raises(ValueError, match="symlink"):
        await load_checkpoint(str(link_cp))

    # save_checkpoint rejects overwriting a symlink
    with pytest.raises(ValueError, match="symlink"):
        await save_checkpoint(str(link_cp), session_id="11111111-1111-1111-1111-111111111111")

    # rename_checkpoint and delete_checkpoint reject symlinks
    with pytest.raises(ValueError):
        rename_checkpoint(str(cp_dir), str(link_cp), "renamed")
    with pytest.raises(ValueError):
        delete_checkpoint(str(cp_dir), str(link_cp))

    assert outside.exists()


@pytest.mark.asyncio
async def test_legacy_row_decoding_and_roundtrip(tmp_path):
    """Legacy column names (target, tool_name) and current columns decode uniformly."""
    legacy_row = {
        "session_id": "11111111-1111-1111-1111-111111111111",
        "target": "192.168.1.10",
        "tool_name": "nikto",
        "stdout_log": '["line1\\n", "line2\\n"]',
        "notes": "legacy note",
    }
    decoded = decode_learning_state_row(legacy_row)
    assert decoded["primary_target"] == "192.168.1.10"
    assert decoded["active_tool"] == "nikto"
    assert decoded["tools_used"] == ["nikto"]
    assert decoded["log_buffer"] == ["line1\n", "line2\n"]
    assert decoded["notes"] == "legacy note"
    assert decoded["has_graph"] is True

    # Round-trip save & load with 0o600 permissions
    store = GraphStore(":memory:")
    await store.initialize()
    try:
        ws_id = await store.create_workspace("Checkpoint WS")
        sess_id = await store.create_session(ws_id, "Checkpoint Lab")
        archive = str(tmp_path / "roundtrip.cyglab")

        saved = await save_checkpoint(
            archive,
            session_id=str(sess_id),
            primary_target="10.10.10.10",
            active_tool="nmap",
            flags="-sV",
            active_recipe_idx=2,
            log_buffer=["scan output\n"],
            explanation_buffer="analysis",
            notes="my notes",
            model_name="test-model",
            store=store,
        )
        assert saved == archive
        assert stat.S_IMODE(os.stat(archive).st_mode) == 0o600

        loaded = await load_checkpoint(archive)
        assert loaded["primary_target"] == "10.10.10.10"
        assert loaded["active_tool"] == "nmap"
        assert loaded["flags"] == "-sV"
        assert loaded["recipe_idx"] == 2
        assert loaded["log_buffer"] == ["scan output\n"]
        assert loaded["notes"] == "my notes"
        assert loaded["has_graph"] is True

        # Verify schema version 2 was applied
        async with aiosqlite.connect(archive) as db:
            cur = await db.execute("PRAGMA user_version")
            row = await cur.fetchone()
            assert row is not None and row[0] >= 2
    finally:
        await store.close()


def test_resolve_checkpoint_in_dir_rejects_traversal(tmp_path):
    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    for bad in ("", "   ", "../escape", "/tmp/abs.cyglab", "sub/file", "bad\x00name", ".."):
        with pytest.raises(ValueError):
            resolve_checkpoint_in_dir(str(cp_dir), bad, add_extension=True)

    resolved = resolve_checkpoint_in_dir(str(cp_dir), "my_lab", add_extension=True)
    assert resolved == cp_dir.resolve() / "my_lab.cyglab"
