"""Unit and rendered tests for shared pane widgets and Home/Practice reuse."""

from __future__ import annotations

import pytest
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label, ListView, Static

from cyguide.ui.styles import STYLESHEET_PATHS
from cyguide.ui.widgets.panes import (
    DashboardRow,
    PaneEmptyState,
    PaneHeader,
    PaneStatusItem,
    ScreenHeader,
    SearchWell,
    SidebarBrand,
)

pytestmark = [pytest.mark.fast, pytest.mark.asyncio]


class _PaneHostApp(App[None]):
    CSS_PATH = STYLESHEET_PATHS
    CSS = "#narrow_box { width: 28; height: 16; }"

    def compose(self) -> ComposeResult:
        with Vertical(id="narrow_box"):
            yield PaneHeader(
                "◆ SESSIONS",
                id="test_header",
                title_id="test_header_title",
                badge="[Active: 2]",
                badge_id="test_header_badge",
            )
            with ListView(id="test_list"):
                yield DashboardRow(
                    "▸  Plain Workspace",
                    id="row_no_meta",
                )
                yield DashboardRow(
                    "●  ExtremelyLongSessionNameThatWouldOtherwiseCrowdOutCounts",
                    "(3 running)",
                    id="row_with_meta",
                )
                yield PaneStatusItem(
                    "No active sessions · [Ctrl+S]",
                    id="row_status",
                )
            yield PaneEmptyState(
                "No active sessions in this workspace",
                "Press [Ctrl+S] to create a session.",
            )


async def test_pane_header_preserves_classes_and_queries():
    app = _PaneHostApp()
    async with app.run_test(size=(60, 20)):
        header = app.query_one("#test_header", PaneHeader)
        assert header.has_class("pane_header")
        title = header.query_one("#test_header_title", Label)
        assert title.has_class("pane_title")
        assert isinstance(title, Static)
        assert "SESSIONS" in str(title.render())

        badge = header.query_one("#test_header_badge", Label)
        assert "Active: 2" in str(badge.render())

        title.update(Text("◆ ARCHIVED SESSIONS"))
        badge.update("[History: 0]")
        assert "ARCHIVED SESSIONS" in str(title.render())
        assert "History: 0" in str(badge.render())


async def test_dashboard_row_hides_empty_meta_and_protects_meta():
    app = _PaneHostApp()
    async with app.run_test(size=(60, 20)):
        row_no_meta = app.query_one("#row_no_meta", DashboardRow)
        assert row_no_meta.has_class("dashboard_row")
        assert "Plain Workspace" in str(row_no_meta.query_one(Static).render())

        row_with_meta = app.query_one("#row_with_meta", DashboardRow)
        meta = row_with_meta.query_one(".dashboard_meta", Static)
        assert "(3 running)" in str(meta.render())
        assert meta.region.width == len("(3 running)")
        assert meta.region.right <= row_with_meta.region.right

        # Clearing metadata returns its columns to the name.
        row_with_meta.update_content("●  ShortName", "")
        assert not meta.display
        assert "ShortName" in str(row_with_meta.query_one(Static).render())


async def test_pane_status_and_empty_state_render_meaningful_feedback():
    app = _PaneHostApp()
    async with app.run_test(size=(60, 20)):
        status_row = app.query_one("#row_status", PaneStatusItem)
        assert status_row.disabled is True
        assert "Ctrl+S" in str(status_row.query_one(Static).render())

        empty = app.query_one(PaneEmptyState)
        assert empty.has_class("session_empty_card")
        assert "No active sessions" in str(empty.query_one(".session_empty_title", Label).render())
        assert "Ctrl+S" in str(empty.query_one(".session_empty_hint", Label).render())


class _PrimitivesHostApp(App[None]):
    CSS_PATH = STYLESHEET_PATHS

    def compose(self) -> ComposeResult:
        yield ScreenHeader(
            Label("Header", id="test_screen_header_label", markup=False),
            id="test_screen_header",
        )
        yield SidebarBrand("CyGuide", id="test_sidebar_brand")
        yield SearchWell(
            placeholder="Search tools",
            hint="Ctrl+U clear",
            id="test_search_well",
        )
        yield Vertical(id="test_surface_pane", classes="surface-pane")


