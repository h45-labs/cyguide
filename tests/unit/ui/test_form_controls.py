"""Headless Textual pilot tests for Phase 2 #52 shared dialog, form validation, and ConfigModal controls."""

import pytest
from textual.app import App
from textual.widgets import Button, Input, Label, TabbedContent

pytestmark = pytest.mark.fast


@pytest.mark.asyncio
async def test_confirmation_dialog_defaults_classes_and_safe_escape():
    """Verify destructive/non-destructive focus defaults, action classes, and Escape=False."""
    from cyguide.ui.dialogs import ConfirmationDialog

    results = []

    class DummyApp(App):
        def compose(self):
            yield Label("Root")

    app = DummyApp()
    async with app.run_test() as pilot:
        destructive = ConfirmationDialog(
            "Delete session?", confirm_label="Delete", cancel_label="Cancel", is_destructive=True
        )
        app.push_screen(destructive, results.append)
        await pilot.pause()

        assert app.focused.id == "cancel"
        confirm_btn = destructive.query_one("#confirm", Button)
        cancel_btn = destructive.query_one("#cancel", Button)
        assert confirm_btn.has_class("action-danger")
        assert cancel_btn.has_class("action-secondary")
        assert destructive.query_one(".dialog-actions") is not None

        await pilot.press("escape")
        await pilot.pause()
        assert results == [False]

        non_destructive = ConfirmationDialog(
            "Apply preset?", confirm_label="Apply", cancel_label="Cancel", is_destructive=False
        )
        app.push_screen(non_destructive, results.append)
        await pilot.pause()
        assert app.focused.id == "confirm"
        assert non_destructive.query_one("#confirm", Button).has_class("action-primary")
        await pilot.press("escape")
        await pilot.pause()
        assert results == [False, False]


@pytest.mark.asyncio
async def test_rename_dialog_validation_preserves_value_focuses_invalid_and_clears_on_edit():
    """Verify RenameDialog keeps typed value, shows inline error, focuses input, and allows Escape."""
    from cyguide.ui.dialogs import RenameDialog

    results = []

    class DummyApp(App):
        def compose(self):
            yield Label("Root")

    app = DummyApp()
    async with app.run_test() as pilot:
        dialog = RenameDialog("Rename Workspace", "Original")
        app.push_screen(dialog, results.append)
        await pilot.pause()

        inp = dialog.query_one("#rename_input", Input)
        err_lbl = dialog.query_one("#rename_input_error", Label)
        assert dialog.query_one("#save", Button).has_class("action-primary")
        assert dialog.query_one("#cancel", Button).has_class("action-secondary")
        assert dialog.query_one(".dialog-actions") is not None
        assert err_lbl.has_class("hidden")

        # Replace with whitespace-only invalid value and move focus away to Save button
        inp.value = "   "
        dialog.query_one("#save", Button).focus()
        await pilot.pause()
        await pilot.click("#save")
        await pilot.pause()

        # Dialog stays open, typed value preserved, inline error shown, focus returned to input
        assert app.screen is dialog
        assert inp.value == "   "
        assert inp.has_class("field-invalid")
        assert not err_lbl.has_class("hidden")
        assert "empty" in str(err_lbl.render()).lower()
        assert app.focused is inp

        # Typing clears invalid state
        await pilot.press("a")
        await pilot.pause()
        assert not inp.has_class("field-invalid")
        assert err_lbl.has_class("hidden")

        # Escape still cancels safely without saving
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is not dialog
        assert results == [None]


