"""Specialized widgets for Power Mode."""

import asyncio
import json
import os
import re
import shlex
from datetime import UTC, datetime
from typing import Any, Dict, List

from ether.schemas.power import JobStatus, JobStatusEnum
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.geometry import Offset
from textual.screen import ModalScreen
from textual.widgets import Input, Label, ListItem, ListView, Static, Tree

from cyguide.ui.presentation import build_ip_to_name_map, format_node_label
from cyguide.ui.widgets.controls import ShortcutHints


def _format_elapsed(seconds: float) -> str:
    secs = max(0, int(seconds))
    if secs < 60:
        return f"{secs:02d}s"
    mins, s = divmod(secs, 60)
    if mins < 60:
        return f"{mins:02d}m:{s:02d}s"
    hrs, m = divmod(mins, 60)
    return f"{hrs:02d}h:{m:02d}m:{s:02d}s"


class EntityBrowser(Tree):
    """Hierarchical browser for findings in the current session."""

    ALLOW_SELECT = False

    def __init__(self, **kwargs):
        super().__init__("ENTITY BROWSER", **kwargs)
        self.root.expand()
        self.filter_query: str = ""
        self._last_graph_data: Dict[str, Any] = {}

    @property
    def last_graph_data(self) -> Dict[str, Any]:
        """Cached entity graph data from the last refresh."""
        return self._last_graph_data

    def set_filter(self, query: str) -> None:
        """Update search filter and preserve query."""
        self.filter_query = (query or "").strip().lower()

    def cursor_label_region(self):
        """Return the rendered label region for the active cursor row."""
        return self._get_label_region(self.cursor_line)

    async def refresh_entities(self, graph_data: Dict[str, Any]):
        """Update the tree based on fresh nodes and edges from the store, preserving branch states."""
        if (
            self._last_graph_data is not None
            and self._last_graph_data == graph_data
            and getattr(self, "_last_filter_query", None) == self.filter_query
            and len(self.root.children) > 0
        ):
            return

        self._last_graph_data = graph_data
        self._last_filter_query = self.filter_query
        # Capture current expanded states if any
        expanded_keys = set()

        def collect_expanded(tree_node):
            if getattr(tree_node, "is_expanded", False):
                key = (
                    tree_node.data.get("id")
                    if (tree_node.data and "id" in tree_node.data)
                    else str(tree_node.label).split(" (")[0]
                )
                expanded_keys.add(key)
            for child in getattr(tree_node, "children", []):
                collect_expanded(child)

        collect_expanded(self.root)

        self.clear()

        def should_expand(key: str, default: bool = True) -> bool:
            if self.filter_query:
                return True
            if not expanded_keys:
                return default
            return key in expanded_keys

        nodes = graph_data.get("nodes", [])
        edges = graph_data.get("edges", [])

        # Build node lookup map
        node_map = {n["id"]: n for n in nodes}

        # Build children map: parent_id -> list of child_ids
        children_map = {n["id"]: [] for n in nodes}
        # A set to keep track of nodes that have a parent (to identify roots)
        has_parent = set()

        for edge in edges:
            src = edge["source_id"]
            dst = edge["target_id"]
            if src in children_map and dst in node_map:
                children_map[src].append(dst)
                has_parent.add(dst)

        # Build IP-to-Name / Hostname / Alias mapping across all nodes and DNS records
        ip_to_name = build_ip_to_name_map(nodes)

        def get_label(node: Dict[str, Any]) -> str:
            return format_node_label(node, ip_to_name)

        MAX_DISPLAY_PER_CATEGORY = 200

        def add_node_to_tree(parent_tree_node, node_id: str, depth: int = 0):
            node = node_map[node_id]
            label = get_label(node)
            child_ids = children_map.get(node_id, [])

            if child_ids:
                is_exp = should_expand(node_id, True)
                new_tree_node = parent_tree_node.add(
                    label, data={"id": node_id, "type": node["schema_type"]}, expand=is_exp
                )
                visible_children = child_ids[:MAX_DISPLAY_PER_CATEGORY]
                for cid in visible_children:
                    add_node_to_tree(new_tree_node, cid, depth + 1)
                if len(child_ids) > MAX_DISPLAY_PER_CATEGORY:
                    remaining = len(child_ids) - MAX_DISPLAY_PER_CATEGORY
                    new_tree_node.add_leaf(
                        f"[dim #94a3b8]… {remaining} more (filter with search)[/]"
                    )
            else:
                parent_tree_node.add_leaf(label, data={"id": node_id, "type": node["schema_type"]})

        def populate_category(root_node, item_list: list):
            visible_items = item_list[:MAX_DISPLAY_PER_CATEGORY]
            for item in visible_items:
                add_node_to_tree(root_node, item["id"])
            if len(item_list) > MAX_DISPLAY_PER_CATEGORY:
                remaining = len(item_list) - MAX_DISPLAY_PER_CATEGORY
                root_node.add_leaf(f"[dim #94a3b8]… {remaining} more (filter with search)[/]")

        if self.filter_query:
            q = self.filter_query
            matching_ids = set()
            for n in nodes:
                st = n.get("schema_type", "").lower()
                lbl = get_label(n).lower()
                pik = n.get("pik_json", "").lower()
                data = n.get("data_json", "").lower()
                extra_match = False
                if st == "network.host":
                    try:
                        nip = json.loads(n.get("pik_json", "{}")).get("ip", "")
                        if nip in ip_to_name and q in ip_to_name[nip].lower():
                            extra_match = True
                    except Exception:
                        pass

                if q in lbl or q in st or q in pik or q in data or extra_match:
                    matching_ids.add(n["id"])

            # Propagate upwards to keep ancestor nodes visible
            parent_map = {}
            for edge in edges:
                parent_map[edge["target_id"]] = edge["source_id"]

            to_check = list(matching_ids)
            for nid in to_check:
                curr = nid
                while curr in parent_map:
                    parent = parent_map[curr]
                    matching_ids.add(parent)
                    curr = parent

            nodes = [n for n in nodes if n["id"] in matching_ids]
            node_map = {n["id"]: n for n in nodes}
            children_map = {
                n["id"]: [c for c in children_map.get(n["id"], []) if c in matching_ids]
                for n in nodes
            }
            has_parent = {c for clist in children_map.values() for c in clist}

        if not nodes:
            if self.filter_query:
                self.root.add_leaf(f"[dim #94a3b8]No matches for '{self.filter_query}'[/]")
            else:
                self.root.add_leaf("[dim #94a3b8]No entities discovered yet[/]")
            return

        # Group root nodes by logical categories
        hosts = [
            n for n in nodes if n["id"] not in has_parent and n["schema_type"] == "network.host"
        ]
        others = [
            n for n in nodes if n["id"] not in has_parent and n["schema_type"] != "network.host"
        ]

        if hosts:
            hosts_root = self.root.add(
                f"Targets ({len(hosts)})", expand=should_expand("Targets", True)
            )
            populate_category(hosts_root, hosts)

        services = [n for n in others if n["schema_type"] == "network.service"]
        web = [n for n in others if n["schema_type"].startswith("web.")]
        domains_dns = [n for n in others if n["schema_type"] in ("domain.info", "dns.record")]
        netblocks = [n for n in others if n["schema_type"] == "network.netblock"]
        creds = [n for n in others if n["schema_type"].startswith("credential.")]
        vulns = [n for n in others if n["schema_type"].startswith("vulnerability.")]
        categorized_ids = {
            n["id"] for n in (services + web + domains_dns + netblocks + creds + vulns)
        }
        misc = [n for n in others if n["id"] not in categorized_ids]

        if services:
            svc_root = self.root.add(
                f"Other Services ({len(services)})", expand=should_expand("Other Services", True)
            )
            populate_category(svc_root, services)

        if domains_dns:
            dns_root = self.root.add(
                f"Domains & DNS ({len(domains_dns)})", expand=should_expand("Domains & DNS", True)
            )
            populate_category(dns_root, domains_dns)

        if netblocks:
            net_root = self.root.add(
                f"Netblocks ({len(netblocks)})", expand=should_expand("Netblocks", True)
            )
            populate_category(net_root, netblocks)

        if web:
            web_root = self.root.add(f"Web ({len(web)})", expand=should_expand("Web", True))
            populate_category(web_root, web)

        if creds:
            cred_root = self.root.add(
                f"Credentials ({len(creds)})", expand=should_expand("Credentials", True)
            )
            populate_category(cred_root, creds)

        if vulns:
            vuln_root = self.root.add(
                f"Vulnerabilities ({len(vulns)})", expand=should_expand("Vulnerabilities", True)
            )
            populate_category(vuln_root, vulns)

        if misc:
            misc_root = self.root.add(
                f"Other Entities ({len(misc)})", expand=should_expand("Other Entities", True)
            )
            populate_category(misc_root, misc)


