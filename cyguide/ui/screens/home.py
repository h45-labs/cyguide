"""Workspace and Session Management Dashboard with refined Delete/Organize flows."""

import asyncio
from datetime import UTC, datetime
from typing import Any, Dict, List, Optional, Set

from rich.markup import escape
from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Footer, Label, ListItem, ListView, Static

from cyguide.ui.dialogs import ConfirmationDialog, RenameDialog
from cyguide.ui.presentation import (
    format_activity_detail,
    get_schema_display_meta,
)
from cyguide.ui.widgets.controls import ActionBar, InlineRename
from cyguide.ui.widgets.panes import (
    DashboardRow,
    PaneEmptyState,
    PaneHeader,
    PaneStatusItem,
)
from cyguide.ui.widgets.resizer import SIDEBAR_BINDINGS, ResizeHandle

SCHEMA_CANONICAL_ORDER: list[str] = [
    # Infrastructure: Device -> Netblock -> Services
    "network.host",  # Hosts / Devices / IPs
    "network.netblock",  # Netblocks / CIDRs
    "network.service",  # Services / Ports
    # Web & Application Layer
    "web.endpoint",  # Web Endpoints
    "web.resource",  # Web Resources
    # Domains & DNS Layer
    "domain.info",  # Domains
    "dns.record",  # DNS Records
    "tls.certificate",  # TLS Certificates
    # Security Findings & Credentials
    "vulnerability.found",  # Vulnerabilities
    "web.vulnerability",  # Web Vulnerabilities
    "credential.found",  # Credentials
    # Internal Host & Processes
    "process.running",  # Processes
    "software.package",  # Packages
    "file.system_object",  # Files
    "entity.alias",  # Aliases
]


def get_schema_sort_key(schema_type: str) -> tuple[int, str]:
    """Sort key for canonical entity ordering across sessions (device -> netblock -> service -> etc.)."""
    try:
        return (SCHEMA_CANONICAL_ORDER.index(schema_type), schema_type)
    except ValueError:
        return (len(SCHEMA_CANONICAL_ORDER), schema_type)


class WorkspaceDivider(ResizeHandle):
    """Join the horizontal rules to the draggable workspace edge."""

    def render(self) -> Text:
        lines = ["│"] * self.size.height
        for selector, joint in (("#workspace_rule", "┼"), ("#activity_rule", "├")):
            row = self.screen.query_one(selector).region.y - self.region.y
            if 0 <= row < len(lines):
                lines[row] = joint
        return Text("\n".join(lines))


class SessionRule(Static):
    """Meet the session divider at its actual column after layout."""

    def render(self) -> Text:
        column = self.screen.query_one("#session_sidebar").region.width
        joint = "┬" if self.id == "workspace_rule" else "┴"
        return Text("─" * column + joint + "─" * max(0, self.size.width - column - 1))


_UNSET = object()
DEFAULT_LIVE_POLL_INTERVAL: float = 5.0


