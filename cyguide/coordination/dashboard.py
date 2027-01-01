"""Personal dashboard coordination service.

Independent of Textual/UI widgets. Persists only safe navigation references
(never targets, tool arguments, or secrets).
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from cyguide.common.recipe_progress import RecipeProgress
from cyguide.coordination.ether.discovery import learning_tools

logger = logging.getLogger(__name__)

_VALID_KINDS = frozenset({"Learn", "Practice"})
_MAX_LEARN_OPENED = 100
_VALID_KEY_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]{0,127}$")
_SETTINGS_SIDEBAR_KEY = "home_sidebar_hidden"
_SETTINGS_OPENED_KEY = "home_opened"


def _relative(timestamp: float) -> str:
    seconds = max(0, int(time.time() - timestamp))
    for unit, interval in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= interval:
            return f"{seconds // interval}{unit} ago"
    return "just now"


def _is_valid_key(key: Any) -> bool:
    return isinstance(key, str) and bool(_VALID_KEY_RE.fullmatch(key))


def _parse_reference(reference: Any) -> tuple[str, str] | None:
    if not isinstance(reference, str) or "/" not in reference:
        return None
    kind, _, key = reference.partition("/")
    if kind not in _VALID_KINDS or not _is_valid_key(key):
        return None
    return kind, key


def _cap_opened(opened: dict[str, float], max_learn: int = _MAX_LEARN_OPENED) -> dict[str, float]:
    learn_entries = [
        (idx, ref, ts) for idx, (ref, ts) in enumerate(opened.items()) if ref.startswith("Learn/")
    ]
    if len(learn_entries) <= max_learn:
        return dict(opened)
    learn_entries.sort(key=lambda entry: (entry[2], entry[0]))
    keep_learn = {ref for _, ref, _ in learn_entries[-max_learn:]}
    return {
        ref: ts for ref, ts in opened.items() if not ref.startswith("Learn/") or ref in keep_learn
    }


def _parse_created_at(value: Any) -> float:
    if not isinstance(value, str) or not value:
        return 0.0
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return 0.0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.timestamp()


@dataclass(frozen=True)
class HomeItem:
    """Recent Learn or Practice destination shown on the personal dashboard."""

    kind: str
    title: str
    key: str
    workspace: str = ""
    activity: str = "Last opened"
    timestamp: float = 0.0

    @property
    def when(self) -> str:
        """Compute relative age dynamically against the current wall clock."""
        return _relative(self.timestamp)


@dataclass(frozen=True)
class DashboardSnapshot:
    """Point-in-time dashboard state with isolated registry and repository metrics."""

    categories: list[tuple[str, int]]
    recent: list[HomeItem]
    tools: int | None
    workspaces: int | None
    practice_sessions: int | None


@dataclass
class PracticeBoardState:
    """3-mode batch selection state machine for the Practice workspace/session board."""

    mode: Literal["NORMAL", "DELETE", "ORGANIZE"] = "NORMAL"
    organize_step: Literal[1, 2] = 1
    selected_workspaces: set[str] = field(default_factory=set)
    selected_sessions: set[str] = field(default_factory=set)

    def enter_delete(self) -> None:
        """Enter DELETE mode and clear any prior selections."""
        self.mode = "DELETE"
        self.organize_step = 1
        self.selected_workspaces.clear()
        self.selected_sessions.clear()

    def enter_organize(self) -> None:
        """Enter ORGANIZE mode at step 1 and clear any prior selections."""
        self.mode = "ORGANIZE"
        self.organize_step = 1
        self.selected_workspaces.clear()
        self.selected_sessions.clear()

    def advance_organize(self) -> bool:
        """Advance from ORGANIZE step 1 to step 2 if at least one session is selected."""
        if self.mode == "ORGANIZE" and self.organize_step == 1 and self.selected_sessions:
            self.organize_step = 2
            return True
        return False

    def cancel(self) -> None:
        """Reset to NORMAL mode and clear all selections."""
        self.mode = "NORMAL"
        self.organize_step = 1
        self.selected_workspaces.clear()
        self.selected_sessions.clear()

    def toggle_workspace(self, workspace_id: str) -> bool:
        """Toggle workspace selection in DELETE mode. Returns True if now selected."""
        if self.mode != "DELETE":
            return False
        if workspace_id in self.selected_workspaces:
            self.selected_workspaces.remove(workspace_id)
            return False
        self.selected_workspaces.add(workspace_id)
        return True

    def toggle_session(self, session_id: str) -> bool:
        """Toggle session selection in DELETE or ORGANIZE step 1. Returns True if now selected."""
        if not (self.mode == "DELETE" or (self.mode == "ORGANIZE" and self.organize_step == 1)):
            return False
        if session_id in self.selected_sessions:
            self.selected_sessions.remove(session_id)
            return False
        self.selected_sessions.add(session_id)
        return True


@dataclass(frozen=True)
class SessionRowSnapshot:
    """Session summary row within a workspace detail snapshot."""

    id: str
    name: str
    status: str
    closed_at: str = ""
    active_jobs: int = 0


@dataclass(frozen=True)
class ActivityItemSnapshot:
    """Recent activity entry within a workspace detail snapshot."""

    id: str
    timestamp: str
    session_name: str
    schema_type: str
    human_readable: str
    finding_json: Any = None


@dataclass(frozen=True)
class WorkspaceDetailSnapshot:
    """Aggregated workspace metadata, session list, stats, and recent activity."""

    workspace_id: str
    name: str
    status: str
    active_count: int
    closed_count: int
    running_jobs_total: int
    hosts_count: int
    services_count: int
    display_sessions: tuple[SessionRowSnapshot, ...]
    recent_activity: tuple[ActivityItemSnapshot, ...]


async def build_workspace_detail_snapshot(
    workspaces: Any,
    power_facade: Any,
    workspace_id: str,
    *,
    session_filter: str = "ACTIVE",
    activity_limit: int = 10,
) -> WorkspaceDetailSnapshot | None:
    """Aggregate workspace metadata, sessions, stats, and recent activity in one coordination call."""
    ws = await workspaces.get_workspace(workspace_id)
    if not ws:
        return None

    all_sessions, ws_stats, activity = await asyncio.gather(
        workspaces.list_sessions(workspace_id),
        workspaces.get_stats(workspace_id=workspace_id),
        workspaces.get_recent_activity(workspace_id, limit=activity_limit),
    )

    active_sessions = [s for s in all_sessions if s.get("status") == "ACTIVE"]
    closed_sessions = [s for s in all_sessions if s.get("status") == "CLOSED"]
    running_jobs_total = sum(power_facade.get_active_jobs_count(s["id"]) for s in all_sessions)
    selected_list = closed_sessions if session_filter == "HISTORY" else active_sessions
    display_sessions = tuple(
        SessionRowSnapshot(
            id=str(s["id"]),
            name=str(s.get("name", "")),
            status=str(s.get("status", "ACTIVE")),
            closed_at=str(s.get("closed_at") or ""),
            active_jobs=int(power_facade.get_active_jobs_count(s["id"])),
        )
        for s in selected_list
    )
    recent_activity = tuple(
        ActivityItemSnapshot(
            id=str(a.get("id", "")),
            timestamp=str(a.get("timestamp") or ""),
            session_name=str(a.get("session_name", "")),
            schema_type=str(a.get("schema_type", "")),
            human_readable=str(a.get("human_readable", "")),
            finding_json=a.get("finding_json"),
        )
        for a in activity
    )

    return WorkspaceDetailSnapshot(
        workspace_id=str(ws.get("id", workspace_id)),
        name=str(ws.get("name", "")),
        status=str(ws.get("status", "ACTIVE")),
        active_count=len(active_sessions),
        closed_count=len(closed_sessions),
        running_jobs_total=int(running_jobs_total),
        hosts_count=int(ws_stats.get("network.host", 0)),
        services_count=int(ws_stats.get("network.service", 0)),
        display_sessions=display_sessions,
        recent_activity=recent_activity,
    )


@dataclass(frozen=True)
class SessionDetailSnapshot:
    """Aggregated session metadata, job counts, and entity breakdown."""

    session_id: str
    name: str
    short_id: str
    status: str
    is_active: bool
    created_at: str
    closed_at: str
    active_jobs_count: int
    closed_jobs_count: int
    total_entities: int
    entity_stats: dict[str, int]


async def build_session_detail_snapshot(
    workspaces: Any,
    power_facade: Any,
    session_id: str,
) -> SessionDetailSnapshot | None:
    """Aggregate session metadata, stats, and job counts in one coordination call."""
    session = await workspaces.get_session(session_id)
    if not session:
        return None

    stats, closed_jobs_count = await asyncio.gather(
        workspaces.get_stats(session_id),
        power_facade.get_closed_events_count(session_id),
    )
    active_jobs_count = int(power_facade.get_active_jobs_count(session_id))
    total_entities = int(stats.get("total", sum(v for k, v in stats.items() if k != "total")))
    entity_stats = {k: int(v) for k, v in stats.items() if k != "total" and v > 0}
    status = str(session.get("status", "ACTIVE"))
    sid = str(session.get("id", session_id))

    return SessionDetailSnapshot(
        session_id=sid,
        name=str(session.get("name", "Untitled Session")),
        short_id=sid[:8],
        status=status,
        is_active=status == "ACTIVE",
        created_at=str(session.get("created_at") or ""),
        closed_at=str(session.get("closed_at") or ""),
        active_jobs_count=active_jobs_count,
        closed_jobs_count=int(closed_jobs_count),
        total_entities=total_entities,
        entity_stats=entity_stats,
    )


@dataclass(frozen=True)
class OrganizeStagedSession:
    """Staged session metadata for ORGANIZE step 2 preview."""

    session_id: str
    name: str
    workspace_name: str
    is_active: bool


@dataclass(frozen=True)
class OrganizePreviewSnapshot:
    """Aggregated ORGANIZE step 2 staged sessions and destination workspace."""

    staged: tuple[OrganizeStagedSession, ...]
    active_count: int
    archived_count: int
    destination_name: str


async def build_organize_preview_snapshot(
    workspaces: Any,
    selected_session_ids: list[str] | set[str],
    dest_workspace_id: str | None = None,
) -> OrganizePreviewSnapshot:
    """Aggregate staged sessions and destination workspace with deduplicated workspace lookups."""
    ws_cache: dict[str, dict[str, Any] | None] = {}

    async def _get_ws(ws_id: str) -> dict[str, Any] | None:
        if not ws_id:
            return None
        if ws_id not in ws_cache:
            ws_cache[ws_id] = await workspaces.get_workspace(ws_id)
        return ws_cache[ws_id]

    staged: list[OrganizeStagedSession] = []
    active_count = 0
    archived_count = 0

    for sid in list(selected_session_ids):
        sess = await workspaces.get_session(sid)
        if not sess:
            continue
        ws = await _get_ws(str(sess.get("workspace_id", "")))
        ws_name = str(ws.get("name", "Unknown")) if ws else "Unknown"
        is_active = sess.get("status") == "ACTIVE"
        if is_active:
            active_count += 1
        else:
            archived_count += 1
        staged.append(
            OrganizeStagedSession(
                session_id=str(sid),
                name=str(sess.get("name", "")),
                workspace_name=ws_name,
                is_active=is_active,
            )
        )

    dest_name = "None"
    if dest_workspace_id:
        dest_ws = await _get_ws(dest_workspace_id)
        if dest_ws:
            dest_name = str(dest_ws.get("name", "None"))

    return OrganizePreviewSnapshot(
        staged=tuple(staged),
        active_count=active_count,
        archived_count=archived_count,
        destination_name=dest_name,
    )


class DashboardService:
    """Resolve personal dashboard state, navigation history, and metrics."""

    def __init__(
        self,
        registry: Any,
        workspaces: Any,
        settings: Callable[[], dict[str, Any]],
        save_settings: Callable[[dict[str, Any]], Any],
        *,
        progress_dir: str | Path | None = None,
    ) -> None:
        self._registry = registry
        self._workspaces = workspaces
        self._settings = settings
        self._save_settings = save_settings
        self._progress = RecipeProgress(progress_dir)

    def completed_recipes(self, tool: str) -> frozenset[str]:
        return self._progress.completed(tool)

    def toggle_recipe_complete(self, tool: str, name: str) -> bool:
        return self._progress.toggle(tool, name)

    def _read_settings(self) -> dict[str, Any]:
        try:
            raw = self._settings()
        except Exception:
            logger.warning("Failed to read dashboard settings")
            return {}
        return raw if isinstance(raw, dict) else {}

    def _opened(self, now: float | None = None) -> dict[str, float]:
        raw = self._read_settings().get(_SETTINGS_OPENED_KEY)
        if not isinstance(raw, dict):
            return {}
        cutoff = time.time() if now is None else now
        validated: dict[str, float] = {}
        for ref, ts in raw.items():
            parsed = _parse_reference(ref)
            if parsed is None:
                continue
            if isinstance(ts, bool) or not isinstance(ts, (int, float)):
                continue
            if not 0 < ts <= cutoff:
                continue
            kind, key = parsed
            validated[f"{kind}/{key}"] = float(ts)
        return validated

    @property
    def sidebar_hidden(self) -> bool:
        """Return whether the dashboard sidebar is hidden in persisted settings."""
        return self._read_settings().get(_SETTINGS_SIDEBAR_KEY) is True

    def set_sidebar_hidden(self, hidden: bool) -> None:
        """Persist dashboard sidebar visibility."""
        self._save_settings({_SETTINGS_SIDEBAR_KEY: bool(hidden)})

    def record(self, kind: str, key: str) -> None:
        """Record a safe Learn or Practice destination opening without targets or args."""
        if kind not in _VALID_KINDS or not _is_valid_key(key):
            return
        now = time.time()
        opened = self._opened(now=now)
        reference = f"{kind}/{key}"
        opened.pop(reference, None)
        opened[reference] = now
        self._save_settings({_SETTINGS_OPENED_KEY: _cap_opened(opened)})

    def remember_recipe(self, tool: str, name: str | None) -> None:
        """Keep a catalogue selection only while its tool is in Learn history."""
        opened = self._opened()
        if f"Learn/{tool}" not in opened:
            return
        saved = self._read_settings().get("home_recipes")
        choices = (
            {
                key: value
                for key, value in saved.items()
                if f"Learn/{key}" in opened and isinstance(value, str)
            }
            if isinstance(saved, dict)
            else {}
        )
        if name:
            choices[tool] = name
        else:
            choices.pop(tool, None)
        self._save_settings({"home_recipes": choices})

    def recipe_index(self, tool: str, recipes: list[Any]) -> int | None:
        saved = self._read_settings().get("home_recipes")
        if not isinstance(saved, dict) or f"Learn/{tool}" not in self._opened():
            return None
        return next((i for i, recipe in enumerate(recipes) if recipe.name == saved.get(tool)), None)

    async def snapshot(self) -> DashboardSnapshot:
        """Collect single-pass categories, metrics, and recent items with error isolation."""
        now = time.time()
        opened = self._opened(now=now)
        recent_items: list[HomeItem] = []

        categories: list[tuple[str, int]] = []
        tools_count: int | None = None
        try:
            if self._registry is None:
                raise RuntimeError("Registry unavailable")
            category_counts: Counter[str] = Counter()
            total_tools = 0
            for name, manifest in learning_tools(self._registry, ""):
                total_tools += 1
                category = (
                    getattr(getattr(manifest, "meta", None), "category", None) or "Uncategorized"
                )
                category_counts[str(category)] += 1
                stamp = opened.get(f"Learn/{name}")
                if stamp is not None:
                    recent_items.append(
                        HomeItem(
                            kind="Learn",
                            title=name,
                            key=name,
                            activity="Last opened",
                            timestamp=stamp,
                        )
                    )
            tools_count = total_tools
            categories = sorted(
                category_counts.items(),
                key=lambda pair: (-pair[1], pair[0]),
            )
        except Exception:
            logger.warning("Dashboard registry snapshot failed")
            categories = []
            tools_count = None

        workspaces_count: int | None = None
        practice_sessions_count: int | None = None
        try:
            if self._workspaces is None:
                raise RuntimeError("Workspace repository unavailable")
            active_workspaces = await self._workspaces.list_workspaces("ACTIVE")
            active_workspaces = [
                ws for ws in active_workspaces if ws.get("status", "ACTIVE") == "ACTIVE"
            ]
            workspaces_count = len(active_workspaces)
            total_sessions = 0
            sessions_failed = False
            for workspace in active_workspaces:
                ws_id = workspace["id"]
                ws_name = workspace.get("name", "")
                try:
                    sessions = await self._workspaces.list_sessions(ws_id, "ACTIVE")
                except Exception:
                    logger.warning(
                        "Dashboard session listing failed for workspace %s",
                        ws_id,
                    )
                    sessions_failed = True
                    continue
                for session in sessions:
                    if session.get("status", "ACTIVE") != "ACTIVE":
                        continue
                    total_sessions += 1
                    sess_id = session["id"]
                    stamp = opened.get(f"Practice/{sess_id}")
                    if stamp is not None:
                        activity = "Last opened"
                    else:
                        activity = "Created"
                        stamp = _parse_created_at(session.get("created_at"))
                    recent_items.append(
                        HomeItem(
                            kind="Practice",
                            title=session.get("name", ""),
                            key=sess_id,
                            workspace=ws_name,
                            activity=activity,
                            timestamp=stamp,
                        )
                    )
            practice_sessions_count = None if sessions_failed else total_sessions
        except Exception:
            logger.warning("Dashboard workspace snapshot failed")
            workspaces_count = None
            practice_sessions_count = None

        recent_items.sort(key=lambda item: item.timestamp, reverse=True)
        return DashboardSnapshot(
            categories=categories,
            recent=recent_items,
            tools=tools_count,
            workspaces=workspaces_count,
            practice_sessions=practice_sessions_count,
        )

    async def resolve(self, item: Any) -> str | None:
        """Resolve a HomeItem to a workspace ID (Practice) or tool name (Learn), else None."""
        kind = getattr(item, "kind", None)
        key = getattr(item, "key", None)
        if kind not in _VALID_KINDS or not _is_valid_key(key):
            return None

        if kind == "Learn":
            try:
                if self._registry is None:
                    return None
                if any(name == key for name, _ in learning_tools(self._registry, "")):
                    return key
            except Exception:
                logger.warning("Failed to resolve Learn item %s", key)
            return None

        try:
            if self._workspaces is None:
                return None
            session = await self._workspaces.get_session(key)
            if session is None:
                opened = self._opened()
                if opened.pop(f"Practice/{key}", None) is not None:
                    self._save_settings({_SETTINGS_OPENED_KEY: opened})
                return None
            if session.get("status") != "ACTIVE":
                return None
            workspace_id = session.get("workspace_id")
            if not workspace_id:
                return None
            workspace = await self._workspaces.get_workspace(workspace_id)
            if not workspace or workspace.get("status") != "ACTIVE":
                return None
            return str(workspace["id"])
        except Exception:
            logger.warning("Failed to resolve Practice item %s", key)
            return None
