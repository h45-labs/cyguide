"""Unit tests for PowerModeScreen, tabs, job restoration, entity browser, and palette."""

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest
from ether.gateway.gate import ActionValidationError
from ether.graph.store import GraphStore
from ether.schemas.power import ActionRequest, ActionSource, JobStatus, JobStatusEnum
from textual.app import App, ComposeResult
from textual.widgets import RichLog, Static, TabbedContent, TabPane

from cyguide.coordination.power_facade import PowerWorkspaceFacade
from cyguide.ui.screens.power import PowerModeScreen
from cyguide.ui.widgets.power import CommandPalette, EntityBrowser, JobQueue


@pytest.mark.asyncio
async def test_power_mode_screen_composition():
    class ScreenApp(App):
        def compose(self) -> ComposeResult:
            yield PowerModeScreen()

    app = ScreenApp()
    async with app.run_test():
        screen = app.query_one(PowerModeScreen)
        assert screen.query_one("#sidebar_resizer") is not None
        assert screen.query_one("#scratchpad_resizer") is not None
        assert screen.query_one("#job_queue") is not None
        assert len(screen.query("#suggestions_pane")) == 0

        sidebar = screen.query_one("#power_sidebar")
        resizer = screen.query_one("#sidebar_resizer")

        # Test Ctrl+B toggle (hide)
        screen.action_toggle_sidebar()
        assert sidebar.has_class("collapsed")
        assert sidebar.display is False
        assert resizer.has_class("hidden")
        assert resizer.display is False

        # Test Ctrl+B toggle (restore)
        screen.action_toggle_sidebar()
        assert not sidebar.has_class("collapsed")
        assert sidebar.display is True
        assert not resizer.has_class("hidden")
        assert resizer.display is True


@pytest.mark.asyncio
async def test_power_mode_running_job_tab_restoration():
    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    job_id = uuid.uuid4()
    job = JobStatus(
        job_id=job_id,
        session_id=uuid.UUID(sess_id),
        tool_name="ncat",
        status=JobStatusEnum.RUNNING,
    )
    facade.register_job(job)
    facade.append_job_buffer(job_id, "Listening on 0.0.0.0 4444...\n")
    facade.execution.register_action(
        ActionRequest(
            action_id=job_id,
            session_id=uuid.UUID(sess_id),
            tool_name="ncat",
            params={"raw_flags": "-lvnp 4444"},
            triggered_by=ActionSource.USER,
            is_explicit_shell=True,
        )
    )

    class PowerApp(App):
        def __init__(self):
            super().__init__()
            self.store = store
            self.power_facade = facade
            self.workspaces = facade.workspaces
            self.selected_session_id = sess_id

        def compose(self) -> ComposeResult:
            yield PowerModeScreen()

    app = PowerApp()
    async with app.run_test() as pilot:
        screen = app.query_one(PowerModeScreen)
        tabs = screen.query_one("#job_tabs", TabbedContent)

        # Ensure tab was restored for the running job
        assert screen.terminal_count >= 1
        active_tab_id = tabs.active
        assert active_tab_id in screen.tab_to_job
        assert screen.tab_to_job[active_tab_id] == str(job_id)

        # Verify running indicator in tab title
        tab_widget = tabs.get_tab(active_tab_id)
        assert "◌" in str(tab_widget.label)

        # Verify buffer content was written
        log = screen.query_one(f"#log_{active_tab_id}", RichLog)
        assert any("Listening on 0.0.0.0 4444" in str(line) for line in log.lines)

        # Simulate job status change to DONE
        job.status = JobStatusEnum.DONE
        facade._notify_job_change(job)
        await pilot.pause()

        # Verify running indicator was stripped
        assert "◌" not in str(tab_widget.label)

    await store.close()