@pytest.mark.asyncio
async def test_config_modal_shared_validation_focuses_first_invalid_and_preserves_values(tmp_path):
    """Verify ConfigModal marks invalid fields, preserves typed text, and focuses first invalid."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.config_modal import ConfigModal

    bad_tools = tmp_path / "not_a_dir.txt"
    bad_tools.write_text("file", encoding="utf-8")

    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(80, 24)) as pilot:
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        url_inp = modal.query_one("#cfg_ollama_base_url", Input)
        tools_inp = modal.query_one("#cfg_tools_dir", Input)

        # Enter invalid values in two different tabs
        url_inp.value = "ftp://bad host"
        tools_inp.value = str(bad_tools)
        modal.query_one("#config_tabs", TabbedContent).active = "tab_tools"
        await pilot.pause()

        await pilot.click("#cfg_save_btn")
        await app.workers.wait_for_complete()
        await pilot.pause()

        # Both typed values preserved, both marked invalid, first invalid focused on its tab
        assert url_inp.value == "ftp://bad host"
        assert tools_inp.value == str(bad_tools)
        assert url_inp.has_class("field-invalid")
        assert tools_inp.has_class("field-invalid")
        assert not modal.query_one("#cfg_ollama_base_url_error", Label).has_class("hidden")
        assert not modal.query_one("#cfg_tools_dir_error", Label).has_class("hidden")
        assert modal.query_one("#config_tabs", TabbedContent).active == "tab_ollama"
        assert app.focused is url_inp

        # Editing the invalid field clears its error state
        url_inp.value = "http://localhost:11434"
        await pilot.pause()
        assert not url_inp.has_class("field-invalid")
        assert modal.query_one("#cfg_ollama_base_url_error", Label).has_class("hidden")


@pytest.mark.asyncio
async def test_config_modal_duplicate_key_validation_never_exposes_credentials():
    """Verify duplicate API key validation focuses #cfg_api_key and never leaks the secret."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.config_modal import ConfigModal

    secret_token = "sk-secret-duplicate-token-998877"
    app = CyGuideApp(db_path=":memory:")
    app.cloud_keys = [
        {
            "id": "k1",
            "name": "Primary",
            "provider": "openai",
            "api_key": secret_token,
            "model": "gpt-4o",
            "base_url": "",
        },
        {
            "id": "k2",
            "name": "Backup",
            "provider": "openai",
            "api_key": secret_token,
            "model": "gpt-4o",
            "base_url": "",
        },
    ]
    app.active_key_id = "k1"

    async with app.run_test(size=(80, 24)) as pilot:
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        await pilot.click("#cfg_save_btn")
        await app.workers.wait_for_complete()
        await pilot.pause()

        api_inp = modal.query_one("#cfg_api_key", Input)
        api_err = modal.query_one("#cfg_api_key_error", Label)
        banner = modal.query_one("#config_feedback_banner", Label)

        assert modal.query_one("#config_tabs", TabbedContent).active == "tab_cloud"
        assert app.focused is api_inp
        assert api_inp.has_class("field-invalid")
        assert not api_err.has_class("hidden")
        assert secret_token not in str(api_err.render())
        assert secret_token not in str(banner.render())


