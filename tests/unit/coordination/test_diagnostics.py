import json

import pytest

from cyguide.coordination.diagnostics import (
    DiagnosticCheck,
    DiagnosticEngine,
    DiagnosticReport,
    run_diagnostics,
)


@pytest.mark.asyncio
async def test_run_diagnostics_healthy():
    report = await run_diagnostics(db_path=":memory:")

    assert isinstance(report, DiagnosticReport)
    assert report.healthy is True
    assert "python_version" in report.system_info
    assert "platform" in report.system_info

    # Check categories
    categories = {c.category for c in report.checks}
    assert "System" in categories
    assert "Database" in categories
    assert "Tools" in categories
    assert "Explainer" in categories

    # Check tool counts
    assert report.tool_counts["total"] >= 5


@pytest.mark.asyncio
async def test_diagnostic_report_serialization():
    report = await run_diagnostics(db_path=":memory:")
    report_dict = report.to_dict()

    # Must be serializable to JSON
    json_str = json.dumps(report_dict)
    assert json_str is not None
    assert "system_info" in report_dict
    assert "checks" in report_dict
    assert "tool_counts" in report_dict


@pytest.mark.asyncio
async def test_format_terminal_report():
    report = await run_diagnostics(db_path=":memory:")
    output = DiagnosticEngine.format_terminal_report(report)

    assert "CYGUIDE SYSTEM & ENVIRONMENT DIAGNOSTICS" in output
    assert "SYSTEM" in output
    assert "DATABASE" in output
    assert "TOOLS" in output
    assert "EXPLAINER" in output
    assert "STATUS:" in output


@pytest.mark.asyncio
async def test_diagnostic_database_error(tmp_path):
    # Test a read-only or invalid directory
    bad_db_path = str(tmp_path / "non_existent_subdir" / "cyguide.db")

    # Even if folder does not exist, run_diagnostics will try to create it,
    # let's test a valid SQLite path vs memory
    report = await run_diagnostics(db_path=bad_db_path)
    db_checks = [c for c in report.checks if c.category == "Database"]
    assert len(db_checks) >= 2


def test_missing_tool_installation_hint():
    check = DiagnosticCheck(
        name="Tool: nmap",
        category="Tools",
        status="warning",
        message="Not found in PATH. Install hint: sudo apt install nmap",
        details={"install_hint": "sudo apt install nmap"},
    )
    report = DiagnosticReport(checks=[check])
    output = DiagnosticEngine.format_terminal_report(report)
    assert "[!]" in output
    assert "Tool: nmap" in output


from unittest.mock import MagicMock, PropertyMock, patch

from ether.registry.registry import ToolRegistry

from cyguide.app import CyGuideApp, ToolHealthChanged
from cyguide.ui.screens.dashboard import DashboardScreen


def test_app_check_and_update_tool_health_broadcasting():
    """Verify check_and_update_tool_health updates cache and emits ToolHealthChanged."""
    app = CyGuideApp(db_path=":memory:")
    app.registry = ToolRegistry()
    app.registry.load_tools()

    received_messages = []
    dummy_screen = MagicMock()
    dummy_screen.post_message = lambda msg: received_messages.append(msg)

    with patch.object(
        CyGuideApp, "screen_stack", new_callable=PropertyMock, return_value=[dummy_screen]
    ):
        # Mock diagnostics to return 1 missing tool
        fake_health_1 = {
            "nmap": {"healthy": False, "status": "missing", "message": "Missing", "binary": None},
            "gobuster": {
                "healthy": True,
                "status": "ok",
                "message": "OK",
                "binary": "/usr/bin/gobuster",
            },
        }
        with patch.object(DiagnosticEngine, "check_tool_health", return_value=fake_health_1):
            res1 = app.check_and_update_tool_health()
            assert res1 == fake_health_1
            assert app._cached_tool_health == fake_health_1
            assert len(received_messages) == 1
            assert isinstance(received_messages[0], ToolHealthChanged)
            assert received_messages[0].health == fake_health_1

        # Second check with same status should not re-broadcast
        with patch.object(DiagnosticEngine, "check_tool_health", return_value=fake_health_1):
            res2 = app.check_and_update_tool_health()
            assert res2 == fake_health_1
            assert len(received_messages) == 1

        # Status changes to all healthy -> should broadcast update
        fake_health_2 = {
            "nmap": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/nmap"},
            "gobuster": {
                "healthy": True,
                "status": "ok",
                "message": "OK",
                "binary": "/usr/bin/gobuster",
            },
        }
        with patch.object(DiagnosticEngine, "check_tool_health", return_value=fake_health_2):
            res3 = app.check_and_update_tool_health()
            assert res3 == fake_health_2
            assert len(received_messages) == 2
            assert received_messages[1].health == fake_health_2


