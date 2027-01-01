"""Unit tests for CyGuide configuration options and Command Palette integration."""

import json
import os
from unittest.mock import MagicMock

import pytest
from textual.command import Hits, Provider
from textual.widgets import Button, Input, Label, Switch

from cyguide.app import CyGuideApp, CyGuideCommandPalette
from cyguide.pedagogy.explainer import ExplanationTutor
from cyguide.ui.screens.config_modal import ConfigModal


def test_system_commands_single_config_entry(tmp_path):
    """Verify that get_system_commands has only ONE consolidated Config entry and correct conventional commands."""
    db_file = str(tmp_path / "test.db")
    app = CyGuideApp(db_path=db_file)
    mock_screen = MagicMock()

    commands = list(app.get_system_commands(mock_screen))
    titles = [cmd.title for cmd in commands]

    # Verify single consolidated Config option
    config_commands = [t for t in titles if "Config" in t]
    assert len(config_commands) == 1
    assert config_commands[0] == "Config"

    # Verify exact conventional command order (6 streamlined items)
    assert any("Toggle Animations" in t for t in titles)
    assert any("Tool Health" in t for t in titles)
    assert "Config" in titles
    assert "Hotkeys" in titles
    assert "Screenshot" in titles
    assert titles[-1] == "Quit"


@pytest.mark.asyncio
async def test_command_palette_order_and_reopen_reset(tmp_path):
    """Verify Command Palette 6-item order, fresh-open highlight reset, and arrow traversal."""
    from textual.command import CommandList

    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path))
    async with app.run_test(size=(100, 40)) as pilot:
        await pilot.press("ctrl+p")
        await pilot.pause()
        cl = app.screen.query_one(CommandList)
        prefixes = [
            "Toggle Animations",
            "Tool Health",
            "Config",
            "Hotkeys",
            "Screenshot",
            "Quit",
        ]
        prompts = []
        for opt in cl.options:
            line = str(opt.prompt).split("\n")[0]
            matched = next((p for p in prefixes if line.startswith(p)), line)
            prompts.append(matched)

        assert prompts == prefixes
        assert cl.highlighted == 0

        # Navigate down to Config and open ConfigModal
        cfg_idx = next(i for i, opt in enumerate(cl.options) if "Config" in str(opt.prompt))
        cl.highlighted = cfg_idx
        await pilot.pause()

        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ConfigModal)

        # Close ConfigModal and reopen palette -> MUST reset to index 0
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, ConfigModal)

        await pilot.press("ctrl+p")
        await pilot.pause()
        cl_reopened = app.screen.query_one(CommandList)
        assert cl_reopened.highlighted == 0
        assert "Toggle Animations" in str(cl_reopened.get_option_at_index(0).prompt)

        # Right arrow on Config moves in, Left arrow moves back with highlight preserved
        cl_reopened.highlighted = cfg_idx
        await pilot.pause()
        await pilot.press("right")
        await pilot.pause()
        assert isinstance(app.screen, ConfigModal)

        await pilot.press("left")
        await pilot.pause()
        assert app.screen.__class__.__name__ == "CyGuideCommandPalette"
        cl_back = app.screen.query_one(CommandList)
        assert cl_back.highlighted == cfg_idx
        assert "Config" in str(cl_back.get_option_at_index(cl_back.highlighted).prompt)


@pytest.mark.asyncio
async def test_nested_palette_navigation(tmp_path):
    """Verify parent_action callback is executed on left arrow in nested sub-palettes."""

    class _DummyProvider(Provider):
        async def search(self, query: str) -> Hits:
            if False:
                yield

    db_file = str(tmp_path / "test.db")
    app = CyGuideApp(db_path=db_file)

    parent_called = False

    def mock_parent_action():
        nonlocal parent_called
        parent_called = True

    palette = CyGuideCommandPalette(
        providers=[_DummyProvider],
        is_sub_palette=True,
        parent_action=mock_parent_action,
    )
    palette._app = app
    palette.dismiss = MagicMock()
    palette.handle_left_arrow()

    assert parent_called is True
    assert palette.dismiss.called


