"""CyGuide #41 — synthetic registered formatter and a process double only."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from ether import Ether, EtherSettings, GatePolicy

from cyguide.coordination.session import local_caller
from cyguide.pedagogy.learning import LearningSession

pytestmark = [pytest.mark.fast, pytest.mark.asyncio]
TARGET = "192.0.2.10"
FLAGS = ["--label", "two  words", "--label", "café"]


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


@pytest.mark.parametrize("flags", [FLAGS, '--label "two  words" --label café'])
async def test_learning_preserves_arguments(formatter, flags):
    context, launch = formatter
    async with context as sdk:
        session = LearningSession(
            sdk.store,
            sdk.registry,
            sdk.exec_session,
            session_id=sdk.session_id,
            caller=local_caller(),
        )
        session.select_tool("formatter")
        async for _ in session.run_scan(TARGET, flags_used=flags):
            pass
        launch.assert_awaited_once()
        assert launch.await_args.args == ("formatter", *FLAGS)


async def test_learning_refuses_manifest_without_adapter(formatter):
    context, launch = formatter
    async with context as sdk:
        session = LearningSession(
            sdk.store,
            sdk.registry,
            sdk.exec_session,
            session_id=sdk.session_id,
            caller=local_caller(),
        )
        assert session.select_tool("unregistered") is None
        with pytest.raises(ValueError, match="not registered"):
            async for _ in session.run_scan(TARGET, skip_preflight=True):
                pass
        launch.assert_not_called()


@pytest.mark.parametrize("tool", ["formatter", "unregistered"])
async def test_power_invocation(formatter, monkeypatch, tool):
    from textual.app import App
    from textual.widgets import Input

    from cyguide.coordination.power_facade import PowerWorkspaceFacade
    from cyguide.ui.screens.power import PowerModeScreen
    from cyguide.ui.widgets.power import CommandPalette

    context, launch = formatter
    async with context as sdk:
        facade = PowerWorkspaceFacade(sdk.store, sdk.exec_session.runner, sdk.registry)
        monkeypatch.setattr(CommandPalette, "_async_update_git_branch", lambda self: None)
        monkeypatch.setattr(CommandPalette, "_update_lhost_badge", lambda self: None)

        class PowerApp(App):
            store = sdk.store
            power_facade = facade
            workspaces = facade.workspaces
            selected_session_id = str(sdk.session_id)

            def compose(self):
                yield PowerModeScreen()

        app = PowerApp()
        app.local_caller = local_caller()
        async with app.run_test() as pilot:
            field = app.query_one("#command_input", Input)
            notify = Mock()
            monkeypatch.setattr(app.query_one(PowerModeScreen), "notify", notify)
            field.value = f'> {tool} --label "two  words" --label café'
            await field.action_submit()
            await app.workers.wait_for_complete()
            await pilot.pause()
            if tool == "unregistered":
                assert "not a registered tool" in str(notify.call_args)
                launch.assert_not_called()
            else:
                jobs = facade.get_session_active_jobs(str(sdk.session_id))
                assert len(jobs) == 1
                task = facade.get_running_task(jobs[0].job_id)
                if task:
                    await task
                await pilot.pause()
                await app.workers.wait_for_complete()
                launch.assert_awaited_once()
                assert launch.await_args.args == ("formatter", *FLAGS)