class DashboardScreen(Screen):
    """The central hub for managing engagements and investigations."""

    BINDINGS = [
        *SIDEBAR_BINDINGS,
        Binding("f1", "show_shortcuts", "Help"),
        Binding("ctrl+b", "toggle_sidebar", "Sidebar", show=False),
        Binding("ctrl+n", "new_workspace", "New WS"),
        Binding("ctrl+s", "new_session", "New Session"),
        Binding("ctrl+h", "toggle_history_mode", "History", show=False),
        Binding("h", "toggle_history_mode", "History", show=False),
        Binding("ctrl+a", "toggle_archive_session", "Archive", show=False),
        Binding("c", "toggle_archive_session", "Archive", show=False),
        Binding("ctrl+l", "nav_learning", "Learning"),
        Binding("ctrl+d", "toggle_delete_mode", "Delete", show=False),
        Binding("ctrl+m", "toggle_organize_mode", "Organize", show=False),
        Binding("f2", "rename_item", "Rename", show=False),
        Binding("space", "toggle_selection", "Select", show=False),
        Binding("escape", "cancel_mode", "Cancel", show=False),
        Binding("q", "app.quit", "Quit"),
        Binding("ctrl+q", "app.quit", "Quit", show=False),
    ]

    def __init__(self, poll_interval: Any = _UNSET):
        super().__init__()
        self._poll_interval = poll_interval
        self._poll_timer: Any = None
        self.mode = "NORMAL"
        self._displayed_session_name: str | None = None
        self.session_filter = "ACTIVE"
        self.selected_workspaces: Set[str] = set()
        self.selected_sessions: Set[str] = set()
        self.organize_step = 1
        self.selected_ws_id: Optional[str] = None
        self.selected_session_id: Optional[str] = None
        self._refresh_lock = asyncio.Lock()
        self._details_lock = asyncio.Lock()
        self._ws_debounce_task: Optional[asyncio.Task] = None
        self._sess_debounce_task: Optional[asyncio.Task] = None
        self._metrics_debounce_task: Optional[asyncio.Task] = None
        self._last_activity_insert_time: float = 0.0
        self._suspended_for_modal: bool = False
        self._suspended_modal_cls: str = ""
        self._rendered_tool_health_state: tuple[bool, tuple[tuple[str, Any, Any], ...]] | None = (
            None
        )
        self._previous_focus = None

    def compose(self) -> ComposeResult:
        yield Label(
            "Practice needs 80 × 24.\nResize or press Esc to return Home.",
            id="practice_minimum",
        )
        with Horizontal(id="workspace_manager"):
            with Vertical(id="workspace_sidebar"):
                yield PaneHeader("WORKSPACES")
                yield ListView(id="workspace_list")

            yield WorkspaceDivider(
                "workspace_sidebar",
                min_size=17,
                max_size=56,
                setting_key="practice_sidebar_width",
                id="workspace_resizer",
            )
            with Vertical(id="workspace_details"):
                with Horizontal(id="ws_header"):
                    yield SessionRule(id="workspace_rule")
                    with Horizontal(id="ws_title_group"):
                        yield Label("›_", id="ws_brand_icon")
                        yield Label("Select a workspace", id="ws_title", markup=False)
                    with Horizontal(id="ws_metrics_inline"):
                        yield Static("Sessions: 0", id="metric_sessions", classes="metric_badge")
                        yield Static("·", id="metric_sep")
                        yield Static("Hosts: 0", id="metric_hosts", classes="metric_badge")
                        yield Static("·", id="metric_sep_2")
                        yield Static("Services: 0", id="metric_services", classes="metric_badge")
                        yield Static("·", id="metric_sep_3")
                        yield Static("Running: 0", id="metric_active", classes="metric_badge")
                    yield Label("", id="ws_status_badge")

                with Horizontal(id="session_container"):
                    with Vertical(id="session_sidebar"):
                        yield PaneHeader(
                            "SESSIONS",
                            title_id="sessions_pane_title",
                            badge="",
                            badge_id="session_filter_badge",
                        )
                        yield ListView(id="session_list")

                        with Vertical(id="tool_health_container", classes="hidden"):
                            yield PaneHeader("TOOL ALERTS", badge_id="alert_count")
                            yield ListView(id="diagnostics_list")

                    with Vertical(id="session_details_area"):
                        yield PaneHeader("SESSION OVERVIEW")
                        with Vertical(id="session_details_content"):
                            yield Label(
                                "Select a session to view details", classes="placeholder_text"
                            )

                with Vertical(id="activity_container"):
                    yield SessionRule(id="activity_rule")
                    yield PaneHeader("LIVE TELEMETRY & ACTIVITY")
                    yield ListView(id="activity_list")

        yield Label("", id="mode_status_label", classes="hidden")
        yield Footer()

    def _apply_responsive_layout(
        self, screen_width: int | None = None, screen_height: int | None = None
    ) -> None:
        """Apply responsive sidebar width and breakpoint classes before rendering."""
        try:
            width_total = (
                int(screen_width)
                if screen_width is not None
                else (self.size.width or self.app.size.width)
            )
            height_total = (
                int(screen_height)
                if screen_height is not None
                else (self.size.height or self.app.size.height)
            )
        except Exception:
            return
        if width_total <= 0 or height_total <= 0:
            return

        was_small = self.has_class("too-small")
        small = width_total < 80 or height_total < 24
        if small and not was_small:
            self._previous_focus = self.focused
            self.set_focus(None)
        self.set_class(small, "too-small")
        if small:
            return

        handle = self.query_one(WorkspaceDivider)
        handle.max_size = max(handle.min_size, min(56, width_total - 57))
        settings = getattr(self.app, "settings", None) or {}
        preferred = settings.get("practice_sidebar_width")
        if type(preferred) is not int:
            preferred = 19 if width_total < 108 else 33
        width = max(handle.min_size, min(preferred, handle.max_size))
        self.query_one("#workspace_sidebar").styles.width = width
        self._fit_workspace(width_total, width, height_total)

        if was_small:
            target = self._previous_focus
            if target is None or not target.is_mounted or not target.display:
                target = self.query_one("#workspace_list", ListView)
            target.focus()

    def on_resize(self, event: events.Resize) -> None:
        self._apply_responsive_layout(event.size.width, event.size.height)

    def on_resize_handle_resized(self, event: ResizeHandle.Resized) -> None:
        self._fit_workspace(self.size.width, event.new_size, self.size.height)

    def _fit_workspace(self, screen_width: int, width: int, height: int) -> None:
        manager = self.query_one("#workspace_manager")
        available = (
            screen_width - width - 1 if self.query_one(WorkspaceDivider).display else screen_width
        )
        compact = available < 74
        if manager.has_class("compact") != compact:
            # Textual cannot animate between auto and fractional widths.
            manager.set_class(compact, "compact", update=False)
            manager.update_node_styles(animate=False)
        # Short terminals need the same vertical savings even with a full sidebar.
        manager.set_class(height < 39, "compact_metrics")
        short = height < 35
        if manager.has_class("short") != short:
            manager.set_class(short, "short")
            for button in self.query("#session_actions_card .action-primary.enter_session_btn"):
                button.set_class(short, "action-compact")
        narrow = available < 84
        if manager.has_class("narrow") != narrow:
            manager.set_class(narrow, "narrow")
            for label in self.query(".session_metrics_grid .job_metric"):
                label.update(self._metric_label(label.id, narrow))
        self._update_session_title()

    @staticmethod
    def _metric_label(label_id: str | None, compact: bool) -> str:
        if label_id == "active_jobs_label":
            return "JOBS" if compact else "ACTIVE JOBS"
        return "CLOSED" if compact else "CLOSED TABS"

    def _update_session_title(self) -> None:
        compact = self.query_one("#workspace_manager").has_class("compact")
        if self.mode == "ORGANIZE" and self.organize_step == 2:
            title = "TO MOVE" if compact else "SESSIONS TO MOVE"
        elif self.session_filter == "HISTORY":
            title = "ARCHIVED" if compact else "ARCHIVED SESSIONS"
        else:
            title = "SESSIONS" if compact else "ACTIVE SESSIONS"
        self.query_one("#sessions_pane_title", Label).update(title)

    def _get_poll_interval(self) -> Optional[float]:
        if self._poll_interval is not _UNSET:
            return self._poll_interval
        return getattr(self.app, "home_poll_interval", DEFAULT_LIVE_POLL_INTERVAL)

    async def on_mount(self) -> None:
        self._apply_responsive_layout()
        if hasattr(self.app.power_facade, "on_findings_batch"):
            self.app.power_facade.on_findings_batch(self.handle_findings_batch)
        else:
            self.app.power_facade.on_finding_upsert(self.handle_new_finding)
        self.app.power_facade.on_job_status_change(self._handle_job_status_change)
        poll_interval = self._get_poll_interval()
        if poll_interval is not None and poll_interval > 0:
            self._poll_timer = self.set_interval(poll_interval, self._poll_live_status)
        await self.refresh_workspaces()
        await self.refresh_diagnostics()

    def on_unmount(self) -> None:
        if hasattr(self, "_poll_timer") and self._poll_timer is not None:
            try:
                self._poll_timer.stop()
            except Exception:
                pass
            self._poll_timer = None
        if self._ws_debounce_task and not self._ws_debounce_task.done():
            self._ws_debounce_task.cancel()
        if self._sess_debounce_task and not self._sess_debounce_task.done():
            self._sess_debounce_task.cancel()
        if self._metrics_debounce_task and not self._metrics_debounce_task.done():
            self._metrics_debounce_task.cancel()
        self.app.power_facade.remove_job_status_change(self._handle_job_status_change)

    def _handle_job_status_change(self, job: Any) -> None:
        self.run_worker(self._refresh_live_status())

    async def _poll_live_status(self) -> None:
        await self._refresh_live_status()

    async def _refresh_live_status(self) -> None:
        if self.mode != "NORMAL":
            return
        try:
            await self.refresh_workspaces()
            if self.selected_ws_id:
                if self.selected_session_id:
                    await self.show_session_details(self.selected_session_id, force=True)
                await self.refresh_session_list()
        except Exception:
            pass

    def on_screen_suspend(self) -> None:
        self._suspended_for_modal = isinstance(self.app.screen, ModalScreen)
        self._suspended_modal_cls = type(self.app.screen).__name__

    async def on_screen_resume(self) -> None:
        """Refresh diagnostics and live status when dashboard is resumed (e.g. closing modals or returning from Power mode)."""
        if not getattr(self, "is_mounted", False):
            return
        self._apply_responsive_layout()
        health = (
            getattr(self.app, "_cached_tool_health", None)
            or self.app.check_and_update_tool_health()
        )
        self.run_worker(self.apply_tool_health(health))
        dirty = (
            self.app.consume_home_refresh_needed()
            if hasattr(self.app, "consume_home_refresh_needed")
            else False
        )
        if (
            self._suspended_for_modal
            and self._suspended_modal_cls
            in ("CyGuideCommandPalette", "ShortcutsDialog", "ToolHealthModal")
            and not dirty
        ):
            return
        await self.refresh_workspaces()
        if self.selected_ws_id:
            await self.refresh_session_list()

    async def on_tool_health_changed(self, event: Any) -> None:
        """Handle real-time tool health updates broadcast from the app."""
        await self.apply_tool_health(event.health)

    async def on_cy_guide_app_tool_health_changed(self, event: Any) -> None:
        """Fallback handler for nested event class names."""
        await self.apply_tool_health(event.health)

    async def refresh_diagnostics(self) -> None:
        """Check tool health and update dashboard alert panel."""
        health = (
            getattr(self.app, "_cached_tool_health", None)
            or self.app.check_and_update_tool_health()
        )
        await self.apply_tool_health(health)

    async def apply_tool_health(self, health: Dict[str, Dict[str, Any]]) -> None:
        """Show tool health on dashboard ONLY if any tool is missing or has a negative status."""
        try:
            container = self.query_one("#tool_health_container", Vertical)
            diag_list = self.query_one("#diagnostics_list", ListView)
        except Exception:
            return

        try:
            _ = self.app
            has_app = True
        except Exception:
            has_app = False

        if has_app and not getattr(self, "is_mounted", False):
            return

        if getattr(diag_list, "is_attached", True) is False:
            return

        issues = {name: info for name, info in health.items() if not info.get("healthy", False)}
        state = (
            bool(issues),
            tuple(
                (name, info.get("status"), info.get("message"))
                for name, info in sorted(issues.items())
            ),
        )
        if (
            state == self._rendered_tool_health_state
            and container.has_class("hidden") == (not issues)
            and (not issues or len(diag_list.children) == len(issues))
        ):
            return
        self._rendered_tool_health_state = state
        await diag_list.clear()

        if not issues:
            # When all tools are present and healthy, tool health is kept off the dashboard
            container.add_class("hidden")
        else:
            # In case the tool is not there, or any other negative status, show on dashboard
            container.remove_class("hidden")
            container.query_one("#alert_count", Label).update(str(len(issues)))
            for tool, info in sorted(issues.items()):
                if info.get("status") == "missing":
                    diag_list.append(
                        ListItem(
                            Static(
                                Text(tool, style="#c8c9d0"),
                                classes="diagnostics_error",
                            ),
                            Static("Missing", classes="alert_status"),
                        )
                    )
                else:
                    diag_list.append(
                        ListItem(
                            Static(
                                f"▲ {tool}: {info.get('message', 'Issue detected')}",
                                classes="diagnostics_error",
                                markup=False,
                            )
                        )
                    )

    async def _debounced_update_metrics(self, delay: float = 0.25) -> None:
        try:
            await asyncio.sleep(delay)
            workspace_id = self.selected_ws_id
            if not workspace_id:
                return
            ws_stats = await self.app.workspaces.get_stats(workspace_id=workspace_id)
            if workspace_id != self.selected_ws_id:
                return
            try:
                self.query_one("#metric_hosts", Static).update(
                    f"[bold #7dd3fc]{ws_stats.get('network.host', 0)}[/] hosts"
                )
                self.query_one("#metric_services", Static).update(
                    f"[bold #7dd3fc]{ws_stats.get('network.service', 0)}[/] services"
                )
            except NoMatches:
                pass
        except asyncio.CancelledError:
            pass

    @staticmethod
    def _activity_row(timestamp: str, name: str, detail: str) -> ListItem:
        column = Text(name.removeprefix("Session "), style="#7dd3fc")
        column.truncate(12, overflow="ellipsis", pad=True)
        line = Text.assemble((timestamp + "  ", "#8e929d"), column, "  ", detail)
        return ListItem(Static(line, markup=False))

    async def handle_findings_batch(self, session_id: str, findings: List[Any]) -> None:
        """Reactive callback triggered by GraphStore on a batch of findings."""
        if not self.selected_ws_id or not findings:
            return

        # 1. Throttle metrics update
        if not self._metrics_debounce_task or self._metrics_debounce_task.done():
            self._metrics_debounce_task = asyncio.create_task(self._debounced_update_metrics())

        # 2. Rate limit activity list prepend to at most 1 item per 0.15s (using latest finding)
        now = asyncio.get_event_loop().time()
        if now - self._last_activity_insert_time >= 0.15:
            self._last_activity_insert_time = now
            session = await self.app.workspaces.get_session(session_id)
            if session and session.get("workspace_id") == self.selected_ws_id:
                try:
                    act_list = self.query_one("#activity_list", ListView)
                    ts = datetime.now(UTC).strftime("%H:%M")
                    latest = findings[-1]
                    msg = format_activity_detail(
                        latest.schema_type,
                        f"Discovered {latest.schema_type}",
                        finding_obj=latest,
                    )
                    try:
                        await act_list.query_one("#empty_activity_placeholder").remove()
                    except NoMatches:
                        pass
                    new_item = self._activity_row(ts, session["name"], msg)
                    await act_list.insert(0, [new_item])
                    if len(act_list.children) > 15:
                        await act_list.children[-1].remove()
                except NoMatches:
                    pass

        # 3. If current session is selected, refresh its details (stats) with debouncing
        if self.selected_session_id == session_id:
            if not self._sess_debounce_task or self._sess_debounce_task.done():
                self._sess_debounce_task = asyncio.create_task(
                    self._debounced_show_session(session_id, delay=0.25)
                )

    async def handle_new_finding(self, session_id: str, finding: Any) -> None:
        """Reactive callback triggered by the GraphStore on every finding."""
        if not self.selected_ws_id:
            return

        # 1. Throttle metrics update
        if not self._metrics_debounce_task or self._metrics_debounce_task.done():
            self._metrics_debounce_task = asyncio.create_task(self._debounced_update_metrics())

        # 2. Rate limit activity list prepend to at most 1 item per 0.15s
        now = asyncio.get_event_loop().time()
        if now - self._last_activity_insert_time >= 0.15:
            self._last_activity_insert_time = now
            session = await self.app.workspaces.get_session(session_id)
            if session and session.get("workspace_id") == self.selected_ws_id:
                try:
                    act_list = self.query_one("#activity_list", ListView)
                    ts = datetime.now(UTC).strftime("%H:%M")
                    msg = format_activity_detail(
                        finding.schema_type,
                        f"Discovered {finding.schema_type}",
                        finding_obj=finding,
                    )
                    try:
                        await act_list.query_one("#empty_activity_placeholder").remove()
                    except NoMatches:
                        pass
                    new_item = self._activity_row(ts, session["name"], msg)
                    await act_list.insert(0, [new_item])
                    if len(act_list.children) > 15:
                        await act_list.children[-1].remove()
                except NoMatches:
                    pass

        # 3. If current session is selected, refresh its details (stats) with debouncing
        if self.selected_session_id == session_id:
            if not self._sess_debounce_task or self._sess_debounce_task.done():
                self._sess_debounce_task = asyncio.create_task(
                    self._debounced_show_session(session_id, delay=0.25)
                )

    def action_toggle_sidebar(self) -> None:
        sidebar = self.query_one("#workspace_sidebar")
        sidebar.display = not sidebar.display
        self.query_one(WorkspaceDivider).display = sidebar.display
        width = (
            int(sidebar.styles.width.value)
            if sidebar.styles.width and sidebar.styles.width.value is not None
            else sidebar.region.width
        )
        self._fit_workspace(
            self.size.width or self.app.size.width,
            width,
            self.size.height or self.app.size.height,
        )
        if not sidebar.display and self.focused is self.query_one("#workspace_list"):
            self.query_one("#session_list").focus()

    def action_shrink_sidebar(self) -> None:
        self.query_one(WorkspaceDivider).step(-4)

    def action_expand_sidebar(self) -> None:
        self.query_one(WorkspaceDivider).step(4)

    def update_mode_ui(self):
        sidebar = self.query_one("#workspace_sidebar")
        status_label = self.query_one("#mode_status_label", Label)

        sidebar.remove_class("delete-mode-border")
        status_label.remove_class("delete-status")
        status_label.remove_class("organize-status")
        status_label.add_class("hidden")
        status_label.update("")

        if self.mode == "DELETE":
            sidebar.add_class("delete-mode-border")
            status_label.remove_class("hidden")
            status_label.add_class("delete-status")
            status_label.update(
                r"[bold #f87171]DELETE MODE:[/] \[Space] Toggle | \[Ctrl+D] Confirm | \[Esc] Cancel"
            )
        elif self.mode == "ORGANIZE":
            status_label.remove_class("hidden")
            status_label.add_class("organize-status")
            if self.organize_step == 1:
                status_label.update(
                    r"[bold #c5a059]ORGANIZE MODE:[/] Step 1: Select sessions | \[Space] Toggle | \[Ctrl+M] Next | \[Esc] Cancel"
                )
            else:
                status_label.update(
                    r"[bold #c5a059]ORGANIZE MODE:[/] Step 2: Choose destination | \[Enter] Move | \[Esc] Cancel"
                )

    async def action_toggle_delete_mode(self) -> None:
        if self.mode == "DELETE":
            # If already in DELETE mode, Ctrl+D triggers the confirmation
            await self.action_confirm_action()
        else:
            self.mode = "DELETE"
            self.selected_workspaces.clear()
            self.selected_sessions.clear()
            self.update_mode_ui()
            await self.refresh_all()

    async def action_toggle_organize_mode(self) -> None:
        if self.mode == "ORGANIZE":
            if self.organize_step == 1:
                if not self.selected_sessions:
                    self.notify("Select at least one session to move.", severity="warning")
                    return
                self.organize_step = 2
                self.update_mode_ui()
                self.query_one("#workspace_list").focus()
                await self.refresh_workspaces()
                await self.render_organize_step2()
            else:
                await self.action_confirm_action()
        else:
            self.mode = "ORGANIZE"
            self.organize_step = 1
            self.selected_sessions.clear()
            self.update_mode_ui()
            await self.refresh_all()
            sess_list = self.query_one("#session_list", ListView)
            if sess_list.children:
                sess_list.focus()

    async def render_organize_step2(self) -> None:
        """Render Staged Sessions in middle pane and destination preview in right pane during Step 2."""
        try:
            self._update_session_title()
            self.query_one("#session_filter_badge", Label).update(str(len(self.selected_sessions)))
        except Exception:
            pass

        sess_list = self.query_one("#session_list", ListView)
        await sess_list.clear()

        active_count = 0
        archived_count = 0

        for sid in list(self.selected_sessions):
            sess = await self.app.workspaces.get_session(sid)
            if not sess:
                continue
            ws = await self.app.workspaces.get_workspace(sess.get("workspace_id", ""))
            ws_name = ws.get("name", "Unknown") if ws else "Unknown"
            is_active = sess.get("status") == "ACTIVE"

            if is_active:
                active_count += 1
                icon = "[#c5a059]●[/]"
                origin_tag = f"[#8e929d](from: {ws_name})[/]"
            else:
                archived_count += 1
                icon = "[#8e929d]■[/]"
                origin_tag = f"[#8e929d](archived · from: {ws_name})[/]"

            item_label = f"  {icon}  {sess['name']}  {origin_tag}"
            sess_list.append(ListItem(Static(item_label), id=f"staged_{sid}"))

        ws_list = self.query_one("#workspace_list", ListView)
        dest_name = "None"
        if ws_list.index is not None and ws_list.index < len(ws_list.children):
            item_id = ws_list.children[ws_list.index].id
            if item_id and item_id.startswith("ws_"):
                dest_ws = await self.app.workspaces.get_workspace(item_id.removeprefix("ws_"))
                if dest_ws:
                    dest_name = dest_ws["name"]

        count = len(self.selected_sessions)
        meta_parts = [f"Staged: {count} session(s) selected to move"]
        if active_count > 0 and archived_count > 0:
            meta_parts.append(f"({active_count} active, {archived_count} archived)")
        elif archived_count > 0:
            meta_parts.append(f"({archived_count} archived)")
        meta_str = " ".join(meta_parts)

        details_area = self.query_one("#session_details_content", Vertical)
        await details_area.remove_children()
        await details_area.mount(
            Vertical(
                Horizontal(
                    Label("MOVE SESSIONS", classes="session_title_text"),
                    Static("[#c5a059]STEP 2[/]", classes="session_status_pill"),
                    classes="session_title_row",
                ),
                Horizontal(
                    Label(meta_str, classes="session_meta_text"),
                    classes="session_meta_row",
                ),
                classes="session_id_card",
            ),
            Horizontal(
                Vertical(
                    Label("SESSIONS TO MOVE", classes="session_stat_box_label"),
                    Label(str(count), classes="session_stat_box_val active-val"),
                    classes="session_stat_box",
                ),
                Vertical(
                    Label("TARGET WORKSPACE", classes="session_stat_box_label"),
                    Label(
                        dest_name,
                        classes="session_stat_box_val discoveries-val",
                        id="organize_target_ws_name",
                    ),
                    classes="session_stat_box",
                ),
                classes="session_metrics_grid",
            ),
            Vertical(
                Label(
                    "Press [Enter] to move sessions to target · [Esc] to cancel",
                    classes="session_quick_hint",
                    markup=False,
                ),
                Button(
                    "❯  CONFIRM MOVE",
                    classes="enter_session_btn action-primary",
                    variant="primary",
                    id="confirm_move_btn",
                ),
                classes="session_actions_card",
                id="organize_actions_card",
            ),
        )

    async def action_rename_item(self) -> None:
        """Rename the currently highlighted workspace or session."""
        view = self.focused
        if self.mode != "NORMAL" or not isinstance(view, ListView):
            return
        row = view.highlighted_child
        if not isinstance(row, DashboardRow) or not row.id:
            return
        # Use the visible row ID, since archived and active sessions share a list.
        kind, _, item_id = row.id.partition("_")
        repo = self.app.workspaces
        if kind == "ws":
            item = await repo.get_workspace(item_id)
        elif kind == "sess":
            item = await repo.get_session(item_id)
        else:
            return
        if not item or row is not view.highlighted_child:
            return
        if kind == "sess" and item.get("status") == "CLOSED":
            self.notify("Reopen this session before renaming it.", severity="warning")
            return

        async def save(name: str) -> None:
            if kind == "ws":
                await repo.rename_workspace(item_id, name)
                await self.refresh_workspaces()
                await self.show_workspace_details(item_id)
            else:
                await repo.rename_session(item_id, name)
                await self.refresh_session_list()

        def anchor():
            region = row.name_label.content_region.intersection(view.scrollable_content_region)
            return region.shrink((0, 0, 0, 2)) if row.is_mounted and region else None

        await self.mount(InlineRename(view, item["name"], anchor, save))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "nav_learning" and getattr(self.app, "chooser_enabled", False):
            return False
        if self.has_class("too-small") and action not in {"cancel_mode", "show_shortcuts", "quit"}:
            return False
        return super().check_action(action, parameters)

    async def action_cancel_mode(self) -> None:
        if self.has_class("too-small"):
            if self.mode != "NORMAL":
                self.mode = "NORMAL"
                self.organize_step = 1
                self.selected_workspaces.clear()
                self.selected_sessions.clear()
                self.update_mode_ui()
            if getattr(self.app, "chooser_enabled", False):
                self.app.switch_screen("home")
            return
        if self.mode == "NORMAL":
            if getattr(self.app, "chooser_enabled", False):
                self.app.switch_screen("home")
            return
        self.mode = "NORMAL"
        self.organize_step = 1
        self.selected_workspaces.clear()
        self.selected_sessions.clear()
        self.update_mode_ui()
        await self.refresh_all()

    async def action_toggle_selection(self) -> None:
        ws_list = self.query_one("#workspace_list", ListView)
        sess_list = self.query_one("#session_list", ListView)

        if self.mode == "DELETE":
            if ws_list.has_focus:
                if ws_list.index is None and ws_list.children:
                    ws_list.index = 0
                if ws_list.index is not None and ws_list.index < len(ws_list.children):
                    item_id = ws_list.children[ws_list.index].id
                    if item_id and item_id.startswith("ws_"):
                        ws_id = item_id.removeprefix("ws_")
                        if ws_id in self.selected_workspaces:
                            self.selected_workspaces.remove(ws_id)
                        else:
                            self.selected_workspaces.add(ws_id)
                        await self.refresh_workspaces()
            elif sess_list.has_focus:
                if sess_list.index is None and sess_list.children:
                    sess_list.index = 0
                if sess_list.index is not None and sess_list.index < len(sess_list.children):
                    item_id = sess_list.children[sess_list.index].id
                    if item_id and item_id.startswith("sess_"):
                        sess_id = item_id.removeprefix("sess_")
                        if sess_id in self.selected_sessions:
                            self.selected_sessions.remove(sess_id)
                        else:
                            self.selected_sessions.add(sess_id)
                        await self.refresh_session_list()

        elif self.mode == "ORGANIZE" and self.organize_step == 1:
            if sess_list.has_focus:
                if sess_list.index is None and sess_list.children:
                    sess_list.index = 0
                if sess_list.index is not None and sess_list.index < len(sess_list.children):
                    item_id = sess_list.children[sess_list.index].id
                    if item_id and item_id.startswith("sess_"):
                        sess_id = item_id.removeprefix("sess_")
                        if sess_id in self.selected_sessions:
                            self.selected_sessions.remove(sess_id)
                        else:
                            self.selected_sessions.add(sess_id)
                        await self.refresh_session_list()

    async def action_confirm_action(self) -> None:
        if self.mode == "DELETE":
            if not self.selected_workspaces and not self.selected_sessions:
                self.notify("No items selected for deletion.", severity="warning")
                return

            ws_count = len(self.selected_workspaces)
            sess_count = len(self.selected_sessions)
            parts = []
            if ws_count:
                parts.append(f"{ws_count} workspace(s)")
            if sess_count:
                parts.append(f"{sess_count} session(s)")
            msg = f"Delete {' and '.join(parts)}?"

            async def check_confirm(confirmed: bool) -> None:
                if confirmed:
                    res = await self.app.workspaces.batch_delete(
                        list(self.selected_workspaces), list(self.selected_sessions)
                    )
                    skipped_sys = (
                        res.get("skipped_system") or res.get("skipped_system_workspaces") or []
                    )
                    for sys_name in skipped_sys:
                        self.notify(f"Cannot delete system workspace: {sys_name}", severity="error")
                    self.notify(f"Deleted {' and '.join(parts)}.")
                    self.mode = "NORMAL"
                    self.selected_workspaces.clear()
                    self.selected_sessions.clear()
                    self.update_mode_ui()
                    await self.refresh_all()

            self.app.push_screen(
                ConfirmationDialog(
                    msg, confirm_label="Delete", cancel_label="Cancel", is_destructive=True
                ),
                check_confirm,
            )

        elif self.mode == "ORGANIZE":
            if self.organize_step == 1:
                if not self.selected_sessions:
                    self.notify("Select at least one session to move.", severity="warning")
                    return
                self.organize_step = 2
                self.update_mode_ui()
                self.query_one("#workspace_list").focus()
                await self.refresh_workspaces()
                await self.render_organize_step2()
            else:
                ws_list = self.query_one("#workspace_list", ListView)
                if ws_list.index is None or not ws_list.children:
                    return
                dest_id = ws_list.children[ws_list.index].id[3:]

                dest_ws = await self.app.workspaces.get_workspace(dest_id)
                dest_name = dest_ws["name"] if dest_ws else "workspace"
                count = len(self.selected_sessions)

                async def check_move(confirmed: bool) -> None:
                    if confirmed:
                        res = await self.app.workspaces.move_sessions(
                            list(self.selected_sessions), dest_id
                        )
                        for err in res.get("errors", []):
                            self.notify(err, severity="error")
                        moved_count = len(res.get("moved", []))
                        self.notify(f"Moved {moved_count} session(s) to '{dest_name}'.")
                        self.mode = "NORMAL"
                        self.organize_step = 1
                        self.selected_sessions.clear()
                        self.selected_ws_id = dest_id
                        self.update_mode_ui()
                        await self.refresh_all()

                self.app.push_screen(
                    ConfirmationDialog(
                        f"Move {count} session(s) to '{dest_name}'?",
                        confirm_label="Move",
                        cancel_label="Cancel",
                        is_destructive=False,
                    ),
                    check_move,
                )

    async def refresh_all(self):
        # Reset selected_ws_id to force a full re-load of details for the currently selected index
        self.selected_ws_id = None
        await self.refresh_workspaces()
        await self.refresh_session_list()

    def _format_workspace_row(self, prefix: str, ws_name: str, running_cnt: int) -> tuple[str, str]:
        primary = f"{prefix}{escape(ws_name)}"
        meta = f"[bold #34d399]({running_cnt} running)[/]" if running_cnt > 0 else ""
        return primary, meta

    def _update_workspace_list_prefixes(self, active_index: Optional[int] = None) -> None:
        """Immediately update the ▸ / ▪ prefixes in workspace_list without waiting for background polling."""
        try:
            ws_list = self.query_one("#workspace_list", ListView)
            if active_index is None:
                active_index = ws_list.index
            workspaces = getattr(self, "_cached_workspaces", None)
            ws_running_counts = getattr(self, "_cached_ws_running_counts", {})
            if not workspaces:
                return

            last_active = getattr(self, "_last_active_ws_index", None)
            self._last_active_ws_index = active_index

            # In normal mode, only update the previous and currently active items for O(1) fast navigation
            if self.mode != "NORMAL" or last_active is None:
                indices_to_update = range(min(len(workspaces), len(ws_list.children)))
            else:
                indices = set()
                if 0 <= last_active < len(ws_list.children):
                    indices.add(last_active)
                if active_index is not None and 0 <= active_index < len(ws_list.children):
                    indices.add(active_index)
                indices_to_update = indices

            for i in indices_to_update:
                if i >= len(workspaces) or i >= len(ws_list.children):
                    continue
                ws = workspaces[i]
                if self.mode == "DELETE":
                    prefix = (
                        r"[bold #f87171]\[x][/]  "
                        if ws["id"] in self.selected_workspaces
                        else r"[#8e929d]\[ ][/]  "
                    )
                elif self.mode == "ORGANIZE" and self.organize_step == 2:
                    prefix = r"[#c5a059]->[/]  " if i == active_index else "    "
                else:
                    prefix = r"[#38bdf8]▸[/] " if (active_index == i) else r"[#8e929d]▪[/] "

                cnt = ws_running_counts.get(ws["id"], 0)
                primary, meta = self._format_workspace_row(prefix, ws["name"], cnt)
                try:
                    row = ws_list.children[i]
                    if isinstance(row, DashboardRow):
                        row.update_content(primary, meta)
                    else:
                        row.query_one(Static).update(f"{primary} {meta}".strip())
                except Exception:
                    pass
        except Exception:
            pass

    async def refresh_workspaces(self) -> None:
        all_workspaces = await self.app.workspaces.list_workspaces()

        # Filter out the SYSTEM Learning Sandbox from the sidebar list
        workspaces = [ws for ws in all_workspaces if ws.get("status") != "SYSTEM"]

        ws_list = self.query_one("#workspace_list", ListView)

        old_index = ws_list.index
        was_focused = ws_list.has_focus

        if not workspaces:
            await self.app.workspaces.create_workspace("Default Project")
            all_workspaces = await self.app.workspaces.list_workspaces()
            workspaces = [ws for ws in all_workspaces if ws.get("status") != "SYSTEM"]

        # Calculate running job counts per workspace
        ws_running_counts: Dict[str, int] = {}
        for ws in workspaces:
            try:
                cnt = await self.app.power_facade.get_workspace_running_jobs_count(ws["id"])
                if cnt > 0:
                    ws_running_counts[ws["id"]] = cnt
            except Exception:
                pass

        self._cached_workspaces = workspaces
        self._cached_ws_running_counts = ws_running_counts

        # Surgical update: if IDs match, update labels in-place
        current_ids = [c.id for c in ws_list.children if c.id]
        expected_ids = [f"ws_{ws['id']}" for ws in workspaces]

        if current_ids == expected_ids:
            for i, ws in enumerate(workspaces):
                if self.mode == "DELETE":
                    prefix = (
                        r"[bold #f87171]\[x][/]  "
                        if ws["id"] in self.selected_workspaces
                        else r"[#8e929d]\[ ][/]  "
                    )
                elif self.mode == "ORGANIZE" and self.organize_step == 2:
                    prefix = r"[#c5a059]->[/]  " if i == old_index else "    "
                else:
                    prefix = r"[#38bdf8]▸[/] " if (ws_list.index == i) else r"[#8e929d]▪[/] "

                cnt = ws_running_counts.get(ws["id"], 0)
                primary, meta = self._format_workspace_row(prefix, ws["name"], cnt)
                try:
                    row = ws_list.children[i]
                    if isinstance(row, DashboardRow):
                        row.update_content(primary, meta)
                    else:
                        row.query_one(Static).update(f"{primary} {meta}".strip())
                except Exception:
                    pass
        else:
            await ws_list.remove_children()
            for i, ws in enumerate(workspaces):
                if self.mode == "DELETE":
                    prefix = (
                        r"[bold #f87171]\[x][/]  "
                        if ws["id"] in self.selected_workspaces
                        else r"[#8e929d]\[ ][/]  "
                    )
                elif self.mode == "ORGANIZE" and self.organize_step == 2:
                    prefix = r"[#c5a059]->[/]  " if i == old_index else "    "
                else:
                    prefix = (
                        r"[#38bdf8]▸[/] "
                        if (old_index == i or (old_index is None and i == 0))
                        else r"[#8e929d]▪[/] "
                    )
                cnt = ws_running_counts.get(ws["id"], 0)
                primary, meta = self._format_workspace_row(prefix, ws["name"], cnt)
                ws_list.append(
                    DashboardRow(
                        primary,
                        meta,
                        markup=True,
                        id=f"ws_{ws['id']}",
                    )
                )

        target_ws_idx = None
        if self.mode != "ORGANIZE" and self.selected_ws_id:
            for i, ws in enumerate(workspaces):
                if ws["id"] == self.selected_ws_id:
                    target_ws_idx = i
                    break

        if target_ws_idx is not None:
            ws_list.index = target_ws_idx
        elif old_index is not None:
            ws_list.index = old_index if old_index < len(workspaces) else 0
        elif workspaces and ws_list.index is None:
            ws_list.index = 0
        if was_focused:
            ws_list.focus()

        if workspaces and ws_list.index is not None:
            try:
                target_id = workspaces[ws_list.index]["id"]
                if not self.selected_ws_id:
                    await self.show_workspace_details(target_id)
            except (IndexError, KeyError):
                pass

    async def refresh_session_list(self) -> None:
        if not self.selected_ws_id:
            return
        await self.show_workspace_details(self.selected_ws_id)

    async def show_workspace_details(self, ws_id: str) -> None:
        if self.mode == "ORGANIZE" and self.organize_step == 2:
            return
        if (
            self._sess_debounce_task
            and not self._sess_debounce_task.done()
            and asyncio.current_task() is not self._sess_debounce_task
        ):
            self._sess_debounce_task.cancel()
        async with self._refresh_lock:
            is_new_workspace = self.selected_ws_id != ws_id
            self.selected_ws_id = ws_id
            self.app.selected_workspace_id = ws_id
            try:
                ws_list = self.query_one("#workspace_list", ListView)
                for idx, child in enumerate(ws_list.children):
                    if child.id == f"ws_{ws_id}":
                        if ws_list.index != idx:
                            ws_list.index = idx
                        self._update_workspace_list_prefixes(idx)
                        break
            except Exception:
                pass
            ws = await self.app.workspaces.get_workspace(ws_id)
            if not ws:
                return

            self.query_one("#ws_title", Label).update(ws["name"])
            ws_status = ws.get("status", "ACTIVE")
            if ws_status == "CLOSED":
                self.query_one("#ws_status_badge", Label).update("[#8e929d]ARCHIVED[/]")
            else:
                self.query_one("#ws_status_badge", Label).update("")

            all_sessions = await self.app.workspaces.list_sessions(ws_id)
            active_sessions = [s for s in all_sessions if s.get("status") == "ACTIVE"]
            closed_sessions = [s for s in all_sessions if s.get("status") == "CLOSED"]
            active_count = len(active_sessions)
            closed_count = len(closed_sessions)
            running_jobs_total = sum(
                self.app.power_facade.get_active_jobs_count(s["id"]) for s in all_sessions
            )

            display_sessions = (
                closed_sessions if self.session_filter == "HISTORY" else active_sessions
            )
            self._update_session_title()
            self.query_one("#session_filter_badge", Label).update(str(len(display_sessions)))

            sess_list = self.query_one("#session_list", ListView)
            old_index = 0 if is_new_workspace else sess_list.index
            was_focused = sess_list.has_focus

            current_sess_ids = [c.id for c in sess_list.children if c.id]
            expected_sess_ids = [f"sess_{s['id']}" for s in display_sessions]

            def get_session_display(s: Dict) -> tuple[str, str]:
                is_active = s.get("status") == "ACTIVE"
                active_jobs = self.app.power_facade.get_active_jobs_count(s["id"])
                if is_active:
                    if active_jobs > 0:
                        status_icon = "[bold #34d399]●[/]"
                        meta = f"[#34d399]({active_jobs} running)[/]"
                    else:
                        status_icon = "[#8e929d]○[/]"
                        meta = ""
                else:
                    status_icon = "[#8e929d]■[/]"
                    closed_date = s.get("closed_at", "")[:10] if s.get("closed_at") else "archived"
                    meta = f"[#8e929d]{closed_date}[/]"

                if self.mode == "DELETE":
                    prefix = (
                        r"[bold #f87171]\[x][/]  "
                        if s["id"] in self.selected_sessions
                        else r"[#8e929d]\[ ][/]  "
                    )
                elif self.mode == "ORGANIZE" and self.organize_step == 1:
                    prefix = (
                        r"[#c5a059]\[x][/]  "
                        if s["id"] in self.selected_sessions
                        else r"[#8e929d]\[ ][/]  "
                    )
                else:
                    prefix = f"{status_icon} "
                return f"{prefix}{escape(s['name'])}", meta

            if not display_sessions:
                sess_list.index = None
                placeholder = (
                    "[#8e929d]No archived sessions · [Ctrl+H] Active[/]"
                    if self.session_filter == "HISTORY"
                    else "[#8e929d]No active sessions · [Ctrl+S][/]"
                )
                if current_sess_ids == ["empty_sess_placeholder"]:
                    sess_list.children[0].query_one(Static).update(f"  {placeholder}")
                else:
                    await sess_list.clear()
                    await sess_list.append(
                        PaneStatusItem(
                            f"  {placeholder}",
                            markup=True,
                            id="empty_sess_placeholder",
                        )
                    )
            elif current_sess_ids == expected_sess_ids:
                for i, s in enumerate(display_sessions):
                    try:
                        primary, meta = get_session_display(s)
                        row = sess_list.children[i]
                        if isinstance(row, DashboardRow):
                            row.update_content(primary, meta)
                        else:
                            row.query_one(Static).update(f"{primary} {meta}".strip())
                    except Exception:
                        pass
            else:
                await sess_list.clear()
                sess_items = []
                for s in display_sessions:
                    primary, meta = get_session_display(s)
                    sess_items.append(
                        DashboardRow(
                            primary,
                            meta,
                            markup=True,
                            id=f"sess_{s['id']}",
                        )
                    )
                if sess_items:
                    await sess_list.mount(*sess_items)

            if display_sessions:
                target_idx = (
                    0
                    if is_new_workspace
                    else (
                        old_index
                        if (old_index is not None and old_index < len(display_sessions))
                        else 0
                    )
                )
                sess_list.index = target_idx
                if sess_list.children and target_idx < len(sess_list.children):
                    for idx, ch in enumerate(sess_list.children):
                        ch.highlighted = idx == target_idx
                await self.show_session_details(
                    display_sessions[target_idx]["id"],
                    force=is_new_workspace
                    or (self._displayed_session_name != display_sessions[target_idx]["name"]),
                )
            else:
                self.selected_session_id = None
                self.app.selected_session_id = None
                details_area = self.query_one("#session_details_content", Vertical)
                await details_area.remove_children()
                if self.session_filter == "HISTORY":
                    title = "No archived sessions in this workspace"
                    hint = "Press [Ctrl+A] on an active session to archive it."
                else:
                    title = "No active sessions in this workspace"
                    hint = "Press [Ctrl+S] to create a session or [Ctrl+H] for History."
                await details_area.mount(PaneEmptyState(title, hint, classes="session_empty_card"))

            if was_focused:
                sess_list.focus()

            self.query_one("#metric_sessions", Static).update(
                f"[bold #7dd3fc]{active_count}[/] active · [bold #7dd3fc]{closed_count}[/] archived"
            )
            self.query_one("#metric_active", Static).update(
                f"[bold #7dd3fc]{running_jobs_total}[/] running"
            )

            # Update Host/Service counts for the workspace
            ws_stats = await self.app.workspaces.get_stats(workspace_id=ws_id)
            self.query_one("#metric_hosts", Static).update(
                f"[bold #7dd3fc]{ws_stats.get('network.host', 0)}[/] hosts"
            )
            self.query_one("#metric_services", Static).update(
                f"[bold #7dd3fc]{ws_stats.get('network.service', 0)}[/] services"
            )

        # Activity list: Only update if the recent activities actually changed
        activity = await self.app.workspaces.get_recent_activity(ws_id, limit=10)
        act_list = self.query_one("#activity_list", ListView)
        new_act_keys = (
            [f"{a.get('id', '')}_{a.get('timestamp', '')}" for a in activity]
            if activity
            else ["empty"]
        )
        if getattr(self, "_last_act_keys", None) != new_act_keys:
            self._last_act_keys = new_act_keys
            await act_list.clear()
            if not activity:
                act_list.append(
                    PaneStatusItem(
                        "No activity yet. Open a session to begin.",
                        id="empty_activity_placeholder",
                    )
                )
            else:
                for a in activity:
                    ts = a["timestamp"][11:16] if a["timestamp"] else "--:--"
                    msg = format_activity_detail(
                        a["schema_type"],
                        a["human_readable"],
                        finding_json=a["finding_json"],
                    )
                    act_list.append(self._activity_row(ts, a["session_name"], msg))

    async def on_key(self, event: events.Key) -> None:
        """Handle left/right arrow keys to navigate between workspace and session lists across all modes."""
        if self.has_class("too-small"):
            return
        ws_list = self.query_one("#workspace_list", ListView)
        sess_list = self.query_one("#session_list", ListView)

        if event.key == "right":
            if ws_list.has_focus:
                # Move IN from workspace list to session list
                event.stop()
                if sess_list.children:
                    sess_list.focus()
                    target = (
                        sess_list.index
                        if (
                            sess_list.index is not None
                            and sess_list.index < len(sess_list.children)
                        )
                        else 0
                    )
                    sess_list.index = None
                    sess_list.index = target
                    if sess_list.children and target < len(sess_list.children):
                        for idx, ch in enumerate(sess_list.children):
                            ch.highlighted = idx == target
            elif sess_list.has_focus and self.mode == "NORMAL":
                # Move IN from session list to execute/enter the session (only in NORMAL mode)
                event.stop()
                if sess_list.index is not None and sess_list.children:
                    item = sess_list.children[sess_list.index]
                    sess_id = self.selected_session_id or (
                        item.id[5:] if item.id and item.id.startswith("sess_") else None
                    )
                    if sess_id:
                        self.selected_session_id = sess_id
                        self.app.selected_session_id = sess_id
                        if self._sess_debounce_task and not self._sess_debounce_task.done():
                            self._sess_debounce_task.cancel()
                        self.app.switch_screen("power_mode")
        elif event.key == "left":
            if sess_list.has_focus:
                # Move OUT from session list back to workspace list, preserving highlighted workspace
                event.stop()
                if not self.query_one("#workspace_sidebar").display:
                    self.action_toggle_sidebar()
                ws_list.focus()
        elif event.key == "space":
            if self.mode in ("DELETE", "ORGANIZE"):
                event.stop()
                await self.action_toggle_selection()

    async def _debounced_show_workspace(self, ws_id: str, delay: float = 0.05) -> None:
        """Debounce workspace details query so rapid arrow navigation doesn't flood event loop."""
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        await self.show_workspace_details(ws_id)

    async def _debounced_show_session(self, sess_id: str, delay: float = 0.05) -> None:
        """Debounce session details query so rapid arrow navigation doesn't flood event loop."""
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        await self.show_session_details(sess_id)

    async def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if self.mode in ("NORMAL", "DELETE") or (
            self.mode == "ORGANIZE" and self.organize_step == 1
        ):
            if event.list_view.id == "workspace_list":
                if event.item and event.item.id and event.item.id.startswith("ws_"):
                    ws_id = event.item.id[3:]
                    active_idx = (
                        event.list_view.index
                        if event.list_view.index is not None
                        else (
                            event.list_view.children.index(event.item)
                            if event.item in event.list_view.children
                            else None
                        )
                    )
                    self._update_workspace_list_prefixes(active_idx)
                    if self._ws_debounce_task and not self._ws_debounce_task.done():
                        self._ws_debounce_task.cancel()
                    self._ws_debounce_task = asyncio.create_task(
                        self._debounced_show_workspace(ws_id)
                    )
            elif event.list_view.id == "session_list":
                if (
                    event.list_view.has_focus
                    and event.item
                    and event.item.id
                    and event.item.id.startswith("sess_")
                ):
                    sess_id = event.item.id[5:]
                    if self._sess_debounce_task and not self._sess_debounce_task.done():
                        self._sess_debounce_task.cancel()
                    self._sess_debounce_task = asyncio.create_task(
                        self._debounced_show_session(sess_id)
                    )
        elif self.mode == "ORGANIZE" and self.organize_step == 2:
            if event.list_view.id == "workspace_list":
                active_idx = (
                    event.list_view.index
                    if event.list_view.index is not None
                    else (
                        event.list_view.children.index(event.item)
                        if event.item in event.list_view.children
                        else None
                    )
                )
                self._update_workspace_list_prefixes(active_idx)
                if event.item and event.item.id and event.item.id.startswith("ws_"):
                    dest_id = event.item.id[3:]
                    dest_ws = await self.app.workspaces.get_workspace(dest_id)
                    if dest_ws:
                        try:
                            self.query_one("#organize_target_ws_name", Label).update(
                                dest_ws["name"]
                            )
                        except Exception:
                            pass

    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        if self.mode == "NORMAL":
            if event.list_view.id == "workspace_list":
                if event.item and event.item.id and event.item.id.startswith("ws_"):
                    ws_id = event.item.id[3:]
                    if (
                        self._ws_debounce_task
                        and not self._ws_debounce_task.done()
                        and asyncio.current_task() is not self._ws_debounce_task
                    ):
                        self._ws_debounce_task.cancel()
                    await self.show_workspace_details(ws_id)
                    sess_list = self.query_one("#session_list", ListView)
                    if sess_list.children:
                        sess_list.focus()
                        target = (
                            sess_list.index
                            if (
                                sess_list.index is not None
                                and sess_list.index < len(sess_list.children)
                            )
                            else 0
                        )
                        if sess_list.index != target:
                            sess_list.index = target
            elif event.list_view.id == "session_list":
                if event.item and event.item.id and event.item.id.startswith("sess_"):
                    if (
                        self._sess_debounce_task
                        and not self._sess_debounce_task.done()
                        and asyncio.current_task() is not self._sess_debounce_task
                    ):
                        self._sess_debounce_task.cancel()
                    self.app.switch_screen("power_mode")
        elif self.mode == "DELETE":
            await self.action_toggle_selection()
        elif self.mode == "ORGANIZE":
            if self.organize_step == 1 and event.list_view.id == "session_list":
                await self.action_toggle_selection()
            elif self.organize_step == 2 and event.list_view.id == "workspace_list":
                await self.action_confirm_action()

    async def show_session_details(self, sess_id: str, force: bool = False) -> None:
        """Display metadata and stats for a selected session with clear visual hierarchy."""
        if self.mode == "ORGANIZE" and self.organize_step == 2:
            return
        if (
            self._ws_debounce_task
            and not self._ws_debounce_task.done()
            and asyncio.current_task() is not self._ws_debounce_task
        ):
            self._ws_debounce_task.cancel()
        if (
            self._sess_debounce_task
            and not self._sess_debounce_task.done()
            and asyncio.current_task() is not self._sess_debounce_task
        ):
            self._sess_debounce_task.cancel()
        if self.selected_session_id == sess_id and not force:
            return

        async with self._details_lock:
            await self._render_session_details(sess_id, force=force)

    async def _render_session_details(self, sess_id: str, force: bool = False) -> None:
        if self.selected_session_id == sess_id and not force:
            return

        is_same_session = self.selected_session_id == sess_id
        self.selected_session_id = sess_id
        self.app.selected_session_id = sess_id
        session = await self.app.workspaces.get_session(sess_id)
        if not session:
            return

        self._displayed_session_name = session["name"]
        stats = await self.app.workspaces.get_stats(sess_id)

        container = self.query_one("#session_details_content", Vertical)

        active_jobs_count = self.app.power_facade.get_active_jobs_count(sess_id)
        closed_jobs_count = await self.app.power_facade.get_closed_events_count(sess_id)
        total_entities = stats.get("total", sum(v for k, v in stats.items() if k != "total"))

        # 1. Session Identity Card
        is_active = session.get("status") == "ACTIVE"
        if is_active:
            if active_jobs_count > 0:
                status_text = f"[bold #34d399]● RUNNING ({active_jobs_count})[/]"
            else:
                status_text = "[#34d399]● ACTIVE[/]"
        else:
            status_text = "[#8e929d]Archived[/]"

        entity_stats = {k: v for k, v in stats.items() if k != "total" and v > 0}
        if not hasattr(self, "_last_rendered_entity_stats"):
            self._last_rendered_entity_stats = {}
        last_entity_stats = self._last_rendered_entity_stats.get(sess_id)

        created_str = session.get("created_at", "")[:16] if session.get("created_at") else "--:--"
        closed_str = (
            f" · Archived: {session.get('closed_at', '')[:16]}" if session.get("closed_at") else ""
        )
        short_id = session.get("id", "")[:8]

        has_skeleton = bool(container.query("#session_title_text")) and bool(
            container.query("#session_actions_card")
        )

        # If the session card skeleton is already mounted, update in place without unmounting!
        if has_skeleton:
            try:
                self.query_one("#session_title_text", Label).update(
                    session.get("name", "Untitled Session")
                )
                self.query_one("#session_status_pill", Static).update(status_text)
                self.query_one("#session_meta_text", Label).update(
                    f"Created: {created_str}{closed_str}"
                )
                self.query_one("#session_meta_id", Label).update(f"ID: {short_id}")

                act_lbl = self.query_one("#session_stat_active_val", Label)
                act_lbl.update(str(active_jobs_count))
                act_lbl.set_class(active_jobs_count > 0, "active-val")
                act_lbl.set_class(active_jobs_count == 0, "dim-val")

                self.query_one("#session_stat_closed_val", Label).update(str(closed_jobs_count))
                self.query_one("#session_graph_total_badge", Label).update(
                    f"{total_entities} total"
                )

                # Update Graph Entities list only if data changed
                if (
                    last_entity_stats != entity_stats
                    or getattr(self, "_rendered_sess_for_graph", None) != sess_id
                ):
                    self._last_rendered_entity_stats[sess_id] = dict(entity_stats)
                    self._rendered_sess_for_graph = sess_id
                    graph_body = self.query_one("#session_graph_card_body", Vertical)
                    if not entity_stats:
                        if not graph_body.query(".entity_empty_box"):
                            await graph_body.remove_children()
                            await graph_body.mount(
                                PaneEmptyState(
                                    "No entities yet",
                                    "Run a tool in Power Mode.",
                                    classes="entity_empty_box",
                                    title_classes="entity_empty_notice",
                                    hint_classes="entity_empty_hint",
                                )
                            )
                    else:
                        await graph_body.remove_children()
                        await graph_body.mount(self._entity_rows(entity_stats))

                # Update Action buttons only if active/archived state differs or children missing
                last_active_state = getattr(self, "_rendered_sess_active_state", None)
                actions_card = self.query_one("#session_actions_card", Vertical)
                if last_active_state != is_active or not actions_card.children:
                    self._rendered_sess_active_state = is_active
                    self._rendered_sess_for_actions = sess_id
                    await actions_card.remove_children()
                    await actions_card.mount(*self._session_actions(is_active))
                return
            except Exception:
                pass

        # Initial mount of session cards skeleton
        self._last_rendered_entity_stats[sess_id] = dict(entity_stats)
        self._rendered_sess_for_graph = sess_id
        self._rendered_sess_active_state = is_active
        self._rendered_sess_for_actions = sess_id
        await container.remove_children()

        header_card = Vertical(
            Horizontal(
                Label(
                    session.get("name", "Untitled Session"),
                    classes="session_title_text",
                    id="session_title_text",
                    markup=False,
                ),
                Static(status_text, classes="session_status_pill", id="session_status_pill"),
                classes="session_title_row",
            ),
            Horizontal(
                Label(
                    f"Created: {created_str}{closed_str}",
                    classes="session_meta_text",
                    id="session_meta_text",
                ),
                Label(f"ID: {short_id}", classes="session_meta_id", id="session_meta_id"),
                classes="session_meta_row",
            ),
            classes="session_id_card",
        )

        # 2. Activity and workload strip
        active_cls = "active-val" if active_jobs_count > 0 else "dim-val"

        def metric_label(label_id: str) -> Label:
            return Label(
                self._metric_label(
                    label_id, self.query_one("#workspace_manager").has_class("narrow")
                ),
                id=label_id,
                classes="session_stat_box_label job_metric",
            )

        metrics_grid = Horizontal(
            Vertical(
                metric_label("active_jobs_label"),
                Label(
                    str(active_jobs_count),
                    classes=f"session_stat_box_val {active_cls}",
                    id="session_stat_active_val",
                ),
                classes="session_stat_box",
            ),
            Vertical(
                metric_label("closed_tabs_label"),
                Label(
                    str(closed_jobs_count),
                    classes="session_stat_box_val",
                    id="session_stat_closed_val",
                ),
                classes="session_stat_box",
            ),
            classes="session_metrics_grid",
        )

        # 3. Discovered Graph Entities Card
        if not entity_stats:
            graph_body = Vertical(
                PaneEmptyState(
                    "No entities yet",
                    "Run a tool in Power Mode.",
                    classes="entity_empty_box",
                    title_classes="entity_empty_notice",
                    hint_classes="entity_empty_hint",
                ),
                id="session_graph_card_body",
            )
        else:
            graph_body = Vertical(self._entity_rows(entity_stats), id="session_graph_card_body")

        graph_card = Vertical(
            Horizontal(
                Label("DISCOVERED ENTITIES", classes="session_graph_header_title"),
                Label(
                    f"{total_entities} total",
                    classes="session_graph_header_badge",
                    id="session_graph_total_badge",
                ),
                classes="session_graph_header_row",
            ),
            graph_body,
            classes="session_graph_card",
        )

        actions_card = Vertical(
            *self._session_actions(is_active),
            classes="session_actions_card",
            id="session_actions_card",
        )
        await container.mount(header_card, metrics_grid, graph_card, actions_card)

    @staticmethod
    def _entity_rows(entity_stats: dict[str, int]) -> Vertical:
        """Render discovered entity categories with coloured markers and right-aligned counts."""
        children = []
        for schema in sorted(entity_stats, key=get_schema_sort_key):
            count = entity_stats[schema]
            symbol, color, display_name = get_schema_display_meta(schema)
            children.append(
                Horizontal(
                    Label(f"[{color}]{symbol}[/]  {display_name}", classes="entity_stat_label"),
                    Static(str(count), classes="entity_stat_badge"),
                    classes="entity_stat_row",
                )
            )
        return Vertical(*children, classes="entity_stats_list")

    def _session_actions(self, is_active: bool) -> ComposeResult:
        if is_active:
            yield Label(
                "[bold #7dd3fc]C[/] Archive",
                classes="session_quick_hint",
            )
            button = Button("Enter Power", classes="enter_session_btn action-primary")
            height = self.size.height or self.app.size.height
            button.set_class(height < 35, "action-compact")
            yield button
        else:
            yield Label(
                "[bold #7dd3fc]Enter[/] Audit · [bold #7dd3fc]C[/] Reopen",
                classes="session_quick_hint",
            )
            yield ActionBar(
                Button("Audit", id="view_audit_btn", classes="enter_session_btn action-secondary"),
                Button("Reopen", id="reopen_session_btn", classes="action-primary"),
                classes="archived_actions_row",
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm_move_btn":
            self.run_worker(self.action_confirm_action())
        elif event.button.has_class("enter_session_btn"):
            self.app.switch_screen("power_mode")
        elif event.button.id == "reopen_session_btn":
            self.run_worker(self.action_toggle_archive_session())

    async def action_toggle_history_mode(self) -> None:
        """Toggle session view between ACTIVE and HISTORY (archived)."""
        self.session_filter = "HISTORY" if self.session_filter == "ACTIVE" else "ACTIVE"
        filter_name = (
            "Archived / History" if self.session_filter == "HISTORY" else "Active Sessions"
        )
        self.notify(f"Switched session view to: {filter_name}")
        if self.selected_ws_id:
            await self.show_workspace_details(self.selected_ws_id)

    async def action_toggle_archive_session(self) -> None:
        """Archive or reopen the currently selected session."""
        if not self.selected_session_id:
            self.notify("No session selected.", severity="warning")
            return
        session = await self.app.workspaces.get_session(self.selected_session_id)
        if not session:
            return
        if session.get("status") == "ACTIVE":
            await self.app.workspaces.close_session(self.selected_session_id)
            self.notify(f"Archived session '{session.get('name')}' (audit trail preserved).")
        else:
            await self.app.workspaces.reopen_session(self.selected_session_id)
            self.notify(f"Reopened session '{session.get('name')}' to ACTIVE.")

        if self.selected_ws_id:
            await self.show_workspace_details(self.selected_ws_id)

    def action_show_shortcuts(self) -> None:
        self.app.action_show_hotkeys()

    def action_nav_learning(self) -> None:
        if getattr(self.app, "chooser_enabled", False):
            return
        self.app.switch_screen("tool_browser")

    async def action_new_workspace(self) -> None:
        default_name = datetime.now().strftime("%H:%M:%S")

        async def handle_create_workspace(name: Optional[str]) -> None:
            if name is None:
                return
            name = name.strip() or default_name
            try:
                ws_id = await self.app.workspaces.create_workspace(name)
                await self.refresh_workspaces()
                ws_list = self.query_one("#workspace_list", ListView)
                for i, child in enumerate(ws_list.children):
                    if child.id == f"ws_{ws_id}":
                        ws_list.index = i
                        break
                await self.show_workspace_details(ws_id)
                self.notify(f"Created workspace '{name}'")
            except ValueError as e:
                self.notify(str(e), severity="error")

        self.app.push_screen(
            RenameDialog("New Workspace Name", default_name), handle_create_workspace
        )

    async def action_new_session(self) -> None:
        if not self.selected_ws_id:
            self.notify("Select a workspace first.", severity="error")
            return
        default_name = datetime.now().strftime("%H:%M:%S")

        async def handle_create_session(name: Optional[str]) -> None:
            if name is None:
                return
            name = name.strip() or default_name
            try:
                sess_id = await self.app.workspaces.create_session(self.selected_ws_id, name)
                await self.refresh_session_list()
                sess_list = self.query_one("#session_list", ListView)
                for i, child in enumerate(sess_list.children):
                    if child.id == f"sess_{sess_id}":
                        sess_list.index = i
                        break
                await self.show_session_details(sess_id)
                self.notify(f"Created session '{name}'")
            except ValueError as e:
                self.notify(str(e), severity="error")

        self.app.push_screen(RenameDialog("New Session Name", default_name), handle_create_session)