def test_flag_regex_detection():
    import re

    flag_pattern = re.compile(
        r"(?:flag|FLAG|ctf|CTF|htb|HTB|thm|THM)\{[A-Za-z0-9_!@#$%^&*+=?.-]+\}"
    )

    sample_output = """
    Target scanned successfully.
    Found secret text: flag{s1mpl3_fl4g_v4lu3}
    Another token: HTB{w3b_3xpl01t_succ3ss!}
    Third token: THM{try_hack_me_2026}
    Noise: some text {not_a_flag} flag{} invalid flag{has space}
    """
    matches = flag_pattern.findall(sample_output)
    assert len(matches) == 3
    assert "flag{s1mpl3_fl4g_v4lu3}" in matches
    assert "HTB{w3b_3xpl01t_succ3ss!}" in matches
    assert "THM{try_hack_me_2026}" in matches


def test_command_palette_ctrl_y():
    palette = CommandPalette()
    mock_input = MagicMock()
    mock_input.value = "> "
    palette.query_one = MagicMock(return_value=mock_input)

    posted_messages = []
    palette.post_message = lambda msg: posted_messages.append(msg)

    event = MagicMock()
    event.key = "ctrl+y"
    palette.on_key(event)

    assert any(isinstance(m, CommandPalette.CopyTabRequest) for m in posted_messages)
    assert event.stop.called
    assert event.prevent_default.called


def test_action_copy_active_tab():
    screen = PowerModeScreen()
    mock_app = MagicMock()

    mock_tabs = MagicMock()
    mock_tabs.active = "term_1"

    line1 = MagicMock()
    line1.text = "nmap -sV 10.10.10.1"
    line2 = MagicMock()
    line2.text = "Port 80/tcp open http"
    mock_log = MagicMock()
    mock_log.lines = [line1, line2]

    def mock_query_one(selector, *args, **kwargs):
        if selector == "#job_tabs":
            return mock_tabs
        if selector == "#log_term_1":
            return mock_log
        raise ValueError(f"Unknown selector: {selector}")

    screen.query_one = mock_query_one

    with patch.object(PowerModeScreen, "app", new_callable=PropertyMock) as mock_prop:
        mock_prop.return_value = mock_app
        screen.action_copy_active_tab()

    mock_app.copy_to_clipboard.assert_called_once_with("nmap -sV 10.10.10.1\nPort 80/tcp open http")


@pytest.mark.asyncio
async def test_send_desktop_notification():
    from cyguide.coordination.power_facade import send_desktop_notification

    with patch("shutil.which", return_value="/usr/bin/notify-send"):
        with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
            mock_proc = MagicMock()
            mock_proc.wait = AsyncMock()
            mock_exec.return_value = mock_proc

            await send_desktop_notification("Job Completed", "Finished scan")
            mock_exec.assert_called_once()
            args = mock_exec.call_args[0]
            assert args[0] == "notify-send"
            assert "Job Completed" in args


def test_command_palette_prefix_normalization():
    palette = CommandPalette()
    mock_input = MagicMock()
    palette.query_one = MagicMock(return_value=mock_input)

    event = MagicMock()
    event.value = "> > whois 104.20.23.154"
    event.input = mock_input
    palette.on_input_changed(event)
    assert mock_input.value == "> whois 104.20.23.154"

    palette.shell_locked = True
    event.value = "! ! ls -la"
    palette.on_input_changed(event)
    assert mock_input.value == "! ls -la"


def test_command_palette_submission_strips_duplicate_prefixes():
    palette = CommandPalette()
    palette.shell_locked = True
    mock_input = MagicMock()

    posted = []
    palette.post_message = lambda msg: posted.append(msg)

    event = MagicMock()
    event.value = "> > whois 104.20.23.154"
    event.input = mock_input

    palette.on_input_submitted(event)
    assert len(posted) == 1
    sub = posted[0]
    assert sub.tool_name == "whois"
    assert sub.expanded_params == ["104.20.23.154"]
    assert sub.value == "whois 104.20.23.154"


@pytest.mark.asyncio
async def test_entity_browser_caps_large_categories():
    browser = EntityBrowser()
    nodes = []
    for i in range(250):
        nodes.append(
            {
                "id": f"dns_{i}",
                "schema_type": "dns.record",
                "pik_json": json.dumps({"domain": f"sub{i}.example.com", "type": "A"}),
                "data_json": "{}",
                "status": "confirmed",
            }
        )

    await browser.refresh_entities({"nodes": nodes, "edges": []})
    assert len(browser.root.children) == 1
    dns_root = browser.root.children[0]
    assert "Domains & DNS (250)" in str(dns_root.label)
    assert len(dns_root.children) == 201
    assert "… 50 more (filter with search)" in str(dns_root.children[-1].label)


