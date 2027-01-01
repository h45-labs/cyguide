# codeguard: disable-file[UNTRACKED_SCHEMA_MUTATION]
"""Unit and integration tests for Learning Mode .cyglab checkpoints."""

import os
import stat

import aiosqlite
import pytest
from ether import GraphStore

from cyguide.pedagogy.learning import LearningSession
from cyguide.ui.screens.checkpoint_modals import LoadCheckpointModal, SaveCheckpointModal


@pytest.mark.asyncio
async def test_learning_session_save_and_load_checkpoint(tmp_path):
    """Verify that save_checkpoint creates a valid 0o600 .cyglab SQLite archive and load_checkpoint restores it."""
    db_file = str(tmp_path / "main.db")
    store = GraphStore(db_file)
    await store.initialize()

    # Create workspace and session
    ws_id = await store.create_workspace("Test WS")
    sess_id = await store.create_session(ws_id, "Test Lab")

    # Insert a test node and event
    from ether.schemas.network import NetworkHost

    host = NetworkHost.create(ip="10.0.0.1")
    await store.upsert_finding(sess_id, host)
    await store.log_audit_event(sess_id, "scan", "Port scan executed", status="SUCCESS")

    session = LearningSession(
        store=store,
        registry=None,
        execution=None,
        session_id=sess_id,
        workspace_id=ws_id,
    )
    session.active_tool = "nmap"
    session.active_recipe_idx = 1
    session.log_buffer = ["Nmap starting...\n", "Discovered 80/tcp open\n"]
    session.explanation_buffer = "### Nmap Service Scan Analysis\nPort 80 is open."
    session.notes = "Found port 80. Need to check HTTP server."

    chk_file = str(tmp_path / "nmap_checkpoint.cyglab")
    saved_path = await session.save_checkpoint(
        checkpoint_path=chk_file,
        target="10.0.0.1",
        flags="-sV -p 80",
        model_name="gemini-2.0-flash",
    )

    assert saved_path == chk_file
    assert os.path.exists(chk_file)

    # 1. Verify strict 0o600 file permissions
    st = os.stat(chk_file)
    mode = stat.S_IMODE(st.st_mode)
    assert mode == 0o600, f"Expected 0o600, got {oct(mode)}"

    # 2. Verify list_checkpoints discovers the archive
    checkpoints = LearningSession.list_checkpoints(str(tmp_path))
    assert len(checkpoints) == 1
    item = checkpoints[0]
    assert item["tool_name"] == "nmap"
    assert item["target"] == "10.0.0.1"
    assert item["recipe_idx"] == 1
    assert "Found port 80" in item["notes_preview"]
    assert item["filename"] == "nmap_checkpoint.cyglab"

    # 3. Create fresh session and restore from checkpoint
    restore_store_file = str(tmp_path / "restored.db")
    restore_store = GraphStore(restore_store_file)
    await restore_store.initialize()

    restore_session = LearningSession(
        store=restore_store,
        registry=None,
        execution=None,
    )

    data = await restore_session.load_checkpoint(chk_file)

    assert data["tool_name"] == "nmap"
    assert data["recipe_idx"] == 1
    assert data["target"] == "10.0.0.1"
    assert data["flags"] == "-sV -p 80"
    assert data["model_name"] == "gemini-2.0-flash"
    assert data["notes"] == "Found port 80. Need to check HTTP server."
    assert "Port 80 is open." in data["explanation_buffer"]
    assert len(data["log_buffer"]) == 2

    # Verify internal session properties were restored
    assert restore_session.active_tool == "nmap"
    assert restore_session.active_recipe_idx == 1
    assert restore_session.notes == "Found port 80. Need to check HTTP server."
    assert restore_session.log_buffer == ["Nmap starting...\n", "Discovered 80/tcp open\n"]

    # Verify graph findings were imported into restore_store
    nodes = await restore_store.get_all_nodes(sess_id)
    assert len(nodes) == 1
    assert nodes[0]["schema_type"] == "network.host"

    await store.close()
    await restore_store.close()