def test_command_palette_tool_health_badge_freshness():
    """Verify Command Palette gets fresh tool health directly."""
    app = CyGuideApp(db_path=":memory:")
    app.registry = ToolRegistry()
    app.registry.load_tools()

    mock_screen = MagicMock()
    mock_screen.query.return_value = []

    fake_issues = {
        "nmap": {"healthy": False, "status": "missing", "message": "Missing", "binary": None},
        "gobuster": {
            "healthy": True,
            "status": "ok",
            "message": "OK",
            "binary": "/usr/bin/gobuster",
        },
    }
    with patch.object(DiagnosticEngine, "check_tool_health", return_value=fake_issues):
        cmds = list(app.get_system_commands(mock_screen))
        tool_cmd = next(c for c in cmds if "Tool Health" in c.title)
        assert "1 Issue" in tool_cmd.title

    fake_healthy = {
        "nmap": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/nmap"},
        "gobuster": {
            "healthy": True,
            "status": "ok",
            "message": "OK",
            "binary": "/usr/bin/gobuster",
        },
    }
    with patch.object(DiagnosticEngine, "check_tool_health", return_value=fake_healthy):
        cmds = list(app.get_system_commands(mock_screen))
        tool_cmd = next(c for c in cmds if "Tool Health" in c.title)
        assert "Healthy (2/2)" in tool_cmd.title


@pytest.mark.asyncio
async def test_dashboard_apply_tool_health_visibility():
    """Verify dashboard hides tool health when clean and shows alerts when tools are missing."""
    dash = DashboardScreen()
    container = MagicMock()
    diag_list = MagicMock()

    async def fake_clear():
        pass

    diag_list.clear = fake_clear
    diag_list.append = MagicMock()

    def fake_query(selector, cls=None):
        if selector == "#tool_health_container":
            return container
        if selector == "#diagnostics_list":
            return diag_list
        raise ValueError(f"Unknown selector {selector}")

    dash.query_one = fake_query

    # 1. Missing tool -> shows alerts container (removes 'hidden') and adds item
    issues_health = {
        "nmap": {"healthy": False, "status": "missing", "message": "Not installed", "binary": None}
    }
    await dash.apply_tool_health(issues_health)
    container.remove_class.assert_called_with("hidden")
    diag_list.append.assert_called_once()

    # 2. All healthy -> hides alerts container (adds 'hidden')
    clean_health = {
        "nmap": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/nmap"}
    }
    container.reset_mock()
    diag_list.reset_mock()
    await dash.apply_tool_health(clean_health)
    container.add_class.assert_called_with("hidden")
    diag_list.append.assert_not_called()