@pytest.mark.asyncio
async def test_config_modal_action_bar_fits_80_cols_and_keyboard_flow():
    """Verify ConfigModal action bar fits 80x24, exposes action classes, and supports arrow/Escape flow."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.config_modal import ConfigModal

    app = CyGuideApp(db_path=":memory:")
    app.ollama_model = "gemma"
    async with app.run_test(size=(80, 24)) as pilot:
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        row = modal.query_one("#config_btn_row")
        assert row.has_class("dialog-actions")
        buttons = [
            modal.query_one("#cfg_save_btn", Button),
            modal.query_one("#cfg_close_btn", Button),
            modal.query_one("#cfg_test_btn", Button),
            modal.query_one("#cfg_reset_btn", Button),
        ]
        assert buttons[0].has_class("action-primary")
        assert all(b.has_class("action-compact") for b in buttons)
        assert all(b.has_class("action-secondary") for b in buttons[1:3])
        assert buttons[3].has_class("action-danger")

        tabs = modal.query_one("#config_tabs", TabbedContent)
        for tab_id in ("tab_ollama", "tab_cloud", "tab_db", "tab_tools"):
            tabs.active = tab_id
            await pilot.pause()
            for btn in buttons:
                assert btn.region.width > 0
                assert btn.region.right <= row.region.right

        # Keyboard flow across action bar buttons
        buttons[0].focus()
        await pilot.pause()
        await pilot.press("right")
        await pilot.pause()
        assert app.focused is buttons[1]
        await pilot.press("right")
        await pilot.pause()
        assert app.focused is buttons[2]
        await pilot.press("left")
        await pilot.pause()
        assert app.focused is buttons[1]

        # Dirty edit + Escape safely discards without mutating app state
        modal.query_one("#cfg_ollama_model", Input).value = "unsaved-model"
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is not modal
        assert app.ollama_model == "gemma"


@pytest.mark.parametrize("address", ["http://[invalid", "http://:80", "https://host:99999"])
def test_malformed_endpoint_gives_recoverable_feedback(address):
    from cyguide.ui.widgets.forms import validate_http_url

    assert (
        validate_http_url(address, "API Base URL")
        == "Enter a valid host and port for API Base URL."
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (132, 42)])
async def test_config_modal_all_tabs_visible_and_unclipped_at_review_sizes(size):
    """Verify 1-row inputs, key editor, tools banner, and footer buttons fit without clipping."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.config_modal import ConfigModal

    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=size) as pilot:
        opener = (
            app.screen.query_one("#nav_settings_item")
            if app.screen.query("#nav_settings_item")
            else app.focused
        )
        if opener is not None and hasattr(opener, "focus"):
            opener.focus()
            await pilot.pause()
        prev_focused = app.focused

        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        card = modal.query_one("#config_card")
        tabs = modal.query_one("#config_tabs", TabbedContent)
        card_height = card.size.height
        assert modal.is_dirty is False
        assert "Unsaved changes" not in str(modal.query_one("#config_feedback_banner").render())

        # Tab 1: Ollama — both inputs visible inside TabPane without clipping
        ollama_pane = modal.query_one("#tab_ollama")
        for field_id in ("#cfg_ollama_model", "#cfg_ollama_base_url"):
            inp = modal.query_one(field_id, Input)
            assert inp.size.height == 1
            assert inp.region.bottom <= ollama_pane.region.bottom
            assert inp.region.right <= card.region.right

        # Tab 2: Database — all 3 inputs visible inside TabPane without clipping, with >=1 row gap
        tabs.active = "tab_db"
        await pilot.pause()
        assert card.size.height == card_height
        db_pane = modal.query_one("#tab_db")
        db_inp = modal.query_one("#cfg_db_path", Input)
        exports_inp = modal.query_one("#cfg_exports_dir", Input)
        reports_inp = modal.query_one("#cfg_reports_dir", Input)
        for inp in (db_inp, exports_inp, reports_inp):
            assert inp.size.height == 1
            assert inp.region.bottom <= db_pane.region.bottom
            assert inp.region.right <= card.region.right
        assert exports_inp.region.y - db_inp.region.bottom >= 1
        assert reports_inp.region.y - exports_inp.region.bottom >= 1

        # Tab 3: Tools — banner and input visible
        tabs.active = "tab_tools"
        await pilot.pause()
        assert card.size.height == card_height
        tools_pane = modal.query_one("#tab_tools")
        tools_inp = modal.query_one("#cfg_tools_dir", Input)
        assert tools_inp.size.height == 1
        assert tools_inp.region.bottom <= tools_pane.region.bottom

        # Tab 4: Cloud AI — list view & key editor fit with zero vertical scroll and clean labels
        tabs.active = "tab_cloud"
        await pilot.pause()
        assert card.size.height == card_height
        await pilot.click("#cfg_key_add_btn")
        await pilot.pause()
        tab_cloud = modal.query_one("#tab_cloud")
        assert tab_cloud.max_scroll_y == 0
        editor_labels = [
            str(lbl.render()) for lbl in modal.query("#cfg_key_editor .cfg_inline_label")
        ]
        assert editor_labels == ["Profile Name", "Provider", "API Key", "Model", "Base URL"]
        for field_id in (
            "#cfg_key_name",
            "#cfg_api_type",
            "#cfg_api_key",
            "#cfg_api_model",
            "#cfg_api_base",
        ):
            inp = modal.query_one(field_id, Input)
            assert inp.region.bottom <= tab_cloud.region.bottom
        key_enabled = modal.query_one("#cfg_key_enabled")
        assert key_enabled.region.bottom <= tab_cloud.region.bottom
        editor_footer = modal.query_one("#cfg_editor_footer_row")
        assert editor_footer.region.bottom <= tab_cloud.region.bottom
        for btn_id in ("#cfg_editor_save_btn", "#cfg_editor_cancel_btn", "#cfg_key_del_btn"):
            btn = modal.query_one(btn_id, Button)
            assert btn.region.width > 0
            assert btn.region.right <= editor_footer.region.right
            assert btn.region.bottom <= tab_cloud.region.bottom

        # Dismiss restores focus to opener
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is not modal
        if prev_focused is not None:
            assert app.focused is prev_focused


