from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from ether.graph.store import GraphStore
from ether.schemas.network import NetworkHost
from ether.schemas.power import ActionRequest, ActionSource

from cyguide.coordination.ether.execution import local_caller
from cyguide.coordination.power_facade import PowerWorkspaceFacade


@pytest.mark.asyncio
async def test_facade_get_context_resolution():
    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()

    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await store.create_workspace("Test")
    sess_id = await store.create_session(ws_id, "Session")

    # 1. Create a node
    host = NetworkHost.create(ip="10.0.0.5")
    node_id = await store.upsert_finding(sess_id, host)

    # 2. Get context with selected node
    ctx = await facade.get_context(sess_id, node_id)

    assert ctx.session_name == "Session"
    assert ctx.resolved_vars["TARGET"] == "10.0.0.5"
    assert ctx.entity_counts["network.host"] == 1

    await store.close()


def _empty_runner():
    executor = MagicMock(spec=["run", "get_exit_code"])

    async def fake_run(*args, **kwargs):
        for item in ():
            yield item

    executor.run = fake_run
    executor.get_exit_code.return_value = 0
    return executor


@pytest.mark.asyncio
async def test_facade_submit_shell_action():
    from uuid import UUID

    store = GraphStore(":memory:")
    await store.initialize()
    executor = _empty_runner()
    registry = MagicMock()
    registry.get_tool.return_value = None

    facade = PowerWorkspaceFacade(store, executor, registry)
    ws_id = await facade.workspaces.create_workspace("TestWS")
    sess_id = await facade.workspaces.create_session(ws_id, "ShellSess")

    action = ActionRequest(
        caller=local_caller(),
        session_id=UUID(sess_id),
        tool_name="ls",
        params={"flags": ["-la"]},
        triggered_by=ActionSource.USER,
        is_explicit_shell=True,
    )

    job_id = await facade.submit_action(action)
    assert job_id == action.action_id
    assert facade.get_job(job_id) is not None
    assert facade.get_job(job_id).tool_name == "ls"
    if task := facade.get_running_task(job_id):
        await task
    await store.close()


@pytest.mark.asyncio
async def test_facade_submit_action_validation():
    store = GraphStore(":memory:")
    await store.initialize()
    from tests.fixtures.mock_tools import MockSimpleAdapter

    executor = _empty_runner()
    registry = MagicMock()
    manifest = MagicMock()
    manifest.meta.name = "formatter"
    manifest.input.get.return_value = ["network.host"]
    registry.get_tool.return_value = {"adapter": MockSimpleAdapter(), "manifest": manifest}

    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await store.create_workspace("Test")
    sess_id = await store.create_session(ws_id, "Session")
    host = NetworkHost.create(ip="10.0.0.5")
    node_id = await store.upsert_finding(sess_id, host)

    action = ActionRequest(
        caller=local_caller(),
        session_id=sess_id,
        tool_name="formatter",
        target_entity_id=node_id,
        triggered_by=ActionSource.USER,
    )

    # This should pass validation and start a background task
    job_id = await facade.submit_action(action)
    assert job_id == action.action_id
    assert facade.get_job(job_id) is not None

    if task := facade.get_running_task(job_id):
        await task
    await store.close()


@pytest.mark.asyncio
async def test_facade_deletion_cleanup():
    store = GraphStore(":memory:")
    await store.initialize()
    executor = AsyncMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("Project A")
    sess_id = await facade.workspaces.create_session(ws_id, "Session A")

    # Mock active jobs
    import datetime
    from uuid import UUID

    from ether.schemas.power import JobStatus, JobStatusEnum

    job_uuid = uuid4()
    job = JobStatus(
        job_id=job_uuid,
        session_id=UUID(sess_id),
        tool_name="nmap",
        status=JobStatusEnum.RUNNING,
        started_at=datetime.datetime.now(datetime.UTC),
    )
    facade.register_job(job)
    facade.mark_job_closed(job_uuid)
    assert facade.is_job_closed(job_uuid) is True

    # Delete session
    await facade.workspaces.delete_session(sess_id)

    executor.stop.assert_awaited_once_with(str(job_uuid))
    assert facade.get_job(job_uuid) is None
    assert facade.is_job_closed(job_uuid) is False

    await store.close()