@pytest.mark.asyncio
async def test_learning_session_multi_tool_checkpoint(tmp_path):
    """Verify universal multi-tool session persistence across nmap and gobuster."""
    from ether.schemas.network import NetworkHost
    from ether.schemas.web import WebEndpoint

    db_file = str(tmp_path / "multi_tool_main.db")
    store = GraphStore(db_file)
    await store.initialize()

    ws_id = await store.create_workspace("Universal WS")
    sess_id = await store.create_session(ws_id, "Universal Lab")

    session = LearningSession(
        store=store,
        registry=None,
        execution=None,
        session_id=sess_id,
        workspace_id=ws_id,
    )

    # 1. First tool: nmap
    session.active_tool = "nmap"
    session.tools_used.add("nmap")
    session.tool_configs["nmap"] = {
        "target": "10.0.0.5",
        "flags": "-sV -p 80,443",
        "recipe_idx": 0,
    }
    host = NetworkHost.create(ip="10.0.0.5")
    await store.upsert_finding(sess_id, host)
    session.log_buffer = ["[nmap] Discovered 80/tcp and 443/tcp open\n"]
    session.explanation_buffer = "Nmap discovered web services on 80 and 443."

    # 2. Second tool: gobuster
    session.active_tool = "gobuster"
    session.tools_used.add("gobuster")
    session.tool_configs["gobuster"] = {
        "target": "http://10.0.0.5",
        "flags": "dir -u http://10.0.0.5 -w common.txt",
        "recipe_idx": 1,
    }
    endpoint = WebEndpoint.create(
        url="http://10.0.0.5/admin",
        host_ip="10.0.0.5",
        port=80,
        status_code=200,
    )
    await store.upsert_finding(sess_id, endpoint)
    session.log_buffer.append("[gobuster] Found /admin (Status: 200)\n")
    session.explanation_buffer += "\nGobuster discovered /admin endpoint."
    session.notes = "10.0.0.5 has port 80 open. Discovered /admin portal."

    # 3. Save universal checkpoint
    chk_file = str(tmp_path / "lab_multi_tool.cyglab")
    await session.save_checkpoint(
        checkpoint_path=chk_file,
        target="http://10.0.0.5",
        flags="dir -u http://10.0.0.5 -w common.txt",
        model_name="claude-3.5-sonnet",
    )

    # 4. Verify discovery via list_checkpoints
    checkpoints = LearningSession.list_checkpoints(str(tmp_path))
    assert len(checkpoints) >= 1
    chk_entry = next(c for c in checkpoints if c["filename"] == "lab_multi_tool.cyglab")
    assert sorted(chk_entry["tools_used"]) == ["gobuster", "nmap"]
    assert chk_entry["active_tool"] == "gobuster"
    assert chk_entry["nodes_count"] >= 2
    assert "Discovered /admin" in chk_entry["notes_preview"]

    # 5. Restore into completely fresh store and session
    restore_store_file = str(tmp_path / "multi_restored.db")
    restore_store = GraphStore(restore_store_file)
    await restore_store.initialize()

    restore_session = LearningSession(
        store=restore_store,
        registry=None,
        execution=None,
    )
    loaded_data = await restore_session.load_checkpoint(chk_file)

    assert sorted(loaded_data["tools_used"]) == ["gobuster", "nmap"]
    assert restore_session.tools_used == {"gobuster", "nmap"}
    assert "nmap" in restore_session.tool_configs
    assert restore_session.tool_configs["nmap"]["target"] == "10.0.0.5"
    assert "gobuster" in restore_session.tool_configs
    assert restore_session.tool_configs["gobuster"]["target"] == "http://10.0.0.5"
    assert restore_session.active_tool == "gobuster"
    assert len(restore_session.log_buffer) == 2
    assert "Discovered /admin portal" in restore_session.notes

    # Verify both findings restored into new store
    restored_nodes = await restore_store.get_all_nodes(sess_id)
    assert len(restored_nodes) >= 2
    node_types = {n["schema_type"] for n in restored_nodes}
    assert "network.host" in node_types
    assert "web.endpoint" in node_types

    await store.close()
    await restore_store.close()


@pytest.mark.asyncio
async def test_learning_checkpoint_error_handling(tmp_path):
    """Verify appropriate error handling for missing and corrupt checkpoint files."""
    session = LearningSession(store=None, registry=None, execution=None)

    with pytest.raises(FileNotFoundError):
        await session.load_checkpoint(str(tmp_path / "non_existent.cyglab"))

    # Corrupt archive (not SQLite)
    corrupt_file = str(tmp_path / "corrupt.cyglab")
    with open(corrupt_file, "w") as f:
        f.write("corrupted content")

    with pytest.raises((ValueError, aiosqlite.DatabaseError)):
        await session.load_checkpoint(corrupt_file)


