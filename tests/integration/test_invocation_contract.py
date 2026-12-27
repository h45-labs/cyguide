"""CyGuide #41 — synthetic registered formatter and a process double only."""

import asyncio
from unittest.mock import Mock

import pytest
from ether import Ether

from cyguide.coordination.ether.execution import local_caller
from cyguide.pedagogy.learning import LearningSession, ScanCompletedEvent, ScanOutputChunkEvent

pytestmark = [pytest.mark.fast, pytest.mark.asyncio]
TARGET = "192.0.2.10"
FLAGS = ["--label", "two  words", "--label", "café"]


@pytest.mark.parametrize("flags", [FLAGS, '--label "two  words" --label café'])
async def test_learning_preserves_arguments(formatter, flags):
    context, launch = formatter
    from cyguide.coordination.power_facade import PowerWorkspaceFacade

    async with context as sdk:
        power = PowerWorkspaceFacade.for_store(sdk.store, sdk.registry)
        session = LearningSession(
            sdk.store,
            sdk.registry,
            power.execution,
            session_id=sdk.session_id,
            caller=local_caller(),
        )
        assert session.select_tool("formatter").recipes == []
        events = [event async for event in session.run_scan(TARGET, flags_used=flags)]
        assert "plain text" in "".join(
            e.chunk for e in events if isinstance(e, ScanOutputChunkEvent)
        )
        completed = next(e for e in events if isinstance(e, ScanCompletedEvent))
        assert completed.action_id
        if hasattr(Ether, "recover_action_evidence"):
            assert completed.findings_count == 0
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
                if hasattr(Ether, "recover_action_evidence"):
                    report = facade.execution.get_outcome_report(jobs[0].job_id)
                    assert report.findings_persisted == 0
                    assert report.capture_outcome == "complete"
                launch.assert_awaited_once()
                assert launch.await_args.args == ("formatter", *FLAGS)


requires_contract = pytest.mark.skipif(
    not hasattr(Ether, "recover_action_evidence"), reason="Requires Ether #204 wheel"
)


@requires_contract
async def test_learning_rejects_unverified_caller_before_launch(formatter):
    from ether.schemas.power import CallerIdentity, InterfaceType

    context, launch = formatter
    async with context as sdk:
        session = LearningSession(
            sdk.store,
            sdk.registry,
            sdk.exec_session,
            session_id=sdk.session_id,
            caller=CallerIdentity.unverified("fixture", interface=InterfaceType.SDK),
        )
        assert session.select_tool("formatter").recipes == []
        with pytest.raises(PermissionError, match="SCOPE_BLOCKED"):
            async for _ in session.run_scan(TARGET, skip_preflight=True):
                pass
        launch.assert_not_called()


@requires_contract
async def test_capture_failure_is_not_a_completed_learning_run(formatter):
    context, launch = formatter
    launch.return_value.stdout.read.side_effect = [b"partial", OSError("read failed"), b""]
    async with context as sdk:
        session = LearningSession(
            sdk.store, sdk.registry, sdk.exec_session, session_id=sdk.session_id, caller=sdk.caller
        )
        session.select_tool("formatter")
        with pytest.raises(RuntimeError, match="CAPTURE_FAILED"):
            async for _ in session.run_scan(TARGET):
                pass
        assert not session.scan_in_progress
        launch.assert_awaited_once()


@requires_contract
async def test_learning_cancellation_stops_the_owning_supervisor(formatter):
    context, launch = formatter
    process = launch.return_value
    process.returncode = None
    stopped = asyncio.Event()

    async def wait():
        await stopped.wait()
        return process.returncode

    def terminate():
        process.returncode = -15
        stopped.set()

    process.wait.side_effect = wait
    process.terminate.side_effect = terminate
    async with context as sdk:
        session = LearningSession(
            sdk.store, sdk.registry, sdk.exec_session, session_id=sdk.session_id, caller=sdk.caller
        )
        session.select_tool("formatter")
        stream = session.run_scan(TARGET)
        async with asyncio.timeout(5):
            async for event in stream:
                if isinstance(event, ScanOutputChunkEvent):
                    assert await session.stop_scan()
                    break
            with pytest.raises(asyncio.CancelledError):
                await anext(stream)
        assert stopped.is_set()
        assert not session.scan_in_progress
        assert not await session.stop_scan()
        assert sdk.exec_session.get_active_jobs_count() == 0
        launch.assert_awaited_once()


async def test_learning_preflight_stops_before_launch(formatter):
    from cyguide.pedagogy.learning import PreflightRequiredEvent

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
        events = [event async for event in session.run_scan("")]
        assert len(events) == 1 and isinstance(events[0], PreflightRequiredEvent)
        assert not events[0].report.is_valid
        launch.assert_not_called()