class _SearchWellNoHintApp(App[None]):
    CSS_PATH = STYLESHEET_PATHS

    def compose(self) -> ComposeResult:
        yield SearchWell(
            label="FIND",
            placeholder="No hint",
            input_id="test_search_input_no_hint",
            id="test_search_well_no_hint",
        )


async def test_screen_header_sidebar_brand_and_search_well_primitives():
    app = _PrimitivesHostApp()
    async with app.run_test(size=(60, 20)):
        header = app.query_one("#test_screen_header", ScreenHeader)
        assert header.has_class("screen-header")
        assert header.styles.border_bottom[0] == "solid"
        assert header.styles.border_left[0] in ("", "none")
        assert header.region.height == 3

        brand = app.query_one("#test_sidebar_brand", SidebarBrand)
        assert brand.has_class("sidebar-brand")
        assert brand.styles.border_bottom[0] == "solid"
        assert brand.region.height == 3

        well = app.query_one("#test_search_well", SearchWell)
        assert well.has_class("search-well")
        assert well.region.height == 1
        assert well.styles.border_left[0] == "wide"
        surface_pane = app.query_one("#test_surface_pane", Vertical)
        assert surface_pane.styles.border_left[0] == "wide"
        label = well.query_one("#search_label", Label)
        assert label.has_class("search-well-label")
        search_input = well.query_one("#search_input", Input)
        assert search_input.has_class("search-well-input")
        assert search_input.select_on_focus is False
        hint = well.query_one("#search_hint", Label)
        assert hint.has_class("search-well-hint")
        assert "Ctrl+U clear" in str(hint.render())

    no_hint_app = _SearchWellNoHintApp()
    async with no_hint_app.run_test(size=(60, 20)):
        no_hint_well = no_hint_app.query_one("#test_search_well_no_hint", SearchWell)
        assert no_hint_well.query_one("#test_search_input_no_hint", Input)
        assert not no_hint_well.query("#search_hint")


async def test_home_unboxed_metrics_and_action_priority(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from cyguide.app import CyGuideApp

    entries = {
        "nmap": {
            "manifest": SimpleNamespace(
                meta=SimpleNamespace(
                    name="nmap",
                    binary="nmap",
                    category="Network Reconnaissance With A Very Long Category Name",
                    description="",
                    one_line_summary="Scanner",
                    theory="",
                ),
                input={},
                output={},
            )
        }
    }
    registry = SimpleNamespace(
        list_tools=lambda: ["nmap"],
        get_tool=entries.get,
        get_tool_summary=lambda name, include_profiles: {"binary": name, "installed": False},
    )
    monkeypatch.setattr("cyguide.app.load_registry", lambda tools_dir: registry)

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(132, 42)) as pilot:
        home = app.screen
        # No redundant metric grid; one unboxed line in header at wide sizes.
        assert not home.query("#home_metrics_grid")
        assert home.query_one("#home_header_metrics").display is True
        assert home.query_one("#home_metrics_inline").display is False
        assert "1 tool" in str(home.query_one("#home_header_metrics", Static).render())

        # The embeddable app has no curriculum unless its caller supplies one.
        assert not home.query("#home_courses_btn, #nav_courses_item")
        await pilot.press("c")
        assert app.screen is home

        # Empty Home: Learn is primary, Resume is hidden, Practice/Browse are secondary.
        learn_btn = home.query_one("#home_learn_btn", Button)
        resume_btn = home.query_one("#home_resume_btn", Button)
        practice_btn = home.query_one("#home_practice_btn", Button)
        browse_btn = home.query_one("#home_browse_all_btn", Button)
        assert learn_btn.has_class("action-primary")
        assert not learn_btn.has_class("action-secondary")
        assert not resume_btn.display
        assert practice_btn.has_class("action-secondary")
        assert browse_btn.has_class("action-secondary")

        # Long category name must not crowd out count in DashboardRow.
        recipe_row = home.query_one("#home_recipes_list ListItem", DashboardRow)
        count_meta = recipe_row.query_one(".dashboard_meta", Static)
        assert str(count_meta.render()) == "1"
        assert count_meta.region.width >= 1

        # Narrow size 40x16 switches metrics to inline unboxed line.
        await pilot.resize_terminal(40, 16)
        await pilot.pause()
        assert home.query_one("#home_header_metrics").display is False
        assert home.query_one("#home_metrics_inline").display is True
        assert "1 tool" in str(home.query_one("#home_metrics_inline", Static).render())

        # Populated Home: Resume becomes primary and Learn becomes secondary.
        await pilot.resize_terminal(132, 42)
        ws_id = await app.workspaces.create_workspace("Target Lab")
        await app.workspaces.create_session(ws_id, "LongSessionNameForHomeTesting")
        await pilot.press("p", "escape")
        await pilot.pause()

        assert resume_btn.display is True
        assert resume_btn.has_class("action-primary")
        assert learn_btn.has_class("action-secondary")
        assert not learn_btn.has_class("action-primary")


