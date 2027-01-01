"""Coordination layer for Power Mode investigation sessions."""

import asyncio
import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple
from uuid import UUID

from ether import (
    ActionGateway,
    ExecutionSession,
    Executor,
    GatePolicy,
    GraphStore,
    ToolRegistry,
    sanitize_subprocess_env,
)
from ether.core.session import (
    CommandRunner,
    TerminalSuspendContext,
)
from ether.gateway.network import get_lhost_info
from ether.schemas.power import ActionRequest, JobStatus, JobStatusEnum, WorkspaceContext

from cyguide.common import extract_ctf_flags as _extract_ctf_flags
from cyguide.coordination.ether.discovery import Preflight, PreflightReport
from cyguide.coordination.ether.execution import power_action
from cyguide.coordination.session import display_command
from cyguide.coordination.workspace_repository import WorkspaceRepository
from cyguide.paths import get_action_log_path
from cyguide.pedagogy.context_builder import WorkspaceContextBuilder

__all__ = [
    "PowerWorkspaceFacade",
    "PreparedSubmission",
    "RestoredTabSnapshot",
    "get_lhost_info",
    "send_desktop_notification",
]


@dataclass(frozen=True)
class PreparedSubmission:
    """Validated action and precomputed display metadata for UI tab binding."""

    action: ActionRequest
    command_display: str
    title: str
    clean_title: str


@dataclass(frozen=True)
class RestoredTabSnapshot:
    """Immutable descriptor for a terminal tab restored from history or live jobs."""

    job_id: str
    tool_name: str
    title: str
    command_display: str
    status: JobStatusEnum
    output_lines: Tuple[str, ...]
    output_text: str
    error: Optional[str] = None
    is_explicit_shell: bool = False
    is_live: bool = False


def _format_tab_title(
    tool_name: str, job_id: str, *, is_explicit_shell: bool = False, is_live: bool = False
) -> Tuple[str, str]:
    """Return (live_or_idle_title, clean_title) for a job tab."""
    title_prefix = "sh › " if is_explicit_shell else ""
    short_id = str(job_id)[:4]
    clean_title = f"{title_prefix}{tool_name} {short_id}"
    title = f"◌ {clean_title}" if is_live else clean_title
    return title, clean_title


