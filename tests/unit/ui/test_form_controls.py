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