@pytest.mark.asyncio
async def test_tool_health_modal_realtime_apply_health():
    """Verify ToolHealthModal updates summary label and rows dynamically."""
    from cyguide.ui.screens.tool_health_modal import ToolHealthModal

    modal = ToolHealthModal()
    summary_label = MagicMock()
    items_list = MagicMock()

    async def fake_clear():
        pass

    items_list.clear = fake_clear
    items_list.append = MagicMock()

    def fake_query(selector, cls=None):
        if selector == "#tool_health_summary_label":
            return summary_label
        if selector == "#tool_health_items":
            return items_list
        raise ValueError(f"Unknown selector {selector}")

    modal.query_one = fake_query

    # 1. With issues
    issues_health = {
        "nmap": {"healthy": False, "status": "missing", "message": "Not installed", "binary": None},
        "gobuster": {
            "healthy": True,
            "status": "ok",
            "message": "OK",
            "binary": "/usr/bin/gobuster",
        },
    }
    await modal.apply_health(issues_health)
    summary_label.update.assert_called_with("▲ 1 issue(s) detected across 2 registered tools.")
    assert items_list.append.call_count == 2
    # Verify missing tool row renders "Not Available"
    first_item = items_list.append.call_args_list[1][0][0]
    first_static = first_item._pending_children[0]
    assert "Not Available" in str(first_static.content)

    # 2. All healthy
    clean_health = {
        "nmap": {"healthy": True, "status": "ok", "message": "OK", "binary": "/usr/bin/nmap"},
        "gobuster": {
            "healthy": True,
            "status": "ok",
            "message": "OK",
            "binary": "/usr/bin/gobuster",
        },
    }
    summary_label.reset_mock()
    items_list.reset_mock()
    await modal.apply_health(clean_health)
    summary_label.update.assert_called_with(
        "● All 2 registered tools are operational and available."
    )
    assert items_list.append.call_count == 2


@pytest.mark.asyncio
async def test_diagnostic_engine_direct():
    from cyguide.coordination.diagnostics import DiagnosticEngine

    engine = DiagnosticEngine(db_path=":memory:")
    report = await engine.run()
    assert report.healthy is True
    assert "System" in {c.category for c in report.checks}
    text = DiagnosticEngine.format_terminal_report(report)
    assert "STATUS: HEALTHY" in text