async def test_practice_panes_long_names_empty_states_and_keyboard(tmp_path):
    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(120, 36)) as pilot:
        await pilot.press("p")
        await pilot.pause()

        dash = app.screen
        ws_list = dash.query_one("#workspace_list", ListView)
        sess_list = dash.query_one("#session_list", ListView)
        act_list = dash.query_one("#activity_list", ListView)

        # Shared PaneHeader preserved with IDs and classes.
        sessions_title = dash.query_one("#sessions_pane_title", Label)
        assert sessions_title.has_class("pane_title")
        assert "ACTIVE SESSIONS" in str(sessions_title.render())

        # Empty workspace shows meaningful empty states for sessions, details, and activity.
        assert isinstance(sess_list.children[0], PaneStatusItem)
        assert sess_list.children[0].id == "empty_sess_placeholder"
        assert dash.query_one("#session_details_content .session_empty_card", PaneEmptyState)
        assert isinstance(act_list.children[0], PaneStatusItem)
        assert act_list.children[0].id == "empty_activity_placeholder"

        # Now populate a long-named workspace and session and refresh Practice.
        ws_id = await app.workspaces.create_workspace(
            "ExtremelyLongWorkspaceNameForTruncationVerification"
        )
        await app.workspaces.create_session(
            ws_id, "ExtremelyLongSessionNameThatMustNotCrowdOutStatusOrDate"
        )
        await dash.refresh_workspaces()
        await dash.show_workspace_details(ws_id)
        await pilot.pause()

        # Primary action class on active Practice launch button.
        enter_btn = dash.query_one(".enter_session_btn", Button)
        assert enter_btn.has_class("action-primary")

        # Keyboard navigation between workspace_list and session_list.
        ws_list.focus()
        await pilot.pause()
        await pilot.press("right")
        await pilot.pause()
        assert sess_list.has_focus

        # Archive session to verify archived meta date and button classes.
        await pilot.press("c")
        await pilot.pause()
        # Switch to history view to inspect archived session row and actions.
        await pilot.press("h")
        await pilot.pause()
        sess_row = sess_list.children[0]
        assert isinstance(sess_row, DashboardRow)
        date_meta = sess_row.query_one(".dashboard_meta", Static)
        assert date_meta.region.width > 0
        assert dash.query_one("#reopen_session_btn", Button).has_class("action-primary")
        assert dash.query_one("#view_audit_btn", Button).has_class("action-secondary")

        await pilot.resize_terminal(80, 24)
        from textual.geometry import Region

        assert date_meta.region.right <= sess_row.region.right
        audit = dash.query_one("#view_audit_btn", Button)
        reopen = dash.query_one("#reopen_session_btn", Button)
        audit.focus()
        await pilot.press("right", "right")
        assert reopen.has_focus
        await pilot.press("left", "left")
        assert audit.has_focus
        for button in (audit, reopen):
            assert dash.query_one(".archived_actions_row").region.contains_region(button.region)
            bounds = Region(0, 0, button.region.width, button.region.height)
            assert str(button.label) in button.render_lines(bounds)[1].text


