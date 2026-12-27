"""InvestigationSession: Core seam defining investigation runtime lifecycles."""

from __future__ import annotations

import shlex
from typing import Any, Dict, List, Optional, Protocol, Tuple, runtime_checkable
from uuid import UUID

from ether.core.session import ExecutionSession
from ether.graph.store import GraphStore
from ether.registry.registry import ToolRegistry
from ether.schemas.power import ActionRequest

from cyguide.pedagogy.explainer import ExplanationTutor


def local_caller():
    """Bind the local OS user only at the interactive app or CLI entry point."""
    if "caller" not in ActionRequest.model_fields:  # Ether 0.1.4
        return None
    from ether.schemas.power import CallerIdentity

    return CallerIdentity.local_cli()


def action_flags(tokens: list[str]) -> list[str] | str:
    """Ether 0.1.4 flattens lists before parsing them again. Quote once for that API."""
    return tokens if "caller" in ActionRequest.model_fields else shlex.join(tokens)


def display_command(tool_name: str, params: dict[str, Any]) -> str:
    """Render current argument vectors and historical text-only events."""
    flags = params.get("flags")
    if isinstance(flags, (list, tuple)):
        return shlex.join([tool_name, *flags])
    raw = (flags or params.get("raw_flags") or "").strip()
    if raw == tool_name or raw.startswith(tool_name + " "):
        return raw
    return f"{tool_name} {raw}".strip()


@runtime_checkable
class InvestigationSession(Protocol):
    """Core seam governing investigation runtime environments (Learning & Power)."""

    session_id: Optional[UUID]
    workspace_id: Optional[UUID]
    store: Optional[GraphStore]
    registry: Optional[ToolRegistry]
    execution: Optional[ExecutionSession]
    explainer: Optional[ExplanationTutor]

    async def extract_structured_findings(
        self,
        store: Optional[GraphStore] = None,
        session_id: Optional[Any] = None,
    ) -> Tuple[str, str]:
        """Format discovered graph findings for UI display and AI context."""
        ...

    def verify_preflight(
        self,
        tool_name: str,
        target: str,
        flags: str = "",
        recipe_idx: Optional[int] = None,
    ) -> Any:
        """Validate tool installation, target semantics, and argument safety before execution."""
        ...

    async def get_graph_snapshot(self, session_id: Optional[str] = None) -> Dict[str, List[Dict]]:
        """Fetch confirmed entity nodes and relational edges for the investigation."""
        ...

    async def get_notes(self, session_id: Optional[str] = None) -> str:
        """Fetch persistent notes for the investigation."""
        ...

    async def save_notes(self, content: str, session_id: Optional[str] = None) -> None:
        """Persist operator notes for the investigation."""
        ...