@pytest.mark.asyncio
async def test_diagnostics_custom_ollama_url_normalized_and_probed(tmp_path, monkeypatch):
    """DiagnosticEngine probes normalized saved ollama_base_url and reports it."""
    from unittest.mock import AsyncMock

    from cyguide.common.preferences import PreferencesStore

    monkeypatch.delenv("CYGUIDE_API_KEY", raising=False)
    db_file = tmp_path / "diag.db"
    PreferencesStore(db_path=str(db_file)).update({"ollama_base_url": "10.20.30.40:11435///"})

    probed_urls = []

    class FakeResp:
        status_code = 200

        def json(self):
            return {"models": [{"name": "gemma3:4b"}, {"name": "llama3.2:latest"}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        get = AsyncMock(side_effect=lambda url: probed_urls.append(url) or FakeResp())

    with patch("cyguide.coordination.diagnostics.httpx.AsyncClient", FakeClient):
        report = await run_diagnostics(db_path=str(db_file))

    assert probed_urls == ["http://10.20.30.40:11435/api/tags"]
    ollama_check = next(c for c in report.checks if c.name == "Ollama Local LLM")
    assert ollama_check.status == "ok"
    assert "http://10.20.30.40:11435" in ollama_check.message
    assert "gemma3:4b" in ollama_check.message
    assert ollama_check.details["base_url"] == "http://10.20.30.40:11435"


@pytest.mark.asyncio
async def test_diagnostics_saved_cloud_profile_without_env_and_no_secret_leak(
    tmp_path, monkeypatch
):
    """Saved active cloud profile is detected without env vars and never leaks the API key."""
    from cyguide.common.preferences import PreferencesStore

    for env_key in (
        "CYGUIDE_API_KEY",
        "CYGUIDE_API_TYPE",
        "CYGUIDE_API_MODEL",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "GROK_API_KEY",
        "GEMINI_API_KEY",
    ):
        monkeypatch.delenv(env_key, raising=False)

    secret_key = "gsk_super_secret_test_token_12345"
    db_file = tmp_path / "diag.db"
    PreferencesStore(db_path=str(db_file)).update(
        {
            "active_key_id": "prof_groq",
            "cloud_keys": [
                {
                    "id": "prof_openai",
                    "name": "Unused OpenAI",
                    "provider": "openai",
                    "model": "gpt-4o",
                    "api_key": "your_api_key_here",
                    "enabled": True,
                },
                {
                    "id": "prof_groq",
                    "name": "Work Groq",
                    "provider": "groq",
                    "model": "llama-3.3-70b-versatile",
                    "api_key": secret_key,
                    "enabled": True,
                },
            ],
        }
    )

    class FailingClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            raise ConnectionError("offline")

    with patch("cyguide.coordination.diagnostics.httpx.AsyncClient", FailingClient):
        report = await run_diagnostics(db_path=str(db_file))

    cloud_check = next(c for c in report.checks if c.name == "Cloud LLM Keys")
    assert cloud_check.status == "ok"
    assert "Work Groq" in cloud_check.message
    assert "groq" in cloud_check.message
    assert "llama-3.3-70b-versatile" in cloud_check.message
    assert secret_key not in json.dumps(report.to_dict())
    assert secret_key not in DiagnosticEngine.format_terminal_report(report)


@pytest.mark.asyncio
async def test_diagnostics_cloud_env_fallback(tmp_path, monkeypatch):
    """Environment cloud credentials still work when no saved profile is configured."""
    monkeypatch.setenv("CYGUIDE_API_KEY", "sk-env-secret-9999")
    monkeypatch.setenv("CYGUIDE_API_TYPE", "anthropic")
    monkeypatch.setenv("CYGUIDE_API_MODEL", "claude-3-5-sonnet-20241022")

    class FailingClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            raise ConnectionError("offline")

    with patch("cyguide.coordination.diagnostics.httpx.AsyncClient", FailingClient):
        report = await run_diagnostics(db_path=str(tmp_path / "diag.db"))

    cloud_check = next(c for c in report.checks if c.name == "Cloud LLM Keys")
    assert cloud_check.status == "ok"
    assert "CYGUIDE_API_KEY" in cloud_check.message
    assert "anthropic" in cloud_check.message
    assert "claude-3-5-sonnet-20241022" in cloud_check.message
    assert "sk-env-secret-9999" not in json.dumps(report.to_dict())


@pytest.mark.asyncio
async def test_diagnostics_memory_mode_ignores_disk_settings(tmp_path, monkeypatch):
    """db_path=':memory:' must stay self-contained and never load settings.json from data_dir."""
    for env_key in (
        "CYGUIDE_API_KEY",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "GROK_API_KEY",
        "GEMINI_API_KEY",
    ):
        monkeypatch.delenv(env_key, raising=False)

    settings_file = tmp_path / "settings.json"
    settings_file.write_text(
        json.dumps(
            {
                "ollama_base_url": "http://disk-only-host:11434",
                "cloud_keys": [
                    {
                        "id": "disk_key",
                        "name": "Disk Profile",
                        "provider": "openai",
                        "model": "gpt-4o",
                        "api_key": "sk-disk-only-secret",
                        "enabled": True,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    probed_urls = []

    class FailingClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            probed_urls.append(url)
            raise ConnectionError("offline")

    with patch("cyguide.coordination.diagnostics.httpx.AsyncClient", FailingClient):
        report = await run_diagnostics(db_path=":memory:", data_dir=str(tmp_path))

    assert probed_urls == ["http://localhost:11434/api/tags"]
    cloud_check = next(c for c in report.checks if c.name == "Cloud LLM Keys")
    assert cloud_check.status == "info"
    assert "Disk Profile" not in cloud_check.message
    assert "sk-disk-only-secret" not in json.dumps(report.to_dict())