@pytest.mark.asyncio
async def test_learning_ui_checkpoint_flow(tmp_path):
    """Verify Learning Mode UI save/load checkpoint buttons, modals, and hotkeys."""
    from textual.widgets import Button, Input, TextArea

    from cyguide.app import CyGuideApp

    checkpoints_dir = str(tmp_path / "checkpoints")
    os.makedirs(checkpoints_dir, mode=0o700, exist_ok=True)

    app = CyGuideApp(db_path=":memory:")
    app.checkpoints_dir = checkpoints_dir

    async with app.run_test(size=(120, 45)) as pilot:
        app.learning_mode_tool = "nmap"
        await app.push_screen("learning_mode")
        await pilot.pause()

        screen = app.screen

        # 1. Verify Save and Load buttons exist in UI, have clean icons/tooltips, and adapt responsively
        save_btn = screen.query_one("#save_checkpoint_btn", Button)
        load_btn = screen.query_one("#load_checkpoint_btn", Button)
        reset_btn = screen.query_one("#reset_session_btn", Button)
        assert save_btn is not None
        assert load_btn is not None
        assert reset_btn is not None
        assert str(save_btn.label) in ("^S", "SAVE")
        assert str(load_btn.label) in ("^O", "LOAD")
        assert str(reset_btn.label) in ("↻", "RESET")
        assert save_btn.tooltip is None
        assert load_btn.tooltip is None
        assert reset_btn.tooltip is None

        # Verify responsive behavior: wide pane expands labels, standard pane shows SAVE/LOAD, narrow pane uses shortcuts
        screen._sync_sidebar_responsive_layout(50)
        assert "SAVE" in str(save_btn.label)
        assert "LOAD" in str(load_btn.label)
        assert "RESET" in str(reset_btn.label)

        screen._sync_sidebar_responsive_layout(32)
        assert "SAVE" in str(save_btn.label)
        assert "LOAD" in str(load_btn.label)
        assert str(reset_btn.label) == "RESET"

        screen._sync_sidebar_responsive_layout(22)
        assert str(save_btn.label) == "^S"
        assert str(load_btn.label) == "^O"
        assert str(reset_btn.label) == "↻"

        # 1b. Verify welcome text is in raw output terminal, and explanation_text has tutor prompt
        from cyguide.ui.widgets import TerminalStreamPane

        terminal = screen.query_one("#raw_output_terminal", TerminalStreamPane)
        assert "NMAP" in terminal.get_text()
        assert "Quick Start Guide" in terminal.get_text()

        # 1c. Test Ctrl+B toggles sidebar
        sidebar = screen.query_one("#lesson_config_pane")
        assert not sidebar.has_class("collapsed")
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert sidebar.has_class("collapsed")
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert not sidebar.has_class("collapsed")

        # 1d. Test Ctrl+Alt+B toggles Copilot
        copilot = screen.query_one("#learning_copilot_pane")
        assert not copilot.has_class("hidden_sidebar")
        await pilot.press("ctrl+alt+b")
        await pilot.pause()
        assert copilot.has_class("hidden_sidebar")
        await pilot.press("ctrl+alt+b")
        await pilot.pause()
        assert not copilot.has_class("hidden_sidebar")

        # 2. Populate target, flags, and notes
        screen.query_one("#target_input", Input).value = "192.168.1.50"
        screen.query_one("#flags_input", Input).value = "-sS -T4"
        notes_area = screen.query_one("#learning_scratchpad_textarea", TextArea)
        notes_area.load_text("Student Lab 1: Found open ports.")
        screen.explanation_buffer = "### AI Analysis: SYN Stealth Scan\nFast scan."
        screen.log_buffer = ["Nmap 7.94 scan initiated...\n", "Host is up (0.001s latency).\n"]

        # 3. Click Save Checkpoint button -> Opens SaveCheckpointModal
        save_btn.press()
        await pilot.pause(0.3)

        save_modal = app.screen
        assert isinstance(save_modal, SaveCheckpointModal)
        assert "nmap" in save_modal.tool_name
        assert save_modal.styles.align == ("center", "middle")
        save_modal.refresh(layout=True)
        await pilot.pause()
        save_card = save_modal.query_one("#checkpoint_modal_card")
        assert save_card.region.width >= 70
        assert save_modal.query_one("#checkpoint_confirm_btn").visible is True
        assert save_modal.query_one("#checkpoint_cancel_btn").visible is True

        # Confirm save with custom name
        name_input = save_modal.query_one("#checkpoint_name_input", Input)
        name_input.value = "my_custom_lab.cyglab"
        save_modal.query_one("#checkpoint_confirm_btn", Button).press()
        await pilot.pause(0.5)

        # Verify file was created in checkpoints directory
        expected_file = os.path.join(checkpoints_dir, "my_custom_lab.cyglab")
        assert os.path.exists(expected_file)
        assert stat.S_IMODE(os.stat(expected_file).st_mode) == 0o600

        # 4. Clear state in UI to simulate starting fresh session
        screen.query_one("#target_input", Input).value = "127.0.0.1"
        screen.query_one("#flags_input", Input).value = ""
        notes_area.load_text("")
        screen.clear_output()
        screen.clear_explanation()

        # 5. Click Load Checkpoint button -> Opens LoadCheckpointModal
        load_btn.press()
        await pilot.pause(0.5)

        load_modal = app.screen
        assert isinstance(load_modal, LoadCheckpointModal)
        assert load_modal.styles.align == ("center", "middle")
        load_modal.refresh(layout=True)
        await pilot.pause()
        load_card = load_modal.query_one("#checkpoint_modal_card")
        assert load_card.region.x > 0
        assert load_card.region.y > 0
        assert load_card.region.width >= 80
        assert load_modal.query_one("#checkpoint_load_confirm_btn").visible is True
        assert load_modal.query_one("#checkpoint_load_cancel_btn").visible is True
        assert len(load_modal.checkpoints) >= 1
        assert load_modal.checkpoints[0]["filename"] == "my_custom_lab.cyglab"

        # Select and load
        load_modal.query_one("#checkpoint_load_confirm_btn", Button).press()
        await pilot.pause(0.5)

        # 6. Verify restored state in UI
        assert screen.query_one("#target_input", Input).value == "192.168.1.50"
        assert screen.query_one("#flags_input", Input).value == "-sS -T4"
        assert "Student Lab 1" in notes_area.text
        assert "SYN Stealth Scan" in screen.explanation_buffer
        assert len(screen.log_buffer) == 2