@pytest.mark.asyncio
async def test_power_mode_live_update_debouncing():
    screen = PowerModeScreen()
    screen.active_session_id = "test-session"
    mock_app = MagicMock()
    mock_facade = MagicMock()
    mock_facade.get_graph_snapshot = AsyncMock(return_value={"nodes": [], "edges": []})
    mock_app.power_facade = mock_facade

    with patch.object(PowerModeScreen, "app", new_callable=PropertyMock) as mock_prop:
        mock_prop.return_value = mock_app
        for _ in range(20):
            await screen.handle_live_update("test-session", MagicMock())

        assert screen._live_update_task is not None
        assert not screen._live_update_task.done()

        await screen._live_update_task
        mock_facade.get_graph_snapshot.assert_called_once_with("test-session")


@pytest.mark.asyncio
async def test_power_mode_welcome_guide_lifecycle():
    class PowerGuideTestApp(App):
        def __init__(self):
            super().__init__()
            self.power_facade = MagicMock()
            self.workspaces = MagicMock()
            mock_ctx = MagicMock()
            mock_ctx.session_name = "test-session"
            self.power_facade.get_context = AsyncMock(return_value=mock_ctx)
            self.power_facade.get_session = AsyncMock(
                return_value={"status": "ACTIVE", "workspace_id": "ws-1"}
            )
            self.workspaces.get_session = self.power_facade.get_session
            self.power_facade.get_active_jobs_count.return_value = 0
            self.power_facade.get_graph_snapshot = AsyncMock(
                return_value={"nodes": [], "edges": []}
            )
            self.power_facade.get_jobs = AsyncMock(return_value=[])
            self.power_facade.get_all_jobs = AsyncMock(return_value=[])

        def compose(self) -> ComposeResult:
            yield PowerModeScreen()

    app = PowerGuideTestApp()
    async with app.run_test() as pilot:
        screen = app.query_one(PowerModeScreen)
        screen.active_session_id = "test-session"
        screen.terminal_count = 0

        await screen._show_welcome_guide()
        tabs = screen.query_one("#job_tabs", TabbedContent)
        guide_pane = next((p for p in tabs.query(TabPane) if p.id == "tab_guide"), None)
        assert guide_pane is not None
        assert "GUIDE" in str(tabs.get_tab("tab_guide").label)

        guide_text = screen.query_one("#power_guide_text", Static)
        markup = getattr(guide_text.content, "markup", str(guide_text.content))
        assert "Ctrl+N" in markup and "F3" in markup and "F1" in markup

        tab_id = await screen.action_new_terminal_tab("nmap 127.0.0.1")
        assert tab_id == "term_1"
        assert not any(p.id == "tab_guide" for p in tabs.query(TabPane))

        await screen.action_close_terminal_tab()
        assert any(p.id == "tab_guide" for p in tabs.query(TabPane))


@pytest.mark.asyncio
async def test_power_mode_scratchpad_debounced_save(tmp_path):
    """Verify that scratchpad saves are debounced and persisted off the main UI thread."""
    from textual.widgets import TextArea

    class ScratchpadApp(App):
        def compose(self) -> ComposeResult:
            yield PowerModeScreen()

    app = ScratchpadApp()
    app.preferences = MagicMock()
    app.preferences.write_scratchpad = MagicMock()

    async with app.run_test() as pilot:
        screen = app.query_one(PowerModeScreen)
        text_area = screen.query_one("#scratchpad_textarea", TextArea)
        assert text_area.show_line_numbers is True

        # Trigger rapid changes
        text_area.text = "Note 1"
        screen.on_text_area_changed(TextArea.Changed(text_area))
        text_area.text = "Note 2"
        screen.on_text_area_changed(TextArea.Changed(text_area))
        text_area.text = "Final Note"
        screen.on_text_area_changed(TextArea.Changed(text_area))

        # Immediately, preferences.write_scratchpad should not have been called yet (debounced)
        assert app.preferences.write_scratchpad.call_count == 0

        # Wait past the debounce duration (300ms) with retry allowance for CI scheduling
        for _ in range(15):
            await pilot.pause(0.1)
            if app.preferences.write_scratchpad.call_count >= 1:
                break

        # Now it should have been called with the latest content
        assert app.preferences.write_scratchpad.call_count >= 1
        app.preferences.write_scratchpad.assert_called_with("Final Note")