class JobQueue(Vertical):
    """Displays running and queued jobs."""

    class JobSelected(events.Event):
        """Emitted when a job is clicked in the list."""

        def __init__(self, job_id: str, session_id: str):
            super().__init__()
            self.job_id = job_id
            self.session_id = session_id

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._update_lock = asyncio.Lock()

    def compose(self) -> ComposeResult:
        yield ListView(id="power_job_list")

    async def update_jobs(self, jobs: List[JobStatus]):
        """Refresh the list of active jobs with live runtime and tab association."""
        async with self._update_lock:
            job_list = self.query_one("#power_job_list", ListView)
            old_idx = job_list.index

            if not jobs:
                current_first = job_list.children[0] if job_list.children else None
                if getattr(current_first, "id", None) != "empty_jobs":
                    await job_list.clear()
                    item = ListItem(
                        Static("[#8e929d]No active jobs[/]"), disabled=True, id="empty_jobs"
                    )
                    job_list.append(item)
                return

            sorted_jobs = sorted(
                jobs, key=lambda j: (j.status == JobStatusEnum.RUNNING, j.started_at), reverse=True
            )
            now = datetime.now(UTC)

            seen_ids = set()
            new_items = []
            for job in sorted_jobs:
                jid_str = str(job.job_id)
                if jid_str in seen_ids:
                    continue
                seen_ids.add(jid_str)

                if job.status == JobStatusEnum.RUNNING:
                    status_icon = "[bold #34d399]◌[/]"
                    status_text = " [bold #34d399]RUNNING[/]"
                    elapsed = (now - job.started_at).total_seconds()
                elif job.status == JobStatusEnum.DONE:
                    status_icon = "[#8e929d]●[/]"
                    status_text = " [#8e929d]DONE[/]"
                    elapsed = ((job.completed_at or now) - job.started_at).total_seconds()
                elif job.status == JobStatusEnum.FAILED:
                    status_icon = "[#f87171]×[/]"
                    status_text = " [#f87171]FAILED[/]"
                    elapsed = ((job.completed_at or now) - job.started_at).total_seconds()
                else:  # QUEUED
                    status_icon = "[#f59e0b]◌[/]"
                    status_text = " [#f59e0b]QUEUED[/]"
                    elapsed = (now - job.started_at).total_seconds()

                dur_str = f" [#8e929d]{_format_elapsed(elapsed)}[/]"
                tab_str = f" [#38bdf8]\\[{job.tab_id}][/]" if job.tab_id else ""
                cmd = job.command_snippet or job.tool_name
                if len(cmd) > 20:
                    cmd = cmd[:19] + "…"

                label = f"{status_icon}{tab_str} {cmd} [#8e929d]{job.job_id.hex[:4]}[/]{dur_str}{status_text}"
                new_items.append((jid_str, str(job.session_id), label))

            # Check if items can be updated in place without clearing
            current_ids = [getattr(c, "job_id", None) for c in job_list.children]
            expected_ids = [item[0] for item in new_items]

            if current_ids == expected_ids:
                for i, (_, _, label) in enumerate(new_items):
                    try:
                        job_list.children[i].query_one(Static).update(label)
                    except Exception:
                        pass
            else:
                await job_list.clear()
                for j_id, s_id, label in new_items:
                    item = ListItem(Static(label))
                    item.job_id = j_id
                    item.session_id = s_id
                    job_list.append(item)

            if old_idx is not None and old_idx < len(job_list.children):
                job_list.index = old_idx

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle job selection in the queue."""
        if hasattr(event.item, "job_id") and hasattr(event.item, "session_id"):
            self.post_message(self.JobSelected(event.item.job_id, event.item.session_id))


_SKIPPED_CONTEXT_KEYS = frozenset({"LHOST", "IFACE", "IP"})


class ContextModal(ModalScreen[None]):
    """Compact, scrollable modal showing workspace-specific variables."""

    BINDINGS = [
        Binding("escape", "close_modal", "Close", show=False),
        Binding("f3", "close_modal", "Close", show=False),
    ]

    def __init__(self, resolved_vars: Dict[str, Any] | None = None, **kwargs):
        super().__init__(**kwargs)
        self._resolved_vars = dict(resolved_vars or {})

    def compose(self) -> ComposeResult:
        filtered = {
            k: v
            for k, v in self._resolved_vars.items()
            if str(k).upper() not in _SKIPPED_CONTEXT_KEYS
        }
        if filtered:
            body_text = "\n".join(f"${k} = {v}" for k, v in filtered.items())
        else:
            body_text = "No session variables yet."

        with Vertical(id="context_modal"):
            with Horizontal(id="context_modal_header"):
                yield Label("◆ SESSION CONTEXT", id="context_modal_title")
                yield Label("Esc / F3 Close", id="context_modal_hint")
            with VerticalScroll(id="context_modal_scroll"):
                yield Static(body_text, id="context_modal_body", markup=False)

    def action_close_modal(self) -> None:
        self.dismiss(None)


class CommandPalette(Vertical):
    """Command prompt with on-demand session context."""

    can_focus = False

    @property
    def allow_vertical_scroll(self) -> bool:
        return False

    @property
    def allow_horizontal_scroll(self) -> bool:
        return False

    def _scroll_to(self, *args, **kwargs) -> bool:
        return False

    def scroll_to(self, *args, **kwargs) -> None:
        pass

    def scroll_relative(self, *args, **kwargs) -> None:
        pass

    def scroll_to_region(self, *args, **kwargs) -> Offset:
        return Offset(0, 0)

    def scroll_to_widget(self, *args, **kwargs) -> bool:
        return True

    class Submitted(Input.Submitted):
        """Event emitted when a command is submitted."""

        def __init__(
            self,
            command: str,
            tool_name: str,
            expanded_params: List[str],
            input: Input,
            is_manual_shell: bool = False,
            new_tab: bool = False,
        ):
            super().__init__(input, command)
            self.tool_name = tool_name
            self.expanded_params = expanded_params
            self.is_manual_shell = is_manual_shell
            self.new_tab = new_tab

    class ShowShortcutsRequest(events.Event):
        """Request to show the shortcuts help dialog."""

        pass

    class CloseTabRequest(events.Event):
        """Request to close the active tab."""

        pass

    class KillJobRequest(events.Event):
        """Request to kill the job in the active tab."""

        pass

    class ExportRequest(events.Event):
        """Request to export the session."""

        pass

    class NextSessionRequest(events.Event):
        """Request to switch to the next session."""

        pass

    class PrevSessionRequest(events.Event):
        """Request to switch to the previous session."""

        pass

    class CopyTabRequest(events.Event):
        """Request to copy active tab log to clipboard."""

        pass

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.resolved_vars: Dict[str, Any] = {}
        self.history: List[str] = []
        self.history_index: int = -1
        self.shell_locked: bool = False
        self._force_new_tab: bool = False
        self.cwd = os.getcwd()

    def compose(self) -> ComposeResult:
        with Horizontal(id="palette_header"):
            with Horizontal(id="palette_header_left"):
                yield Label("● Tool", id="mode_status")
            yield Label("│", id="palette_header_sep")
            yield ShortcutHints("F3 Context", "F1 Help", "Esc Back", id="shortcuts_hint")
        yield Input(
            value="> ",
            placeholder="Enter command (e.g. nmap -sV target or !ls)...",
            id="command_input",
        )

    def update_context(
        self, resolved_vars: Dict[str, Any], is_registered_tool: bool = True, cwd: str = ""
    ):
        """Update the resolved workspace variables and active mode indicator."""
        self.resolved_vars = dict(resolved_vars or {})
        self.cwd = cwd
        self._update_mode_label()

    def _update_mode_label(self):
        mode_label = self.query_one("#mode_status", Label)
        cmd_input = self.query_one("#command_input", Input)

        if self.shell_locked:
            mode_label.update("● Shell locked")
            mode_label.set_class(True, "shell-mode")
        elif cmd_input.value.startswith("!"):
            mode_label.update("● Shell")
            mode_label.set_class(True, "shell-mode")
        else:
            mode_label.update("● Tool")
            mode_label.set_class(False, "shell-mode")

    def _open_context_modal(self) -> None:
        """Open the workspace context modal and restore focus/draft on dismiss."""
        cmd_input = self.query_one("#command_input", Input)
        prev_focus = self.app.focused
        cursor_pos = cmd_input.cursor_position if prev_focus is cmd_input else None

        def _restore_focus(_result: None) -> None:
            target = prev_focus if prev_focus is not None else cmd_input
            try:
                target.focus()
                if target is cmd_input and cursor_pos is not None:
                    cmd_input.cursor_position = min(cursor_pos, len(cmd_input.value))
            except Exception:
                pass

        self.app.push_screen(ContextModal(self.resolved_vars), callback=_restore_focus)

    def on_key(self, event: events.Key) -> None:
        """Handle Up/Down arrows, '!' shortcut, Tab completion, and Tab management shortcuts."""
        cmd_input = self.query_one("#command_input", Input)

        # Intercept shortcuts that Input normally consumes
        if event.key == "f1":
            event.stop()
            event.prevent_default()
            self.post_message(self.ShowShortcutsRequest())
            return
        elif event.key == "f3":
            event.stop()
            event.prevent_default()
            self._open_context_modal()
            return
        elif event.key == "ctrl+w":
            if cmd_input.has_focus:
                return
            event.stop()
            event.prevent_default()
            self.post_message(self.CloseTabRequest())
            return
        elif event.key == "ctrl+y":
            event.stop()
            event.prevent_default()
            self.post_message(self.CopyTabRequest())
            return
        elif event.key == "ctrl+k":
            event.stop()
            event.prevent_default()
            self.post_message(self.KillJobRequest())
            return
        elif event.key == "ctrl+e":
            event.stop()
            event.prevent_default()
            self.post_message(self.ExportRequest())
            return
        elif event.key == "ctrl+right":
            event.stop()
            event.prevent_default()
            self.post_message(self.NextSessionRequest())
            return
        elif event.key == "ctrl+left":
            event.stop()
            event.prevent_default()
            self.post_message(self.PrevSessionRequest())
            return

        elif event.key in ("shift+enter", "alt+enter", "ctrl+j"):
            self._force_new_tab = True
            asyncio.create_task(cmd_input.action_submit())
            event.stop()
            event.prevent_default()
            return

        # Protect the 2-char "> " / "! " prefix during local editing keys
        if cmd_input.has_focus and cmd_input.value.startswith(("> ", "! ")):
            if event.key in ("home", "ctrl+a"):
                cmd_input.cursor_position = 2
                event.stop()
                event.prevent_default()
                return
            if event.key == "left" and cmd_input.cursor_position <= 2:
                cmd_input.cursor_position = 2
                event.stop()
                event.prevent_default()
                return
            if event.key in ("backspace", "ctrl+w") and cmd_input.cursor_position <= 2:
                event.stop()
                event.prevent_default()
                return

        # '!' shortcut: Toggle prefix
        if event.character == "!" and not self.shell_locked:
            if not cmd_input.has_focus:
                event.stop()
                event.prevent_default()
                cmd_input.focus()
            return

        # Tab completion in Locked mode
        if event.key == "tab" and self.shell_locked:
            event.stop()
            event.prevent_default()
            self._handle_tab_completion(cmd_input)
            return

        if event.key == "up":
            if self.history and self.history_index < len(self.history) - 1:
                self.history_index += 1
                cmd_input.value = self.history[-(self.history_index + 1)]
                cmd_input.cursor_position = len(cmd_input.value)
        elif event.key == "down":
            if self.history_index > 0:
                self.history_index -= 1
                cmd_input.value = self.history[-(self.history_index + 1)]
                cmd_input.cursor_position = len(cmd_input.value)
            elif self.history_index == 0:
                self.history_index = -1
                mode_label = self.query_one("#mode_status", Label)
                cmd_input.value = "! " if mode_label.has_class("shell-mode") else "> "
                cmd_input.cursor_position = 2

    def _handle_tab_completion(self, cmd_input: Input) -> None:
        """Simple filename completion for the current CWD."""
        if not self.cwd or not os.path.isdir(self.cwd):
            return

        val = cmd_input.value
        pos = cmd_input.cursor_position

        # Find the word being typed
        before_cursor = val[:pos]
        parts = before_cursor.split()
        if not parts:
            return

        last_word = parts[-1]

        try:
            # List files in CWD
            files = os.listdir(self.cwd)
            matches = [f for f in files if f.startswith(last_word)]

            if len(matches) == 1:
                # Complete the word
                completion = matches[0][len(last_word) :]
                cmd_input.value = before_cursor + completion + val[pos:]
                cmd_input.cursor_position = pos + len(completion)
            elif len(matches) > 1:
                # Find common prefix
                common = os.path.commonprefix(matches)
                if len(common) > len(last_word):
                    completion = common[len(last_word) :]
                    cmd_input.value = before_cursor + completion + val[pos:]
                    cmd_input.cursor_position = pos + len(completion)
        except Exception:
            pass

    def on_input_changed(self, event: Input.Changed) -> None:
        """Ensure the prefix (> or !) is never deleted and handle pattern-based toggles."""
        val = event.value

        # 1. Pattern-based mode toggle (ONLY if it's the only character after prefix)
        if val == "> !":
            event.input.value = "! "
            event.input.cursor_position = 2
            self._update_mode_label()
            return
        elif val == "! !":
            event.input.value = "> "
            event.input.cursor_position = 2
            self._update_mode_label()
            return

        # Redundant multiple prefix protection: e.g. "> >", "! !", "> !", "! >", ">>", "!!"
        if val.startswith(("> >", "! !", "> !", "! >", ">>", "!!")):
            active_prefix = "! " if (self.shell_locked or val.startswith("!")) else "> "
            clean_tail = val.lstrip(">! ")
            event.input.value = active_prefix + clean_tail
            event.input.cursor_position = len(event.input.value)
            self._update_mode_label()
            return

        # 2. Prefix protection: Ensure "> " or "! " prefix stays intact
        expected_prefix = "! " if self.shell_locked else "> "
        if val in (">", "!"):
            event.input.value = val + " "
            event.input.cursor_position = 2
        elif val.startswith((">", "!")) and not val.startswith(("> ", "! ")):
            old_pos = event.input.cursor_position
            event.input.value = val[0] + " " + val[1:]
            event.input.cursor_position = max(2, old_pos + 1)
        elif not val.startswith(("> ", "! ")):
            if "> " in val or "! " in val:
                for marker in ("> ", "! "):
                    if marker in val:
                        head, tail = val.split(marker, 1)
                        event.input.value = marker + head + tail
                        event.input.cursor_position = 2 + len(head)
                        break
            else:
                event.input.value = expected_prefix + val.lstrip()
                event.input.cursor_position = len(event.input.value)

        self._update_mode_label()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Intercept input and bubble a custom event."""
        event.stop()
        raw_cmd = event.value.strip()
        if not raw_cmd:
            return

        # Record History
        if not self.history or self.history[-1] != raw_cmd:
            self.history.append(raw_cmd)
        self.history_index = -1

        # Determine mode from prefix
        is_manual_shell = raw_cmd.startswith("!") or self.shell_locked

        # Strip all leading prefix symbols (> or !) and whitespace
        clean_cmd = re.sub(r"^[>!\s]+", "", raw_cmd).strip()

        if not clean_cmd:
            event.input.value = "! " if is_manual_shell and not self.shell_locked else "> "
            return

        parts = clean_cmd.split()
        if not parts:
            return
        tool_name = parts[0]
        params_str = clean_cmd[len(tool_name) :].strip()

        try:
            params = [params_str] if is_manual_shell else shlex.split(params_str)
        except ValueError as exc:
            self.notify(f"Invalid arguments: {exc}", severity="error")
            return

        # Clear input and restore the active prefix (sticky mode)
        event.input.value = "! " if is_manual_shell and not self.shell_locked else "> "
        if self.shell_locked:
            event.input.value = "! "

        # The screen will handle the rejection if tool_name is not registered and ! wasn't used
        self.post_message(
            self.Submitted(
                clean_cmd,
                tool_name,
                params,
                event.input,
                is_manual_shell,
                new_tab=self._force_new_tab,
            )
        )
        self._force_new_tab = False
