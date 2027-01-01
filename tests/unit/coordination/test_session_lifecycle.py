from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest
from ether.graph.store import GraphStore
from ether.schemas.network import NetworkHost
from ether.schemas.power import ActionRequest, ActionSource

from cyguide.app import CyGuideApp
from cyguide.coordination.ether.execution import local_caller
from cyguide.coordination.power_facade import PowerWorkspaceFacade


@pytest.mark.asyncio
async def test_facade_close_reopen_and_guard():
    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    executor.stop_task = AsyncMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("FacadeWS")
    sess_id = await facade.workspaces.create_session(ws_id, "Audited Engagement")

    # Close session via workspaces
    await facade.workspaces.close_session(sess_id)
    sess = await facade.store.get_session(sess_id)
    assert sess["status"] == "CLOSED"

    # Verify audit event was logged
    events = await facade.store.get_event_log(sess_id)
    assert any(e.get("schema_type") == "system.session_closed" for e in events)

    # Forensic execution guard: attempt to submit action to closed session
    action = ActionRequest(
        caller=local_caller(),
        session_id=UUID(sess_id),
        tool_name="nmap",
        params={"raw_flags": "127.0.0.1"},
        triggered_by=ActionSource.USER,
    )

    with pytest.raises(PermissionError, match="Cannot execute actions in an archived session"):
        await facade.submit_action(action)

    # Reopen session
    await facade.workspaces.reopen_session(sess_id)
    sess = await facade.store.get_session(sess_id)
    assert sess["status"] == "ACTIVE"

    # Verify reopen audit event
    events = await facade.store.get_event_log(sess_id)
    assert any(e.get("schema_type") == "system.session_reopened" for e in events)

    await store.close()


@pytest.mark.asyncio
async def test_dashboard_history_archive_and_finding_throttling():
    app = CyGuideApp(db_path=":memory:")
    async with app.run_test() as pilot:
        await pilot.pause()
        dash = app.screen
        assert hasattr(dash, "session_filter")
        assert dash.session_filter == "ACTIVE"

        # Create a workspace and session
        ws_id = await app.store.create_workspace("TestEngagement")
        sess_id = await app.store.create_session(ws_id, "ReconSession")
        await dash.show_workspace_details(ws_id)
        await pilot.pause()

        assert dash.selected_ws_id == ws_id
        assert dash.selected_session_id == sess_id

        # 1. Archive the active session
        await dash.action_toggle_archive_session()
        await pilot.pause()
        archived_sess = await app.store.get_session(sess_id)
        assert archived_sess["status"] == "CLOSED"

        # 2. Toggle to history view
        await dash.action_toggle_history_mode()
        await pilot.pause()
        assert dash.session_filter == "HISTORY"

        # 3. Reopen the session while in history view
        assert dash.selected_session_id == sess_id
        await dash.action_toggle_archive_session()
        await pilot.pause()
        reopened_sess = await app.store.get_session(sess_id)
        assert reopened_sess["status"] == "ACTIVE"

        # 4. Toggle back to active view
        await dash.action_toggle_history_mode()
        await pilot.pause()
        assert dash.session_filter == "ACTIVE"

        # 5. Verify physical keybindings (ctrl+a and ctrl+h)
        await pilot.press("ctrl+a")
        await pilot.pause()
        sess_after_key = await app.store.get_session(sess_id)
        assert sess_after_key["status"] == "CLOSED"

        await pilot.press("ctrl+h")
        await pilot.pause()
        assert dash.session_filter == "HISTORY"

        await pilot.press("ctrl+a")
        await pilot.pause()
        sess_reopened_key = await app.store.get_session(sess_id)
        assert sess_reopened_key["status"] == "ACTIVE"

        # 6. Fire 50 findings rapidly and verify activity throttling & debounce
        act_list = dash.query_one("#activity_list")
        before_count = len(act_list.children)
        for i in range(50):
            finding = NetworkHost.create(ip=f"10.0.0.{i}")
            await dash.handle_new_finding(sess_id, finding)

        assert dash._metrics_debounce_task is not None
        await dash._metrics_debounce_task
        assert len(act_list.children) - before_count < 5