@pytest.mark.asyncio
async def test_palette_does_not_query_network_for_display():
    class PaletteApp(App):
        def compose(self) -> ComposeResult:
            yield CommandPalette()

    app = PaletteApp()
    with patch("cyguide.coordination.power_facade.get_lhost_info") as lookup:
        async with app.run_test() as pilot:
            app.query_one(CommandPalette).update_context({})
            await pilot.pause()
            lookup.assert_not_called()


@pytest.mark.asyncio
async def test_tool_health_modal_offloaded():
    """Verify that ToolHealthModal.refresh_health uses asyncio.to_thread for check_and_update_tool_health."""
    from cyguide.ui.screens.tool_health_modal import ToolHealthModal

    class HealthApp(App):
        def __init__(self):
            super().__init__()
            self.check_and_update_tool_health = MagicMock(
                return_value={"nmap": {"status": "ok", "healthy": True, "binary": "/usr/bin/nmap"}}
            )

        def compose(self) -> ComposeResult:
            yield Static("test")

    app = HealthApp()
    modal = ToolHealthModal()
    async with app.run_test() as pilot:
        app.push_screen(modal)
        await pilot.pause(0.1)

        assert app.check_and_update_tool_health.called
        summary = modal.query_one("#tool_health_summary_label")
        assert "All 1 registered tools are operational" in str(summary.render())


@pytest.mark.asyncio
async def test_power_mode_scratchpad_rapid_toggle_protection(tmp_path):
    """Verify that rapid key-repeat toggles of scratchpad never wipe notes on disk."""
    from textual.widgets import TextArea

    scratchpad_path = str(tmp_path / "scratchpad.md")
    with open(scratchpad_path, "w", encoding="utf-8") as f:
        f.write("# Critical Investigation Notes\nFound admin credentials.")

    class GuardedApp(App):
        def compose(self) -> ComposeResult:
            yield PowerModeScreen()

    app = GuardedApp()
    app.preferences = MagicMock()
    app.preferences.read_scratchpad = MagicMock(
        return_value="# Critical Investigation Notes\nFound admin credentials."
    )
    app.preferences.write_scratchpad = MagicMock()

    async with app.run_test() as pilot:
        screen = app.query_one(PowerModeScreen)
        screen.scratchpad_file = scratchpad_path

        # Simulate uninitialized / loading state
        screen._scratchpad_loading = True
        screen._scratchpad_loaded = False

        # Attempt to save during load-in-flight (simulating rapid key repeat toggle close)
        screen._save_scratchpad(immediate=True)
        assert app.preferences.write_scratchpad.call_count == 0

        # Attempt to save with empty text before initial load finishes
        screen._scratchpad_loading = False
        text_area = screen.query_one("#scratchpad_textarea", TextArea)
        text_area.text = ""
        screen._save_scratchpad(immediate=True)
        assert app.preferences.write_scratchpad.call_count == 0

        # After proper load, saving non-empty user text succeeds
        screen._scratchpad_loaded = True
        text_area.text = "# Critical Investigation Notes\nUpdated finding."
        screen._save_scratchpad(immediate=True)
        assert app.preferences.write_scratchpad.call_count == 1
        app.preferences.write_scratchpad.assert_called_with(
            "# Critical Investigation Notes\nUpdated finding."
        )


