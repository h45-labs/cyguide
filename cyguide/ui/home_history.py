"""Personal Home destinations. Never persist targets, tool arguments or lesson bodies."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from time import time
from typing import TYPE_CHECKING

from cyguide.coordination.ether.discovery import get_learning_recipes, learning_tools

if TYPE_CHECKING:
    from cyguide.app import CyGuideApp


@dataclass(frozen=True)
class HomeItem:
    kind: str
    title: str
    key: str
    when: str
    workspace: str = ""
    activity: str = "Last opened"


def _relative(timestamp: float) -> str:
    seconds = max(0, int(time() - timestamp))
    for unit, interval in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= interval:
            return f"{seconds // interval}{unit} ago"
    return "just now"


class HomeHistory:
    """Resolve personal navigation references against the current registry and store."""

    def __init__(self, app: CyGuideApp):
        self.app = app
        self.show_tools = False

    @property
    def sidebar_hidden(self) -> bool:
        return self.app.settings.get("home_sidebar_hidden") is True

    def set_sidebar_hidden(self, hidden: bool) -> None:
        self.app.save_settings({"home_sidebar_hidden": hidden})

    def recipes(self) -> list[tuple[str, int]]:
        tools: Counter[str] = Counter()
        counts: Counter[str] = Counter()
        for _, manifest in learning_tools(self.app.registry, ""):
            tools[manifest.meta.category] += 1
            count = len(get_learning_recipes(manifest))
            if count:
                counts[manifest.meta.category] += count
        self.show_tools = not counts
        return (counts or tools).most_common()

    def _opened(self) -> dict[str, float]:
        raw = self.app.settings.get("home_opened")
        if not isinstance(raw, dict):
            return {}
        now = time()
        return {k: v for k, v in raw.items() if isinstance(v, (float, int)) and 0 < v <= now}

    def record(self, kind: str, key: str) -> None:
        opened = self._opened()
        reference = f"{kind}/{key}"
        opened.pop(reference, None)
        opened[reference] = time()
        self.app.save_settings({"home_opened": dict(list(opened.items())[-100:])})

    async def recent(self) -> list[HomeItem]:
        opened = self._opened()
        items = []
        for name, _ in learning_tools(self.app.registry, ""):
            stamp = opened.get(f"Learn/{name}")
            if stamp:
                items.append((stamp, HomeItem("Learn", name, name, _relative(stamp))))
        repo = self.app.workspaces
        for workspace in await repo.list_workspaces("ACTIVE"):
            for session in await repo.list_sessions(workspace["id"], "ACTIVE"):
                key = session["id"]
                stamp = opened.get(f"Practice/{key}")
                activity = "Last opened" if stamp else "Created"
                if not stamp:
                    # Sessions created before Home shipped have no last-opened timestamp.
                    stamp = (
                        datetime.fromisoformat(session["created_at"])
                        .replace(tzinfo=UTC)
                        .timestamp()
                    )
                items.append(
                    (
                        stamp,
                        HomeItem(
                            "Practice",
                            session["name"],
                            key,
                            _relative(stamp),
                            workspace["name"],
                            activity,
                        ),
                    )
                )
        items.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in items]

    async def resume(self, item: HomeItem) -> bool:
        app = self.app
        if item.kind == "Learn":
            if not any(name == item.key for name, _ in learning_tools(app.registry, "")):
                return False
            app.learning_mode_tool = item.key
            app.switch_screen("learning_mode")
            return True

        session = await app.workspaces.get_session(item.key)
        if not session or session["status"] != "ACTIVE":
            return False
        workspace = await app.workspaces.get_workspace(session["workspace_id"])
        if (
            not workspace
            or workspace["status"] != "ACTIVE"
            or app.screen is not app.get_screen("home")
        ):
            return False
        app.selected_workspace_id = workspace["id"]
        app.selected_session_id = session["id"]
        app.switch_screen("power_mode")
        return True