def test_terminal_stream_pane_write_lines():
    """Verify TerminalStreamPane write_line and write_lines methods."""
    from cyguide.ui.widgets import TerminalStreamPane

    pane = TerminalStreamPane()
    pane.write_line("Line 1")
    pane.write_line("Line 2\n")
    pane.write_lines(["Line 3", "Line 4\n"])
    text = pane.get_text()
    assert text == "Line 1\nLine 2\nLine 3\nLine 4"


@pytest.mark.asyncio
async def test_learning_screen_sidebar_graph_toggle():
    """Verify toggling between recipes list and entity knowledge graph in learning mode."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.learning import LearningModeScreen

    app = CyGuideApp()
    async with app.run_test(size=(140, 40)) as pilot:
        screen = LearningModeScreen()
        await app.push_screen(screen)
        await pilot.pause()

        recipes_btn = screen.query_one("#toggle_recipes_btn")
        graph_btn = screen.query_one("#toggle_graph_btn")
        recipe_list = screen.query_one("#recipe_list")
        browser = screen.query_one("#learning_entity_browser")

        assert "active_view" in recipes_btn.classes
        assert "hidden" in browser.classes
        assert "hidden" not in recipe_list.classes

        # Toggle via button press
        graph_btn.press()
        await pilot.pause()

        assert "active_view" in graph_btn.classes
        assert "hidden" not in browser.classes
        assert "hidden" in recipe_list.classes

        # Toggle back via shortcut
        await pilot.press("ctrl+g")
        await pilot.pause()

        assert "active_view" in recipes_btn.classes
        assert "hidden" in browser.classes
        assert "hidden" not in recipe_list.classes


@pytest.mark.asyncio
async def test_learning_screen_reset_session_shortcut():
    """Verify reset session via ctrl+alt+r shortcut and confirmation dialog."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.dialogs import ConfirmationDialog
    from cyguide.ui.screens.learning import LearningModeScreen

    app = CyGuideApp()
    async with app.run_test(size=(140, 40)) as pilot:
        screen = LearningModeScreen()
        await app.push_screen(screen)
        await pilot.pause()

        # Seed state
        screen.session.log_buffer = ["Line 1\n", "Line 2\n"]
        screen.session.explanation_buffer = "Scan explanation text"
        screen.session.notes = "Initial notes"
        screen.query_one("#learning_scratchpad_textarea").load_text("Initial notes")

        # Press ctrl+alt+r shortcut
        await pilot.press("ctrl+alt+r")
        await pilot.pause()

        # Modal confirmation dialog should be displayed
        dialog = app.screen
        assert isinstance(dialog, ConfirmationDialog)
        assert "Reset lab session" in dialog.message

        # Cancel first to test cancellation
        dialog.query_one("#cancel").press()
        await pilot.pause()

        # State should be unchanged
        assert len(screen.session.log_buffer) == 2
        assert screen.session.explanation_buffer == "Scan explanation text"

        # Now trigger and confirm reset
        await pilot.press("ctrl+alt+r")
        await pilot.pause()
        dialog = app.screen
        assert isinstance(dialog, ConfirmationDialog)
        dialog.query_one("#confirm").press()
        await pilot.pause(0.5)

        # State must be completely reset
        assert screen.session.log_buffer == []
        assert screen.session.explanation_buffer == ""
        assert screen.session.notes == ""
        assert screen.query_one("#learning_scratchpad_textarea").text == ""
        r = screen.query_one("#explanation_text").render()
        assert "Lesson help" in r._renderable.markup


