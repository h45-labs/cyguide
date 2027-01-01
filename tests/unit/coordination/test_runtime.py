"""Unit tests for RuntimeCoordinator (shell-env probing, tool health, lifecycle hot-swap)."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from cyguide.coordination.diagnostics import DiagnosticEngine
from cyguide.coordination.runtime import RuntimeCoordinator

pytestmark = pytest.mark.fast


def test_detect_user_shell_defaults_to_bash(monkeypatch):
    """detect_user_shell returns $SHELL or falls back to /bin/bash."""
    monkeypatch.delenv("SHELL", raising=False)
    runtime = RuntimeCoordinator(data_dir="/tmp/cyguide-test", db_path=":memory:")
    assert runtime.detect_user_shell() == "/bin/bash"

    monkeypatch.setenv("SHELL", "/bin/zsh")
    assert runtime.detect_user_shell() == "/bin/zsh"


def test_get_shell_environment_path_heuristic_and_capture_flag(monkeypatch):
    """PATH heuristic skips subshell; capture_shell_env=False skips unless force_subshell=True."""
    monkeypatch.setenv("HOME", "/home/alice")
    monkeypatch.setenv("PATH", "/home/alice/.local/bin:/usr/bin")

    runtime = RuntimeCoordinator(
        data_dir="/tmp/cyguide-test",
        db_path=":memory:",
        capture_shell_env=True,
    )
    with patch("cyguide.coordination.runtime.subprocess.run") as mock_run:
        env = runtime.get_shell_environment()
    mock_run.assert_not_called()
    assert env["PATH"] == "/home/alice/.local/bin:/usr/bin"

    monkeypatch.setenv("HOME", "/nonexistent_user_dir")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("SHELL", "/bin/sh")
    runtime_no_capture = RuntimeCoordinator(
        data_dir="/tmp/cyguide-test",
        db_path=":memory:",
        capture_shell_env=False,
    )
    with patch("cyguide.coordination.runtime.subprocess.run") as mock_run:
        env = runtime_no_capture.get_shell_environment()
    mock_run.assert_not_called()
    assert env["PATH"] == "/usr/bin:/bin"


def test_get_shell_environment_scrubs_subprocess_env(monkeypatch):
    """Subshell probing scrubs sensitive secrets before spawning the login shell."""
    monkeypatch.setenv("HOME", "/nonexistent_user_dir")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("SHELL", "/bin/sh")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-value")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws-secret")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp-secret")
    monkeypatch.setenv("CYGUIDE_SECRET", "cyg-secret")

    runtime = RuntimeCoordinator(
        data_dir="/tmp/cyguide-test",
        db_path=":memory:",
        capture_shell_env=True,
    )
    fake_proc = MagicMock(stdout="PATH=/custom/bin:/usr/bin\nFOO=bar=baz\n")
    with patch("cyguide.coordination.runtime.subprocess.run", return_value=fake_proc) as mock_run:
        env = runtime.get_shell_environment()

    mock_run.assert_called_once()
    call_kwargs = mock_run.call_args.kwargs
    assert mock_run.call_args.args == (["/bin/sh", "-l", "-c", "env"],)
    assert call_kwargs["capture_output"] is True
    assert call_kwargs["text"] is True
    assert call_kwargs["timeout"] == 2
    passed_env = call_kwargs["env"]
    assert "OPENAI_API_KEY" not in passed_env
    assert "AWS_SECRET_ACCESS_KEY" not in passed_env
    assert "GITHUB_TOKEN" not in passed_env
    assert "CYGUIDE_SECRET" not in passed_env
    assert env == {"PATH": "/custom/bin:/usr/bin", "FOO": "bar=baz"}


def test_get_shell_environment_falls_back_on_error(monkeypatch):
    """Subprocess errors fall back to current os.environ copy."""
    monkeypatch.setenv("HOME", "/nonexistent_user_dir")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    runtime = RuntimeCoordinator(
        data_dir="/tmp/cyguide-test",
        db_path=":memory:",
        capture_shell_env=True,
    )
    with patch(
        "cyguide.coordination.runtime.subprocess.run",
        side_effect=subprocess.TimeoutExpired("sh", 2),
    ):
        env = runtime.get_shell_environment()

    assert env["PATH"] == "/usr/bin:/bin"


def test_check_and_update_tool_health_caches_and_diffs():
    """check_and_update_tool_health caches results and fires callback only on state changes."""
    changes = []
    runtime = RuntimeCoordinator(
        data_dir="/tmp/cyguide-test",
        db_path=":memory:",
        on_health_changed=changes.append,
    )
    runtime.registry = MagicMock()

    health_1 = {
        "nmap": {"healthy": False, "status": "missing", "binary": None},
        "gobuster": {"healthy": True, "status": "ok", "binary": "/usr/bin/gobuster"},
    }
    with patch.object(DiagnosticEngine, "check_tool_health", return_value=health_1):
        assert runtime.check_and_update_tool_health() == health_1
        assert runtime.cached_tool_health == health_1
        assert len(changes) == 1

        # Identical second check does not re-emit
        assert runtime.check_and_update_tool_health() == health_1
        assert len(changes) == 1

    health_2 = {
        "nmap": {"healthy": True, "status": "ok", "binary": "/usr/bin/nmap"},
        "gobuster": {"healthy": True, "status": "ok", "binary": "/usr/bin/gobuster"},
    }
    with patch.object(DiagnosticEngine, "check_tool_health", return_value=health_2):
        assert runtime.check_and_update_tool_health() == health_2
        assert len(changes) == 2
        assert changes[1] == health_2


@pytest.mark.asyncio
async def test_runtime_initialize_reload_and_switch_database(tmp_path):
    """RuntimeCoordinator initializes, reloads explainer/registry, and hot-swaps database."""
    db1 = str(tmp_path / "one.db")
    db2 = str(tmp_path / "two.db")
    runtime = RuntimeCoordinator(data_dir=str(tmp_path), db_path=db1, capture_shell_env=False)

    await runtime.initialize(settings={})
    try:
        assert runtime.store is not None
        assert runtime.registry is not None
        assert runtime.explainer is not None
        assert runtime.power_facade is not None
        assert runtime.learning_session is not None

        old_explainer = runtime.explainer
        runtime.reload_explainer(
            settings={"ollama_base_url": "http://localhost:11434"},
            use_ollama=True,
            ollama_model="mistral",
            use_cloud_api=False,
        )
        assert runtime.explainer is not old_explainer
        assert runtime.power_facade.explainer is runtime.explainer

        old_registry = runtime.registry
        runtime.reload_registry()
        assert runtime.registry is not old_registry
        assert runtime.power_facade.registry is runtime.registry

        old_store = runtime.store
        switched = await runtime.switch_database(db2)
        assert switched is True
        assert runtime.db_path == db2
        assert runtime.store is not old_store
        assert runtime.power_facade.store is runtime.store
        assert runtime.learning_session.store is runtime.store

        # Same path is a no-op
        assert await runtime.switch_database(db2) is False
    finally:
        await runtime.shutdown()


@pytest.mark.asyncio
async def test_switch_database_rejects_active_jobs_without_leaking_store(tmp_path):
    """switch_database refuses to swap when jobs are active and closes the candidate store."""
    db1 = str(tmp_path / "one.db")
    db2 = str(tmp_path / "two.db")
    runtime = RuntimeCoordinator(data_dir=str(tmp_path), db_path=db1, capture_shell_env=False)

    await runtime.initialize(settings={})
    try:
        original_store = runtime.store
        with patch.object(runtime.power_facade, "get_active_jobs_count", return_value=1):
            with pytest.raises(RuntimeError, match="Finish active jobs"):
                await runtime.switch_database(db2)
        assert runtime.db_path == db1
        assert runtime.store is original_store
    finally:
        await runtime.shutdown()


@pytest.mark.asyncio
async def test_runtime_apply_normalized_config_updates_persists_and_skips_unchanged(tmp_path):
    """apply_normalized_config persists settings, reloads explainer, and skips unchanged DB/registry."""
    from cyguide.common.preferences import PreferencesStore
    from cyguide.coordination.config_service import ConfigDraft, ConfigService

    db1 = str(tmp_path / "one.db")
    settings_path = tmp_path / "settings.json"
    prefs = PreferencesStore(data_dir=str(tmp_path), settings_path=str(settings_path))
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    runtime = RuntimeCoordinator(data_dir=str(tmp_path), db_path=db1, capture_shell_env=False)
    await runtime.initialize(settings={})
    try:
        draft = ConfigDraft(
            use_ollama=True,
            use_cloud_api=False,
            ollama_model="llama3.2",
            ollama_base_url="http://localhost:11434",
            cloud_keys=[],
            active_key_id=None,
            db_path=db1,
            tools_dir="",
        )
        normalized, issues = svc.validate_and_normalize(draft)
        assert issues == []
        assert normalized is not None

        with (
            patch.object(runtime, "switch_database", wraps=runtime.switch_database) as sw_spy,
            patch.object(runtime, "reload_registry", wraps=runtime.reload_registry) as reg_spy,
            patch.object(runtime, "reload_explainer", wraps=runtime.reload_explainer) as exp_spy,
        ):
            result = await runtime.apply_normalized_config(normalized, config_service=svc)

        assert result.db_changed is False
        assert result.tools_changed is False
        assert result.tool_load_errors == 0
        assert sw_spy.call_count == 0
        assert reg_spy.call_count == 0
        assert exp_spy.call_count == 1
        assert runtime.use_ollama is True
        assert runtime.ollama_model == "llama3.2"
        assert runtime.use_cloud_api is False
        assert prefs.get("ollama_model") == "llama3.2"
    finally:
        await runtime.shutdown()


@pytest.mark.asyncio
async def test_runtime_apply_normalized_config_swaps_db_and_reloads_registry(tmp_path):
    """apply_normalized_config hot-swaps DB and reloads registry when paths change."""
    from cyguide.common.preferences import PreferencesStore
    from cyguide.coordination.config_service import ConfigDraft, ConfigService

    db1 = str(tmp_path / "one.db")
    db2 = str(tmp_path / "two.db")
    custom_tools = tmp_path / "custom_tools"
    custom_tools.mkdir()

    prefs = PreferencesStore(data_dir=str(tmp_path), settings_path=str(tmp_path / "settings.json"))
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    runtime = RuntimeCoordinator(data_dir=str(tmp_path), db_path=db1, capture_shell_env=False)
    await runtime.initialize(settings={})
    try:
        old_store = runtime.store
        draft = ConfigDraft(
            use_ollama=False,
            use_cloud_api=True,
            ollama_model="gemma",
            ollama_base_url="http://localhost:11434",
            cloud_keys=[],
            active_key_id=None,
            db_path=db2,
            tools_dir=str(custom_tools),
        )
        normalized, issues = svc.validate_and_normalize(draft)
        assert issues == []
        assert normalized is not None

        result = await runtime.apply_normalized_config(normalized, config_service=svc)
        assert result.db_changed is True
        assert result.tools_changed is True
        assert runtime.db_path == db2
        assert runtime.tools_dir == str(custom_tools)
        assert runtime.store is not old_store
        assert prefs.get("db_path") == db2
        assert prefs.get("tools_dir") == str(custom_tools)
    finally:
        await runtime.shutdown()


@pytest.mark.asyncio
async def test_runtime_apply_normalized_config_aborts_atomically_on_db_error(tmp_path):
    """If DB hot-swap fails, apply_normalized_config does not persist settings or mutate state."""
    from cyguide.common.preferences import PreferencesStore
    from cyguide.coordination.config_service import ConfigDraft, ConfigService

    db1 = str(tmp_path / "one.db")
    db2 = str(tmp_path / "two.db")
    prefs = PreferencesStore(
        data_dir=str(tmp_path),
        settings_path=str(tmp_path / "settings.json"),
        initial_settings={"ollama_model": "gemma", "db_path": db1},
    )
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    runtime = RuntimeCoordinator(
        data_dir=str(tmp_path), db_path=db1, ollama_model="gemma", capture_shell_env=False
    )
    await runtime.initialize(settings={})
    try:
        draft = ConfigDraft(
            use_ollama=True,
            use_cloud_api=False,
            ollama_model="mistral",
            ollama_base_url="http://localhost:11434",
            cloud_keys=[],
            active_key_id=None,
            db_path=db2,
            tools_dir="",
        )
        normalized, issues = svc.validate_and_normalize(draft)
        assert issues == []
        assert normalized is not None

        with patch.object(runtime.power_facade, "get_active_jobs_count", return_value=1):
            with pytest.raises(RuntimeError, match="Finish active jobs"):
                await runtime.apply_normalized_config(normalized, config_service=svc)

        assert runtime.db_path == db1
        assert runtime.ollama_model == "gemma"
        assert prefs.get("ollama_model") == "gemma"
        assert prefs.get("db_path") == db1
    finally:
        await runtime.shutdown()