async def test_practice_pane_bounds_and_visible_content_on_resize(tmp_path):
    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("p")
        dash = app.screen
        await app.workspaces.create_session(dash.selected_ws_id, "Lab ] notes")
        await dash.refresh_session_list()
        await dash.apply_tool_health({"example": {"healthy": False, "message": "Missing [PATH]"}})
        await pilot.press("right")

        panes = (
            "#workspace_sidebar",
            "#ws_header",
            "#session_sidebar",
            "#session_details_area",
            "#activity_container",
        )
        compact = [
            (0, 0, 19, 23),
            (20, 0, 60, 2),
            (20, 2, 24, 13),
            (44, 2, 36, 13),
            (20, 15, 60, 8),
        ]
        wide = [(0, 0, 33, 41), (34, 0, 98, 2), (34, 2, 39, 31), (73, 2, 59, 31), (34, 33, 98, 8)]
        for size, expected in [((80, 24), compact), ((132, 42), wide), ((80, 24), compact)]:
            await pilot.resize_terminal(*size)
            await pilot.pause()
            assert [tuple(dash.query_one(pane).region) for pane in panes] == expected
            lines = [line.text for line in dash._compositor.render_strips()]
            assert "WORKSPACES" in lines[0] and "Default Project" in lines[0]
            assert "1 active · 0 archived" in lines[0]
            assert lines[2].index("SESSION OVERVIEW") == expected[3][0] + 2
            activity_x = expected[4][0] + 1
            assert lines[expected[4][1] + 1].index("LIVE TELEMETRY") == activity_x
            assert next(line for line in lines if "Session created" in line)[activity_x].isdigit()
            assert any("Lab ] notes" in line and "Session created" in line for line in lines)
            for label in ("[PATH]", "DISCOVERED ENTITIES", "C Archive", "Enter Power"):
                assert any(label in line for line in lines)
            assert not any("Enter Open" in line for line in lines)
            assert not dash.query("#session_stat_entities_val")
            assert not dash.query("#entities_label")
            assert dash.query_one("#session_stat_active_val", Label)
            assert dash.query_one("#session_stat_closed_val", Label)
            assert "0 total" in str(dash.query_one("#session_graph_total_badge", Label).render())
            if size == (132, 42):
                assert "0 hosts · 0 services · 0 running" in lines[0]
                assert any("ACTIVE JOBS" in line and "CLOSED TABS" in line for line in lines)
            else:
                assert any("JOBS" in line and "CLOSED" in line for line in lines)


async def test_practice_live_activity_uses_selected_workspace(tmp_path):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("p")
        dash = app.screen
        workspace = dash.selected_ws_id
        session = await app.workspaces.create_session(workspace, "Local notes")
        await dash.refresh_session_list()
        await pilot.press("right")
        assert dash.selected_session_id == session
        stats = AsyncMock(wraps=app.workspaces.get_stats)
        app.workspaces.get_stats = stats
        finding = SimpleNamespace(schema_type="system.event")
        await dash.handle_findings_batch(session, [finding])
        await dash._metrics_debounce_task
        await dash._sess_debounce_task
        stats.assert_any_await(workspace_id=workspace)
        await pilot.pause()
        assert any(
            "Local notes" in line.text and "Discovered system.event" in line.text
            for line in dash._compositor.render_strips()
        )