@pytest.mark.asyncio
async def test_job_queue_renders_without_headers():
    class JobQueueApp(App):
        def compose(self) -> ComposeResult:
            yield JobQueue(id="test_job_queue")

    app = JobQueueApp()
    async with app.run_test() as pilot:
        jq = app.query_one("#test_job_queue", JobQueue)

        # Verify no "JOB QUEUE" Label widget is in JobQueue children
        labels = list(jq.query("Label"))
        assert len(labels) == 0

        # Feed some jobs
        s_id = uuid.uuid4()
        job1 = JobStatus(
            job_id=uuid.uuid4(),
            session_id=s_id,
            tool_name="nmap",
            status=JobStatusEnum.RUNNING,
            started_at=datetime.now(timezone.utc),
        )
        job2 = JobStatus(
            job_id=uuid.uuid4(),
            session_id=s_id,
            tool_name="gobuster",
            status=JobStatusEnum.DONE,
            started_at=datetime.now(timezone.utc),
        )

        await jq.update_jobs([job1, job2])
        await pilot.pause()

        job_list = jq.query_one("#power_job_list")
        assert len(job_list.children) == 2
        static0 = job_list.children[0].query_one(Static)
        assert "nmap" in str(static0.content)
        assert "◌" in str(static0.content)
        static1 = job_list.children[1].query_one(Static)
        assert "gobuster" in str(static1.content)
        assert "●" in str(static1.content)


@pytest.mark.asyncio
async def test_handle_submission_validation_error_on_guide_tab():
    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    facade.validate_action = AsyncMock(
        side_effect=ActionValidationError(
            "Action 'namp' is not a registered tool and no explicit shell prefix ('!') was provided."
        )
    )
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    class PowerApp(App):
        def __init__(self):
            super().__init__()
            self.store = store
            self.power_facade = facade
            self.workspaces = facade.workspaces
            self.selected_session_id = sess_id

        def compose(self) -> ComposeResult:
            yield PowerModeScreen()

    app = PowerApp()
    async with app.run_test() as pilot:
        screen = app.query_one(PowerModeScreen)
        tabs = screen.query_one("#job_tabs", TabbedContent)
        assert tabs.active == "tab_guide"

        # Submit an invalid command (e.g. unregistered tool 'namp' without '!')
        event = CommandPalette.Submitted(
            command="namp -sV 127.0.0.1",
            tool_name="namp",
            expanded_params=["-sV", "127.0.0.1"],
            input=MagicMock(),
        )
        # A later mode change must never turn a queued tool request into a shell command.
        screen.query_one(CommandPalette).shell_locked = True
        with patch.object(screen, "notify") as mock_notify:
            await screen._handle_submission(event)
            assert not facade.validate_action.await_args.args[0].is_explicit_shell
            await pilot.pause()

            # Should create a new terminal tab for the error without throwing NoMatches
            assert tabs.active == "term_1"
            log = screen.query_one("#log_term_1", RichLog)
            assert log is not None
            mock_notify.assert_called_once()
            assert "Validation Error" in str(mock_notify.call_args)

    await store.close()


@pytest.mark.asyncio
async def test_clear_and_copy_on_guide_tab_no_crash():
    screen = PowerModeScreen()
    mock_app = MagicMock()
    mock_tabs = MagicMock()
    mock_tabs.active = "tab_guide"

    def mock_query_one(selector, *args, **kwargs):
        if selector == "#job_tabs":
            return mock_tabs
        raise ValueError(f"Unknown selector: {selector}")

    screen.query_one = mock_query_one
    screen.notify = MagicMock()

    with patch.object(PowerModeScreen, "app", new_callable=PropertyMock) as mock_prop:
        mock_prop.return_value = mock_app
        # action_copy_active_tab should warn and not crash
        screen.action_copy_active_tab()
        screen.notify.assert_called_with("No active terminal tab to copy.", severity="warning")

        # action_close_terminal_tab should return early without crash
        await screen.action_close_terminal_tab()
        # action_kill_job should return early without crash
        await screen.action_kill_job()


