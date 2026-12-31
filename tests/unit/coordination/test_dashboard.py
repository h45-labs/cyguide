"""Unit tests for the DashboardService coordination module."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from ether.graph.store import GraphStore

from cyguide.coordination.dashboard import DashboardService, DashboardSnapshot, HomeItem
from cyguide.coordination.workspace_repository import WorkspaceRepository

pytestmark = pytest.mark.fast


def _make_manifest(
    name: str,
    category: str,
    *,
    learning: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        meta=SimpleNamespace(
            name=name,
            category=category,
            one_line_summary=f"{name} summary",
        ),
        modes={"learning": learning},
        learning=None,
    )


class FakeRegistry:
    def __init__(self, tools: dict[str, SimpleNamespace] | None = None) -> None:
        self._tools = tools or {}

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())

    def get_tool(self, name: str) -> dict[str, Any] | None:
        manifest = self._tools.get(name)
        if manifest is None:
            return None
        return {"manifest": manifest}


class FakeWorkspaceRepo:
    def __init__(
        self,
        workspaces: list[dict[str, Any]] | None = None,
        sessions_by_ws: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        self._workspaces = workspaces or []
        self._sessions_by_ws = sessions_by_ws or {}

    async def list_workspaces(self, status_filter: str | None = None) -> list[dict[str, Any]]:
        if status_filter is None:
            return list(self._workspaces)
        return [ws for ws in self._workspaces if ws.get("status") == status_filter]

    async def list_sessions(
        self, workspace_id: str, status_filter: str | None = None
    ) -> list[dict[str, Any]]:
        sessions = self._sessions_by_ws.get(workspace_id, [])
        if status_filter is None:
            return list(sessions)
        return [s for s in sessions if s.get("status") == status_filter]

    async def get_workspace(self, workspace_id: str) -> dict[str, Any] | None:
        return next((ws for ws in self._workspaces if ws["id"] == workspace_id), None)

    async def get_session(self, session_id: str) -> dict[str, Any] | None:
        for sessions in self._sessions_by_ws.values():
            for session in sessions:
                if session["id"] == session_id:
                    return session
        return None


def _make_settings_pair(initial: dict[str, Any] | None = None):
    state: dict[str, Any] = dict(initial or {})

    def get_settings() -> dict[str, Any]:
        return state

    def save_settings(updates: dict[str, Any]) -> None:
        state.update(updates)

    return state, get_settings, save_settings


def test_sidebar_hidden_preserves_settings_key():
    state, get_settings, save_settings = _make_settings_pair()
    service = DashboardService(FakeRegistry(), FakeWorkspaceRepo(), get_settings, save_settings)

    assert service.sidebar_hidden is False

    service.set_sidebar_hidden(True)
    assert state["home_sidebar_hidden"] is True
    assert service.sidebar_hidden is True

    service.set_sidebar_hidden(False)
    assert state["home_sidebar_hidden"] is False
    assert service.sidebar_hidden is False

    state["home_sidebar_hidden"] = "true"
    assert service.sidebar_hidden is False


def test_home_item_when_computes_relative_dynamically(monkeypatch: pytest.MonkeyPatch):
    now = 1_700_000_000.0
    monkeypatch.setattr("cyguide.coordination.dashboard.time.time", lambda: now)

    item = HomeItem(kind="Learn", title="nmap", key="nmap", timestamp=now - 10)
    assert item.when == "just now"

    now += 300
    assert item.when == "5m ago"

    now += 7200
    assert item.when == "2h ago"

    now += 3 * 86400
    assert item.when == "3d ago"


def test_record_rejects_secrets_args_and_invalid_kinds(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("cyguide.coordination.dashboard.time.time", lambda: 1_700_000_000.0)
    state, get_settings, save_settings = _make_settings_pair()
    service = DashboardService(FakeRegistry(), FakeWorkspaceRepo(), get_settings, save_settings)

    invalid_calls = [
        ("Unknown", "nmap"),
        ("", "nmap"),
        ("Learn", ""),
        ("Learn", "   "),
        ("Learn", "nmap -sV 10.0.0.1"),
        ("Learn", "--api-key=secret"),
        ("Learn", "https://example.com?token=abc"),
        ("Learn", "OPENAI_API_KEY=sk-123"),
        ("Learn", "foo/bar"),
        ("Practice", "sess\nid"),
        ("Practice", "x" * 129),
    ]
    for kind, key in invalid_calls:
        service.record(kind, key)

    assert "home_opened" not in state

    service.record("Learn", "nmap")
    service.record("Practice", "550e8400-e29b-41d4-a716-446655440000")
    assert set(state["home_opened"]) == {
        "Learn/nmap",
        "Practice/550e8400-e29b-41d4-a716-446655440000",
    }


def test_record_sanitizes_corrupt_entries(monkeypatch: pytest.MonkeyPatch):
    now = 1_700_000_000.0
    monkeypatch.setattr("cyguide.coordination.dashboard.time.time", lambda: now)

    corrupt_opened = {
        "Learn/valid": now - 50,
        "Learn/future": now + 500,
        "Learn/zero": 0,
        "Learn/negative": -10,
        "Learn/bool_ts": True,
        "Learn/nan": float("nan"),
        "Learn/inf": float("inf"),
        "Learn/str_ts": "12345",
        "Learn/nmap -sV": now - 10,
        "Other/badkind": now - 10,
        "no_slash": now - 10,
        123: now - 10,
    }
    state, get_settings, save_settings = _make_settings_pair({"home_opened": corrupt_opened})
    service = DashboardService(FakeRegistry(), FakeWorkspaceRepo(), get_settings, save_settings)

    service.record("Learn", "dig")
    assert state["home_opened"] == {
        "Learn/valid": now - 50,
        "Learn/dig": now,
    }

    state["home_opened"] = "not-a-dict"
    service.record("Practice", "sess-1")
    assert state["home_opened"] == {"Practice/sess-1": now}


def test_record_caps_100_unique_learn_independent_of_practice(
    monkeypatch: pytest.MonkeyPatch,
):
    now = 1_700_000_000.0
    monkeypatch.setattr("cyguide.coordination.dashboard.time.time", lambda: now)

    state, get_settings, save_settings = _make_settings_pair()
    service = DashboardService(FakeRegistry(), FakeWorkspaceRepo(), get_settings, save_settings)

    service.record("Practice", "sess-keep-1")
    now += 1
    service.record("Practice", "sess-keep-2")

    for i in range(105):
        now += 1
        service.record("Learn", f"tool_{i:03d}")

    opened = state["home_opened"]
    learn_keys = [k for k in opened if k.startswith("Learn/")]
    practice_keys = [k for k in opened if k.startswith("Practice/")]

    assert len(learn_keys) == 100
    assert "Learn/tool_000" not in opened
    assert "Learn/tool_004" not in opened
    assert "Learn/tool_005" in opened
    assert "Learn/tool_104" in opened
    assert practice_keys == ["Practice/sess-keep-1", "Practice/sess-keep-2"]

    # Re-recording an existing Learn tool updates its timestamp without evicting others
    now += 1
    service.record("Learn", "tool_005")
    assert len([k for k in state["home_opened"] if k.startswith("Learn/")]) == 100
    assert state["home_opened"]["Learn/tool_005"] == now


@pytest.mark.asyncio
async def test_snapshot_categories_metrics_filtering_and_ordering(
    monkeypatch: pytest.MonkeyPatch,
):
    now = 1_700_000_000.0
    monkeypatch.setattr("cyguide.coordination.dashboard.time.time", lambda: now)

    registry = FakeRegistry(
        {
            "nmap": _make_manifest("nmap", "Network"),
            "masscan": _make_manifest("masscan", "Network"),
            "gobuster": _make_manifest("gobuster", "Web"),
            "whois": _make_manifest("whois", "Recon"),
            "power_only": _make_manifest("power_only", "Internal", learning=False),
        }
    )

    created_old = datetime.fromtimestamp(now - 3600, tz=UTC).replace(tzinfo=None).isoformat()
    created_new = datetime.fromtimestamp(now - 120, tz=UTC).isoformat()

    repo = FakeWorkspaceRepo(
        workspaces=[
            {"id": "ws-1", "name": "Client A", "status": "ACTIVE"},
            {"id": "ws-2", "name": "Client B", "status": "ACTIVE"},
            {"id": "ws-arch", "name": "Archived WS", "status": "CLOSED"},
        ],
        sessions_by_ws={
            "ws-1": [
                {
                    "id": "sess-opened",
                    "name": "Opened Sess",
                    "status": "ACTIVE",
                    "created_at": created_old,
                },
                {
                    "id": "sess-closed",
                    "name": "Closed Sess",
                    "status": "CLOSED",
                    "created_at": created_new,
                },
            ],
            "ws-2": [
                {
                    "id": "sess-created",
                    "name": "Created Sess",
                    "status": "ACTIVE",
                    "created_at": created_new,
                },
            ],
            "ws-arch": [
                {
                    "id": "sess-in-arch",
                    "name": "Hidden Sess",
                    "status": "ACTIVE",
                    "created_at": created_new,
                },
            ],
        },
    )

    state, get_settings, save_settings = _make_settings_pair(
        {
            "home_opened": {
                "Learn/nmap": now - 60,
                "Learn/stale_removed_tool": now - 30,
                "Learn/power_only": now - 20,
                "Practice/sess-opened": now - 300,
                "Practice/sess-missing": now - 10,
                "Practice/sess-closed": now - 5,
            }
        }
    )
    service = DashboardService(registry, repo, get_settings, save_settings)

    snap = await service.snapshot()
    assert isinstance(snap, DashboardSnapshot)
    assert snap.categories == [("Network", 2), ("Recon", 1), ("Web", 1)]
    assert snap.tools == 4
    assert snap.workspaces == 2
    assert snap.practice_sessions == 2

    assert [(item.kind, item.key, item.activity, item.workspace) for item in snap.recent] == [
        ("Learn", "nmap", "Last opened", ""),
        ("Practice", "sess-created", "Created", "Client B"),
        ("Practice", "sess-opened", "Last opened", "Client A"),
    ]
    assert snap.recent[0].when == "1m ago"
    assert snap.recent[1].when == "2m ago"
    assert snap.recent[2].when == "5m ago"

    # Snapshot must not delete persisted history when filtering stale entries
    assert "Learn/stale_removed_tool" in state["home_opened"]


@pytest.mark.asyncio
async def test_snapshot_isolates_registry_and_repo_errors_without_losing_data(
    monkeypatch: pytest.MonkeyPatch,
):
    now = 1_700_000_000.0
    monkeypatch.setattr("cyguide.coordination.dashboard.time.time", lambda: now)

    class BrokenRegistry:
        def list_tools(self) -> list[str]:
            raise RuntimeError("registry down")

    class BrokenWorkspaces:
        async def list_workspaces(self, status_filter: str | None = None):
            raise RuntimeError("db locked")

    class PartialBrokenWorkspaces(FakeWorkspaceRepo):
        async def list_sessions(self, workspace_id: str, status_filter: str | None = None):
            if workspace_id == "ws-bad":
                raise RuntimeError("corrupt workspace")
            return await super().list_sessions(workspace_id, status_filter)

    created = datetime.fromtimestamp(now - 60, tz=UTC).isoformat()
    initial_opened = {"Learn/nmap": now - 120, "Practice/sess-1": now - 30}
    state, get_settings, save_settings = _make_settings_pair({"home_opened": dict(initial_opened)})

    # 1. Registry fails, repository succeeds
    repo = FakeWorkspaceRepo(
        workspaces=[{"id": "ws-1", "name": "WS", "status": "ACTIVE"}],
        sessions_by_ws={
            "ws-1": [{"id": "sess-1", "name": "S1", "status": "ACTIVE", "created_at": created}]
        },
    )
    svc1 = DashboardService(BrokenRegistry(), repo, get_settings, save_settings)
    snap1 = await svc1.snapshot()
    assert snap1.tools is None
    assert snap1.categories == []
    assert snap1.workspaces == 1
    assert snap1.practice_sessions == 1
    assert [i.key for i in snap1.recent] == ["sess-1"]
    assert state["home_opened"] == initial_opened

    # 2. Repository fails, registry succeeds
    reg = FakeRegistry({"nmap": _make_manifest("nmap", "Network")})
    svc2 = DashboardService(reg, BrokenWorkspaces(), get_settings, save_settings)
    snap2 = await svc2.snapshot()
    assert snap2.tools == 1
    assert snap2.categories == [("Network", 1)]
    assert snap2.workspaces is None
    assert snap2.practice_sessions is None
    assert [i.key for i in snap2.recent] == ["nmap"]
    assert state["home_opened"] == initial_opened

    # 3. Partial session listing failure -> workspaces known, practice_sessions None
    partial_repo = PartialBrokenWorkspaces(
        workspaces=[
            {"id": "ws-1", "name": "WS1", "status": "ACTIVE"},
            {"id": "ws-bad", "name": "WSBad", "status": "ACTIVE"},
        ],
        sessions_by_ws={
            "ws-1": [{"id": "sess-1", "name": "S1", "status": "ACTIVE", "created_at": created}]
        },
    )
    svc3 = DashboardService(reg, partial_repo, get_settings, save_settings)
    snap3 = await svc3.snapshot()
    assert snap3.tools == 1
    assert snap3.workspaces == 2
    assert snap3.practice_sessions is None
    assert {i.key for i in snap3.recent} == {"nmap", "sess-1"}
    assert state["home_opened"] == initial_opened


@pytest.mark.asyncio
async def test_resolve_returns_tool_or_workspace_id_else_none():
    registry = FakeRegistry(
        {
            "nmap": _make_manifest("nmap", "Network"),
            "power_only": _make_manifest("power_only", "Internal", learning=False),
        }
    )
    repo = FakeWorkspaceRepo(
        workspaces=[
            {"id": "ws-active", "name": "Active", "status": "ACTIVE"},
            {"id": "ws-closed", "name": "Closed", "status": "CLOSED"},
        ],
        sessions_by_ws={
            "ws-active": [
                {
                    "id": "sess-active",
                    "name": "S1",
                    "status": "ACTIVE",
                    "workspace_id": "ws-active",
                },
                {
                    "id": "sess-closed",
                    "name": "S2",
                    "status": "CLOSED",
                    "workspace_id": "ws-active",
                },
            ],
            "ws-closed": [
                {
                    "id": "sess-in-closed-ws",
                    "name": "S3",
                    "status": "ACTIVE",
                    "workspace_id": "ws-closed",
                },
            ],
        },
    )
    _, get_settings, save_settings = _make_settings_pair()
    service = DashboardService(registry, repo, get_settings, save_settings)

    assert await service.resolve(HomeItem("Learn", "nmap", "nmap")) == "nmap"
    assert await service.resolve(HomeItem("Learn", "missing", "missing")) is None
    assert await service.resolve(HomeItem("Learn", "power_only", "power_only")) is None
    assert await service.resolve(HomeItem("Practice", "S1", "sess-active")) == "ws-active"
    assert await service.resolve(HomeItem("Practice", "S2", "sess-closed")) is None
    assert await service.resolve(HomeItem("Practice", "S3", "sess-in-closed-ws")) is None
    assert await service.resolve(HomeItem("Practice", "Missing", "missing")) is None
    assert await service.resolve(HomeItem("Invalid", "x", "x")) is None
    assert await service.resolve(None) is None


@pytest.mark.asyncio
async def test_snapshot_and_resolve_with_real_workspace_repository():
    store = GraphStore(":memory:")
    await store.initialize()
    repo = WorkspaceRepository(store)

    try:
        ws_id = await repo.create_workspace("Engagement Alpha")
        sess_id = await repo.create_session(ws_id, "Initial Recon")
        _, get_settings, save_settings = _make_settings_pair()
        service = DashboardService(
            FakeRegistry({"nmap": _make_manifest("nmap", "Network")}),
            repo,
            get_settings,
            save_settings,
        )

        snap = await service.snapshot()
        assert snap.tools == 1
        assert snap.workspaces == 1
        assert snap.practice_sessions == 1
        assert len(snap.recent) == 1
        assert snap.recent[0].kind == "Practice"
        assert snap.recent[0].key == sess_id
        assert snap.recent[0].activity == "Created"

        assert await service.resolve(snap.recent[0]) == ws_id

        await repo.close_session(sess_id)
        snap_after = await service.snapshot()
        assert snap_after.practice_sessions == 0
        assert snap_after.recent == []
        assert await service.resolve(snap.recent[0]) is None
    finally:
        await store.close()


def test_recipe_selection_tracks_name_after_catalogue_changes():
    state, read, save = _make_settings_pair({"home_opened": {"Learn/invalid": 10**500}})
    service = DashboardService(FakeRegistry(), FakeWorkspaceRepo(), read, save)
    service.record("Learn", "example")
    service.remember_recipe("example", "Overview")
    recipes = [SimpleNamespace(name="Other"), SimpleNamespace(name="Overview", flags=["private"])]
    assert service.recipe_index("example", recipes) == 1
    assert service.recipe_index("example", recipes[:1]) is None
    assert state["home_recipes"] == {"example": "Overview"}
    assert "Learn/invalid" not in state["home_opened"]
    service.remember_recipe("example", None)
    assert service.recipe_index("example", recipes) is None


def test_recipe_marks_survive_restart_and_are_scoped_by_tool(tmp_path):
    def dashboard():
        _, read, save = _make_settings_pair({})
        return DashboardService(
            FakeRegistry(), FakeWorkspaceRepo(), read, save, progress_dir=tmp_path
        )

    first = dashboard()
    assert first.completed_recipes("alpha") == frozenset()
    assert first.toggle_recipe_complete("alpha", "Overview")
    assert first.toggle_recipe_complete("alpha", "Reading")
    assert first.completed_recipes("beta") == frozenset()
    second = dashboard()
    assert second.completed_recipes("alpha") == {"Reading", "Overview"}
    assert not second.toggle_recipe_complete("alpha", "Overview")
    assert dashboard().completed_recipes("alpha") == {"Reading"}
    assert (tmp_path / "recipe-progress.json").stat().st_mode & 0o777 == 0o600


def test_broken_recipe_progress_does_not_block_startup_or_get_overwritten(tmp_path):
    path = tmp_path / "recipe-progress.json"
    path.write_text("invalid")
    _, read, save = _make_settings_pair({})
    service = DashboardService(
        FakeRegistry(), FakeWorkspaceRepo(), read, save, progress_dir=tmp_path
    )
    assert not service.completed_recipes("alpha")
    with pytest.raises(ValueError):
        service.toggle_recipe_complete("alpha", "Overview")
    assert path.read_text() == "invalid"
