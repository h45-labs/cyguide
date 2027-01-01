"""Tests for explicit background timer and shell-environment capture seams."""

import asyncio
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from cyguide.app import (
    DEFAULT_CAPTURE_SHELL_ENV,
    DEFAULT_HOME_POLL_INTERVAL,
    DEFAULT_TOOL_HEALTH_INTERVAL,
    CyGuideApp,
)
from cyguide.ui.screens.dashboard import DEFAULT_LIVE_POLL_INTERVAL, DashboardScreen

pytestmark = pytest.mark.fast


def test_production_default_constants_and_attributes(monkeypatch):
    """Verify production defaults are 2.0s tool-health, 5.0s home-poll, and shell capture enabled."""
    assert DEFAULT_TOOL_HEALTH_INTERVAL == 2.0
    assert DEFAULT_HOME_POLL_INTERVAL == 5.0
    assert DEFAULT_CAPTURE_SHELL_ENV is True
    assert DEFAULT_LIVE_POLL_INTERVAL == 5.0

    monkeypatch.setattr(CyGuideApp, "DEFAULT_TOOL_HEALTH_INTERVAL", DEFAULT_TOOL_HEALTH_INTERVAL)
    monkeypatch.setattr(CyGuideApp, "DEFAULT_HOME_POLL_INTERVAL", DEFAULT_HOME_POLL_INTERVAL)
    monkeypatch.setattr(CyGuideApp, "DEFAULT_CAPTURE_SHELL_ENV", DEFAULT_CAPTURE_SHELL_ENV)

    app = CyGuideApp(db_path=":memory:")
    assert app.tool_health_interval == 2.0
    assert app.home_poll_interval == 5.0
    assert app.capture_shell_env is True


@pytest.mark.asyncio
async def test_production_default_timers_created_on_mount(monkeypatch, tmp_path):
    """Verify production defaults create 2.0s tool-health and 5.0s home-poll timers on mount."""
    monkeypatch.setattr(CyGuideApp, "DEFAULT_TOOL_HEALTH_INTERVAL", DEFAULT_TOOL_HEALTH_INTERVAL)
    monkeypatch.setattr(CyGuideApp, "DEFAULT_HOME_POLL_INTERVAL", DEFAULT_HOME_POLL_INTERVAL)
    monkeypatch.setattr(CyGuideApp, "DEFAULT_CAPTURE_SHELL_ENV", False)

    app = CyGuideApp(db_path=str(tmp_path / "defaults.db"))
    app_intervals: list[tuple[float, str | None]] = []
    orig_app_set_interval = app.set_interval

    def spy_app_set_interval(interval, callback, *, name=None, **kwargs):
        app_intervals.append((interval, name))
        return orig_app_set_interval(interval, callback, name=name, **kwargs)

    monkeypatch.setattr(app, "set_interval", spy_app_set_interval)

    async with app.run_test() as pilot:
        await pilot.pause()
        assert (2.0, "tool_health_watcher") in app_intervals
        assert app._tool_health_timer is not None
        dashboard = app.get_screen("dashboard")
        assert isinstance(dashboard, DashboardScreen)
        assert dashboard._poll_timer is not None
        assert dashboard._poll_timer._interval == 5.0

    assert app._tool_health_timer is None
    assert dashboard._poll_timer is None


@pytest.mark.asyncio
async def test_tool_health_timer_fires_and_stops_on_unmount(tmp_path):
    """Verify tool-health timer fires periodically when enabled and stops on unmount."""
    app = CyGuideApp(
        db_path=str(tmp_path / "health_timer.db"),
        tool_health_interval=0.03,
        home_poll_interval=None,
    )
    calls = 0
    fired = asyncio.Event()

    def fake_check():
        nonlocal calls
        calls += 1
        if calls >= 2:
            fired.set()
        return {}

    with patch.object(app, "check_and_update_tool_health", side_effect=fake_check):
        async with app.run_test():
            await asyncio.wait_for(fired.wait(), timeout=2.0)
            timer = app._tool_health_timer
            assert timer is not None

        assert calls >= 2
        assert app._tool_health_timer is None