@pytest.mark.asyncio
async def test_config_modal_active_status_distinguishes_enabled_configured_reachable(monkeypatch):
    """Verify _get_active_status_text distinguishes enabled, configured, and reachable states."""
    from textual.widgets import Switch

    from cyguide.app import CyGuideApp
    from cyguide.ui.screens import config_modal as cm_mod

    app = CyGuideApp(db_path=":memory:")
    app.use_ollama = False
    app.use_cloud_api = False
    app.cloud_keys = []

    async def fake_check_ollama(url, model):
        return (True, "● Ollama Online · Model 'gemma' ready")

    monkeypatch.setattr(cm_mod, "check_ollama_status", fake_check_ollama)

    async with app.run_test(size=(80, 24)) as pilot:
        modal = cm_mod.ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()
        await app.workers.wait_for_complete()

        status_lbl = modal.query_one("#config_status_label", Label)
        # Both disabled -> AI-free mode
        assert "No AI Engine Active" in str(status_lbl.render())
        assert "disabled" in str(status_lbl.render()).lower()

        # Cloud enabled, no key -> No AI Engine Active
        modal.query_one("#cfg_use_cloud_api", Switch).value = True
        await pilot.pause()
        assert "No AI Engine Active" in str(status_lbl.render())
        assert "No Cloud key configured" in str(status_lbl.render())

        # Cloud enabled with valid active key -> Enabled · Configured
        modal.cloud_keys = [
            {
                "id": "k1",
                "name": "Primary",
                "provider": "openai",
                "api_key": "sk-live-123456789",
                "model": "gpt-4o",
                "enabled": True,
            }
        ]
        modal.active_key_id = "k1"
        status_lbl.update(modal._get_active_status_text())
        assert "Cloud AI (Enabled · Configured)" in str(status_lbl.render())

        # Active profile missing key, fallback key configured
        modal.cloud_keys.insert(
            0,
            {
                "id": "k0",
                "name": "Empty",
                "provider": "openai",
                "api_key": "",
                "model": "gpt-4o",
                "enabled": True,
            },
        )
        modal.active_key_id = "k0"
        status_lbl.update(modal._get_active_status_text())
        assert "Fallback key configured" in str(status_lbl.render())

        # Ollama enabled + reachable + cloud fallback
        await modal.probe_status_async()
        modal.query_one("#cfg_use_ollama", Switch).value = True
        await pilot.pause()
        assert "Local Ollama (Enabled · Reachable · Cloud fallback ready)" in str(
            status_lbl.render()
        )

        # Changing Ollama URL resets reachability to Checking…
        modal.query_one("#cfg_ollama_base_url", Input).value = "http://127.0.0.1:11435"
        await pilot.pause()
        assert "Checking…" in str(status_lbl.render())

        # Offline probe updates status to Offline
        async def fake_check_offline(url, model):
            return (False, "▲ Ollama Offline")

        monkeypatch.setattr(cm_mod, "check_ollama_status", fake_check_offline)
        await modal.probe_status_async()
        assert "Local Ollama (Enabled · Offline" in str(status_lbl.render())


