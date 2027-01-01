"""Isolated CLI launches and local formatter fixtures for workflow proofs."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from ether import Ether, EtherSettings, GatePolicy


@pytest.fixture(autouse=True)
def disable_background_timers_by_default(monkeypatch):
    """Disable periodic background timers and login-shell forks in tests by default.

    Keep mirrored with tests/conftest.py so isolated verify_wheel.py runs never
    fork login shells or run background poll timers.
    """
    from cyguide.app import CyGuideApp

    monkeypatch.setattr(CyGuideApp, "DEFAULT_TOOL_HEALTH_INTERVAL", None)
    monkeypatch.setattr(CyGuideApp, "DEFAULT_HOME_POLL_INTERVAL", None)
    monkeypatch.setattr(CyGuideApp, "DEFAULT_CAPTURE_SHELL_ENV", False)


@pytest.fixture
def launched_app(monkeypatch, tmp_path):
    """Capture the app created by the normal CLI without starting a terminal."""
    from textual.app import App

    from cyguide.cli import main

    monkeypatch.setenv("CYGUIDE_DATA_DIR", str(tmp_path))
    launches = []
    monkeypatch.setattr(App, "run", lambda app: launches.append(app))
    assert main([]) == 0
    (app,) = launches
    return app


@pytest.fixture
def formatter(tmp_path: Path, monkeypatch):
    """Install only a local fixture. Keep production plugin trust unchanged."""
    root = tmp_path / "tools"
    tool = root / "formatter"
    tool.mkdir(parents=True)
    (tool / "manifest.toml").write_text(
        """[meta]
name = "formatter"
description = "Plain text formatter"
binary = "formatter"
[input]
accepts = ["network.host"]
[output]
produces = []
[flags]
allowed = ["--label"]
[flags.value_types]
"--label" = "string"
"""
    )
    (tool / "adapter.py").write_text(
        """from ether import ToolAdapter

class Formatter(ToolAdapter):
    name = "formatter"

    def validate_install(self):
        return True

    def build_command(self, target, params):
        return [self.name, *self.normalize_flags(params)]

    async def parse_output(self, raw_stdout, target, context=None):
        # A valid output line produces no typed finding.
        for finding in ():
            yield finding
"""
    )
    (root / "unregistered").mkdir()
    (root / "unregistered" / "manifest.toml").write_text(
        (tool / "manifest.toml").read_text().replace("formatter", "unregistered")
    )
    settings = EtherSettings.load(data_dir=str(tmp_path))
    settings.registry.trust_mode = "dev"
    settings.storage.capture_evidence = True
    process = Mock(returncode=0)
    process.wait = AsyncMock(return_value=0)
    process.stdout.read = AsyncMock(side_effect=[b"plain text\n", b""])
    process.stderr.read = AsyncMock(return_value=b"")
    launch = AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", launch)
    return Ether.open(
        settings=settings,
        db_path=str(tmp_path / "store.db"),
        tools_dir=str(root),
        policy=GatePolicy.SAFE,
    ), launch