@pytest.mark.asyncio
async def test_power_mode_responsive_header_context_and_local_editing(tmp_path):
    from textual.widgets import Input, Label

    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True)
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("p")
        await pilot.pause()
        dash = app.screen
        await app.workspaces.create_session(
            dash.selected_ws_id, "Very Long Penetration Testing Engagement Session Name 2026"
        )
        await dash.refresh_session_list()
        await pilot.press("right", "enter")
        await pilot.pause()

        import os

        power = app.screen
        assert isinstance(power, PowerModeScreen)
        palette = power.query_one("#command_palette", CommandPalette)
        home_wordlist = os.path.join(
            os.path.expanduser("~"), ".ether", "wordlists", "common_dirs.txt"
        )
        session_text = str(power.query_one("#session_label", Label).render())
        assert "…" in session_text
        assert "▪" in session_text

        cmd = power.query_one("#command_input", Input)
        await pilot.press(*"draft")
        for size, dismiss in [((132, 42), "escape"), ((80, 24), "f3")]:
            await pilot.resize_terminal(*size)
            # Closing a modal refreshes session data. Seed the same values for each size.
            palette.update_context(
                {
                    "LHOST": "10.94.159.210",
                    "IFACE": "wlp59s0",
                    "WORDLIST": home_wordlist,
                },
                cwd=str(tmp_path),
            )
            await pilot.pause()
            assert cmd.region.height == 3
            assert cmd.content_region.y == cmd.region.y + 1
            assert cmd.content_region.height == 1
            view = "\n".join(line.text for line in power._compositor.render_strips())
            assert not any(ch in view for ch in "╭╮╰╯")
            assert "F3 Context" in view and "F1 Help" in view
            for value in ("10.94.159.210", "wlp59s0", "common_dirs.txt", "LOCK:", "pwd:"):
                assert value not in view

            await pilot.press("f3")
            await pilot.pause()
            assert app.screen is not power
            details = "\n".join(line.text for line in app.screen._compositor.render_strips())
            assert "common_dirs.txt" in details
            assert "10.94.159.210" not in details and "wlp59s0" not in details
            await pilot.press(dismiss)
            assert app.screen is power and app.focused is cmd
            assert cmd.value == "> draft"
        await pilot.press("ctrl+u")

        # Local editing keys protect "> " prefix without jumping cursor
        await pilot.press(*"whois")
        await pilot.press("home", *"dig ")
        assert cmd.value == "> dig whois"
        assert cmd.cursor_position == 6
        await pilot.press("ctrl+a", "left", "backspace")
        assert cmd.value == "> dig whois"
        assert cmd.cursor_position == 2
        await pilot.press("end", "ctrl+u", "backspace")
        assert cmd.value == "> "
        assert cmd.cursor_position == 2


def _make_hermetic_power_app(store, facade, sess_id, settings=None):
    from pathlib import Path

    class HermeticPowerApp(App):
        CSS_PATH = str(Path(__file__).resolve().parents[3] / "cyguide" / "ui" / "style.css")

        def __init__(self):
            super().__init__()
            self.store = store
            self.power_facade = facade
            self.workspaces = facade.workspaces
            self.selected_session_id = sess_id
            self.settings = dict(settings or {})

        def save_settings(self, updates: dict) -> None:
            self.settings.update(updates)

        def on_mount(self) -> None:
            self.push_screen(PowerModeScreen())

    return HermeticPowerApp()


@pytest.mark.asyncio
async def test_power_mode_notes_open_preserves_workbench_and_guide_at_80x24_and_75x15():
    """With notes open at 80x24 and 75x15, sidebar auto-hides, command_input >= 36, guide fits."""
    from textual.widgets import Input, TextArea

    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    app = _make_hermetic_power_app(store, facade, sess_id)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        sidebar = screen.query_one("#power_sidebar")
        sidebar_resizer = screen.query_one("#sidebar_resizer")
        right_pane = screen.query_one("#power_right_pane")
        cmd_input = screen.query_one("#command_input", Input)
        scratchpad = screen.query_one("#scratchpad_pane")
        scratchpad_ta = screen.query_one("#scratchpad_textarea", TextArea)
        guide_text = screen.query_one("#power_guide_text", Static)

        # Shortened empty-state guide points to prompt, notes, context, help
        guide_markup = getattr(guide_text.content, "markup", str(guide_text.content))
        assert "Ctrl+N" in guide_markup
        assert "F3" in guide_markup
        assert "F1" in guide_markup
        assert "Shift+Enter" not in guide_markup

        # Open scratchpad at 80x24 -> sidebar auto-hides, workbench >= 40, input >= 36
        await pilot.press("ctrl+n")
        await pilot.pause()
        assert scratchpad.display is True
        assert not scratchpad.has_class("hidden")
        assert sidebar.display is False
        assert sidebar.has_class("collapsed")
        assert sidebar_resizer.display is False
        assert right_pane.region.width >= 40
        assert cmd_input.region.width >= 36
        assert guide_text.region.width >= 35
        assert app.focused is scratchpad_ta

        # Resize to 75x15 with notes still open -> workbench >= 40, input >= 36, focus preserved
        await pilot.resize_terminal(75, 15)
        await pilot.pause()
        assert scratchpad.display is True
        assert sidebar.display is False
        assert right_pane.region.width >= 40
        assert cmd_input.region.width >= 36
        assert guide_text.region.width >= 35
        assert app.focused is scratchpad_ta

    await store.close()


