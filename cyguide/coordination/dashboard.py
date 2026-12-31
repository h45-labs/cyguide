"""Personal dashboard coordination service.

Independent of Textual/UI widgets. Persists only safe navigation references
(never targets, tool arguments, or secrets).
"""

from __future__ import annotations

import logging
import re
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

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