@pytest.mark.asyncio
async def test_config_modal_tools_tab_distinguishes_loaded_vs_ready_binaries(monkeypatch):
    """Verify Tools tab distinguishes loaded manifests from missing binaries on PATH."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.config_modal import ConfigModal

    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=(80, 24)) as pilot:
        # Simulate 3 loaded tools, 1 ready, 2 missing
        monkeypatch.setattr(
            "cyguide.ui.screens.config_modal.tool_names",
            lambda _reg: ["nmap", "whois", "nikto"],
        )
        app._cached_tool_health = {
            "nmap": {"healthy": True},
            "whois": {"healthy": False},
            "nikto": {"healthy": False},
        }
        modal = ConfigModal(focus_target="tools")
        await app.push_screen(modal)
        await pilot.pause()

        tools_lbl = modal.query_one("#cfg_tools_status_msg", Label)
        txt = str(tools_lbl.render())
        assert "3 tools loaded" in txt
        assert "1 ready" in txt
        assert "2 missing on PATH" in txt
        assert tools_lbl.has_class("status_warn")

        ok, test_msg = modal._test_tools_directory("")
        assert ok is True
        assert "tools" in test_msg.lower()
        assert "2 missing on PATH" in test_msg

        # Now all 3 ready
        app._cached_tool_health = {
            "nmap": {"healthy": True},
            "whois": {"healthy": True},
            "nikto": {"healthy": True},
        }
        modal._refresh_tools_status_banner("")
        txt_ready = str(tools_lbl.render())
        assert "3/3 binaries available" in txt_ready
        assert tools_lbl.has_class("status_ok")


@pytest.mark.asyncio
async def test_config_modal_long_paths_and_persistence_across_restart(tmp_path):
    """Verify long paths render cleanly and saved preferences persist across CyGuideApp restart."""
    from textual.widgets import Switch

    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.config_modal import ConfigModal

    data_dir = str(tmp_path / "cyguide_data")
    db_file = str(
        tmp_path / "very_long_nested_directory_name_for_testing_layout" / "cyguide_custom.db"
    )
    exports_dir = str(tmp_path / "very_long_exports_directory_path_for_layout_check")
    reports_dir = str(tmp_path / "very_long_reports_directory_path_for_layout_check")

    app1 = CyGuideApp(db_path=db_file, data_dir=data_dir)
    async with app1.run_test(size=(80, 24)) as pilot:
        modal = ConfigModal()
        await app1.push_screen(modal)
        await pilot.pause()

        modal.query_one("#cfg_use_ollama", Switch).value = True
        modal.query_one("#cfg_ollama_model", Input).value = "llama3.2"
        modal.query_one("#cfg_use_cloud_api", Switch).value = False
        modal.query_one("#cfg_exports_dir", Input).value = exports_dir
        modal.query_one("#cfg_reports_dir", Input).value = reports_dir

        card = modal.query_one("#config_card")
        assert modal.query_one("#cfg_exports_dir", Input).region.right <= card.region.right

        await pilot.click("#cfg_save_btn")
        await app1.workers.wait_for_complete()
        await pilot.pause()

        assert app1.use_ollama is True
        assert app1.ollama_model == "llama3.2"
        assert app1.use_cloud_api is False

    # Restart with a fresh CyGuideApp pointing to the same data_dir
    app2 = CyGuideApp(db_path=db_file, data_dir=data_dir)
    assert app2.use_ollama is True
    assert app2.ollama_model == "llama3.2"
    assert app2.use_cloud_api is False
    assert app2.exports_dir == exports_dir
    assert app2.reports_dir == reports_dir


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (132, 42)])
async def test_config_modal_feedback_banner_no_duplicate_glyph_or_truncation(monkeypatch, size):
    """Verify diagnostic feedback banner is hidden initially, avoids duplicate '▲', and wraps cleanly."""
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens import config_modal as cm_mod

    async def fake_check_offline(url, model):
        return (False, f"▲ Ollama Offline (Cannot connect to {url})")

    monkeypatch.setattr(cm_mod, "check_ollama_status", fake_check_offline)

    app = CyGuideApp(db_path=":memory:")
    async with app.run_test(size=size) as pilot:
        modal = cm_mod.ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        banner = modal.query_one("#config_feedback_banner", Label)
        assert banner.has_class("hidden")

        await pilot.click("#cfg_test_btn")
        await app.workers.wait_for_complete()
        await pilot.pause()

        assert not banner.has_class("hidden")
        text = str(banner.render())
        assert text.count("▲") == 1
        assert "Cannot connect to http://localhost:11434" in text
        assert banner.size.height >= 1