@pytest.mark.asyncio
async def test_home_poll_timer_fires_and_stops_on_unmount(tmp_path):
    """Verify home poll timer fires periodically when enabled and stops on unmount."""
    app = CyGuideApp(
        db_path=str(tmp_path / "home_timer.db"),
        tool_health_interval=None,
        home_poll_interval=0.03,
    )
    polls = 0
    polled = asyncio.Event()

    async with app.run_test() as pilot:
        await pilot.pause()
        dashboard = app.get_screen("dashboard")
        assert isinstance(dashboard, DashboardScreen)
        timer = dashboard._poll_timer
        assert timer is not None

        async def spy_poll():
            nonlocal polls
            polls += 1
            polled.set()

        with patch.object(dashboard, "_refresh_live_status", side_effect=spy_poll):
            await asyncio.wait_for(polled.wait(), timeout=2.0)

        assert polls >= 1

    assert dashboard._poll_timer is None


@pytest.mark.asyncio
@pytest.mark.parametrize("disabled_value", [None, 0])
async def test_timers_can_be_disabled_explicitly(tmp_path, disabled_value):
    """Verify None and 0 disable both tool-health and home-poll timers."""
    app = CyGuideApp(
        db_path=str(tmp_path / "disabled.db"),
        tool_health_interval=disabled_value,
        home_poll_interval=disabled_value,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app._tool_health_timer is None
        dashboard = app.get_screen("dashboard")
        assert isinstance(dashboard, DashboardScreen)
        assert dashboard._poll_timer is None


def test_get_shell_environment_path_heuristic_skips_subshell(monkeypatch):
    """Verify PATH heuristic avoids forking a login shell when user/home bins are present."""
    monkeypatch.setenv("HOME", "/home/alice")
    monkeypatch.setenv("PATH", "/home/alice/.local/bin:/usr/bin")

    app = CyGuideApp(db_path=":memory:", capture_shell_env=True)
    with patch("cyguide.coordination.runtime.subprocess.run") as mock_run:
        env = app.get_shell_environment()

    mock_run.assert_not_called()
    assert env["PATH"] == "/home/alice/.local/bin:/usr/bin"


def test_get_shell_environment_captures_subshell_even_under_ci_env_vars(monkeypatch):
    """Verify login-shell capture runs when PATH lacks user bins, regardless of CI/pytest env vars."""
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "test_something")
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("HOME", "/nonexistent_user_dir")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("SHELL", "/bin/sh")

    app = CyGuideApp(db_path=":memory:", capture_shell_env=True)
    fake_proc = MagicMock(stdout="PATH=/custom/bin:/usr/bin\nFOO=bar=baz\n")
    with patch("cyguide.coordination.runtime.subprocess.run", return_value=fake_proc) as mock_run:
        env = app.get_shell_environment()

    mock_run.assert_called_once()
    assert mock_run.call_args.args == (["/bin/sh", "-l", "-c", "env"],)
    assert mock_run.call_args.kwargs["capture_output"] is True
    assert mock_run.call_args.kwargs["text"] is True
    assert mock_run.call_args.kwargs["timeout"] == 2
    assert "env" in mock_run.call_args.kwargs
    assert env == {"PATH": "/custom/bin:/usr/bin", "FOO": "bar=baz"}


def test_get_shell_environment_respects_capture_flag_and_force_subshell(monkeypatch):
    """Verify capture_shell_env=False skips subshell unless force_subshell=True."""
    monkeypatch.setenv("HOME", "/nonexistent_user_dir")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("SHELL", "/bin/bash")

    app = CyGuideApp(db_path=":memory:", capture_shell_env=False)
    with patch("cyguide.coordination.runtime.subprocess.run") as mock_run:
        env = app.get_shell_environment()
    mock_run.assert_not_called()
    assert env["PATH"] == "/usr/bin:/bin"

    fake_proc = MagicMock(stdout="CAPTURED=1\n")
    with patch("cyguide.coordination.runtime.subprocess.run", return_value=fake_proc) as mock_run:
        env = app.get_shell_environment(force_subshell=True)
    mock_run.assert_called_once()
    assert env == {"CAPTURED": "1"}


def test_get_shell_environment_falls_back_on_subprocess_error(monkeypatch):
    """Verify login-shell capture falls back to current env on subprocess failure."""
    monkeypatch.setenv("HOME", "/nonexistent_user_dir")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    app = CyGuideApp(db_path=":memory:", capture_shell_env=True)
    with patch(
        "cyguide.coordination.runtime.subprocess.run",
        side_effect=subprocess.TimeoutExpired("sh", 2),
    ):
        env = app.get_shell_environment()

    assert env["PATH"] == "/usr/bin:/bin"