@pytest.mark.asyncio
async def test_facade_job_output_buffering_and_subscription():
    from uuid import UUID

    from ether.schemas.power import JobStatus, JobStatusEnum

    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("StreamWS")
    sess_id = await facade.workspaces.create_session(ws_id, "StreamSess")

    job_uuid = uuid4()
    job = JobStatus(
        job_id=job_uuid, session_id=UUID(sess_id), tool_name="whois", status=JobStatusEnum.RUNNING
    )
    facade.register_job(job)
    facade.append_job_buffer(job_uuid, "chunk1 ")
    facade.append_job_buffer(job_uuid, "chunk2 ")

    # 1. Test get_job_buffer
    buf = facade.get_job_buffer(job_uuid)
    assert buf == "chunk1 chunk2 "

    # 2. Test live subscription
    received = []

    async def sub(chunk: str):
        received.append(chunk)

    facade.subscribe_job_output(job_uuid, sub)
    assert facade.has_job_subscriber(job_uuid, sub) is True

    # Unsubscribe
    facade.unsubscribe_job_output(job_uuid, sub)
    assert facade.has_job_subscriber(job_uuid, sub) is False

    await store.close()


@pytest.mark.asyncio
async def test_facade_workspace_and_session_running_counts():
    from uuid import UUID

    from ether.schemas.power import JobStatus, JobStatusEnum

    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("CountWS")
    sess1_id = await facade.workspaces.create_session(ws_id, "Sess1")
    sess2_id = await facade.workspaces.create_session(ws_id, "Sess2")

    job1 = JobStatus(
        job_id=uuid4(), session_id=UUID(sess1_id), tool_name="nmap", status=JobStatusEnum.RUNNING
    )
    job2 = JobStatus(
        job_id=uuid4(), session_id=UUID(sess2_id), tool_name="whois", status=JobStatusEnum.RUNNING
    )
    job3 = JobStatus(
        job_id=uuid4(), session_id=UUID(sess1_id), tool_name="ping", status=JobStatusEnum.DONE
    )
    facade.register_job(job1)
    facade.register_job(job2)
    facade.register_job(job3)

    # Check counts
    assert facade.get_active_jobs_count(sess1_id) == 1
    assert facade.get_active_jobs_count(sess2_id) == 1
    ws_count = await facade.get_workspace_running_jobs_count(ws_id)
    assert ws_count == 2

    # Check session active jobs
    s1_jobs = facade.get_session_active_jobs(sess1_id)
    assert len(s1_jobs) == 2  # job1 (RUNNING) and job3 (DONE)

    # Status change listener
    notified = []

    def on_change(j):
        notified.append(j.status)

    facade.on_job_status_change(on_change)
    job1.status = JobStatusEnum.DONE
    facade._notify_job_change(job1)
    assert notified == [JobStatusEnum.DONE]

    facade.remove_job_status_change(on_change)
    facade._notify_job_change(job1)
    assert len(notified) == 1

    await store.close()


@pytest.mark.asyncio
async def test_facade_shutdown_graceful_drain():
    import asyncio

    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    executor.shutdown = AsyncMock()

    # Simulate running task
    stop_event = asyncio.Event()

    async def dummy_task():
        try:
            await stop_event.wait()
        except asyncio.CancelledError:
            pass

    t = asyncio.create_task(dummy_task())
    task_id = uuid4()
    facade.track_task(task_id, t)

    # Shutdown facade before closing store
    await facade.shutdown()
    assert t.cancelled() or t.done()

    # Now closing store should succeed with no dangling tasks
    await store.close()
    assert store._closed is True