@pytest.mark.asyncio
async def test_learning_session_legacy_checkpoint_compatibility(tmp_path):
    """Verify that older checkpoints without primary_target column load cleanly and upgrade gracefully."""
    import sqlite3

    legacy_chk = str(tmp_path / "legacy_lab.cyglab")
    conn = sqlite3.connect(legacy_chk)
    conn.execute(
        """
        CREATE TABLE learning_state (
            session_id TEXT PRIMARY KEY,
            tool_name TEXT,
            recipe_idx INTEGER,
            target TEXT,
            flags TEXT,
            stdout_log TEXT,
            explanation_buffer TEXT,
            notes TEXT,
            model_name TEXT,
            saved_at TEXT
        )
        """
    )
    conn.execute(
        """
        INSERT INTO learning_state (
            session_id, tool_name, recipe_idx, target, flags, stdout_log, explanation_buffer, notes, model_name, saved_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "11111111-2222-3333-4444-555555555555",
            "ffuf",
            2,
            "http://example.com/api",
            "-w /usr/share/wordlists/dirb/common.txt",
            '["Scanning http://example.com/api...\\n"]',
            "### Ffuf Analysis\\nFuzzing API endpoint",
            "Legacy lab notes",
            "ollama:mistral",
            "2026-11-20T10:00:00Z",
        ),
    )
    conn.commit()
    conn.close()

    # 1. list_checkpoints should handle legacy column names
    cps = LearningSession.list_checkpoints(str(tmp_path))
    assert len(cps) == 1
    assert cps[0]["target"] == "http://example.com/api"
    assert cps[0]["active_tool"] == "ffuf"

    # 2. load_checkpoint should load cleanly without 'no such column' errors
    session = LearningSession(store=None, registry=None, execution=None)
    data = await session.load_checkpoint(legacy_chk)
    assert data["target"] == "http://example.com/api"
    assert data["primary_target"] == "http://example.com/api"
    assert data["active_tool"] == "ffuf"
    assert data["notes"] == "Legacy lab notes"

    # 3. re-saving into the same checkpoint upgrades the table schema without error
    await session.save_checkpoint(
        legacy_chk, target="http://example.com/api", flags="-w wordlist.txt"
    )
    reloaded = await session.load_checkpoint(legacy_chk)
    assert reloaded["primary_target"] == "http://example.com/api"


@pytest.mark.asyncio
async def test_reset_and_restore_select_durable_attempt(tmp_path):
    from ether.schemas.network import NetworkHost

    from cyguide.coordination.ether.persistence import learning_sandbox

    path = str(tmp_path / "attempts.db")
    archive = str(tmp_path / "before-reset.cyglab")
    store = GraphStore(path)
    await store.initialize()
    try:
        workspace, original = await learning_sandbox(store)
        session = LearningSession(
            store, registry=None, execution=None, session_id=original, workspace_id=workspace
        )
        await store.upsert_finding(original, NetworkHost.create(ip="192.0.2.1"))
        await session.save_notes("first attempt")
        await session.save_checkpoint(archive)
        await session.reset_session()
        attempt = str(session.session_id)
        assert attempt != original
        assert await session.get_notes() == ""
        assert await store.get_all_nodes(attempt) == []
        assert len(await store.get_all_nodes(original)) == 1
        assert await store.get_notes("learning", original) == "first attempt"
    finally:
        await store.close()

    store = GraphStore(path)
    await store.initialize()
    try:
        assert await learning_sandbox(store) == (workspace, attempt)
        session = LearningSession(
            store, registry=None, execution=None, session_id=attempt, workspace_id=workspace
        )
        data = await session.load_checkpoint(archive)
        assert data["session_id"] == str(session.session_id) == original
        assert await learning_sandbox(store) == (workspace, original)
        assert await session.get_notes() == "first attempt"
    finally:
        await store.close()


@pytest.mark.asyncio
async def test_failed_export_keeps_previous_checkpoint(tmp_path, monkeypatch):
    path = tmp_path / "saved.cyglab"
    store = GraphStore(":memory:")
    await store.initialize()
    try:
        workspace = await store.create_workspace("Lab")
        session_id = await store.create_session(workspace, "Attempt")
        session = LearningSession(store, registry=None, execution=None, session_id=session_id)
        await session.save_checkpoint(str(path))
        original = path.read_bytes()

        async def fail_export(*args, **kwargs):
            raise OSError("disk full")

        monkeypatch.setattr(store, "export_session", fail_export)
        with pytest.raises(OSError, match="disk full"):
            await session.save_checkpoint(str(path))
        assert path.read_bytes() == original
    finally:
        await store.close()


@pytest.mark.asyncio
async def test_active_attempt_cannot_select_another_workspace(in_memory_store):
    from cyguide.coordination.ether.persistence import learning_sandbox

    store = in_memory_store
    workspace, original = await learning_sandbox(store)
    other = await store.create_workspace("Other")
    foreign = await store.create_session(other, "Other session")
    await store.save_notes("cyguide.learning.active", workspace, foreign)
    assert await learning_sandbox(store) == (workspace, original)


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [7, 14])
async def test_checkpoint_picker(monkeypatch, tmp_path, count):
    from textual.widgets import ListView

    from cyguide.app import CyGuideApp

    saves = [
        dict(
            filename=f"lesson-{i}.cyglab",
            path=str(tmp_path / f"lesson-{i}.cyglab"),
            target=f"host-{i}",
            tools_used=["formatter"],
            saved_at="2026-12-31T12:34:56",
            notes_preview=f"[draft] note {i}",
        )
        for i in range(count)
    ]
    from cyguide.coordination import checkpoints

    saves[-1]["filename"] = "long-" + "name" * 28 + ".cyglab"
    monkeypatch.setattr(checkpoints, "list_checkpoints", lambda _: saves)
    app = CyGuideApp(db_path=":memory:")
    results = []
    async with app.run_test(size=(132, 42)) as pilot:
        opener = app.focused
        modal = LoadCheckpointModal(str(tmp_path))
        await app.push_screen(modal, results.append)
        await pilot.pause()

        def rendered():
            region = modal.query_one("#checkpoint_modal_card").region
            return "\n".join(
                line.text[region.x : region.right]
                for line in modal._compositor.render_strips()[region.y : region.bottom]
            )

        listing = modal.query_one(ListView)
        assert listing.has_focus
        assert rendered().count("2026-12-31 12:34") == min(count, 10)
        await pilot.press(*(["down"] * (count - 1)))
        for size in [(80, 24), (40, 16), (132, 42)]:
            await pilot.resize_terminal(*size)
            await pilot.pause()
            assert "▎ long-" in rendered()
            if count == 7:
                assert rendered().count("2026-12-31 12:34") == 7
            assert f"host-{count - 1}" in rendered()
            assert f"[draft] note {count - 1}" in rendered()
            assert "Cancel" in rendered()
            assert listing.has_focus
        if count == 14:
            await pilot.press("f2", "backspace")
            editor = modal.query_one("#inline_rename")
            draft = editor.value
            await pilot.resize_terminal(40, 16)
            await pilot.pause()
            assert editor.has_focus and editor.value == draft
            assert editor.region.y == listing.highlighted_child.region.y
            assert "Enter Save" in rendered()
            await pilot.press("escape")
            assert "F2 Rename" in rendered()
        button = modal.query_one("#checkpoint_load_confirm_btn")
        bounds = button.region
        await pilot.hover(button)
        assert button.region == bounds
        await pilot.press("tab", "right")
        assert button.has_focus
        assert button.region == bounds
        await pilot.press("shift+tab", "shift+tab", "enter")
        assert results == [saves[-1]["path"]]
        assert app.focused is opener
        await app.push_screen(LoadCheckpointModal(str(tmp_path)), results.append)
        await pilot.pause()
        await pilot.click(app.screen.query_one(ListView).children[1])
        assert results[-1] == saves[1]["path"]
        saves.clear()
        modal = LoadCheckpointModal(str(tmp_path))
        await app.push_screen(modal, results.append)
        await pilot.pause()
        assert "No saved checkpoints" in rendered()
        assert modal.focused.id == "checkpoint_load_cancel_btn"
        await pilot.press("escape")
        assert results[-1] is None
        assert app.focused is opener


def test_rename_checkpoint_disk_safety(tmp_path):
    """LearningSession.rename_checkpoint enforces directory bounds, extensions, and no-overwrite."""
    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    outside = tmp_path / "outside.cyglab"
    outside.write_text("outside")

    src = cp_dir / "alpha.cyglab"
    src.write_text("alpha-data")
    existing = cp_dir / "beta.cyglab"
    existing.write_text("beta-data")

    # Traversal, hidden, empty, and non-directory-local source rejections
    for bad_name in [
        "",
        "   ",
        ".cyglab",
        ".hidden",
        "..",
        "../escape",
        "sub/child",
        "sub\\child",
        "bad\x00name",
        "foo..bar",
    ]:
        with pytest.raises(ValueError):
            LearningSession.rename_checkpoint(str(cp_dir), str(src), bad_name)
    assert src.exists() and src.read_text() == "alpha-data"

    # Collision / overwrite rejection
    with pytest.raises(ValueError, match="already exists"):
        LearningSession.rename_checkpoint(str(cp_dir), str(src), "beta")
    with pytest.raises(ValueError, match="already exists"):
        LearningSession.rename_checkpoint(str(cp_dir), str(src), "beta.cyglab")
    assert src.read_text() == "alpha-data"
    assert existing.read_text() == "beta-data"

    # Source outside checkpoints_dir or non-.cyglab source rejected
    with pytest.raises(ValueError):
        LearningSession.rename_checkpoint(str(cp_dir), str(outside), "gamma")
    non_cp = cp_dir / "notes.txt"
    non_cp.write_text("text")
    with pytest.raises(ValueError):
        LearningSession.rename_checkpoint(str(cp_dir), str(non_cp), "gamma")

    alias = cp_dir / "alias.cyglab"
    alias.symlink_to(src)
    with pytest.raises(ValueError):
        LearningSession.rename_checkpoint(str(cp_dir), str(alias), "gamma")
    assert src.read_text() == "alpha-data"

    # Valid rename normalizes .cyglab without doubling it
    renamed = LearningSession.rename_checkpoint(str(cp_dir), str(src), "renamed.cyglab")
    assert renamed == str(cp_dir / "renamed.cyglab")
    assert not src.exists()
    assert (cp_dir / "renamed.cyglab").read_text() == "alpha-data"

    # Valid rename without .cyglab appends .cyglab
    renamed2 = LearningSession.rename_checkpoint(str(cp_dir), renamed, "final_lab")
    assert renamed2 == str(cp_dir / "final_lab.cyglab")
    assert (cp_dir / "final_lab.cyglab").read_text() == "alpha-data"


@pytest.mark.asyncio
async def test_load_checkpoint_f2_inline_rename_journey(tmp_path):
    """F2 renames inline on the selected row, shows errors inline, and preserves selection."""
    from textual.widgets import Input, Label, ListView

    from cyguide.app import CyGuideApp

    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    first = cp_dir / "alpha.cyglab"
    second = cp_dir / "beta.cyglab"

    # Minimal valid .cyglab SQLite archives for list_checkpoints
    for path, target in [(first, "10.0.0.1"), (second, "10.0.0.2")]:
        async with aiosqlite.connect(path) as db:
            await db.execute(
                "CREATE TABLE learning_state (primary_target TEXT, active_tool TEXT, saved_at TEXT)"
            )
            await db.execute(
                "INSERT INTO learning_state VALUES (?, ?, ?)",
                (target, "nmap", "2026-12-31T12:34:00+00:00"),
            )
            await db.commit()

    app = CyGuideApp(data_dir=tmp_path)
    results = []
    notifications = []
    app.notify = lambda *args, **kwargs: notifications.append((args, kwargs))

    async with app.run_test(size=(80, 24)) as pilot:
        modal = LoadCheckpointModal(str(cp_dir))
        await app.push_screen(modal, results.append)
        await pilot.pause()

        assert "F2 Rename" in str(modal.query_one("#checkpoint_keys", Label).render())
        listing = modal.query_one(ListView)
        assert listing.has_focus
        await pilot.press("down")
        selected_idx = listing.index
        row = listing.highlighted_child
        row_region = row.region

        # F2 opens inline edit directly on the selected row without .cyglab
        await pilot.press("f2")
        assert app.screen is modal
        editor = modal.query_one("#inline_rename", Input)
        assert editor.has_focus
        assert editor.value == row.name_label.render().plain
        assert not editor.value.endswith(".cyglab")
        assert editor.region.y == row_region.y and editor.region.height == 1

        # Esc cancels edit only, preserves selection and focus without loading
        await pilot.press("backspace", "escape")
        assert not modal.query("#inline_rename")
        assert app.screen is modal
        assert results == []
        assert listing.has_focus
        assert listing.index == selected_idx

        # Empty and collision errors render inline without losing input or firing popups
        await pilot.press("f2")
        editor = modal.query_one("#inline_rename", Input)
        other_name = modal.checkpoints[1 - selected_idx]["filename"].removesuffix(".cyglab")
        await pilot.press("ctrl+u", "enter")
        details = modal.query_one("#checkpoint_details", Label)
        assert details.has_class("checkpoint_inline_error")
        assert editor.has_focus

        await pilot.press(*other_name, "enter")
        assert details.has_class("checkpoint_inline_error")
        assert "already exists" in str(details.render())
        assert editor.has_focus
        assert editor.value == other_name

        # Typing clears inline error; resizing keeps inline editor compact and aligned
        await pilot.press(*"_v2")
        assert not details.has_class("checkpoint_inline_error")
        for size in [(40, 16), (132, 42), (80, 24)]:
            await pilot.resize_terminal(*size)
            await pilot.pause()
            assert editor.region.y == listing.highlighted_child.region.y
            assert editor.region.height == 1

        # Enter applies rename, updates row, keeps modal open and selection focused
        await pilot.press("enter")
        assert not modal.query("#inline_rename")
        assert app.screen is modal
        assert results == []
        assert listing.has_focus
        assert listing.index == selected_idx
        expected_filename = f"{other_name}_v2.cyglab"
        assert (cp_dir / expected_filename).exists()
        assert modal.checkpoints[selected_idx]["filename"] == expected_filename
        assert notifications == []

        # Enter now loads the renamed checkpoint path
        await pilot.press("enter")
        assert results == [str(cp_dir / expected_filename)]


def test_delete_checkpoint_disk_safety(tmp_path):
    """LearningSession.delete_checkpoint enforces directory bounds and rejects symlinks."""
    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    outside = tmp_path / "outside.cyglab"
    outside.write_text("outside")

    real_cp = cp_dir / "keep.cyglab"
    real_cp.write_text("keep")
    link_cp = cp_dir / "linked.cyglab"
    link_cp.symlink_to(outside)
    non_cp = cp_dir / "notes.txt"
    non_cp.write_text("notes")

    for bad_path in [outside, link_cp, non_cp, cp_dir / "missing.cyglab", cp_dir]:
        with pytest.raises(ValueError):
            LearningSession.delete_checkpoint(str(cp_dir), str(bad_path))

    assert outside.read_text() == "outside"
    assert link_cp.is_symlink()
    assert real_cp.read_text() == "keep"
    assert non_cp.read_text() == "notes"

    LearningSession.delete_checkpoint(str(cp_dir), str(real_cp))
    assert not real_cp.exists()
    assert outside.exists()


@pytest.mark.asyncio
async def test_load_checkpoint_delete_journey(tmp_path):
    """Delete requires inline Y confirmation, blocks other actions while pending, and handles empty state."""
    from textual.widgets import Button, Input, Label, ListView

    from cyguide.app import CyGuideApp

    cp_dir = tmp_path / "checkpoints"
    cp_dir.mkdir()
    paths = [cp_dir / "alpha.cyglab", cp_dir / "beta.cyglab", cp_dir / "gamma.cyglab"]
    for idx, path in enumerate(paths):
        async with aiosqlite.connect(path) as db:
            await db.execute(
                "CREATE TABLE learning_state (primary_target TEXT, active_tool TEXT, saved_at TEXT)"
            )
            await db.execute(
                "INSERT INTO learning_state VALUES (?, ?, ?)",
                (f"10.0.0.{idx + 1}", "nmap", f"2026-12-31T12:3{idx}:00+00:00"),
            )
            await db.commit()

    app = CyGuideApp(data_dir=tmp_path)
    results = []
    notifications = []
    app.notify = lambda *args, **kwargs: notifications.append((args, kwargs))

    async with app.run_test(size=(80, 24)) as pilot:
        opener = app.focused
        modal = LoadCheckpointModal(str(cp_dir))
        await app.push_screen(modal, results.append)
        await pilot.pause()

        assert "Del Delete" in str(modal.query_one("#checkpoint_keys", Label).render())
        listing = modal.query_one(ListView)
        assert listing.has_focus

        # Delete during inline rename edits text normally instead of triggering delete
        await pilot.press("f2", "left", "delete")
        editor = modal.query_one("#inline_rename", Input)
        assert editor.has_focus
        assert modal._pending_delete_index is None
        await pilot.press("escape")
        assert listing.has_focus

        # Select middle item (index 1) and press Delete -> inline confirmation
        await pilot.press("down")
        assert listing.index == 1
        target_name = modal.checkpoints[1]["filename"].removesuffix(".cyglab")
        await pilot.press("delete")
        details = modal.query_one("#checkpoint_details", Label)
        assert details.has_class("checkpoint_inline_error")
        details_text = str(details.render())
        assert target_name in details_text
        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        assert "Y Delete / Esc Cancel" in "".join(
            strip.text for strip in modal._compositor.render_strips()
        )
        assert notifications == []

        # While pending: block selection changes, F2, repeat delete, Enter, and mouse clicks
        await pilot.press("down", "up", "f2", "delete", "enter")
        assert listing.index == 1
        assert not modal.query("#inline_rename")
        assert results == []
        assert app.screen is modal
        await pilot.click(listing.children[0])
        assert not modal.query_one("#checkpoint_load_confirm_btn", Button).region
        assert not modal.query_one("#checkpoint_load_cancel_btn", Button).region
        assert listing.index == 1
        assert results == []
        assert app.screen is modal
        assert all(p.exists() for p in paths)

        # Esc cancels confirmation only and restores metadata
        await pilot.press("escape")
        assert modal._pending_delete_index is None
        assert not details.has_class("checkpoint_inline_error")
        assert listing.has_focus
        assert listing.index == 1
        assert app.screen is modal

        # Confirm delete of middle item with Y -> selects next item, updates count
        deleted_mid = modal.checkpoints[1]["path"]
        await pilot.press("delete", "y")
        assert not os.path.exists(deleted_mid)
        assert len(modal.checkpoints) == 2
        assert "(2)" in str(modal.query_one("#checkpoint_modal_title", Label).render())
        assert listing.has_focus
        assert listing.index == 1

        # Compactness check across 40x16, 132x42, 80x24
        for size in [(40, 16), (132, 42), (80, 24)]:
            await pilot.resize_terminal(*size)
            await pilot.pause()
            assert listing.has_focus

        # Confirm delete of last item -> selects previous (index 0)
        deleted_end = modal.checkpoints[1]["path"]
        await pilot.press("delete", "y")
        assert not os.path.exists(deleted_end)
        assert len(modal.checkpoints) == 1
        assert listing.index == 0
        assert listing.has_focus

        # Confirm delete of final item -> transitions to empty state and focuses Cancel
        deleted_last = modal.checkpoints[0]["path"]
        await pilot.press("delete", "y")
        assert not os.path.exists(deleted_last)
        assert len(modal.checkpoints) == 0
        assert "(0)" in str(modal.query_one("#checkpoint_modal_title", Label).render())
        assert not modal.query(ListView)
        assert not modal.query("#checkpoint_load_confirm_btn")
        assert modal.focused.id == "checkpoint_load_cancel_btn"
        assert "Esc Cancel" in str(modal.query_one("#checkpoint_keys", Label).render())
        assert notifications == []

        await pilot.press("escape")
        assert results == [None]
        assert app.focused is opener