async def send_desktop_notification(title: str, message: str) -> None:
    """Send an OS desktop notification using notify-send if available."""
    try:
        if shutil.which("notify-send"):
            proc = await asyncio.create_subprocess_exec(
                "notify-send",
                "-a",
                "CyGuide",
                title,
                message,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
    except Exception:
        pass


class PowerWorkspaceFacade:
    """The central coordination layer for Power Mode.

    This is the primary API for the TUI and future agents. It orchestrates
    sessions, validates actions, manages tool execution, and builds workspace context.
    """

    @classmethod
    def for_store(cls, store: GraphStore, registry: ToolRegistry):
        """Create a fresh supervisor bound to this store for its full lifetime."""
        return cls(store, Executor(store), registry)

    def replace_registry(self, registry: ToolRegistry) -> None:
        """Keep discovery, validation and dispatch on the same set of registrations."""
        self.registry = self.gateway.registry = self.execution.registry = registry
        self.preflight_verifier = Preflight(registry)

    @staticmethod
    async def send_desktop_notification(title: str, message: str) -> None:
        """Send an OS desktop notification using notify-send if available."""
        await send_desktop_notification(title, message)

    def __init__(
        self,
        store: GraphStore,
        executor: Executor,
        registry: ToolRegistry,
        command_runner: Optional[CommandRunner] = None,
        policy: GatePolicy = GatePolicy.UNRESTRICTED,
    ):
        self._store = store
        self.executor = executor
        self.registry = registry
        self.gateway = ActionGateway(registry, store, policy=policy)

        # Injected or default CommandRunner for ExecutionSession
        self.runner = executor if command_runner is None else command_runner
        self.execution = ExecutionSession(
            store=self._store,
            gateway=self.gateway,
            registry=self.registry,
            command_runner=self.runner,
            user_env=sanitize_subprocess_env(getattr(self, "user_env", os.environ.copy())),
            user_shell=getattr(self, "user_shell", "/bin/bash"),
        )
        self.workspaces = WorkspaceRepository(self._store, self.execution)
        self.context_builder = WorkspaceContextBuilder(self._store, self.execution)

        # Global status change listeners
        self._job_change_listeners: List[Callable] = []
        self.execution.add_status_listener(self._notify_job_change)

        # Callback subscribers for output chunks (job_id -> set of callbacks)
        self._output_subscribers: Dict[UUID, set] = {}

        # InvestigationSession seam fields
        self.session_id: Optional[UUID] = None
        self.workspace_id: Optional[UUID] = None
        self.explainer: Optional[Any] = None
        self.preflight_verifier = Preflight(registry=self.registry)

    def verify_preflight(
        self,
        tool_name: str,
        target: str,
        flags: str = "",
        recipe_idx: Optional[int] = None,
    ) -> PreflightReport:
        """Validate execution dependencies, target variables, and security parameters."""
        return self.preflight_verifier.verify(
            tool_name=tool_name,
            target=target,
            flags=flags,
            recipe_idx=recipe_idx,
        )

    async def extract_structured_findings(
        self,
        store: Optional[GraphStore] = None,
        session_id: Optional[Any] = None,
    ) -> Tuple[str, str]:
        """Format discovered graph findings for UI display and AI context."""
        from cyguide.coordination.reporter import SessionReportService

        target_store = store or self.store
        target_session_id = session_id or self.session_id
        if not target_store or not target_session_id:
            return "*No structured findings in current session yet.*", "None"
        return await SessionReportService(target_store).extract_structured_findings(
            str(target_session_id)
        )

    @property
    def store(self) -> GraphStore:
        return self._store

    def mark_job_closed(self, job_id: Any) -> None:
        """Mark a job as closed."""
        self.execution.mark_job_closed(job_id)

    def has_job_subscriber(self, job_id: UUID, callback: Callable) -> bool:
        """Check if an output subscriber is registered for a job."""
        return callback in self._output_subscribers.get(job_id, set())

    def get_running_task(self, job_id: UUID) -> Optional[asyncio.Task]:
        """Retrieve background execution task for a job by UUID."""
        return self.execution.get_running_task(job_id)

    def track_task(self, job_id: UUID, task: asyncio.Task) -> None:
        """Register an asynchronous task under session lifecycle management."""
        self.execution.track_task(job_id, task)

    async def get_notes(self, session_id: Optional[str] = None) -> str:
        """Fetch persistent notes for an investigation session from SQLite."""
        target_id = session_id or (str(self.session_id) if self.session_id else None)
        if not target_id:
            return ""
        return await self.workspaces.get_session_notes(target_id)

    async def save_notes(self, content: str, session_id: Optional[str] = None) -> None:
        """Atomically persist notes for an investigation session into SQLite."""
        target_id = session_id or (str(self.session_id) if self.session_id else None)
        if target_id:
            await self.workspaces.save_session_notes(target_id, content)

    async def get_closed_events_count(self, session_id: str) -> int:
        """Count closed tool execution events for a session."""
        return await self.store.get_closed_events_count(session_id)

    def on_finding_upsert(self, callback: Any) -> None:
        """Register a callback for finding upserts."""
        self.store.on_upsert(callback)

    def on_findings_batch(self, callback: Any) -> None:
        """Register a callback for batched finding upserts."""
        self.store.on_findings_batch(callback)

    async def generate_markdown_report(self, session_id: str) -> str:
        """Generate markdown report string for a session."""
        from cyguide.coordination.reporter import SessionReportService

        return await SessionReportService(self.store).generate_markdown_report(session_id)

    @staticmethod
    def extract_ctf_flags(text: str, seen: Optional[set[str]] = None) -> List[str]:
        """Extract newly observed CTF flags from text, updating `seen` if provided."""
        flags = _extract_ctf_flags(text)
        if seen is None:
            return flags
        fresh: List[str] = []
        for flag in flags:
            if flag not in seen:
                seen.add(flag)
                fresh.append(flag)
        return fresh

    async def prepare_submission(
        self,
        *,
        session_id: str,
        tool_name: str,
        entity_id: Optional[str],
        tokens: List[str],
        caller: Optional[Any],
        explicit_shell: bool,
    ) -> PreparedSubmission:
        """Build and validate an ActionRequest with preformatted tab/command display."""
        action = power_action(
            session_id=session_id,
            tool=tool_name,
            entity_id=entity_id,
            tokens=tokens,
            caller=caller,
            explicit_shell=explicit_shell,
        )
        await self.validate_action(action)
        title, clean_title = _format_tab_title(
            tool_name,
            action.action_id.hex,
            is_explicit_shell=action.is_explicit_shell,
            is_live=True,
        )
        return PreparedSubmission(
            action=action,
            command_display=display_command(tool_name, action.params),
            title=title,
            clean_title=clean_title,
        )

    async def submit_action(
        self,
        action: ActionRequest,
        on_output: Optional[Callable] = None,
        on_complete: Optional[Callable] = None,
        on_error_output: Optional[Callable] = None,
        suspend_context: Optional[TerminalSuspendContext] = None,
    ) -> UUID:
        """Validate and execute a tool action via ExecutionSession deep module."""

        async def handle_chunk(text: str) -> None:
            if on_output:
                try:
                    res = on_output(text)
                    if asyncio.iscoroutine(res):
                        await res
                except Exception:
                    pass
            for sub in list(self._output_subscribers.get(action.action_id, set())):
                try:
                    res = sub(text)
                    if asyncio.iscoroutine(res):
                        await res
                except Exception:
                    pass

        return await self.execution.dispatch(
            action=action,
            suspend_context=suspend_context,
            on_chunk=handle_chunk,
            on_complete=on_complete,
        )

    # Alias for InvestigationSession polymorphic interface
    execute = submit_action

    async def shutdown(self) -> None:
        """Cancel and drain all running action tasks before store closes."""
        await self.execution.shutdown()

    async def kill_job(self, job_id: UUID) -> bool:
        """Terminate a running job."""
        return await self.execution.kill_job(job_id)

    async def get_context(
        self, session_id: str, selected_entity_id: Optional[str] = None
    ) -> WorkspaceContext:
        """Build a point-in-time snapshot of the workspace context."""
        return await self.context_builder.build(session_id, selected_entity_id)

    async def get_session_events(self, session_id: str) -> List[Dict]:
        return await self.store.get_event_log(session_id)

    async def restore_session_tabs(self, session_id: str) -> List[RestoredTabSnapshot]:
        """Reconstruct ordered historical and live tab snapshots for a session."""
        events = await self.get_session_events(session_id)
        snapshots: List[RestoredTabSnapshot] = []

        for event in events:
            if event.get("schema_type") != "system.event":
                continue

            action_payload = event.get("action_payload")
            result_payload = event.get("result_payload")
            if not action_payload or not result_payload:
                continue

            try:
                action = json.loads(action_payload)
                result = json.loads(result_payload)
            except Exception:
                continue

            if not isinstance(action, dict) or not isinstance(result, dict):
                continue
            if "output" not in result:
                continue

            action_id = str(action.get("action_id", "unknown"))
            if self.is_job_closed(action_id):
                continue

            try:
                active_job = self.get_job(UUID(action_id))
                if active_job and active_job.status in (
                    JobStatusEnum.RUNNING,
                    JobStatusEnum.QUEUED,
                ):
                    continue
            except Exception:
                pass

            tool_name = str(action.get("tool_name", "unknown"))
            is_explicit = bool(action.get("is_explicit_shell", False))
            title, _ = _format_tab_title(
                tool_name, action_id, is_explicit_shell=is_explicit, is_live=False
            )

            error = result.get("error")
            status = JobStatusEnum.FAILED if error else JobStatusEnum.DONE

            if action_id != "unknown":
                try:
                    job_uuid = UUID(action_id)
                    now = datetime.now(timezone.utc)
                    self.register_job(
                        JobStatus(
                            job_id=job_uuid,
                            session_id=UUID(str(session_id)),
                            tool_name=tool_name,
                            status=status,
                            started_at=now,
                            completed_at=now,
                        )
                    )
                except Exception:
                    pass

            params = action.get("params") or {}
            cmd_display = display_command(tool_name, params)
            output_text = str(result.get("output") or "")
            snapshots.append(
                RestoredTabSnapshot(
                    job_id=action_id,
                    tool_name=tool_name,
                    title=title,
                    command_display=cmd_display,
                    status=status,
                    output_lines=tuple(output_text.splitlines()),
                    output_text=output_text,
                    error=str(error) if error else None,
                    is_explicit_shell=is_explicit,
                    is_live=False,
                )
            )

        running_jobs = [
            j
            for j in self.get_session_active_jobs(str(session_id))
            if j.status in (JobStatusEnum.RUNNING, JobStatusEnum.QUEUED)
        ]
        for r_job in running_jobs:
            snapshots.append(self.get_job_tab_snapshot(r_job.job_id))

        return snapshots

    def get_job_tab_snapshot(self, job_id: UUID) -> RestoredTabSnapshot:
        """Build a point-in-time tab snapshot for a tracked or buffered job."""
        job = self.get_job(job_id)
        action = self.get_job_action(job_id)
        tool_name = (job.tool_name if job else None) or (action.tool_name if action else "job")
        status = job.status if job else JobStatusEnum.DONE
        is_live = status in (JobStatusEnum.RUNNING, JobStatusEnum.QUEUED)
        is_explicit = action.is_explicit_shell if action else False
        title, _ = _format_tab_title(
            tool_name, str(job_id), is_explicit_shell=is_explicit, is_live=is_live
        )
        cmd_display = display_command(tool_name, action.params or {}) if action else tool_name
        output_text = self.get_job_buffer(job_id)
        return RestoredTabSnapshot(
            job_id=str(job_id),
            tool_name=tool_name,
            title=title,
            command_display=cmd_display,
            status=status,
            output_lines=tuple(output_text.splitlines()),
            output_text=output_text,
            is_explicit_shell=is_explicit,
            is_live=is_live,
        )

    async def get_graph_snapshot(self, session_id: Optional[str] = None) -> Dict[str, List[Dict]]:
        """Returns all confirmed nodes and edges for the session."""
        target_id = session_id or (str(self.session_id) if self.session_id else None)
        if not target_id:
            return {"nodes": [], "edges": []}
        nodes = await self.store.get_all_nodes(target_id)
        edges = await self.store.get_all_edges(target_id)
        confirmed_nodes = [n for n in nodes if n.get("status") == "confirmed"]
        return {"nodes": confirmed_nodes, "edges": edges}

    async def get_workspace_graph_snapshot(self, workspace_id: str) -> Dict[str, List[Dict]]:
        """Returns all confirmed nodes and edges across the workspace, deduplicated."""
        nodes = await self.store.get_workspace_nodes(workspace_id)
        edges = await self.store.get_workspace_edges(workspace_id)

        unique_nodes = {}
        for n in nodes:
            if n.get("status") == "confirmed":
                unique_nodes[n["id"]] = n

        unique_edges = {}
        for e in edges:
            key = (e["source_id"], e["target_id"], e["relation_type"])
            unique_edges[key] = e

        return {"nodes": list(unique_nodes.values()), "edges": list(unique_edges.values())}

    async def remove_job(self, job_id: UUID) -> None:
        """Remove a job from tracking, e.g., when its tab is closed."""
        job = self.execution.remove_job(job_id)
        self._output_subscribers.pop(job_id, None)
        session_id = str(job.session_id) if job else None
        await self.store.mark_event_closed(str(job_id), session_id=session_id)
        if job:
            self._notify_job_change(job)

    def subscribe_job_output(self, job_id: UUID, callback: Callable[[str], Coroutine]) -> None:
        """Subscribe a live UI tab to output streaming for a running job."""
        if job_id not in self._output_subscribers:
            self._output_subscribers[job_id] = set()
        self._output_subscribers[job_id].add(callback)

    def unsubscribe_job_output(self, job_id: UUID, callback: Callable[[str], Coroutine]) -> None:
        """Unsubscribe a tab from a job's output stream."""
        if job_id in self._output_subscribers:
            self._output_subscribers[job_id].discard(callback)

    def get_job_buffer(self, job_id: UUID) -> str:
        """Get accumulated stdout/stderr output for an active/running job."""
        chunks = self.execution.get_output_history(job_id)
        if chunks:
            return "".join(chunks)
        log_path = get_action_log_path(str(job_id))
        if os.path.exists(log_path):
            try:
                with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()
            except Exception:
                pass
        return ""

    def append_job_buffer(self, job_id: UUID, chunk: str) -> None:
        """Append an output chunk to in-memory job buffer."""
        self.execution.append_job_buffer(job_id, chunk)

    def register_job(self, job: JobStatus) -> None:
        """Register or update a JobStatus in active job tracking."""
        self.execution.register_job(job)

    def register_action(self, action: ActionRequest) -> None:
        """Register the ActionRequest for a job."""
        self.execution.register_action(action)

    def on_job_status_change(self, callback: Callable[[JobStatus], Any]) -> None:
        """Register a callback for job state changes (started, running, completed, killed)."""
        if callback not in self._job_change_listeners:
            self._job_change_listeners.append(callback)

    def remove_job_status_change(self, callback: Callable[[JobStatus], Any]) -> None:
        """Unregister a job state change callback."""
        if callback in self._job_change_listeners:
            self._job_change_listeners.remove(callback)

    def _notify_job_change(self, job: JobStatus) -> None:
        """Notify all listeners that a job status changed."""
        for cb in list(self._job_change_listeners):
            try:
                res = cb(job)
                if asyncio.iscoroutine(res):
                    asyncio.create_task(res)
            except Exception:
                pass

    def running_session_ids(self) -> list[str]:
        """One session ID per queued or running job, including concurrent jobs."""
        return [
            str(job.session_id)
            for job in self.execution.get_active_jobs()
            if job.status in (JobStatusEnum.RUNNING, JobStatusEnum.QUEUED)
        ]

    def get_active_jobs_count(self, session_id: Optional[str] = None) -> int:
        """Get count of active (running/queued) jobs for a session."""
        return self.execution.get_active_jobs_count(session_id)

    async def get_workspace_running_jobs_count(self, workspace_id: str) -> int:
        """Get count of active (running/queued) jobs for all sessions in a workspace."""
        sessions = await self.store.list_sessions(workspace_id)
        session_ids = {s["id"] for s in sessions}
        return sum(
            1
            for j in self.execution.get_active_jobs()
            if str(j.session_id) in session_ids
            and j.status in (JobStatusEnum.RUNNING, JobStatusEnum.QUEUED)
        )

    def get_session_active_jobs(self, session_id: str) -> List[JobStatus]:
        """Get all active/tracked jobs for a session (running, queued, or recently completed)."""
        return self.execution.get_session_active_jobs(session_id)

    def get_job(self, job_id: UUID) -> Optional[JobStatus]:
        """Fetch JobStatus by UUID from active job registry."""
        return self.execution.get_job(job_id)

    def is_job_closed(self, job_id: str) -> bool:
        """Check if a job has been marked closed by the operator."""
        return self.execution.is_job_closed(job_id)

    async def validate_action(self, action: ActionRequest) -> bool:
        """Validate an action request against registry and store policies."""
        return await self.gateway.validate_action(action)

    async def stop_job(self, job_id: str) -> None:
        """Terminate a running job task via executor."""
        await self.kill_job(UUID(str(job_id)))

    def get_job_action(self, job_id: UUID) -> Optional[ActionRequest]:
        """Get the original ActionRequest for a job."""
        return self.execution.get_job_action(job_id)