@pytest.mark.asyncio
async def test_workspace_context_builder():
    from ether.schemas.network import NetworkHost

    from cyguide.pedagogy.context_builder import WorkspaceContextBuilder

    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("Context WS")
    sess_id = await facade.workspaces.create_session(ws_id, "Context Sess")

    host = NetworkHost.create(ip="172.16.0.5", hostname="target.corp")
    await store.upsert_finding(sess_id, host)
    node_id = store.generate_node_id(host.schema_type, host.pik)

    builder = WorkspaceContextBuilder(store, facade.execution)
    ctx = await builder.build(sess_id, selected_entity_id=node_id)

    assert str(ctx.session_id) == sess_id
    assert ctx.session_name == "Context Sess"
    assert ctx.selected_entity is not None
    assert ctx.selected_entity.pik["ip"] == "172.16.0.5"
    assert ctx.resolved_vars["TARGET"] == "172.16.0.5"
    assert "network.host" in ctx.entity_counts
    await store.close()


@pytest.mark.asyncio
async def test_facade_verify_preflight():
    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    registry.get_tool.return_value = None
    facade = PowerWorkspaceFacade(store, executor, registry)

    # Valid command report
    report = facade.verify_preflight(tool_name="nmap", target="127.0.0.1", flags="-sS")
    assert report.tool_name == "nmap"
    assert report.target == "127.0.0.1"

    # Blocked SSRF target report
    ssrf_report = facade.verify_preflight(tool_name="curl", target="169.254.169.254", flags="")
    assert not ssrf_report.is_valid
    assert any(i.category == "security" for i in ssrf_report.errors)

    await store.close()


@pytest.mark.asyncio
async def test_facade_restore_session_tabs_history_live_closed_and_corrupt_json():
    from uuid import UUID

    from ether.schemas.power import JobStatus, JobStatusEnum

    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("RestoreWS")
    sess_id = await facade.workspaces.create_session(ws_id, "RestoreSess")

    done_id = uuid4()
    failed_id = uuid4()
    closed_id = uuid4()
    live_id = uuid4()

    # 1. Completed historical event
    await store.append_event(
        sess_id,
        ActionRequest(
            action_id=done_id,
            caller=local_caller(),
            session_id=UUID(sess_id),
            tool_name="nmap",
            params={"target": "10.0.0.1"},
            triggered_by=ActionSource.USER,
            is_explicit_shell=False,
        ),
        {"output": "PORT 80/tcp open\n"},
        "nmap completed",
    )
    # 2. Failed historical event
    await store.append_event(
        sess_id,
        ActionRequest(
            action_id=failed_id,
            caller=local_caller(),
            session_id=UUID(sess_id),
            tool_name="bash",
            params={"flags": "false"},
            triggered_by=ActionSource.USER,
            is_explicit_shell=True,
        ),
        {"output": "", "error": "Terminated manually"},
        "bash terminated",
    )
    # 3. Closed event (should be filtered out)
    await store.append_event(
        sess_id,
        ActionRequest(
            action_id=closed_id,
            caller=local_caller(),
            session_id=UUID(sess_id),
            tool_name="id",
            params={},
            triggered_by=ActionSource.USER,
        ),
        {"output": "uid=0\n"},
        "id completed",
    )
    facade.mark_job_closed(closed_id)

    # 4. Event without output key (should be skipped)
    await store.append_event(
        sess_id,
        ActionRequest(
            action_id=uuid4(),
            caller=local_caller(),
            session_id=UUID(sess_id),
            tool_name="noop",
            params={},
            triggered_by=ActionSource.USER,
        ),
        {"status": "ok"},
        "noop",
    )
    # 5. Historical event for a job that is currently live (should be deduplicated to live)
    await store.append_event(
        sess_id,
        ActionRequest(
            action_id=live_id,
            caller=local_caller(),
            session_id=UUID(sess_id),
            tool_name="ncat",
            params={"raw_flags": "-lvnp 4444"},
            triggered_by=ActionSource.USER,
            is_explicit_shell=True,
        ),
        {"output": "old output\n"},
        "ncat started",
    )
    live_job = JobStatus(
        job_id=live_id,
        session_id=UUID(sess_id),
        tool_name="ncat",
        status=JobStatusEnum.RUNNING,
    )
    facade.register_job(live_job)
    facade.append_job_buffer(live_id, "Listening on 4444\n")
    facade.register_action(
        ActionRequest(
            action_id=live_id,
            caller=local_caller(),
            session_id=UUID(sess_id),
            tool_name="ncat",
            params={"raw_flags": "-lvnp 4444"},
            triggered_by=ActionSource.USER,
            is_explicit_shell=True,
        )
    )

    # Inject a corrupt JSON event alongside real store events
    orig_get_event_log = store.get_event_log

    async def get_event_log_with_corrupt(sid: str):
        events = await orig_get_event_log(sid)
        return [
            *events,
            {
                "schema_type": "system.event",
                "action_payload": "{not-valid-json",
                "result_payload": "{also-broken",
            },
            {
                "schema_type": "other.event",
                "action_payload": "{}",
                "result_payload": '{"output": "ignored"}',
            },
        ]

    store.get_event_log = get_event_log_with_corrupt

    snapshots = await facade.restore_session_tabs(sess_id)
    assert len(snapshots) == 3

    done_snap, failed_snap, live_snap = snapshots
    assert done_snap.job_id == str(done_id)
    assert done_snap.tool_name == "nmap"
    assert done_snap.status == JobStatusEnum.DONE
    assert done_snap.is_live is False
    assert done_snap.output_lines == ("PORT 80/tcp open",)
    assert facade.get_job(done_id).status == JobStatusEnum.DONE

    assert failed_snap.job_id == str(failed_id)
    assert failed_snap.status == JobStatusEnum.FAILED
    assert failed_snap.is_explicit_shell is True
    assert failed_snap.title.startswith("sh › bash ")
    assert failed_snap.error == "Terminated manually"
    assert facade.get_job(failed_id).status == JobStatusEnum.FAILED

    assert live_snap.job_id == str(live_id)
    assert live_snap.is_live is True
    assert live_snap.status == JobStatusEnum.RUNNING
    assert live_snap.title.startswith("◌ sh › ncat ")
    assert live_snap.output_lines == ("Listening on 4444",)

    await store.close()