@pytest.mark.asyncio
async def test_power_mode_resize_preserves_scratchpad_focus_and_restores_widths():
    """Resizing never steals scratchpad focus; widening or closing restores preferred widths."""
    from textual.widgets import Input, TextArea

    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    app = _make_hermetic_power_app(
        store, facade, sess_id, settings={"power_sidebar_width": 30, "scratchpad_width": 36}
    )
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause()
        screen = app.screen
        sidebar = screen.query_one("#power_sidebar")
        scratchpad = screen.query_one("#scratchpad_pane")
        scratchpad_ta = screen.query_one("#scratchpad_textarea", TextArea)
        cmd_input = screen.query_one("#command_input", Input)

        assert int(sidebar.styles.width.value) == 30

        # Open notes at wide size -> both panes visible at saved widths, scratchpad focused
        await pilot.press("ctrl+n")
        await pilot.pause()
        assert sidebar.display is True
        assert scratchpad.display is True
        assert int(sidebar.styles.width.value) == 30
        assert int(scratchpad.styles.width.value) == 36
        assert app.focused is scratchpad_ta

        # Narrow to 80x24 -> sidebar auto-hides, scratchpad keeps focus
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert sidebar.display is False
        assert scratchpad.display is True
        assert app.focused is scratchpad_ta

        # Drop below minimum (60x14) then widen back to 132x42 -> both widths & focus restore
        await pilot.resize_terminal(60, 14)
        await pilot.pause()
        assert screen.query_one("#screen_container").display is False
        assert screen.query_one("#size_warning").display is True

        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert screen.query_one("#screen_container").display is True
        assert sidebar.display is True
        assert scratchpad.display is True
        assert int(sidebar.styles.width.value) == 30
        assert int(scratchpad.styles.width.value) == 36
        assert app.focused is scratchpad_ta

        # Close notes at 80x24 -> sidebar restores to preferred width, focus returns to cmd_input
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        await pilot.press("ctrl+n")
        await pilot.pause()
        assert scratchpad.display is False
        assert sidebar.display is True
        assert int(sidebar.styles.width.value) == 30
        assert app.focused is cmd_input

    await store.close()


@pytest.mark.asyncio
async def test_power_mode_drag_and_keyboard_resize_honor_budget_and_settings():
    """Drag messages and keyboard steps preserve >=40 workbench and persist settings."""
    from cyguide.ui.widgets.resizer import ResizeHandle

    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    app = _make_hermetic_power_app(store, facade, sess_id)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        sidebar = screen.query_one("#power_sidebar")
        right_pane = screen.query_one("#power_right_pane")
        sidebar_resizer = screen.query_one("#sidebar_resizer", ResizeHandle)

        # Keyboard expand at 80x24 clamps to <= 39 so workbench stays >= 40
        for _ in range(4):
            await pilot.press("ctrl+]")
            await pilot.pause()
        assert int(sidebar.styles.width.value) <= 39
        assert right_pane.region.width >= 40
        assert app.settings["power_sidebar_width"] == int(sidebar.styles.width.value)

        # Simulate drag message on scratchpad_resizer after opening notes
        await pilot.press("ctrl+n")
        await pilot.pause()
        scratchpad = screen.query_one("#scratchpad_pane")
        screen.post_message(ResizeHandle.Resized("scratchpad_pane", 28))
        await pilot.pause()
        assert int(scratchpad.styles.width.value) == 28
        assert right_pane.region.width >= 40

        # Step scratchpad wider via keyboard while keeping workbench >= 40
        await pilot.press("ctrl+alt+[")
        await pilot.pause()
        assert int(scratchpad.styles.width.value) == 32
        assert app.settings["scratchpad_width"] == 32
        assert right_pane.region.width >= 40
        assert sidebar_resizer.min_size == 20

    await store.close()