async def test_practice_discovered_entities_layout_and_incremental_refresh(tmp_path, monkeypatch):
    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(118, 35)) as pilot:
        await pilot.press("p")
        dash = app.screen
        ws_id = dash.selected_ws_id
        sess_id = await app.workspaces.create_session(ws_id, "Scan Session")

        current_stats = {
            "total": 163,
            "network.host": 1,
            "network.service": 3,
            "web.endpoint": 1,
            "domain.info": 1,
            "dns.record": 157,
        }

        async def fake_get_stats(session_id=None, workspace_id=None):
            if workspace_id is not None:
                return {"network.host": 12, "network.service": 23}
            return dict(current_stats)

        monkeypatch.setattr(app.workspaces, "get_stats", fake_get_stats)
        await dash.refresh_workspaces()
        await dash.refresh_session_list()
        await pilot.press("right")
        await pilot.pause()

        assert dash.selected_session_id == sess_id
        assert not dash.query(".entity_bar")
        assert not dash.query("#session_stat_entities_val")
        assert dash.query_one("#session_stat_active_val", Label)
        assert dash.query_one("#session_stat_closed_val", Label)
        assert "163 total" in str(dash.query_one("#session_graph_total_badge", Label).render())

        rows = list(dash.query(".entity_stat_row"))
        assert len(rows) == 5
        lines = [line.text for line in dash._compositor.render_strips()]
        assert any("DNS Records" in line and "157" in line for line in lines)
        assert any("Enter Power" in line for line in lines)
        for row in rows:
            badge = row.query_one(".entity_stat_badge", Static)
            assert badge.region.right == row.region.right

        title_widget = dash.query_one("#session_title_text", Label)

        # Incremental refresh updates counts in place without remounting the skeleton.
        current_stats = {"total": 5, "network.host": 4, "network.service": 1}
        await dash.show_workspace_details(ws_id)
        await dash.show_session_details(sess_id, force=True)
        await pilot.pause()

        assert dash.query_one("#session_title_text", Label) is title_widget
        assert "5 total" in str(dash.query_one("#session_graph_total_badge", Label).render())
        assert "12 hosts" in str(dash.query_one("#metric_hosts", Static).render())
        assert "23 services" in str(dash.query_one("#metric_services", Static).render())
        assert "4" in str(dash.query(".entity_stat_badge").first(Static).render())


async def test_practice_sidebar_drag_and_divider_joins(tmp_path):
    from cyguide.app import CyGuideApp

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(132, 42)) as pilot:
        await pilot.press("p")
        screen = app.screen
        handle = screen.query_one("#workspace_resizer")
        sidebar = screen.query_one("#workspace_sidebar")
        start = handle.region.x
        await pilot.mouse_down(handle, offset=(0, 5))
        await pilot.hover(offset=(start + 6, 5))
        await pilot.mouse_up(offset=(start + 6, 5))
        await pilot.pause()
        assert sidebar.size.width == start + 6
        await pilot.press("ctrl+[")
        assert sidebar.size.width == start + 2
        await pilot.press("ctrl+]")
        assert sidebar.size.width == start + 6

        for width, height in [(132, 42), (80, 24), (132, 42)]:
            await pilot.resize_terminal(width, height)
            await pilot.pause()
            strips = screen._compositor.render_strips()
            lines = [line.text for line in strips]
            x = handle.region.x
            # The divider occupies a full cell, including the space below the stroke.
            for column in (1, x + 2, width - 1):
                cell = next(iter(strips[1].crop(column, column + 1)))
                assert cell.style.bgcolor == sidebar.styles.background.rich_color
            split = screen.query_one("#session_details_area").region.x
            activity = screen.query_one("#activity_container").region.y
            assert x == (23 if width == 80 else start + 6)
            assert lines[1] == "─" * x + "┼" + "─" * (split - x - 1) + "┬" + "─" * (
                width - split - 1
            )
            assert lines[activity][x:] == "├" + "─" * (split - x - 1) + "┴" + "─" * (
                width - split - 1
            )
            assert all(
                line[x] == "│" for y, line in enumerate(lines[:-1]) if y not in (1, activity)
            )
        await pilot.press("ctrl+b")
        assert not sidebar.display and not handle.display
        await pilot.press("ctrl+b")
        assert sidebar.display and handle.region.x == start + 6


