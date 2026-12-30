"""Unit and rendered tests for shared pane widgets and Home/Practice reuse."""

from __future__ import annotations

import pytest
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label, ListView, Static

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
    CSS_PATH = "../../../cyguide/ui/style.css"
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
    CSS_PATH = "../../../cyguide/ui/style.css"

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


class _SearchWellNoHintApp(App[None]):
    CSS_PATH = "../../../cyguide/ui/style.css"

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
        assert header.styles.border_bottom[0] in ("", "none")
        assert header.styles.border_left[0] == "solid"
        assert header.region.height == 3

        brand = app.query_one("#test_sidebar_brand", SidebarBrand)
        assert brand.has_class("sidebar-brand")
        assert brand.styles.border_bottom[0] in ("", "none")
        assert brand.region.height == 3

        well = app.query_one("#test_search_well", SearchWell)
        assert well.has_class("search-well")
        assert well.region.height == 1
        assert well.styles.border_left[0] == "solid"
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
