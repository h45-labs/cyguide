"""Translate CyGuide submissions and stream supervised results to Learning Mode."""

from __future__ import annotations

import asyncio
import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from ether import ActionValidationError as ActionValidationError
from ether import ExecutionSession, SupervisedExecutionService
from ether import sanitize_subprocess_env as sanitize_subprocess_env
from ether.schemas.power import ActionRequest, ActionSource

if TYPE_CHECKING:
    from ether.schemas.power import CallerIdentity

# The lockfile still has the pre-identity SDK. Never retry a denied modern request on it.
_HAS_CALLER = "caller" in ActionRequest.model_fields


def local_caller() -> CallerIdentity | None:
    """Bind the local OS user only at the interactive app or CLI entry point."""
    if not _HAS_CALLER:
        return None
    from ether.schemas.power import CallerIdentity

    return CallerIdentity.local_cli()


def power_action(
    *,
    session_id: str,
    tool: str,
    entity_id: str | None,
    tokens: list[str],
    caller: CallerIdentity | None,
    explicit_shell: bool,
) -> ActionRequest:
    """Keep explicit interactive shell text separate from registered tool arguments."""
    if explicit_shell:
        flags = " ".join(tokens)
    else:
        flags = list(tokens) if _HAS_CALLER else shlex.join(tokens)
    return ActionRequest(
        session_id=UUID(session_id),
        tool_name=tool,
        target_entity_id=entity_id,
        params={"flags": flags},
        caller=caller,
        triggered_by=ActionSource.USER,
        is_explicit_shell=explicit_shell,
    )


@dataclass(frozen=True)
class RunResult:
    action_id: UUID
    findings_count: int | None


async def run_learning(
    execution: ExecutionSession,
    *,
    session_id: UUID,
    tool: str,
    target: str,
    tokens: list[str],
    caller: CallerIdentity | None,
    output: asyncio.Queue[str | None],
) -> RunResult:
    """Use the existing supervisor. Cancelling this coroutine cancels the SDK operation."""
    if not _HAS_CALLER:
        # 0.1.4 joins lists before parsing them again and has no synchronous stream API.
        action = ActionRequest(
            session_id=session_id,
            tool_name=tool,
            params={"flags": shlex.join(tokens), "target": target},
            triggered_by=ActionSource.USER,
        )
        job = await execution.dispatch(action=action, on_chunk=output.put)
        task = execution.get_running_task(job)
        if task:
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                await execution.kill_job(job)
                raise
        return RunResult(job, None)

    service = SupervisedExecutionService(
        execution.gateway, execution.store, execution_session=execution, default_caller=caller
    )
    result = await service.execute_tool(
        tool,
        target,
        arguments={"flags": tokens},
        session_id=str(session_id),
        chunk_callback=output.put_nowait,
    )
    if result.get("is_error"):
        code = result.get("code", "EXECUTION_FAILED")
        if code == "SCOPE_BLOCKED":
            raise PermissionError(code)
        raise RuntimeError(code)
    if result.get("status") == "running":
        # The wait deadline is not a completion. Do not orphan a background job.
        await execution.kill_job(UUID(result["action_id"]))
        raise TimeoutError("Learning session wait deadline exceeded")
    if result.get("status") != "completed" or not result.get("phase_outcomes"):
        raise RuntimeError("Missing terminal execution report")
    return RunResult(UUID(result["action_id"]), result["findings_count"])
