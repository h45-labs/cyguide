"""Modal dialogs for saving and loading Learning Mode laboratory checkpoints (.cyglab)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import List, Optional

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.geometry import Region
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, ListView

from cyguide.pedagogy.learning import LearningSession
from cyguide.ui.presentation import build_wordmark
from cyguide.ui.widgets.controls import ActionBar, InlineRename, ShortcutHints
from cyguide.ui.widgets.panes import DashboardRow, PaneEmptyState


class SaveCheckpointModal(ModalScreen[Optional[str]]):
    """Modal dialog prompting the student for a checkpoint file name."""

    DEFAULT_CSS = """
    SaveCheckpointModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.75);
    }
    """

    BINDINGS = [
        ("escape", "dismiss_modal", "Cancel"),
    ]

    def __init__(
        self,
        default_name: str = "",
        tool_name: str = "",
        target: str = "",
        tools_used: Optional[List[str]] = None,
        findings_count: int = 0,
    ):
        super().__init__()
        self.default_name = default_name
        self.tool_name = tool_name
        self.target = target
        self.tools_used = tools_used or (
            [tool_name] if tool_name and tool_name != "learning" else []
        )
        self.findings_count = findings_count

    def compose(self) -> ComposeResult:
        with Vertical(id="checkpoint_modal_card", classes="checkpoint_save_card"):
            with Horizontal(id="checkpoint_modal_header"):
                yield Label(
                    build_wordmark("  /  Save Checkpoint"),
                    id="checkpoint_modal_title",
                    markup=False,
                )
                yield ShortcutHints("[Esc] Cancel", id="checkpoint_modal_hint")

            target_display = self.target if self.target else "Universal Target"
            badge_text = (
                f"LAB ({len(self.tools_used)} TOOLS)"
                if len(self.tools_used) > 1
                else (self.tools_used[0].upper() if self.tools_used else "LAB")
            )
            with Horizontal(id="checkpoint_modal_meta_row"):
                yield Label(
                    badge_text,
                    classes="checkpoint_tool_badge",
                    markup=False,
                )
                yield Label(
                    f"Target: [bold #38bdf8]{target_display}[/bold #38bdf8]",
                    id="checkpoint_modal_meta_target",
                )
                if self.tools_used and len(self.tools_used) > 1:
                    tools_str = ", ".join(self.tools_used)
                    yield Label(
                        f"Tools: [bold #a78bfa]{tools_str}[/bold #a78bfa]",
                        id="checkpoint_modal_meta_tools",
                    )
                if self.findings_count > 0:
                    yield Label(
                        f"Findings: [bold #34d399]{self.findings_count}[/bold #34d399]",
                        id="checkpoint_modal_meta_findings",
                    )
                yield Label("0o600 Private", classes="checkpoint_sec_badge", markup=False)

            yield Label(
                "Serializes terminal stdout, multi-tool graph findings, AI tutor dialogue, and lab notes into a universal .cyglab archive.",
                id="checkpoint_modal_desc",
                markup=False,
            )

            yield Label("Checkpoint File Name:", classes="checkpoint_input_label", markup=False)
            yield Input(
                value=self.default_name,
                placeholder="e.g. nmap_lab_portscan",
                id="checkpoint_name_input",
            )

            with ActionBar(classes="dialog_buttons dialog-actions"):
                yield Button(
                    "Cancel",
                    id="checkpoint_cancel_btn",
                    classes="action-secondary action-compact",
                )
                yield Button(
                    "Save Checkpoint",
                    variant="primary",
                    id="checkpoint_confirm_btn",
                    classes="action-primary action-compact",
                )

    def on_mount(self) -> None:
        def focus_input():
            try:
                inp = self.query_one("#checkpoint_name_input", Input)
                inp.focus()
            except Exception:
                pass

        self.call_after_refresh(focus_input)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "checkpoint_name_input":
            self._submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "checkpoint_confirm_btn":
            self._submit()
        elif event.button.id == "checkpoint_cancel_btn":
            self.dismiss(None)

    def _submit(self) -> None:
        try:
            val = self.query_one("#checkpoint_name_input", Input).value.strip()
            if not val:
                val = self.default_name
            # sanitize filename
            import re

            clean_name = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", val)
            if not clean_name.endswith(".cyglab"):
                clean_name += ".cyglab"
            self.dismiss(clean_name)
        except Exception:
            self.dismiss(None)

    def action_dismiss_modal(self) -> None:
        self.dismiss(None)


class LoadCheckpointModal(ModalScreen[Optional[str]]):
    """Modal dialog displaying available .cyglab checkpoints to restore."""

    DEFAULT_CSS = """
    LoadCheckpointModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.75);
    }
    """

    BINDINGS = [
        ("escape", "dismiss_modal", "Cancel"),
        ("f2", "rename_selected", "Rename"),
        ("delete", "request_delete", "Delete"),
    ]

    def __init__(self, checkpoints_dir: str):
        super().__init__()
        self.checkpoints_dir = checkpoints_dir
        self.checkpoints: List[dict] = LearningSession.list_checkpoints(self.checkpoints_dir)
        self._pending_delete_index: Optional[int] = None

    def _title_text(self) -> Text:
        title = build_wordmark("  /  Load checkpoint")
        title.append(f" ({len(self.checkpoints)})", style="bold #7dd3fc")
        return title

    @staticmethod
    def _format_saved_at(item: dict) -> str:
        saved = item.get("saved_at", "")[:16].replace("T", " ")
        if not saved and item.get("mtime"):
            saved = datetime.fromtimestamp(item["mtime"], tz=timezone.utc).strftime(
                "%Y-%m-%d %H:%M"
            )
        return saved

    @classmethod
    def _checkpoint_row(cls, item: dict) -> DashboardRow:
        name = item["filename"]
        row = DashboardRow(name.removesuffix(".cyglab"), cls._format_saved_at(item))
        row.tooltip = Text(name)
        return row

    def compose(self) -> ComposeResult:
        with Vertical(id="checkpoint_modal_card", classes="checkpoint_load_card"):
            yield Label(self._title_text(), id="checkpoint_modal_title", markup=False)

            if self.checkpoints:
                listing = ListView(
                    *(self._checkpoint_row(item) for item in self.checkpoints),
                    id="checkpoint_list_view",
                )
                listing.styles.height = min(10, len(self.checkpoints))
                yield listing
                yield Label(id="checkpoint_details", markup=False)
                if any(item.get("notes_preview") for item in self.checkpoints):
                    yield Label(id="checkpoint_notes", markup=False)
            else:
                yield PaneEmptyState("No saved checkpoints", "Press Ctrl+S in Learn to save one.")

            yield Label("Enter Save  ·  Esc Cancel", id="checkpoint_edit_keys")
            with ActionBar(classes="dialog_buttons dialog-actions"):
                hints = ["Esc Cancel"]
                if self.checkpoints:
                    hints = ["F2 Rename", "Del Delete", "Esc Cancel", "↑↓ Browse", "Enter Load"]
                yield ShortcutHints(*hints, id="checkpoint_keys")
                yield Button(
                    "Cancel",
                    id="checkpoint_load_cancel_btn",
                    classes="action-secondary action-compact",
                )
                if self.checkpoints:
                    yield Button(
                        "Load",
                        variant="primary",
                        id="checkpoint_load_confirm_btn",
                        classes="action-primary action-compact",
                    )

    def on_mount(self) -> None:
        if self.checkpoints:
            self.query_one(ListView).focus()
        else:
            self.query_one(Button).focus()

    def on_resize(self) -> None:
        if self.checkpoints:
            self.call_after_refresh(self._reveal_selection)

    def _reveal_selection(self) -> None:
        selected = self.query_one(ListView).highlighted_child
        if selected is not None:
            selected.scroll_visible(animate=False)

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if self._pending_delete_index is not None:
            if event.list_view.index != self._pending_delete_index:
                event.list_view.index = self._pending_delete_index
            return
        self._update_details(event.list_view.index)

    def _update_details(self, index: Optional[int]) -> None:
        if index is None or not (0 <= index < len(self.checkpoints)):
            return
        item = self.checkpoints[index]
        tools = item.get("tools_used") or [item.get("tool_name") or "Lab"]
        size = item.get("size_bytes", 0) / 1024
        parts = [", ".join(tools), item.get("target") or "No target"]
        if item.get("nodes_count"):
            parts.append(f"Findings: {item['nodes_count']}")
        if item.get("log_count"):
            parts.append(f"Logs: {item['log_count']}")
        parts.append(f"{size:.1f} KB" if size < 1024 else f"{size / 1024:.2f} MB")
        details = self.query_one("#checkpoint_details", Label)
        details.remove_class("checkpoint_inline_error")
        details.update("  ·  ".join(parts))
        for notes in self.query("#checkpoint_notes").results(Label):
            notes.update(" ".join(item.get("notes_preview", "").split()))

    def _show_checkpoint_error(self, message: Optional[str]) -> None:
        details = self.query_one("#checkpoint_details", Label)
        if message:
            details.add_class("checkpoint_inline_error")
            details.update(message)
        elif details.has_class("checkpoint_inline_error"):
            self._update_details(self.query_one(ListView).index)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "rename_selected":
            return (
                bool(self.checkpoints)
                and self._pending_delete_index is None
                and not self.query("#inline_rename")
            )
        if action == "request_delete":
            return (
                bool(self.checkpoints)
                and self._pending_delete_index is None
                and not self.query("#inline_rename")
                and self.query_one(ListView).has_focus
            )
        return super().check_action(action, parameters)

    async def on_key(self, event: events.Key) -> None:
        if self._pending_delete_index is None:
            return
        event.stop()
        event.prevent_default()
        if event.key in ("y", "Y"):
            await self._confirm_delete()
        elif event.key == "escape":
            self._cancel_delete()

    def action_request_delete(self) -> None:
        if not self.checkpoints or self._pending_delete_index is not None:
            return
        if self.query("#inline_rename"):
            return
        listing = self.query_one(ListView)
        index = listing.index
        if not listing.has_focus or index is None or not (0 <= index < len(self.checkpoints)):
            return
        self._pending_delete_index = index
        stem = self.checkpoints[index]["filename"].removesuffix(".cyglab")
        self.query_one("#checkpoint_edit_keys", Label).update("Y Delete / Esc Cancel")
        self.add_class("confirming_delete")
        self._show_checkpoint_error(f"Delete {stem}?")

    def _cancel_delete(self) -> None:
        index = self._pending_delete_index
        self._pending_delete_index = None
        self.remove_class("confirming_delete")
        self.query_one("#checkpoint_edit_keys", Label).update("Enter Save  ·  Esc Cancel")
        self._update_details(index)
        self.query_one(ListView).focus()

    async def _confirm_delete(self) -> None:
        index = self._pending_delete_index
        if index is None:
            return
        item = self.checkpoints[index]
        self._cancel_delete()
        try:
            LearningSession.delete_checkpoint(self.checkpoints_dir, item["path"])
        except ValueError as err:
            self._show_checkpoint_error(str(err))
            return
        except OSError:
            self._show_checkpoint_error("Unable to delete checkpoint.")
            return

        self.checkpoints.pop(index)
        self.query_one("#checkpoint_modal_title", Label).update(self._title_text())
        listing = self.query_one(ListView)
        if self.checkpoints:
            await listing.pop(index)
            next_index = min(index, len(self.checkpoints) - 1)
            listing.index = next_index
            listing.styles.height = min(10, len(self.checkpoints))
            self._update_details(next_index)
            listing.focus()
            self.call_after_refresh(self._reveal_selection)
        else:
            await listing.remove()
            await self.query_one("#checkpoint_details", Label).remove()
            for notes in self.query("#checkpoint_notes").results(Label):
                await notes.remove()
            for load_btn in self.query("#checkpoint_load_confirm_btn").results(Button):
                await load_btn.remove()
            card = self.query_one("#checkpoint_modal_card", Vertical)
            await card.mount(
                PaneEmptyState("No saved checkpoints", "Press Ctrl+S in Learn to save one."),
                before=self.query_one("#checkpoint_edit_keys", Label),
            )
            self.query_one("#checkpoint_keys", ShortcutHints).set_hints("Esc Cancel")
            self.query_one("#checkpoint_load_cancel_btn", Button).focus()

    async def action_rename_selected(self) -> None:
        if not self.checkpoints or self.query("#inline_rename"):
            return
        listing = self.query_one(ListView)
        index = listing.index
        row = listing.highlighted_child
        if index is None or not isinstance(row, DashboardRow) or not row.is_mounted:
            return
        item = self.checkpoints[index]
        current_name = item["filename"].removesuffix(".cyglab")

        async def save(new_name: str) -> None:
            try:
                new_path = LearningSession.rename_checkpoint(
                    self.checkpoints_dir,
                    item["path"],
                    new_name,
                )
            except OSError as err:
                raise ValueError("Unable to rename checkpoint.") from err
            new_filename = os.path.basename(new_path)
            item["path"] = new_path
            item["filename"] = new_filename
            row.update_content(new_filename.removesuffix(".cyglab"), self._format_saved_at(item))
            row.tooltip = Text(new_filename)

        def anchor() -> Optional[Region]:
            if not row.is_mounted:
                return None
            # A shorter viewport can temporarily hide the row before the resize
            # callback scrolls it back into view. Keep the draft mounted.
            region = row.name_label.content_region
            if not region.overlaps(listing.scrollable_content_region):
                row.scroll_visible(animate=False)
            return region

        await self.mount(
            InlineRename(
                listing,
                current_name,
                anchor,
                save,
                on_error=self._show_checkpoint_error,
            )
        )

    def on_descendant_focus(self, event: events.DescendantFocus) -> None:
        if isinstance(event.widget, InlineRename):
            self.add_class("renaming")
        elif self._pending_delete_index is not None and event.widget is not self.query_one(
            ListView
        ):
            self.query_one(ListView).focus()

    def on_descendant_blur(self, event: events.DescendantBlur) -> None:
        if isinstance(event.widget, InlineRename):
            self.remove_class("renaming")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if self._pending_delete_index is not None:
            return
        self._confirm_selected()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if self._pending_delete_index is not None:
            return
        if event.button.id == "checkpoint_load_confirm_btn":
            self._confirm_selected()
        elif event.button.id == "checkpoint_load_cancel_btn":
            self.dismiss(None)

    def _confirm_selected(self) -> None:
        if self._pending_delete_index is not None:
            return
        index = self.query_one(ListView).index
        if index is not None:
            self.dismiss(self.checkpoints[index]["path"])

    def action_dismiss_modal(self) -> None:
        if self._pending_delete_index is not None:
            self._cancel_delete()
            return
        self.dismiss(None)