async def test_practice_dashboard_applies_responsive_width_before_first_async_render(
    tmp_path, monkeypatch
):
    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.dashboard import DashboardScreen

    observed_before_async: list[tuple[int, frozenset[str]]] = []
    orig_refresh = DashboardScreen.refresh_workspaces

    async def spy_refresh(self):
        sb = self.query_one("#workspace_sidebar")
        mgr = self.query_one("#workspace_manager")
        observed_before_async.append((int(sb.styles.width.value), frozenset(mgr.classes)))
        return await orig_refresh(self)

    monkeypatch.setattr(DashboardScreen, "refresh_workspaces", spy_refresh)

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(90, 35)) as pilot:
        await pilot.press("p")
        await pilot.pause()
        dash = app.screen
        assert isinstance(dash, DashboardScreen)
        assert observed_before_async[0][0] == 19
        assert {"compact", "narrow", "compact_metrics"}.issubset(observed_before_async[0][1])
        assert dash.query_one("#workspace_sidebar").region.width == 19

        # Resizing while away updates layout immediately on resume before async refresh.
        await pilot.press("escape")
        await pilot.resize_terminal(132, 42)
        await pilot.press("p")
        await pilot.pause()
        assert observed_before_async[-1][0] == 33
        assert not ({"compact", "narrow", "compact_metrics"} & observed_before_async[-1][1])
        assert dash.query_one("#workspace_sidebar").region.width == 33

    pref_app = CyGuideApp(data_dir=tmp_path / "pref", chooser_enabled=True)
    pref_app.preferences.update({"practice_sidebar_width": 27})
    pref_app.settings = pref_app.preferences.all()
    observed_before_async.clear()
    async with pref_app.run_test(size=(100, 35)) as pilot:
        await pilot.press("p")
        await pilot.pause()
        assert observed_before_async[0][0] == 27
        assert pref_app.screen.query_one("#workspace_sidebar").region.width == 27


@pytest.mark.asyncio
async def test_practice_dashboard_minimum_size_and_recovery(tmp_path):
    from textual.widgets import Label

    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.dashboard import DashboardScreen
    from cyguide.ui.screens.home import HomeScreen

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(40, 16)) as pilot:
        await pilot.press("p")
        await pilot.pause()
        dash = app.screen
        assert isinstance(dash, DashboardScreen)
        assert dash.has_class("too-small")
        min_msg = dash.query_one("#practice_minimum", Label)
        assert min_msg.display is True
        rendered = str(min_msg.render())
        assert "80 × 24" in rendered
        assert "Esc" in rendered
        assert dash.query_one("#workspace_manager").display is False

        # Esc returns to Home when too small.
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, HomeScreen)

        # Re-enter Practice, then resize to 80x24 -> restores layout and focus.
        await pilot.press("p")
        await pilot.pause()
        assert app.screen.has_class("too-small")
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        dash = app.screen
        assert isinstance(dash, DashboardScreen)
        assert not dash.has_class("too-small")
        assert dash.query_one("#practice_minimum").display is False
        assert dash.query_one("#workspace_manager").display is True
        assert dash.focused is not None

        # Boundary checks: 79x24 and 80x23 both enter too-small, 80x24 recovers.
        for bad_size in [(79, 24), (80, 23)]:
            await pilot.resize_terminal(*bad_size)
            await pilot.pause()
            assert dash.has_class("too-small")
            assert dash.query_one("#workspace_manager").display is False
            await pilot.resize_terminal(80, 24)
            await pilot.pause()
            assert not dash.has_class("too-small")
            assert dash.query_one("#workspace_manager").display is True
            assert dash.focused is not None


@pytest.mark.asyncio
async def test_practice_empty_state_wraps_without_clipping(tmp_path):
    from textual.widgets import Label, Static

    from cyguide.app import CyGuideApp
    from cyguide.ui.screens.dashboard import DashboardScreen

    app = CyGuideApp(data_dir=tmp_path, chooser_enabled=True)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("p")
        await pilot.pause()
        dash = app.screen
        assert isinstance(dash, DashboardScreen)

        card = dash.query_one("#session_details_content .session_empty_card", PaneEmptyState)
        title = card.query_one(".session_empty_title", Label)
        hint = card.query_one(".session_empty_hint", Label)
        assert title.region.width > 0
        assert hint.region.width > 0
        assert title.virtual_size.width <= title.region.width
        assert hint.virtual_size.width <= hint.region.width
        assert title.region.height >= 2
        assert hint.region.height >= 2

        placeholder = dash.query_one("#empty_sess_placeholder", PaneStatusItem)
        placeholder_static = placeholder.query_one(Static)
        assert placeholder_static.region.width > 0
        assert placeholder_static.virtual_size.width <= placeholder_static.region.width
        assert placeholder.region.height >= 2

        await pilot.resize_terminal(132, 42)
        await pilot.pause()
        assert title.virtual_size.width <= title.region.width
        assert hint.virtual_size.width <= hint.region.width
        assert hint.region.height >= 2