@pytest.mark.asyncio
async def test_config_modal_save_backend_export_and_reset(tmp_path):
    """Verify ConfigModal save/apply, cloud backend switch, export/report dirs, and reset defaults."""
    from textual.widgets import TabbedContent

    app = CyGuideApp(db_path=str(tmp_path / "test.db"), data_dir=str(tmp_path))

    async with app.run_test(size=(100, 40)) as pilot:
        # 1. Save and apply Ollama + Cloud + Tools settings
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        modal.query_one("#cfg_use_ollama", Switch).value = True
        modal.query_one("#cfg_ollama_model", Input).value = "mistral"
        modal.query_one("#cfg_api_key", Input).value = "gsk_test12345678"
        modal.query_one("#cfg_api_type", Input).value = "groq"
        modal.query_one("#cfg_api_model", Input).value = "llama-3.3-70b-versatile"
        modal.query_one("#cfg_api_base", Input).value = "https://api.groq.com/openai/v1"
        custom_tools = str(tmp_path / "custom_tools")
        modal.query_one("#cfg_tools_dir", Input).value = custom_tools

        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert app.use_ollama is True
        assert app.ollama_model == "mistral"
        assert app.tools_dir == custom_tools
        active_key = app.get_active_cloud_key()
        assert active_key is not None
        assert active_key["api_key"] == "gsk_test12345678"
        assert active_key["provider"] == "groq"
        assert "CYGUIDE_API_KEY" not in os.environ
        assert "CYGUIDE_API_TYPE" not in os.environ

        assert isinstance(app.explainer_backend, ExplanationTutor)
        assert app.explainer_backend.prefer_ollama is True
        assert app.explainer_backend.ollama_backend is not None
        assert app.explainer_backend.ollama_backend.model == "mistral"

        settings_path = app._get_settings_path()
        assert os.path.exists(settings_path)
        with open(settings_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert data["use_ollama"] is True
            assert data["ollama_model"] == "mistral"
            assert data["api_key"] == "gsk_test12345678"
            assert data["tools_dir"] == custom_tools

        # 2. Disabling Ollama with an API key switches backend to CloudAPIBackend
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        modal.query_one("#cfg_use_ollama", Switch).value = False
        modal.query_one("#cfg_api_key", Input).value = "sk-test-key"
        modal.query_one("#cfg_api_type", Input).value = "openai"
        modal.query_one("#cfg_api_model", Input).value = "gpt-4o"

        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert app.use_ollama is False
        assert isinstance(app.explainer_backend, ExplanationTutor)
        assert app.explainer_backend.model == "gpt-4o"

        # 3. Configuring custom exports and reports directories persists and updates app paths
        custom_exports = str(tmp_path / "custom_exports")
        custom_reports = str(tmp_path / "custom_reports")
        modal = ConfigModal(focus_target="exports_dir")
        await app.push_screen(modal)
        await pilot.pause()

        tabs = modal.query_one("#config_tabs", TabbedContent)
        assert tabs.active == "tab_db"

        modal.query_one("#cfg_exports_dir", Input).value = custom_exports
        modal.query_one("#cfg_reports_dir", Input).value = custom_reports

        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert app.exports_dir == custom_exports
        assert app.reports_dir == custom_reports
        assert app.get_exports_dir() == custom_exports
        assert app.get_reports_dir() == custom_reports

        with open(settings_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data.get("exports_dir") == custom_exports
        assert data.get("reports_dir") == custom_reports

        # 4. Reset Defaults resets input fields to CLI standard values
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        modal.query_one("#cfg_use_ollama", Switch).value = True
        modal.query_one("#cfg_ollama_model", Input).value = "custom-model"
        modal.query_one("#cfg_tools_dir", Input).value = "custom_path"

        await pilot.click("#cfg_reset_btn")
        await pilot.pause()

        assert modal.query_one("#cfg_use_ollama", Switch).value is False
        assert modal.query_one("#cfg_ollama_model", Input).value == "gemma"
        assert modal.query_one("#cfg_tools_dir", Input).value == ""


def test_app_init_loads_saved_settings(tmp_path, monkeypatch):
    """Verify CyGuideApp initializes with saved settings from settings.json."""
    monkeypatch.delenv("CYGUIDE_API_KEY", raising=False)
    db_file = str(tmp_path / "test_saved.db")
    base_dir = tmp_path
    settings_file = base_dir / "settings.json"
    settings_file.write_text(
        json.dumps(
            {
                "use_ollama": True,
                "ollama_model": "deepseek-coder",
                "tools_dir": "extra_tools/",
                "cloud_keys": [
                    {
                        "id": "key_1",
                        "name": "Primary Key",
                        "provider": "openai",
                        "api_key": "saved_key_123",
                        "model": "gpt-4o",
                        "base_url": "",
                        "enabled": True,
                    }
                ],
            }
        )
    )

    app = CyGuideApp(db_path=db_file)
    assert app.use_ollama is True
    assert app.ollama_model == "deepseek-coder"
    assert app.tools_dir == "extra_tools/"
    active_key = app.get_active_cloud_key()
    assert active_key is not None
    assert active_key["api_key"] == "saved_key_123"
    assert os.environ.get("CYGUIDE_API_KEY") is None


@pytest.mark.asyncio
async def test_app_init_and_config_save_do_not_mutate_os_environ(tmp_path, monkeypatch):
    """Regression: CyGuideApp init, .env defaults, and ConfigModal save never mutate os.environ."""
    for var in ("CYGUIDE_API_KEY", "CYGUIDE_API_TYPE", "CYGUIDE_API_MODEL", "CYGUIDE_API_BASE"):
        monkeypatch.delenv(var, raising=False)

    dotenv_file = tmp_path / ".env"
    dotenv_file.write_text(
        "CYGUIDE_API_KEY=dotenv_secret_key\n"
        "CYGUIDE_API_TYPE=openai\n"
        "CYGUIDE_API_MODEL=gpt-4o-mini\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path))
    active_key = app.get_active_cloud_key()
    assert active_key is not None
    assert active_key["api_key"] == "dotenv_secret_key"
    assert active_key["model"] == "gpt-4o-mini"
    assert "CYGUIDE_API_KEY" not in os.environ
    assert "CYGUIDE_API_TYPE" not in os.environ
    assert "CYGUIDE_API_MODEL" not in os.environ
    assert "CYGUIDE_API_BASE" not in os.environ

    async with app.run_test(size=(100, 40)) as pilot:
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        modal.query_one("#cfg_api_key", Input).value = "sk-runtime-only-key"
        modal.query_one("#cfg_api_type", Input).value = "groq"
        modal.query_one("#cfg_api_model", Input).value = "llama-3.3-70b-versatile"
        modal.query_one("#cfg_api_base", Input).value = "https://api.groq.com/openai/v1"

        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert "CYGUIDE_API_KEY" not in os.environ
        assert "CYGUIDE_API_TYPE" not in os.environ
        assert "CYGUIDE_API_MODEL" not in os.environ
        assert "CYGUIDE_API_BASE" not in os.environ
        saved_active = app.get_active_cloud_key()
        assert saved_active is not None
        assert saved_active["api_key"] == "sk-runtime-only-key"
        assert saved_active["provider"] == "groq"


def test_db_path_normalization_edge_cases(tmp_path):
    """Verify database path normalization handles directory paths, :memory:, and empty inputs."""
    from cyguide.paths import get_default_db_path
    from cyguide.ui.screens.config_modal import normalize_and_validate_db_path

    # 1. Empty string yields default
    res, err = normalize_and_validate_db_path("", data_dir=str(tmp_path))
    assert res == get_default_db_path(str(tmp_path))
    assert err is None

    # 2. :memory: is preserved
    res, err = normalize_and_validate_db_path(":memory:")
    assert res == ":memory:"
    assert err is None

    # 3. Directory path automatically appends cyguide.db
    test_dir = str(tmp_path / "custom_data")
    os.makedirs(test_dir, exist_ok=True)
    res, err = normalize_and_validate_db_path(test_dir)
    assert res == os.path.join(test_dir, "cyguide.db")
    assert err is None

    # 4. Trailing slash appends cyguide.db
    res, err = normalize_and_validate_db_path(f"{test_dir}/")
    assert res == os.path.join(test_dir, "cyguide.db")
    assert err is None


def test_tools_dir_validation_edge_cases(tmp_path):
    """Verify tools directory validation detects non-existent paths and files."""
    from cyguide.ui.screens.config_modal import normalize_and_validate_tools_dir

    # 1. Empty string yields None (bundled tools)
    res, err = normalize_and_validate_tools_dir("")
    assert res is None
    assert err is None

    # 2. Non-existent path returns error
    non_existent = str(tmp_path / "does_not_exist_folder")
    res, err = normalize_and_validate_tools_dir(non_existent)
    assert "does not exist" in (err or "")

    # 3. File instead of directory returns error
    fake_file = tmp_path / "fake.txt"
    fake_file.write_text("hello")
    res, err = normalize_and_validate_tools_dir(str(fake_file))
    assert "not a directory" in (err or "")

    # 4. Valid directory returns no error
    valid_dir = tmp_path / "my_tools"
    valid_dir.mkdir()
    res, err = normalize_and_validate_tools_dir(str(valid_dir))
    assert err is None
    assert res == str(valid_dir)


def test_ollama_url_normalization():
    """Verify Ollama URL normalization ensures http/https scheme and strips trailing slashes."""
    from cyguide.ui.screens.config_modal import normalize_ollama_url

    assert normalize_ollama_url("localhost:11434") == "http://localhost:11434"
    assert normalize_ollama_url("http://127.0.0.1:11434/") == "http://127.0.0.1:11434"
    assert (
        normalize_ollama_url("https://myollama.remote.io:11434///")
        == "https://myollama.remote.io:11434"
    )
    assert normalize_ollama_url("") == "http://localhost:11434"


@pytest.mark.asyncio
async def test_switch_database_runtime(tmp_path):
    """Verify switch_database safely switches active store and updates references."""
    db1 = str(tmp_path / "db1.db")
    db2 = str(tmp_path / "db2.db")
    app = CyGuideApp(db_path=db1)

    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.db_path == db1
        assert app.store.db_path == db1

        # Switch to db2
        await app.switch_database(db2)
        await pilot.pause()

        assert app.db_path == db2
        assert app.store.db_path == db2
        assert app.executor.store == app.store
        assert app.power_facade.store == app.store


@pytest.mark.asyncio
async def test_config_modal_diagnostics_tabs_and_toggle_ollama(tmp_path, monkeypatch):
    """Verify action_toggle_ollama, consistent modal height, tab-specific diagnostics, and non-blocking worker."""
    from textual.widgets import TabbedContent

    monkeypatch.delenv("CYGUIDE_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path), use_ollama=False)

    async with app.run_test(size=(120, 42)) as pilot:
        # 1. action_toggle_ollama toggles state and updates explainer
        assert app.use_ollama is False
        app.action_toggle_ollama()
        await pilot.pause()
        assert app.use_ollama is True
        assert isinstance(app.explainer_backend, ExplanationTutor)
        assert app.explainer_backend.prefer_ollama is True

        app.action_toggle_ollama()
        await pilot.pause()
        assert app.use_ollama is False

        # 2. ConfigModal consistent height and tab-specific diagnostics
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        card = modal.query_one("#config_card")
        tabs = modal.query_one("#config_tabs", TabbedContent)
        btn = modal.query_one("#cfg_test_btn")
        banner = modal.query_one("#config_feedback_banner", Label)

        initial_height = card.size.height
        assert "Ollama" in str(btn.label)

        # Tab: Cloud AI
        tabs.active = "tab_cloud"
        await pilot.pause()
        assert card.size.height == initial_height
        assert "Cloud" in str(btn.label)
        await pilot.click("#cfg_test_btn")
        await app.workers.wait_for_complete()
        await pilot.pause(0.1)
        banner_text = str(banner.render()).lower()
        assert "cloud" in banner_text or "api" in banner_text
        assert "ollama" not in banner_text

        # Tab: Database
        tabs.active = "tab_db"
        await pilot.pause()
        assert card.size.height == initial_height
        assert "Database" in str(btn.label)
        await pilot.click("#cfg_test_btn")
        await app.workers.wait_for_complete()
        await pilot.pause(0.1)
        banner_text = str(banner.render()).lower()
        assert "database" in banner_text
        assert "ollama" not in banner_text

        # Tab: Tools
        tabs.active = "tab_tools"
        await pilot.pause()
        assert card.size.height == initial_height
        assert "Tools" in str(btn.label)
        await pilot.click("#cfg_test_btn")
        await app.workers.wait_for_complete()
        await pilot.pause(0.1)
        banner_text = str(banner.render()).lower()
        assert "tools" in banner_text
        assert "ollama" not in banner_text

        # Tab: Ollama
        tabs.active = "tab_ollama"
        await pilot.pause()
        assert card.size.height == initial_height
        assert "Ollama" in str(btn.label)
        await pilot.click("#cfg_test_btn")
        await app.workers.wait_for_complete()
        await pilot.pause(0.1)
        banner_text = str(banner.render()).lower()
        assert "ollama" in banner_text

        # 3. Non-blocking Cloud API test worker
        tabs.active = "tab_cloud"
        await pilot.pause()
        test_called = False

        async def mock_test_cloud(*args, **kwargs):
            nonlocal test_called
            test_called = True
            return True, "Cloud API authenticated (20ms) · openai / gpt-4o"

        monkeypatch.setattr(modal, "_test_cloud_api", mock_test_cloud)
        modal.query_one("#cfg_api_key", Input).value = "sk-test-live-key-123"
        await pilot.click("#cfg_test_btn")
        await app.workers.wait_for_complete()
        await pilot.pause(0.1)

        assert test_called is True
        assert "authenticated" in str(banner.render()).lower()


@pytest.mark.asyncio
async def test_config_modal_cloud_toggle_and_key_bar_layout(tmp_path):
    """Verify ConfigModal has Enable Cloud AI Access switch, key list cards, editor, and saves toggle state."""
    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path))

    async with app.run_test(size=(100, 40)) as pilot:
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()

        tabs = modal.query_one("#config_tabs")
        tabs.active = "tab_cloud"
        await pilot.pause()

        # Cloud AI toggle switch & badge
        cloud_switch = modal.query_one("#cfg_use_cloud_api", Switch)
        badge = modal.query_one("#cfg_cloud_switch_badge")
        assert cloud_switch.value is True
        assert "ON" in str(badge.render())

        # Toggle switch to OFF
        cloud_switch.value = False
        await pilot.pause()
        assert "OFF" in str(badge.render())

        # Key list and editor structure
        add_btn = modal.query_one("#cfg_key_add_btn")
        keys_list = modal.query_one("#cfg_keys_list")
        key_editor = modal.query_one("#cfg_key_editor")
        save_btn = key_editor.query_one("#cfg_editor_save_btn")
        cancel_btn = key_editor.query_one("#cfg_editor_cancel_btn")
        del_btn = key_editor.query_one("#cfg_key_del_btn")
        assert add_btn is not None
        assert keys_list is not None
        assert key_editor is not None
        assert save_btn is not None
        assert cancel_btn is not None
        assert del_btn is not None
        # Set Active is only on list cards, not in key editor
        assert len(key_editor.query("#cfg_key_set_active_btn")) == 0

        # TabPane and Input scrolling styling checks (no scrollbars covering text, no horiz page scroll)
        tab_cloud_pane = modal.query_one("#tab_cloud")
        assert tab_cloud_pane.styles.overflow_y == "auto"
        assert tab_cloud_pane.styles.overflow_x == "hidden"
        name_input = modal.query_one("#cfg_key_name", Input)
        assert name_input.styles.overflow_x == "hidden"
        assert name_input.styles.overflow_y == "hidden"

        # Save & Apply and verify app.use_cloud_api is persisted as False
        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert app.use_cloud_api is False


@pytest.mark.asyncio
async def test_config_modal_cloud_keys_crud_and_missing_credential(tmp_path, monkeypatch):
    """Verify Cloud AI list/editor view switching, delete, missing-credential indicator, and multi-key save."""
    settings_file = tmp_path / "settings.json"
    settings_file.write_text(json.dumps({"cloud_keys": []}))
    monkeypatch.delenv("CYGUIDE_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    app = CyGuideApp(db_path=str(tmp_path / "test_cloud.db"), data_dir=str(tmp_path))

    async with app.run_test(size=(120, 45)) as pilot:
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()
        modal.query_one("#config_tabs").active = "tab_cloud"
        await pilot.pause()

        # 1. Default state: List visible, editor hidden
        list_view = modal.query_one("#cfg_cloud_list_view")
        editor_view = modal.query_one("#cfg_key_editor")
        assert not list_view.has_class("hidden")
        assert editor_view.has_class("hidden")

        # 2. Add Key switches to editor view; Save & Back displays card; Edit -> Delete removes it
        modal.query_one("#cfg_key_add_btn", Button).press()
        await pilot.pause()

        new_id = modal.editing_profile_id
        assert new_id is not None
        assert list_view.has_class("hidden")
        assert not editor_view.has_class("hidden")
        assert len(modal.query("#cfg_key_editor #cfg_key_set_active_btn")) == 0

        modal.query_one("#cfg_key_name", Input).value = "Anthropic Production"
        modal.query_one("#cfg_api_type", Input).value = "anthropic"
        modal.query_one("#cfg_api_key", Input).value = "sk-ant-123456789"
        await pilot.pause()

        modal.query_one("#cfg_editor_save_btn", Button).press()
        await pilot.pause()

        assert not list_view.has_class("hidden")
        assert editor_view.has_class("hidden")
        assert modal.query_one(f"#cfg_card_{new_id}") is not None
        assert "Anthropic Production" in str(modal.query_one(f"#cfg_title_{new_id}").render())

        modal.query_one(f"#cfg_edit_key_{new_id}", Button).press()
        await pilot.pause()
        assert list_view.has_class("hidden")
        assert not editor_view.has_class("hidden")

        modal.query_one("#cfg_key_del_btn", Button).press()
        await pilot.pause()
        assert not list_view.has_class("hidden")
        assert editor_view.has_class("hidden")
        assert not any(k.get("id") == new_id for k in modal.cloud_keys)

        # 3. Profile without an API key displays missing credential indicator and is preserved on save
        await pilot.click("#cfg_key_add_btn")
        await pilot.pause()

        modal.query_one("#cfg_key_name", Input).value = "Pending Profile"
        modal.query_one("#cfg_api_type", Input).value = "openai"
        modal.query_one("#cfg_api_model", Input).value = "gpt-4o"
        await pilot.pause()

        status_msg = str(modal.query_one("#cfg_cloud_status_msg").render())
        assert "has no API key" in status_msg or "Missing Credentials" in status_msg

        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert len(modal.cloud_keys) == 1
        assert modal.cloud_keys[0]["name"] == "Pending Profile"
        assert modal.cloud_keys[0]["api_key"] == ""
        assert len(app.cloud_keys) == 1

        # 4. Add multiple keys, set active, and save
        modal = ConfigModal()
        await app.push_screen(modal)
        await pilot.pause()
        modal.query_one("#config_tabs").active = "tab_cloud"
        await pilot.pause()

        await pilot.click("#cfg_key_add_btn")
        await pilot.pause()
        modal.query_one("#cfg_key_name", Input).value = "My Groq"
        modal.query_one("#cfg_api_type", Input).value = "groq"
        modal.query_one("#cfg_api_key", Input).value = "gsk_first_key"
        modal.query_one("#cfg_api_model", Input).value = "llama-3.3-70b-versatile"
        modal.query_one("#cfg_api_base", Input).value = "https://api.groq.com/openai/v1"
        await pilot.pause()

        modal.query_one("#cfg_editor_save_btn").scroll_visible(animate=False)
        await pilot.pause()
        await pilot.click("#cfg_editor_save_btn")
        await pilot.pause()

        modal.query_one("#cfg_key_add_btn").scroll_visible(animate=False)
        await pilot.pause()
        await pilot.click("#cfg_key_add_btn")
        await pilot.pause()
        assert not modal.query_one("#cfg_key_editor").has_class("hidden")

        modal.query_one("#cfg_key_name", Input).value = "My OpenAI"
        modal.query_one("#cfg_api_type", Input).value = "openai"
        modal.query_one("#cfg_api_key", Input).value = "sk_second_key"
        modal.query_one("#cfg_api_model", Input).value = "gpt-4o"
        modal.query_one("#cfg_api_base", Input).value = "https://api.openai.com/v1"
        await pilot.pause()

        modal.query_one("#cfg_editor_save_btn").scroll_visible(animate=False)
        await pilot.pause()
        await pilot.click("#cfg_editor_save_btn")
        await pilot.pause()

        second_key_id = modal.cloud_keys[-1]["id"]
        act_btn = modal.query_one(f"#cfg_activate_key_{second_key_id}")
        act_btn.scroll_visible(animate=False)
        await pilot.pause()
        await pilot.click(act_btn)
        await pilot.pause()
        assert modal.active_key_id == second_key_id

        await pilot.click("#cfg_save_btn")
        await pilot.pause()

        assert len(app.cloud_keys) >= 2
        active_prof = app.get_active_cloud_key()
        assert active_prof["name"] == "My OpenAI"
        assert active_prof["api_key"] == "sk_second_key"

        settings_path = app._get_settings_path()
        with open(settings_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert len(data["cloud_keys"]) >= 2
            assert data["active_key_id"] == active_prof["id"]


@pytest.mark.asyncio
async def test_config_modal_cloud_toggle_and_key_bar_layout(tmp_path):
    """Verify ConfigModal has Enable Cloud AI Access switch, key list cards, editor, and saves toggle state."""
    app = CyGuideApp(db_path=":memory:", data_dir=str(tmp_path))