def test_facade_extract_ctf_flags_deduplicates_across_chunks():
    store = MagicMock()
    executor = MagicMock()
    registry = MagicMock()
    facade = PowerWorkspaceFacade(store, executor, registry)

    seen: set[str] = set()
    first = facade.extract_ctf_flags("output HTB{alpha_1} and HTB{alpha_1} plus flag{beta}", seen)
    assert first == ["HTB{alpha_1}", "flag{beta}"]
    assert seen == {"HTB{alpha_1}", "flag{beta}"}

    second = facade.extract_ctf_flags("repeat HTB{alpha_1} new CTF{gamma!}", seen)
    assert second == ["CTF{gamma!}"]
    assert seen == {"HTB{alpha_1}", "flag{beta}", "CTF{gamma!}"}


@pytest.mark.asyncio
async def test_facade_prepare_submission_validates_and_formats():
    from uuid import UUID

    from ether.gateway.gate import ActionValidationError

    store = GraphStore(":memory:")
    await store.initialize()
    executor = MagicMock()
    registry = MagicMock()
    registry.get_tool.return_value = None
    facade = PowerWorkspaceFacade(store, executor, registry)

    ws_id = await facade.workspaces.create_workspace("SubWS")
    sess_id = await facade.workspaces.create_session(ws_id, "SubSess")

    prepared = await facade.prepare_submission(
        session_id=sess_id,
        tool_name="ls",
        entity_id=None,
        tokens=["-la"],
        caller=local_caller(),
        explicit_shell=True,
    )
    assert prepared.action.session_id == UUID(sess_id)
    assert prepared.action.tool_name == "ls"
    assert prepared.action.is_explicit_shell is True
    assert prepared.clean_title.startswith("sh › ls ")
    assert prepared.title == f"◌ {prepared.clean_title}"
    assert "ls" in prepared.command_display

    facade.validate_action = AsyncMock(side_effect=ActionValidationError("blocked"))
    with pytest.raises(ActionValidationError, match="blocked"):
        await facade.prepare_submission(
            session_id=sess_id,
            tool_name="nmap",
            entity_id=None,
            tokens=["127.0.0.1"],
            caller=local_caller(),
            explicit_shell=False,
        )

    await store.close()