@pytest.mark.asyncio
async def test_power_mode_toggle_priority_and_user_hidden_sidebar_on_widen():
    """Ctrl+B swaps priority at 80x24; explicit user hide stays hidden on widen."""
    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    app = _make_hermetic_power_app(store, facade, sess_id)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        screen = app.screen
        sidebar = screen.query_one("#power_sidebar")
        scratchpad = screen.query_one("#scratchpad_pane")
        right_pane = screen.query_one("#power_right_pane")

        # Open notes -> sidebar auto-hides
        await pilot.press("ctrl+n")
        await pilot.pause()
        assert scratchpad.display is True
        assert sidebar.display is False

        # Press Ctrl+B -> sidebar opens, notes auto-hide, workbench >= 40
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert sidebar.display is True
        assert scratchpad.display is False
        assert right_pane.region.width >= 40

        # Widen to 132x42 -> both restore since neither was explicitly closed by user
        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert sidebar.display is True
        assert scratchpad.display is True

        # Explicitly hide sidebar with Ctrl+B, narrow to 80x24, widen back -> stays hidden
        await pilot.press("ctrl+b")
        await pilot.pause()
        assert sidebar.display is False
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert sidebar.display is False
        assert scratchpad.display is True

    await store.close()


@pytest.mark.asyncio
async def test_power_mode_applies_responsive_layout_on_screen_resume(monkeypatch):
    """Resuming PowerModeScreen after a resize updates pane layout before async work."""
    store = GraphStore(":memory:")
    await store.initialize()
    facade = PowerWorkspaceFacade(store, MagicMock(), MagicMock())
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "TestSess")

    observed_on_resume: list[tuple[bool, bool]] = []
    orig_get_session = facade.workspaces.get_session

    async def spy_get_session(sid: str):
        if len(app.screen_stack) and isinstance(app.screen, PowerModeScreen):
            observed_on_resume.append(
                (
                    app.screen.query_one("#screen_container").display,
                    app.screen.query_one("#size_warning").display,
                )
            )
        return await orig_get_session(sid)

    monkeypatch.setattr(facade.workspaces, "get_session", spy_get_session)

    app = _make_hermetic_power_app(store, facade, sess_id)
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.pause()
        screen = app.screen
        assert screen.query_one("#power_sidebar").region.width == 34

        await pilot.resize_terminal(60, 14)
        await pilot.pause()
        observed_on_resume.clear()
        await screen.on_screen_resume()
        assert observed_on_resume and observed_on_resume[0] == (False, True)

    await store.close()


@pytest.mark.asyncio
async def test_power_mode_long_session_name_preserves_status_badge(tmp_path):
    from textual.widgets import Label

    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=str(tmp_path), chooser_enabled=True)
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("p")
        await pilot.pause()
        dash = app.screen
        await app.workspaces.create_session(
            dash.selected_ws_id,
            "A very long reconnaissance session name for layout checking",
        )
        await dash.refresh_session_list()
        await pilot.press("right", "enter")
        await pilot.pause()

        power = app.screen
        assert isinstance(power, PowerModeScreen)
        label = power.query_one("#session_label", Label)
        rendered_wide = str(label.render())
        assert "…" in rendered_wide
        assert "▪ IDLE" in rendered_wide
        assert label.virtual_size.width <= label.region.width
        assert len(rendered_wide) <= label.content_region.width

        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        rendered_narrow = str(label.render())
        assert "…" in rendered_narrow
        assert "▪ IDLE" in rendered_narrow
        assert label.virtual_size.width <= label.region.width
        assert len(rendered_narrow) <= label.content_region.width
